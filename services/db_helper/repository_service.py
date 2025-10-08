from packages.db.models.repository import Repository
from services.db_helper.user_service import get_by_username


def get_repository_details(repo_id):
    """
    Fetch repository details from the database using repo_id.
    :param repo_id: The ID of the repository.
    :return: A dictionary containing repository details (provider, repo_path, etc.), or None if not found.
    """
    repo = Repository.query.filter_by(repo_id=repo_id).first()
    if not repo:
        return None

    return {
        "provider": repo.provider,
        "repo_path": repo.repo_path
    }


def add_repository_details(repo_id, provider, repo_path, username):
    """
    Add repository details to the database.
    params:
        repo_id: The ID of the repository.
        provider: The provider of the repository (e.g., GitHub, GitLab).
        repo_path: The path to the repository.
        username: The username associated with the repository.
    return:
        None
    """
    user = get_by_username(username)
    if not user:
        print("User not found to add repo")
        return None

    repo = Repository(repo_id=repo_id, provider=provider, repo_path=repo_path, user_id=user.id)
    repo.save()
    return repo