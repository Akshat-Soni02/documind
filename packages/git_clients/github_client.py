"""
GitHub-specific implementation of the GitClient.
Provides methods to interact with the GitHub REST API and handle GitHub webhook payloads.
"""

import os
import requests
import base64
import re
import subprocess
import logging
from typing import List, Dict, Any, Optional, Tuple

from config import Config
from packages.enums import GitEventTypeEnum, CommitActionEnum
from .git_client import GitClient

logger = logging.getLogger('DocuMind_Server')


class GitHubClientError(Exception):
    """Custom exception for errors specifically related to the GitHub client."""
    pass


class GitHubClient(GitClient):
    """
    Handles all interactions with GitHub, including API calls and local cloning operations.
    """

    def __init__(self, token: Optional[str] = None):
        """
        Initializes the GitHub client with optional authentication.
        """
        super().__init__(token)
        self.api_base_url = Config.github_url
        self._update_headers()

    def set_token(self, token: Optional[str]) -> None:
        """Updates the GitHub authentication token and refreshes request headers."""
        self.token = token
        self._update_headers()

    def _update_headers(self) -> None:
        """Helper to maintain consistent GitHub API headers."""
        self.headers = {
            "Authorization": f"Bearer {self.token}" if self.token else "",
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }

    def _make_request(self, method: str, url: str, **kwargs) -> requests.Response:
        """Internal helper to make HTTP requests with standardized headers and basic error logging."""
        try:
            response = requests.request(method, url, headers=self.headers, **kwargs)
            return response
        except requests.exceptions.RequestException as e:
            logger.error(f"GitHub request failed: {e}")
            raise GitHubClientError(f"HTTP Request failed: {e}")

    def _parse_repo_path(self, repo_path: str) -> Tuple[str, str]:
        """Splits a 'owner/repo' string into separate owner and repository parts."""
        parts = repo_path.split('/')
        if len(parts) != 2:
            raise GitHubClientError(f"Invalid repo_path format: '{repo_path}'. Expected 'owner/repo'")
        return parts[0], parts[1]

    # --- Payload Extraction Methods ---

    def get_git_url(self, payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("repository", {}).get("clone_url")

    def get_repo_path(self, payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("repository", {}).get("full_name")

    def get_pr_branch(self, payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("pull_request", {}).get("head", {}).get("ref")

    def get_pr_base_sha(self, payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("pull_request", {}).get("base", {}).get("sha")

    def get_pr_head_sha(self, payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("pull_request", {}).get("head", {}).get("sha")

    # --- Core Git Operations ---

    def clone_repo(self, git_url: str, vector_repo_id: str) -> Tuple[str, bool]:
        """
        Clones a repository into a local directory dedicated to its vector mapping.
        """
        repo_clone_path = os.path.join(Config.BASE_DIR, vector_repo_id)

        if os.path.exists(repo_clone_path):
            logger.info(f"Repo already exists at {repo_clone_path}")
            return vector_repo_id, True

        os.makedirs(repo_clone_path, exist_ok=True)
        
        # Security check for URL injection
        if not re.match(r"https://github\.com/[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+(\.git)?/?$", git_url):
            raise GitHubClientError(f"Invalid GitHub URL format: {git_url}")

        clone_url = git_url
        if self.token:
            clone_url = git_url.replace("https://", f"https://oauth2:{self.token}@")

        logger.info(f"Cloning fresh repository: {git_url}")
        subprocess.run(["git", "clone", clone_url, repo_clone_path], check=True)
        
        return vector_repo_id, False

    def get_file_or_dir_content(self, repo_path: str, path: str, ref: str) -> Any:
        """
        Fetches blob (file) or tree (directory) information from GitHub.
        """
        owner, repo = self._parse_repo_path(repo_path)
        url = f"{self.api_base_url}/repos/{owner}/{repo}/contents/{path}"
        
        response = self._make_request("GET", url, params={'ref': ref})
        if response.status_code == 404:
            return None
            
        response.raise_for_status()
        data = response.json()

        # Case: Directory listing
        if isinstance(data, list):
            return [{'name': item['name'], 'type': item['type'], 'path': item['path']} for item in data]
        
        # Case: Single file
        try:
            return base64.b64decode(data['content']).decode('utf-8')
        except Exception as e:
            logger.error(f"Error decoding content for {path}: {e}")
            return ""

    def get_tree(self, repo_path: str, ref: str) -> List[str]:
        """
        Recursively fetches the repository tree using the Git Trees API.
        Handles nested structures by manually traversing directories to avoid size limits.
        """
        owner, repo = self._parse_repo_path(repo_path)
        
        # Identify the root tree SHA for the commit
        commit_url = f"{self.api_base_url}/repos/{owner}/{repo}/commits/{ref}"
        res = self._make_request("GET", commit_url)
        res.raise_for_status()
        root_tree_sha = res.json()['commit']['tree']['sha']

        all_paths = []
        queue = [(root_tree_sha, "")]

        while queue:
            sha, parent = queue.pop(0)
            url = f"{self.api_base_url}/repos/{owner}/{repo}/git/trees/{sha}"
            
            tree_res = self._make_request("GET", url)
            tree_res.raise_for_status()
            
            for item in tree_res.json().get('tree', []):
                full_path = os.path.join(parent, item['path'])
                all_paths.append(full_path)
                if item['type'] == 'tree':
                    queue.append((item['sha'], full_path))
        
        return all_paths

    def get_file_diff(self, repo_path: str, base_ref: str, head_ref: str) -> Dict[str, Any]:
        """
        Compares two references and returns detailed file-level changes.
        """
        owner, repo = self._parse_repo_path(repo_path)
        url = f"{self.api_base_url}/repos/{owner}/{repo}/compare/{base_ref}...{head_ref}"
        
        res = self._make_request("GET", url)
        res.raise_for_status()
        data = res.json()
        
        files = []
        total_add = 0
        total_del = 0
        
        for f in data.get('files', []):
            files.append({
                'filename': f['filename'],
                'status': f['status'],
                'additions': f.get('additions', 0),
                'deletions': f.get('deletions', 0),
                'patch': f.get('patch', ''),
                'previous_filename': f.get('previous_filename')
            })
            total_add += f.get('additions', 0)
            total_del += f.get('deletions', 0)
        
        return {
            'files': files,
            'total_additions': total_add,
            'total_deletions': total_del,
            'commits': data.get('total_commits', 0)
        }

    def push_commit(self, repo_path: str, branch: str, commit_message: str, changes: List[Dict[str, Any]]) -> str:
        """
        Performs an atomic multi-file commit using GitHub's Low-Level Git Data API.
        Sequence: Create Blobs -> Create Tree -> Create Commit -> Update Ref.
        """
        owner, repo = self._parse_repo_path(repo_path)

        # 1. Get current reference
        ref_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/ref/heads/{branch}"
        ref_res = self._make_request("GET", ref_url)
        ref_res.raise_for_status()
        parent_sha = ref_res.json()['object']['sha']
        
        # 2. Get base tree
        commit_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/commits/{parent_sha}"
        commit_res = self._make_request("GET", commit_url)
        commit_res.raise_for_status()
        base_tree_sha = commit_res.json()['tree']['sha']

        # 3. Create Blobs and Tree Items
        tree_items = []
        for change in changes:
            file_path = change['file_path']
            action = change.get('action', CommitActionEnum.CREATE.value)

            if action == CommitActionEnum.DELETE.value:
                tree_items.append({'path': file_path, 'mode': '100644', 'type': 'blob', 'sha': None})
            else:
                blob_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/blobs"
                blob_res = self._make_request("POST", blob_url, json={'content': change['content'], 'encoding': 'utf-8'})
                blob_res.raise_for_status()
                tree_items.append({
                    'path': file_path, 
                    'mode': '100644', 
                    'type': 'blob', 
                    'sha': blob_res.json()['sha']
                })
        
        # 4. Create New Tree
        tree_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/trees"
        tree_res = self._make_request("POST", tree_url, json={'base_tree': base_tree_sha, 'tree': tree_items})
        tree_res.raise_for_status()
        new_tree_sha = tree_res.json()['sha']
        
        # 5. Create New Commit
        commit_create_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/commits"
        commit_payload = {'message': commit_message, 'tree': new_tree_sha, 'parents': [parent_sha]}
        commit_gen_res = self._make_request("POST", commit_create_url, json=commit_payload)
        commit_gen_res.raise_for_status()
        new_commit_sha = commit_gen_res.json()['sha']
        
        # 6. Update Branch Reference
        ref_update_url = f"{self.api_base_url}/repos/{owner}/{repo}/git/refs/heads/{branch}"
        update_res = self._make_request("PATCH", ref_update_url, json={'sha': new_commit_sha, 'force': False})
        update_res.raise_for_status()
        
        return new_commit_sha

    def validate_event(self, event_type: str, repo_config: Any, payload: Dict[str, Any]) -> bool:
        """
        Validates GitHub events against repository configuration.
        Checks if the event source branch matches the monitored branch.
        """
        if event_type == GitEventTypeEnum.PUSH.value:
            ref = payload.get('ref', '')
            return repo_config.monitor_branch == ref.split('/')[-1]

        if event_type == GitEventTypeEnum.PR_LABEL.value:
            action = payload.get('action', '')
            if action != 'labeled':
                return False
            
            target_label = repo_config.triggers.get('pr_label', '')
            event_label = payload.get('label', {}).get('name', '')
            base_branch = payload.get('pull_request', {}).get('base', {}).get('ref', '')
            
            return (event_label == target_label and base_branch == repo_config.monitor_branch)

        return False

    def get_push_changed_files(self, payload: Dict[str, Any]) -> Tuple[List[str], List[str], List[str]]:
        """Extracts file change categories from a GitHub push webhook payload."""
        added, removed, modified = set(), set(), set()

        for commit in payload.get("commits", []):
            added.update(commit.get("added", []))
            removed.update(commit.get("removed", []))
            modified.update(commit.get("modified", []))

        return list(added), list(removed), list(modified)
