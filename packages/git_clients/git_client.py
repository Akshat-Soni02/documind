"""
This module defines the abstract base class for Git client implementations.
It establishes a standard interface for interacting with different Git providers
(e.g., GitHub, GitLab) to perform operations like fetching content, comparing
refs, and committing changes.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple

class GitClient(ABC):
    """
    Abstract Base Class for Git Provider Clients.
     defines the contract that all concrete implementations (GitHub, GitLab, etc.) 
     must fulfill.
    """

    def __init__(self, token: Optional[str] = None):
        self.token = token

    @abstractmethod
    def set_token(self, token: Optional[str]) -> None:
        """Sets the authentication token for the Git client."""
        pass

    @abstractmethod
    def get_git_url(self, payload: Dict[str, Any]) -> Optional[str]:
        """Extracts the Git clone URL from a webhook payload."""
        pass

    @abstractmethod
    def get_repo_path(self, payload: Dict[str, Any]) -> Optional[str]:
        """Extracts the full repository name/path (e.g., 'owner/repo') from a payload."""
        pass

    @abstractmethod
    def get_pr_branch(self, payload: Dict[str, Any]) -> Optional[str]:
        """Extracts the source branch name of a Pull/Merge Request from a payload."""
        pass

    @abstractmethod
    def get_pr_base_sha(self, payload: Dict[str, Any]) -> Optional[str]:
        """Extracts the base commit SHA of a Pull/Merge Request from a payload."""
        pass

    @abstractmethod
    def get_pr_head_sha(self, payload: Dict[str, Any]) -> Optional[str]:
        """Extracts the head commit SHA of a Pull/Merge Request from a payload."""
        pass

    @abstractmethod
    def _parse_repo_path(self, repo_path: str) -> Tuple[str, str]:
        """Parses a repository path into its constituent owner and repository name parts."""
        pass

    @abstractmethod
    def clone_repo(self, git_url: str, vector_repo_id: str) -> Tuple[str, bool]:
        """Clones the repository locally and returns the local path and a 'was_cloned' flag."""
        pass

    @abstractmethod
    def get_file_or_dir_content(self, repo_path: str, path: str, ref: str) -> Any:
        """
        Retrieves the content of a file or a listing of a directory at a specific ref.
        
        Returns:
            str: If the path is a file.
            List[Dict]: If the path is a directory (metadata about children).
            None: If the path does not exist.
        """
        pass

    @abstractmethod
    def get_tree(self, repo_path: str, ref: str) -> List[str]:
        """
        Fetches the complete directory structure (file paths) of the repository at a ref.
        """
        pass

    @abstractmethod
    def get_file_diff(self, repo_path: str, base_ref: str, head_ref: str) -> Dict[str, Any]:
        """
        Computes the differences between two refs and returns metadata about changed files.
        """
        pass

    @abstractmethod
    def push_commit(self, repo_path: str, branch: str, commit_message: str, changes: List[Dict[str, Any]]) -> str:
        """
        Performs an atomic commit of multiple file changes to the specified branch.
        Each change in 'changes' should have 'file_path', 'content', and 'action'.
        """
        pass

    @abstractmethod
    def validate_event(self, event_type: str, repo_config: Any, payload: Dict[str, Any]) -> bool:
        """
        Validates if an incoming webhook event should trigger a workflow based on configuration.
        """
        pass

    @abstractmethod
    def get_push_changed_files(self, payload: Dict[str, Any]) -> Tuple[List[str], List[str], List[str]]:
        """
        Extracts added, removed, and modified files from a push event payload.
        """
        pass