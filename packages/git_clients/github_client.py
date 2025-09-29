from git_client import GitClientInterface
from typing import List, Dict, Any


class github_client(GitClientInterface):
    # add the methods
    def get_file_content(self, repo_path: str, file_path: str, ref: str) -> str:
        pass

    def get_file_diff(self, repo_path: str, base_ref: str, head_ref: str) -> Dict[str, Any]:
        pass

    def get_repository_tree(self, repo_path: str, ref: str, recursive: bool) -> List[Dict]:
        pass

    def push_commit(self, repo_path: str, branch: str, commit_message: str, changes: List[Dict]) -> str:
        pass