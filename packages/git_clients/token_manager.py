from packages.db.models.repository import Repository
from packages.db.db import db
import datetime

def set_git_client_token(git_client, repo_id: int):
    """
    Sets the access token for the given Git client.
    :param git_client: The Git client instance.
    :param provider: The Git provider (e.g., 'github', 'gitlab').
    :param repo_id: The ID of the repository.
    """
    # Fetch repository details from the database
    repo = Repository.query.filter_by(repo_id=repo_id).first()

    if not repo:
        raise ValueError(f"Repository not found for repo_id '{repo_id}'")

    if is_token_expired(repo):
        repo.access_token = refresh_access_token(repo.provider, repo.refresh_token)
        db.session.commit()

    # Set the token in the Git client
    git_client.set_token(repo.access_token)

def is_token_expired(repo: Repository) -> bool:
    """
    Check if the access token is expired.
    :param repo: The repository object containing token details.
    :return: True if the token is expired, False otherwise.
    """
    # Assuming tokens expire after 1 hour
    token_lifetime = datetime.timedelta(hours=1)
    return (datetime.datetime.utcnow() - repo.updated_at) > token_lifetime

def refresh_access_token(provider: str, refresh_token: str) -> str:
    """
    Refresh the access token using the refresh token.
    :param provider: The Git provider (e.g., 'github', 'gitlab').
    :param refresh_token: The refresh token to use for generating a new access token.
    :return: The new access token.
    """
    if provider == "github":
        # Example GitHub token refresh logic
        # Replace this with actual GitHub API calls
        return "new_github_access_token"
    elif provider == "gitlab":
        # Example GitLab token refresh logic
        # Replace this with actual GitLab API calls
        return "new_gitlab_access_token"
    else:
        raise ValueError(f"Unsupported provider: {provider}")