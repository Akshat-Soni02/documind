from packages.db.models.repository import Repository
from services.db_helper.user_service import get_by_username
from packages.db.db import db
import logging

logger = logging.getLogger('DocuMind_Server')


def get_repository_details(repo_id):
    """
    Fetch repository details from the database using repo_id.
    :param repo_id: The ID of the repository.
    :return: A dictionary containing repository details (provider, repo_path, etc.), or None if not found or an error occurs.
    """
    try:
        repo = Repository.query.filter_by(repo_id=repo_id).first()
        if not repo:
            logger.info(f"Repository with ID {repo_id} not found.")
            return None
        return {
            "provider": repo.provider,
            "repo_path": repo.repo_path
        }
    except Exception as e:
        logger.error(f"Error fetching repository details for repo_id {repo_id}: {e}")
        return None


def add_repository_details(repo_id, provider, repo_path, username):
    """
    Add repository details to the database.
    :param:
        repo_id: The ID of the repository.
        provider: The provider of the repository (e.g., GitHub, GitLab).
        repo_path: The path to the repository.
        username: The username associated with the repository.
    :return: The created Repository object, or None if the user is not found or an error occurs.
    """
    try:
        user = get_by_username(username)
        if not user:
            logger.warning(f"User '{username}' not found. Cannot add repository.")
            return None
        repo = Repository(repo_id=repo_id, provider=provider, repo_path=repo_path, user_id=user.id)
        db.session.add(repo)
        db.session.commit()
        logger.info(f"Repository {repo_path} (ID: {repo_id}) added successfully for user {username}.")
        return repo
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error adding repository {repo_path} (ID: {repo_id}) for user {username}: {e}")
        return None