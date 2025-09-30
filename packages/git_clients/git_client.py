from abc import ABC, abstractmethod
from typing import List, Dict, Any

class git_client(ABC):
    """
    An interface defining the contract for all Git provider operations.
    The agent core will only ever interact with this interface.
    """

    @abstractmethod
    def get_file_content(self, repo_path: str, file_path: str, ref: str) -> str:
        """Fetches the content of a single file at a specific commit or branch."""
        pass

    @abstractmethod
    def get_file_diff(self, repo_path: str, base_ref: str, head_ref: str) -> Dict[str, Any]:
        """Gets the 'before' and 'after' content for files changed between two refs."""
        pass

    @abstractmethod
    def get_repository_tree(self, repo_path: str, ref: str, recursive: bool) -> List[Dict]:
        """Gets the file and directory structure of the repository."""
        pass

    @abstractmethod
    def push_commit(self, repo_path: str, branch: str, commit_message: str, changes: List[Dict]) -> str:
        """
        Commits one or more file changes to a branch.
        'changes' is a list of {'file_path': '...', 'content': '...'}.
        Returns the new commit hash or relevant URL.
        """
        pass

    @abstractmethod
    def validate_event(self, event_type: str, repo_config: dict, payload: dict) -> bool:
        """"
        Validates git client webhook events,
        impose checks and config restrictions
        """
        pass

    @abstractmethod    
    def get_push_changed_files(payload):
        """
        gets all the changed files in a push event
        """
        pass

    @abstractmethod
    def get_pr_base_sha(payload):
        """
        returns base sha of a pr
        """
        pass

    @abstractmethod
    def get_pr_head_sha(payload):
        """
        returns head sha of a pr
        """
        pass

    @abstractmethod
    def get_repo_path(payload):
        """
        returns repo path of a pr
        """
        pass