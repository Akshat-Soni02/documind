from packages.db.models.repository import Repository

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
        # "access_token": repo.access_token,
        # "refresh_token": repo.refresh_token
    }