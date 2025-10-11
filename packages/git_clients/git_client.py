from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

# required git operations in application
# get file's content, get a push's changed files, put a commit to remote 

class GitClient(ABC):
    """
    An interface defining the contract for all Git provider operations.
    """

    @abstractmethod
    def set_token(self, token: Optional[str]) -> None:
        """
        sets token of the client
        """
        pass

    @abstractmethod
    def get_git_url(self, payload) -> str:
        """
        gets git url from payload
        """
        pass

    @abstractmethod
    def get_repo_path(self, payload) -> str:
        """
        gets repo path from payload
        """
        pass

    @abstractmethod
    def get_pr_branch(self, payload) -> str:
        """
        gets pr branch from payload
        """
        pass

    @abstractmethod
    def _parse_repo_path(self, repo_path: str) -> tuple:
        """Parse repo_path into owner and repo name."""
        pass

    @abstractmethod
    def clone_repo(self, git_url: str, vector_repo_id: str) -> tuple[str, bool]:
        """Clone repository and return repo_id and whether it was already cloned."""
        pass

    @abstractmethod
    def get_file_or_dir_content(self, repo_path: str, path: str, ref: str) -> str:
        """
        Fetches the content of a single file/directory at a specific commit or branch.

        Args:
            repo_path: Repository identifier (e.g., 'owner/repo')
            path: Path to file/directory within repository
            ref: Branch name, tag, or commit SHA

        Returns:
            Either list[str] or File content as string
        """
        pass

    @abstractmethod
    def get_tree(self, repo_path: str, ref: str) -> List[str]:
        """
        Fetch the complete repository file structure, handling pagination for large repositories.

        This function recursively fetches the tree to build a complete list of file paths.
        It makes multiple API calls to avoid truncation issues with the standard recursive tree API call.

        Args:
            repo_path: The full path to the repository (e.g., 'owner/repo').
            ref: The branch, tag, or commit SHA to get the tree for.

        Returns:
            A list of all file and directory paths in the repository.
        """
        pass

    @abstractmethod
    def get_file_diff(self, repo_path: str, base_ref: str, head_ref: str) -> Dict[str, Any]:
        """
        Gets the 'before' and 'after' content for files changed between two refs.

        Args:
            repo_path: Repository identifier
            base_ref: Base branch/commit to compare from
            head_ref: Head branch/commit to compare to

        Returns:
            Dictionary containing file diffs with structure:
            {
                'files': [
                    {
                        'filename': 'path/to/file',
                        'status': 'added|modified|removed',
                        'additions': int,
                        'deletions': int,
                        'patch': 'diff content'
                    }
                ],
                'total_additions': int,
                'total_deletions': int
            }
        """
        pass

    # @abstractmethod
    # def get_repository_tree(self, repo_path: str, ref: str, recursive: bool = False) -> List[Dict]:
    #     """
    #     Gets the file and directory structure of the repository.

    #     Args:
    #         repo_path: Repository identifier
    #         ref: Branch name, tag, or commit SHA
    #         recursive: Whether to recursively fetch all subdirectories

    #     Returns:
    #         List of dictionaries with structure:
    #         [
    #             {
    #                 'path': 'file/path',
    #                 'type': 'blob|tree',
    #                 'size': int,
    #                 'sha': 'commit_sha'
    #             }
    #         ]
    #     """
    #     pass

    @abstractmethod
    def push_commit(self, repo_path: str, branch: str, commit_message: str,
                    changes: List[Dict]) -> str:
        """
        Commits one or more file changes to a branch.

        Args:
            repo_path: Repository identifier
            branch: Target branch name
            commit_message: Commit message
            changes: List of changes with structure:
                [
                    {
                        'file_path': 'path/to/file',
                        'content': 'file content',
                        'action': 'create|update|delete'
                    }
                ]

        Returns:
            New commit hash or relevant URL
        """
        pass

    # @abstractmethod
    # def create_branch(self, repo_path: str, branch_name: str, from_ref: str) -> str:
    #     """
    #     Creates a new branch from an existing reference.

    #     Args:
    #         repo_path: Repository identifier
    #         branch_name: Name for new branch
    #         from_ref: Source branch/commit to create from

    #     Returns:
    #         Success message with branch details
    #     """
    #     pass

    # @abstractmethod
    # def list_branches(self, repo_path: str) -> List[str]:
    #     """
    #     Lists all branches in the repository.

    #     Args:
    #         repo_path: Repository identifier

    #     Returns:
    #         List of branch names
    #     """
    #     pass

    # @abstractmethod
    # def get_commit_history(self, repo_path: str, ref: str, limit: int = 10) -> List[Dict]:
    #     """
    #     Gets recent commit history for a branch.

    #     Args:
    #         repo_path: Repository identifier
    #         ref: Branch name or commit SHA
    #         limit: Maximum number of commits to retrieve

    #     Returns:
    #         List of commit dictionaries with structure:
    #         [
    #             {
    #                 'sha': 'commit_sha',
    #                 'message': 'commit message',
    #                 'author': 'author name',
    #                 'date': 'ISO date string',
    #                 'url': 'commit url'
    #             }
    #         ]
    #     """
    #     pass

    # @abstractmethod
    # def create_pull_request(self, repo_path: str, title: str, body: str,
    #                        head_branch: str, base_branch: str) -> Dict[str, Any]:
    #     """
    #     Creates a pull/merge request.

    #     Args:
    #         repo_path: Repository identifier
    #         title: PR title
    #         body: PR description
    #         head_branch: Source branch
    #         base_branch: Target branch

    #     Returns:
    #         Dictionary with PR details:
    #         {
    #             'number': int,
    #             'url': 'pr_url',
    #             'state': 'open|closed|merged'
    #         }
    #     """
    #     pass

    # @abstractmethod
    # def get_repository_info(self, repo_path: str) -> Dict[str, Any]:
    #     """
    #     Gets basic repository information.

    #     Args:
    #         repo_path: Repository identifier

    #     Returns:
    #         Dictionary with repository metadata
    #     """
    #     pass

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