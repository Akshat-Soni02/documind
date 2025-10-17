from packages.dto.repo_config import RepoConfig
from packages.git_clients.factory import get_git_client, get_repo_id
from packages.git_clients.token_manager import set_git_client_token
from packages.enums import GitClientEnum, GitEventTypeEnum

from config import Config

from packages.vector.vector_db import ingest_repository, check_repo_exists

from services.agent_core.dispatcher import Dispatcher
from services.db_helper.repository_service import get_repository_details, add_repository_details

import logging
import yaml

from banners import BANNERS

logger = logging.getLogger('DocuMind_Server')


# we check the type of event we got
# two types of events we listen -> push and tag
# if its a push we check if its branch matches the monitoring branch by looking yml
# if yes we update the db
# if its a tag to PR we check if the tag matches the yml tag, also if the pr is raised to correct merge in monitoring branch or not

# also this finds coming hook's provider

# we might need to develop an extension for the authentication part

# this triggers one of the dispatchers -> label dispatcher, new code in main dispatcher and possibly newly adding to a repo dispatcher

# here once we read the configs from the yml we should transform that to an object to pass to downstream service

# this is actually where we recieve message from pub/sub
# there is a cloud functiion which listens the event and 
# pushes to pub/sub which then do a push to our workflow

# cloud function -> most important for the security reason, 
# should check if the request is actually coming from github/gitlab
# then the pub/sub is to safely handle the messages(we don't loose any hits)
# and pass that to our server

# for repo identification we use repo's id
# we remove owner section from data sent

# type of events - push, tag & baseline commit(ignoring this for now)


def event_handler(event):
    """
    Handles incoming events from Pub/Sub, determines the event source (GitHub/GitLab),
    and routes the event to the appropriate workflow based on its type.

    Supported Event Types:
    - GitHub: 'push', 'pull_request'
    - GitLab: 'Push Hook', 'Merge Request Hook'

    Args:
        event (dict): The event payload received from Pub/Sub. It should include:
            - 'event_source': The source of the event (e.g., GitHub, GitLab).
            - 'event_type_header': The type of event (e.g., 'push', 'pull_request').

    Returns:
        tuple: A response message and HTTP status code.
    """
    source = event.get('event_source')
    event_type = event.get('event_type_header')
    logger.info(f"Received event from '{source}' of type '{event_type}'")
    try:
        if source is None or event_type is None:
            logger.warning("Source or event_type missing in the event payload.")
            return "Source or event_type missing", 200
        
        logger.info(f"Received event from {source} of type {event_type}")
        logger.info(f"predefined sources: {GitClientEnum.GITHUB.value}, {GitClientEnum.GITLAB.value}")

        if source not in [GitClientEnum.GITHUB.value, GitClientEnum.GITLAB.value]:
            logger.warning(f"Unknown event source: {source}")
            return "Unknown event source", 200
        
        git_client_instance = get_git_client(source)
        repo_id = get_repo_id(event, source)

        repo_path = git_client_instance.get_repo_path(event)
        if not repo_path:
            logger.warning("Repository path not found in the event payload")
            return "Repository path not found", 200
        
        
        set_git_client_token(git_client=git_client_instance, repo_id=repo_id)
        print(f"repo path: {repo_path} having access_token: {git_client_instance.token}")

        repo_config_data = git_client_instance.get_file_or_dir_content(repo_path, Config.DEFAULT_YML_PATH, Config.DEFAULT_YML_BRANCH)
        repo_config_yml = yaml.safe_load(repo_config_data)
        logger.info(repo_config_yml)

        repo_config_instance = RepoConfig(repo_config_yml, source)
        monitoring_branch = repo_config_instance.get_monitoring_branch()

        vector_repo_id = f"{repo_id}_{monitoring_branch}"


        dispatcher_instance = Dispatcher(git_client_instance, repo_config_instance)

        if event_type == 'push' or event_type == 'Push Hook':
            if git_client_instance.validate_event(GitEventTypeEnum.PUSH.value, repo_config_instance, event):
                logger.info(BANNERS["PUSH"])
                # check if the repo data exists in repo db, if not add the details in the repo db
                if not get_repository_details(repo_id):
                    provider = source
                    repo_path = git_client_instance.get_repo_path(event)
                    username = git_client_instance._parse_repo_path(repo_path)[0] # Assuming username is the first part of repo_path
                    add_repository_details(repo_id, provider, repo_path, username)

                logger.info(f"Valid push event from {source}, running workflow")
                dispatcher_instance.push_dispatcher(event, vector_repo_id)
            else:
                logger.info(f"Invalid push event from {source}, skipping workflow")
        elif event_type == 'pull_request' or event_type == 'Merge Request Hook':
            if git_client_instance.validate_event(GitEventTypeEnum.PR_LABEL.value, repo_config_instance, event):
                logger.info(BANNERS["PR_LABEL"])

                # check if the repo data exists in repo db, if not add the details in the repo db
                if not get_repository_details(repo_id):
                    provider = source
                    repo_path = git_client_instance.get_repo_path(event)
                    username = git_client_instance._parse_repo_path(repo_path)[0] # Assuming username is the first part of repo_path
                    add_repository_details(repo_id, provider, repo_path, username)

                logger.info(f"Valid pull request label event from {source}, running workflow")
                dispatcher_instance.label_dispatcher(event, repo_id, vector_repo_id)
            else:
                logger.info(f"Invalid pull request label event from {source}, skipping workflow")
        else:
            logger.warning(f"Received unhandled {source} event type: {event_type}")

        return "Event processed successfully", 200
    except Exception as e:
        logger.error(f"Error processing event: {e}", exc_info=True)
        return f"Error processing event: {e}", 500
