import requests
from config import Config
from packages.db.models.repository import Repository
from packages.db.models.user import User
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
    
    user = User.query.filter_by(id=repo.user_id).first()

    if is_token_expired(user):
        user.access_token = refresh_access_token(repo.provider, user.refresh_token)
        db.session.commit()

    # Set the token in the Git client
    git_client.set_token(user.access_token)

def is_token_expired(user: User) -> bool:
    """
    Check if the access token is expired.
    :param user: The user object containing token details.
    :return: True if the token is expired, False otherwise.
    """
    # Assuming tokens expire after 1 hour
    return False
    # token_lifetime = datetime.timedelta(hours=1)
    # return (datetime.datetime.utcnow() - user.updated_at) > token_lifetime

def refresh_access_token(provider: str, refresh_token: str) -> str:
    """
    Refresh the access token using the refresh token.
    :param provider: The Git provider (e.g., 'github', 'gitlab').
    :param refresh_token: The refresh token to use for generating a new access token.
    :return: The new access token.
    """
    if provider == "github":
        # GitHub token refresh logic
        url = "https://github.com/login/oauth/access_token"
        payload = {
            "client_id": Config.GITHUB_CLIENT_ID,
            "client_secret": Config.GITHUB_CLIENT_SECRET,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token"
        }
        headers = {"Accept": "application/json"}

        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            data = response.json()
            return data.get("access_token")
        else:
            raise ValueError(f"Failed to refresh GitHub access token: {response.text}")

    elif provider == "gitlab":
        # GitLab token refresh logic
        url = "https://gitlab.com/oauth/token"
        payload = {
            "client_id": Config.GITLAB_CLIENT_ID,
            "client_secret": Config.GITLAB_CLIENT_SECRET,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token"
        }
        headers = {"Accept": "application/json"}

        response = requests.post(url, data=payload, headers=headers)
        if response.status_code == 200:
            data = response.json()
            return data.get("access_token")
        else:
            raise ValueError(f"Failed to refresh GitLab access token: {response.text}")

    else:
        raise ValueError(f"Unsupported provider: {provider}")