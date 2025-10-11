import os
import requests
import base64
from typing import List, Dict, Any, Optional
from .git_client import GitClient
from typing import List, Dict, Any
from packages.enums import GitEventTypeEnum
from config import Config

import re
import subprocess

import logging

logger = logging.getLogger('DocuMind_Server')


class GitHubClientError(Exception):
    """Custom exception for GitHub client errors."""
    pass



class GitHubClient(GitClient):
    """
    GitHub-specific implementation of the GitClientInterface.
    Handles all GitHub API interactions.
    """

    def __init__(self, token: Optional[str] = None):
        """
        Initialize GitHub client.
        Args:
            token: GitHub personal access token
        """
        self.token = token
        
        self.api_base_url = Config.github_url
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }

    def set_token(self, token: Optional[str]) -> None:
        """Set GitHub token."""
        self.token = token
        self.headers["Authorization"] = f"Bearer {self.token}"
    
    def _make_request(self, method: str, url: str, **kwargs) -> requests.Response:
        """Make HTTP request with consistent error handling."""
        try:
            response = requests.request(method, url, headers=self.headers, **kwargs)
            return response
        except requests.exceptions.RequestException as e:
            raise GitHubClientError(f"github req fail: {e}")
    
    def _parse_repo_path(self, repo_path: str) -> tuple:
        """Parse repo_path into owner and repo name."""
        parts = repo_path.split('/')
        if len(parts) != 2:
            raise GitHubClientError(
                f"Invalid repo_path format: '{repo_path}'. Expected 'owner/repo'"
            )
        return parts[0], parts[1]
    
    def get_git_url(self, payload):
        """Get git url from payload"""
        return payload.get("repository", {}).get("clone_url")
    
    def get_repo_path(self, payload):
        """Get repo path from payload"""
        return payload.get("repository", {}).get("full_name")
    
    def get_pr_branch(self, payload):
        """Get pull request branch"""
        return payload.get("pull_request", {}).get("head", {}).get("ref")
    
    def clone_repo(self, git_url: str, vector_repo_id: str):
        """Clone repository and return repo_id and whether it was already cloned."""

        repo_clone_path = os.path.join(Config.BASE_DIR, vector_repo_id)

        if not os.path.exists(repo_clone_path):
            os.makedirs(repo_clone_path, exist_ok=True)
            logger.info(f"Cloning fresh repo into {repo_clone_path}...")

            # Validate GitHub URL format
            if not re.match(r"https://github\.com/[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+(\.git)?/?$", git_url):
                raise ValueError(f"Invalid GitHub URL format: {git_url}")

            clone_url = git_url
            if self.token:
                clone_url = git_url.replace("https://", f"https://oauth2:{self.token}@")

            subprocess.run(["git", "clone", clone_url, repo_clone_path], check=True)
            logger.info("Repository cloned successfully.")
            return vector_repo_id, False  # False = not already cloned
        else:
            logger.info(f"Repo already cloned at {repo_clone_path}")
            return vector_repo_id, True   # True = already cloned
    
    def get_file_or_dir_content(self, repo_path: str, path: str, ref: str) -> str | list:
        """Fetch file/dir content from GitHub."""
        try:
            owner, repo = self._parse_repo_path(repo_path)
            url = f"{self.api_base_url}/repos/{owner}/{repo}/contents/{path}"
            params = {'ref': ref}
            
            response = self._make_request("GET", url, params=params)
            if response.status_code == 404:
                logger.warning(f"file '{path}' not found in '{repo_path}' at ref '{ref}'")
                return None
                
            response.raise_for_status()
            
            file_data = response.json()
            if isinstance(file_data, list):
                dir_content = []

                for item in file_data:
                    dir_content.append({
                        'name': item['name'],
                        'type': item['type'],
                        'path': item['path']
                    })
                return dir_content
            
            content = base64.b64decode(file_data['content']).decode('utf-8')
            return content
        except GitHubClientError:
            logger.error(f"failed to fetch file/dir content for path '{path}' in repo '{repo_path}' at ref '{ref}'")
            return None
        except Exception as e:
            logger.error(f"An unexpected error occurred while fetching file/dir content for path '{path}': {e}")
            return None
    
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
        owner, repo = self._parse_repo_path(repo_path)
        
        # First, get the root tree SHA for the given ref (branch, tag, or commit).
        commit_url = f"{self.api_base_url}/repos/{owner}/{repo}/commits/{ref}"
        commit_response = self._make_request("GET", commit_url)
        commit_response.raise_for_status()
        root_tree_sha = commit_response.json()['commit']['tree']['sha']

        all_paths = []
        trees_to_process = [(root_tree_sha, "")]  # A queue of (tree_sha, parent_path)

        while trees_to_process:
            sha, parent_path = trees_to_process.pop(0)
            
            tree_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/trees/{sha}"
            tree_response = self._make_request("GET", tree_url) # Non-recursive call
            tree_response.raise_for_status()
            
            tree_contents = tree_response.json().get('tree', [])

            for item in tree_contents:
                # Construct the full path for the item
                current_path = os.path.join(parent_path, item['path'])
                all_paths.append(current_path)

                # If the item is a directory (tree), add it to the queue to be processed.
                if item['type'] == 'tree':
                    trees_to_process.append((item['sha'], current_path))
        
        return all_paths
    
    def get_file_diff(self, repo_path: str, base_ref: str, head_ref: str) -> Dict[str, Any]:
        """Get diff between two refs."""
        owner, repo = self._parse_repo_path(repo_path)
        url = f"{self.api_base_url}/repos/{owner}/{repo}/compare/{base_ref}...{head_ref}"
        
        response = self._make_request("GET", url)
        response.raise_for_status()
        
        data = response.json()
        files = []
        total_additions = 0
        total_deletions = 0
        
        for file in data.get('files', []):
            files.append({
                'filename': file['filename'],
                'status': file['status'],
                'additions': file.get('additions', 0),
                'deletions': file.get('deletions', 0),
                'patch': file.get('patch', ''),
                'previous_filename': file.get('previous_filename')
            })
            total_additions += file.get('additions', 0)
            total_deletions += file.get('deletions', 0)
        
        return {
            'files': files,
            'total_additions': total_additions,
            'total_deletions': total_deletions,
            'commits': data.get('total_commits', 0)
        }
    
    # def get_repository_tree(self, repo_path: str, ref: str, recursive: bool = False) -> List[Dict]:
    #     """Get repository file tree."""
    #     owner, repo = self._parse_repo_path(repo_path)
        
    #     # First get the tree SHA for the ref
    #     ref_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/ref/heads/{ref}"
    #     ref_response = self._make_request("GET", ref_url)
        
    #     if ref_response.status_code == 404:
    #         # Try as a direct commit SHA
    #         commit_url = f"{self.api_base_url}/repos/{owner}/{repo}/commits/{ref}"
    #         commit_response = self._make_request("GET", commit_url)
    #         commit_response.raise_for_status()
    #         tree_sha = commit_response.json()['commit']['tree']['sha']
    #     else:
    #         ref_response.raise_for_status()
    #         commit_sha = ref_response.json()['object']['sha']
            
    #         # Get commit to find tree SHA
    #         commit_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/commits/{commit_sha}"
    #         commit_response = self._make_request("GET", commit_url)
    #         commit_response.raise_for_status()
    #         tree_sha = commit_response.json()['tree']['sha']
        
    #     # Get the tree
    #     tree_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/trees/{tree_sha}"
    #     params = {'recursive': '1' if recursive else '0'}
    #     tree_response = self._make_request("GET", tree_url, params=params)
    #     tree_response.raise_for_status()
        
    #     tree_data = tree_response.json()
    #     result = []
    #     for item in tree_data.get('tree', []):
    #         result.append({
    #             'path': item['path'],
    #             'type': item['type'],  # 'blob' for file, 'tree' for directory
    #             'size': item.get('size', 0),
    #             'sha': item['sha'],
    #             'url': item.get('url')
    #         })
        
    #     return result
    
    def push_commit(self, repo_path: str, branch: str, commit_message: str,
                    changes: List[Dict]) -> str:
        """
        Push multiple file changes as a single commit.
        This uses the low-level Git API for atomic commits.
        """
        owner, repo = self._parse_repo_path(repo_path)

        logger.info(f"Pushing commit....")
        
        # Get current branch reference - note: using /git/ref/ for GET
        ref_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/ref/heads/{branch}"
        ref_response = self._make_request("GET", ref_url)
        ref_response.raise_for_status()
        current_commit_sha = ref_response.json()['object']['sha']

        logger.info(f"Current commit SHA: {current_commit_sha}, pushing commit")
        
        # Get current commit to get tree
        commit_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/commits/{current_commit_sha}"
        commit_response = self._make_request("GET", commit_url)
        commit_response.raise_for_status()
        base_tree_sha = commit_response.json()['tree']['sha']

        logger.info(f"Base tree SHA: {base_tree_sha}, pushing commit")

        logger.info(f"{len(changes)} changes to push, pushing commit")
        
        # Create blobs for each file change
        tree_items = []
        for change in changes:
            action = change.get('action', 'create')
            file_path = change['file_path']

            logger.info(f"pushing commit for {file_path}")
            
            if action == 'delete':
                logger.info(f"deleting {file_path} for push commit")
                tree_items.append({
                    'path': file_path,
                    'mode': '100644',
                    'type': 'blob',
                    'sha': None  # null means delete
                })
            else:
                content = change['content']
                blob_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/blobs"
                blob_payload = {
                    'content': content,
                    'encoding': 'utf-8'
                }

                logger.info(f"creating blob for {file_path}")

                blob_response = self._make_request("POST", blob_url, json=blob_payload)
                blob_response.raise_for_status()
                blob_sha = blob_response.json()['sha']

                logger.info(f"blob created for {file_path}")
                
                tree_items.append({
                    'path': file_path,
                    'mode': '100644',
                    'type': 'blob',
                    'sha': blob_sha
                })
        
        # Create new tree
        tree_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/trees"
        tree_payload = {
            'base_tree': base_tree_sha,
            'tree': tree_items
        }

        logger.info(f"creating new tree for push commit")

        tree_response = self._make_request("POST", tree_url, json=tree_payload)
        tree_response.raise_for_status()
        new_tree_sha = tree_response.json()['sha']

        logger.info(f"new tree created for push commit")
        
        # Create new commit
        commit_create_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/commits"
        commit_payload = {
            'message': commit_message,
            'tree': new_tree_sha,
            'parents': [current_commit_sha]
        }

        logger.info(f"creating new commit payload for push commit")

        commit_create_response = self._make_request("POST", commit_create_url, json=commit_payload)
        commit_create_response.raise_for_status()
        new_commit_sha = commit_create_response.json()['sha']
        
        # Update branch reference - note: using /git/refs/ (with 's') for PATCH
        ref_update_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/refs/heads/{branch}"
        ref_update_payload = {
            'sha': new_commit_sha,
            'force': False
        }

        logger.info(f"updating branch reference for push commit")

        ref_update_response = self._make_request("PATCH", ref_update_url, json=ref_update_payload)
        ref_update_response.raise_for_status()
        
        return new_commit_sha
    
    # def create_branch(self, repo_path: str, branch_name: str, from_ref: str) -> str:
    #     """Create a new branch."""
    #     owner, repo = self._parse_repo_path(repo_path)
        
    #     # Get SHA of source ref
    #     ref_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/ref/heads/{from_ref}"
    #     ref_response = self._make_request("GET", ref_url)
        
    #     if ref_response.status_code == 404:
    #         raise GitHubClientError(f"Source ref '{from_ref}' not found")
        
    #     ref_response.raise_for_status()
    #     base_sha = ref_response.json()['object']['sha']
        
    #     # Create new branch
    #     create_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/refs"
    #     payload = {
    #         "ref": f"refs/heads/{branch_name}",
    #         "sha": base_sha
    #     }
        
    #     create_response = self._make_request("POST", create_url, json=payload)
        
    #     if create_response.status_code == 422:
    #         raise GitHubClientError(f"Branch '{branch_name}' already exists")
        
    #     create_response.raise_for_status()
        
    #     return f"Successfully created branch '{branch_name}' from '{from_ref}'"
    
    # def list_branches(self, repo_path: str) -> List[str]:
    #     """List all branches."""
    #     owner, repo = self._parse_repo_path(repo_path)
    #     url = f"{self.api_base_url}/repos/{owner}/{repo}/branches"
        
    #     response = self._make_request("GET", url)
    #     response.raise_for_status()
        
    #     branches = response.json()
    #     return [branch['name'] for branch in branches]
    
    # def get_commit_history(self, repo_path: str, ref: str, limit: int = 10) -> List[Dict]:
    #     """Get commit history."""
    #     owner, repo = self._parse_repo_path(repo_path)
    #     url = f"{self.api_base_url}/repos/{owner}/{repo}/commits"
    #     params = {
    #         'sha': ref,
    #         'per_page': min(limit, 100)
    #     }
        
    #     response = self._make_request("GET", url, params=params)
    #     response.raise_for_status()
        
    #     commits = response.json()
    #     result = []
    #     for commit in commits:
    #         result.append({
    #             'sha': commit['sha'],
    #             'short_sha': commit['sha'][:7],
    #             'message': commit['commit']['message'],
    #             'author': commit['commit']['author']['name'],
    #             'date': commit['commit']['author']['date'],
    #             'url': commit['html_url']
    #         })
        
    #     return result
    
    # def create_pull_request(self, repo_path: str, title: str, body: str,
    #                        head_branch: str, base_branch: str) -> Dict[str, Any]:
    #     """Create a pull request."""
    #     owner, repo = self._parse_repo_path(repo_path)
    #     url = f"{self.api_base_url}/repos/{owner}/{repo}/pulls"
        
    #     payload = {
    #         "title": title,
    #         "head": head_branch,
    #         "base": base_branch,
    #         "body": body
    #     }
        
    #     response = self._make_request("POST", url, json=payload)
        
    #     if response.status_code == 422:
    #         raise GitHubClientError(
    #             f"Could not create PR. A PR from '{head_branch}' to '{base_branch}' "
    #             "may already exist or there's a validation error"
    #         )
        
    #     response.raise_for_status()
        
    #     pr_data = response.json()
    #     return {
    #         'number': pr_data['number'],
    #         'url': pr_data['html_url'],
    #         'state': pr_data['state'],
    #         'title': pr_data['title']
    #     }
    
    # def get_repository_info(self, repo_path: str) -> Dict[str, Any]:
    #     """Get repository information."""
    #     owner, repo = self._parse_repo_path(repo_path)
    #     url = f"{self.api_base_url}/repos/{owner}/{repo}"
        
    #     response = self._make_request("GET", url)
    #     response.raise_for_status()
        
    #     data = response.json()
    #     return {
    #         'name': data['name'],
    #         'full_name': data['full_name'],
    #         'description': data.get('description'),
    #         'language': data.get('language'),
    #         'stars': data['stargazers_count'],
    #         'forks': data['forks_count'],
    #         'open_issues': data['open_issues_count'],
    #         'default_branch': data['default_branch'],
    #         'created_at': data['created_at'],
    #         'updated_at': data['updated_at'],
    #         'url': data['html_url'],
    #         'private': data['private']
    #     }

    def get_pr_base_sha(self, payload):
        base_sha = payload.get("pull_request", {}).get("base", {}).get("sha")
        return base_sha

    def get_pr_head_sha(self, payload):
        head_sha = payload.get("pull_request", {}).get("head", {}).get("sha")
        return head_sha

    def get_repo_path(self, payload):
        repo_path = payload.get("repository", {}).get("full_name")
        return repo_path

    def validate_event(self, event_type: str, repo_config: dict, payload: dict) -> bool:
        if event_type == GitEventTypeEnum.PUSH.value:
            ref = payload.get('ref', 'N/A')
            if repo_config.monitor_branch == ref.split('/')[-1]:
                return True
            else:
                return False
        elif event_type == GitEventTypeEnum.PR_LABEL.value:
            action = payload.get('action', 'N/A')
            if action == 'labeled' and payload.get('label', {}).get('name', 'N/A') == repo_config.triggers.get('pr_label', 'N/A') and payload.get('pull_request', {}).get('base', {}).get('ref', 'N/A').split('/')[-1] == repo_config.monitor_branch:
                return True
            else:
                return False
        elif event_type == GitEventTypeEnum.BASELINE_COMMIT.value:
            # todo: incomplete logic
            return True
        else:
            return False
        

    def get_push_changed_files(self, payload):
        removed_files = set()
        added_files = set()
        modified_files = set()

        for commit in payload.get("commits", []):

            for file_list in ["added"]:
                added_files.update(commit.get(file_list, []))

            for file_list in ["removed"]:
                removed_files.update(commit.get(file_list, []))

            for file_list in ["modified"]:
                modified_files.update(commit.get(file_list, []))

        return list(added_files), list(removed_files), list(modified_files)
    
    
    def download_file(self, repo_path: str, file_path: str, ref: str, local_dir: str = ".") -> str:
        """
        Download a file from GitLab and save it to the local directory.

        Args:
            repo_path: GitLab repo path (namespace/project)
            file_path: Path of the file in the repo
            ref: Branch, tag, or commit SHA
            local_dir: Directory to save the file (default: current directory)

        Returns:
            The local file path where content is saved
        """
        content = self.get_file_content(repo_path, file_path, ref)

        # Ensure directory exists
        os.makedirs(local_dir, exist_ok=True)

        # Extract just the filename, not the full repo path
        local_file_path = os.path.join(local_dir, os.path.basename(file_path))

        with open(local_file_path, "w", encoding="utf-8") as f:
            f.write(content)

        return local_file_path
