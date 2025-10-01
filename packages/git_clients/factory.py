import git_client, github_client, gitlab_client
from enums import git_client

def get_git_client(provider: str) -> git_client:
    if provider == git_client.GITHUB:
        return github_client()
    elif provider == git_client.GITLAB:
        return gitlab_client()
    else:
        raise ValueError(f"Unknown provider: {provider}")
