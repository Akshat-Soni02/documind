from packages.dto.repo_config import RepoConfig
from packages.git_clients.factory import get_git_client
from packages.enums import GitClientEnum, GitEventTypeEnum

from agent_core import Dispatcher
import logging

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

    # Initialize variables for repository configuration and Git client
    repo_config_instance = None
    git_client_instance = None

    # Route the event based on its source
    if source == GitClientEnum.GITHUB:
        # Handle GitHub events
        repo_config_instance = RepoConfig(event, GitClientEnum.GITHUB)
        git_client_instance = get_git_client(GitClientEnum.GITHUB)

        if event_type == 'push':
            # Validate and process GitHub push events
            if git_client_instance.validate_event(GitEventTypeEnum.PUSH, repo_config_instance, event):
                logger.info("Valid push event from GitHub, running workflow")
        elif event_type == 'pull_request':
            # Validate and process GitHub pull request label events
            if git_client_instance.validate_event(GitEventTypeEnum.PR_LABEL, repo_config_instance, event):
                logger.info("Valid pull request label event from GitHub, running workflow")
        else:
            # Log unhandled GitHub event types
            logger.warning(f"Received unhandled GitHub event type: {event_type}")

    elif source == GitClientEnum.GITLAB:
        # Handle GitLab events
        repo_config_instance = RepoConfig(event, GitClientEnum.GITLAB)
        git_client_instance = get_git_client(GitClientEnum.GITLAB)

        if event_type == 'Push Hook':
            # Validate and process GitLab push events
            if git_client_instance.validate_event(GitEventTypeEnum.PUSH, repo_config_instance, event):
                logger.info("Valid push event from GitLab, running workflow")
        elif event_type == 'Merge Request Hook':
            # Validate and process GitLab merge request label events
            if git_client_instance.validate_event(GitEventTypeEnum.PR_LABEL, repo_config_instance, event):
                logger.info("Valid merge request label event from GitLab, running workflow")
        else:
            # Log unhandled GitLab event types
            logger.warning(f"Received unhandled GitLab event type: {event_type}")

    else:
        # Log and return an error for unknown event sources
        logger.error(f"Received message from unknown source: {source}")
        return "Unknown event source", 200

    # Return a success response for valid events
    return "Event processed successfully", 200

