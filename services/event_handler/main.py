"""
Event Handler: The core logic for routing incoming Git webhook events.
Determines the event source, validates its integrity/applicability,
and hands off to the appropriate Dispatcher.
"""

import logging
import yaml
from typing import Dict, Any, Tuple, Optional

from config import Config
from banners import BANNERS
from packages.dto.repo_config import RepoConfig
from packages.git_clients.factory import get_git_client, get_repo_id
from packages.git_clients.token_manager import set_git_client_token
from packages.enums import GitClientEnum, GitEventTypeEnum
from services.agent_core.dispatcher import Dispatcher
from services.db_helper.repository_service import get_repository_details, add_repository_details

logger = logging.getLogger('DocuMind_Server')


def event_handler(event: Dict[str, Any]) -> Tuple[str, int]:
    """
    Main entry point for processing Pub/Sub events routed from Git providers.
    
    Args:
        event: Dictionary containing source, type, and payload data.
        
    Returns:
        Tuple[str, int]: A status message and HTTP status code.
    """
    source = event.get('event_source')
    event_type = event.get('event_type_header')

    if not source or not event_type:
        logger.warning("Abort: Missing 'event_source' or 'event_type_header'.")
        return "Incomplete metadata", 200

    try:
        # 1. Source Validation
        if source not in [GitClientEnum.GITHUB.value, GitClientEnum.GITLAB.value]:
            return f"Unsupported provider: {source}", 200
        
        # 2. Client Initialization
        git_client = get_git_client(source)
        repo_id = get_repo_id(event, source)
        repo_path = git_client.get_repo_path(event)

        if not repo_path:
            return "Reference repository path missing", 200
        
        # 3. Security: Set Authentication Context
        set_git_client_token(git_client=git_client, repo_id=repo_id)

        # 4. Configuration Loading (documind.yml)
        repo_config = _load_repository_config(git_client, repo_path, source)
        if not repo_config:
            return "Documind configuration not found/invalid", 200
            
        vector_repo_id = f"{repo_id}_{repo_config.get_monitoring_branch() or 'main'}"

        # 5. Routing Logic
        dispatcher = Dispatcher(git_client, repo_config)
        
        return _route_to_dispatcher(event, event_type, repo_id, source, git_client, dispatcher, vector_repo_id)

    except Exception as e:
        logger.error(f"Event handler critical failure: {e}", exc_info=True)
        return "Internal server error during event routing", 500


# --- Internal Routing and Persistence Helpers ---

def _load_repository_config(client: Any, path: str, source: str) -> Optional[RepoConfig]:
    """Attempts to fetch and parse the documind.yml config from the remote repository."""
    try:
        raw_yml = client.get_file_or_dir_content(path, Config.DEFAULT_YML_PATH, Config.DEFAULT_YML_BRANCH)
        if not raw_yml:
            return None
        return RepoConfig(yaml.safe_load(raw_yml), source)
    except Exception as e:
        logger.error(f"Failed to load documind.yml for {path}: {e}")
        return None


def _route_to_dispatcher(event: Dict, e_type: str, r_id: int, source: str, client: Any, disp: Dispatcher, v_r_id: str) -> Tuple[str, int]:
    """Directly dispatches to Push or Label logic based on event headers."""
    
    # Handle Push Events
    if e_type in ['push', 'Push Hook']:
        if client.validate_event(GitEventTypeEnum.PUSH.value, disp.repo_config, event):
            logger.info(BANNERS["PUSH"])
            _ensure_repo_registered(r_id, source, client, event)
            disp.push_dispatcher(event, v_r_id)
            return "Push event processed", 200

    # Handle Pull Request Label Events
    elif e_type in ['pull_request', 'Merge Request Hook']:
        if client.validate_event(GitEventTypeEnum.PR_LABEL.value, disp.repo_config, event):
            logger.info(BANNERS["PR_LABEL"])
            _ensure_repo_registered(r_id, source, client, event)
            disp.label_dispatcher(event, r_id, v_r_id)
            return "Label event processed", 200

    logger.debug(f"Event {e_type} filtered or unhandled.")
    return "Event accepted but no action taken", 200


def _ensure_repo_registered(repo_id: int, source: str, git_client: Any, event: Dict[str, Any]) -> None:
    """Ensures repository metadata is preserved in our local database for cross-referencing."""
    if not get_repository_details(repo_id):
        repo_path = git_client.get_repo_path(event)
        username = git_client._parse_repo_path(repo_path)[0] if repo_path else "unknown"
        add_repository_details(repo_id, source, repo_path, username)
        logger.info(f"Auto-registered repository ID {repo_id} ({repo_path})")
