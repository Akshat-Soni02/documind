"""
GitLab-specific implementation of the GitClient.
Provides methods to interact with the GitLab v4 API and handle GitLab webhook payloads.
"""

import os
import requests
import base64
import re
import subprocess
import logging
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import quote

from config import Config
from packages.enums import GitEventTypeEnum, CommitActionEnum
from .git_client import GitClient

logger = logging.getLogger('DocuMind_Server')


class GitLabClientError(Exception):
    """Custom exception for errors specifically related to the GitLab client."""
    pass


class GitLabClient(GitClient):
    """
    Handles all interactions with GitLab, including API calls and local cloning operations.
    Supports both standard gitlab.com and self-hosted instances.
    """

    def __init__(self, token: Optional[str] = None, gitlab_url: Optional[str] = None):
        """
        Initializes the GitLab client.
        """
        super().__init__(token)
        self.gitlab_url = (gitlab_url or Config.gitlab_url).rstrip('/')
        self.api_base_url = f"{self.gitlab_url}/api/v4"
        self._update_headers()

    def set_token(self, token: Optional[str]) -> None:
        """Updates the GitLab private token and refreshes request headers."""
        self.token = token
        self._update_headers()

    def _update_headers(self) -> None:
        """Helper to maintain consistent GitLab API headers."""
        self.headers = {
            "PRIVATE-TOKEN": self.token if self.token else "",
            "Content-Type": "application/json"
        }

    def _make_request(self, method: str, url: str, **kwargs) -> requests.Response:
        """Internal helper for HTTP requests with logging and error mapping."""
        try:
            response = requests.request(method, url, headers=self.headers, **kwargs)
            return response
        except requests.exceptions.RequestException as e:
            logger.error(f"GitLab request failed: {e}")
            raise GitLabClientError(f"HTTP Request failed: {e}")

    def _get_project_id(self, repo_path: str) -> str:
        """Encodes the repository path for use as a GitLab project ID."""
        return quote(repo_path, safe='')

    def _parse_repo_path(self, repo_path: str) -> Tuple[str, str]:
        """Splits a GitLab path with namespace into namespace and project parts."""
        parts = repo_path.split('/')
        if len(parts) < 2:
            raise GitLabClientError(f"Invalid repo_path format: '{repo_path}'")
        return "/".join(parts[:-1]), parts[-1]

    # --- Payload Extraction Methods ---

    def get_git_url(self, payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("project", {}).get("git_http_url")

    def get_repo_path(self, payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("project", {}).get("path_with_namespace")

    def get_pr_branch(self, payload: Dict[str, Any]) -> Optional[str]:
        return payload.get("object_attributes", {}).get("source_branch")

    def get_pr_base_sha(self, payload: Dict[str, Any]) -> Optional[str]:
        # GitLab compare API helps find the base SHA between source and target
        source = self.get_pr_branch(payload)
        target = payload.get('object_attributes', {}).get('target_branch')
        project_id = payload.get('project', {}).get('id')
        
        if not all([source, target, project_id]):
            return None

        url = f"{self.api_base_url}/projects/{project_id}/repository/compare"
        res = self._make_request("GET", url, params={'from': target, 'to': source})
        if res.status_code == 200:
            return res.json().get('diff_refs', {}).get('base_sha')
        return None

    def get_pr_head_sha(self, payload: Dict[str, Any]) -> Optional[str]:
        return payload.get('object_attributes', {}).get('last_commit', {}).get('id')

    # --- Core Git Operations ---

    def clone_repo(self, git_url: str, vector_repo_id: str) -> Tuple[str, bool]:
        """
        Clones a repository into a local directory for vector indexing.
        """
        repo_clone_path = os.path.join(Config.BASE_DIR, vector_repo_id)

        if os.path.exists(repo_clone_path):
            return vector_repo_id, True

        os.makedirs(repo_clone_path, exist_ok=True)
        
        # Security validation for URL
        if not re.match(r"^https://[a-zA-Z0-9.-]+/.*\.git/?$", git_url):
            raise GitLabClientError(f"Invalid GitLab URL format: {git_url}")

        clone_url = git_url
        if self.token:
            clone_url = git_url.replace("https://", f"https://oauth2:{self.token}@")

        logger.info(f"Cloning GitLab repository: {git_url}")
        subprocess.run(["git", "clone", clone_url, repo_clone_path], check=True)
        
        return vector_repo_id, False

    def get_file_or_dir_content(self, repo_path: str, path: str, ref: str) -> Any:
        """
        Attempts to fetch content as a directory listing first, then as a file.
        """
        project_id = self._get_project_id(repo_path)
        
        # 1. Try Tree (Directory) API
        tree_url = f"{self.api_base_url}/projects/{project_id}/repository/tree"
        res = self._make_request("GET", tree_url, params={'path': path, 'ref': ref})
        if res.status_code == 200 and res.json():
            return [{
                'name': item['name'],
                'type': 'dir' if item['type'] == 'tree' else 'file',
                'path': item['path']
            } for item in res.json()]

        # 2. Try Files API
        encoded_path = quote(path, safe='')
        file_url = f"{self.api_base_url}/projects/{project_id}/repository/files/{encoded_path}"
        file_res = self._make_request("GET", file_url, params={'ref': ref})
        
        if file_res.status_code == 200:
            data = file_res.json()
            return base64.b64decode(data['content']).decode('utf-8')
            
        return None

    def get_tree(self, repo_path: str, ref: str) -> List[str]:
        """
        Fetches the complete recursive file tree from GitLab with pagination support.
        """
        project_id = self._get_project_id(repo_path)
        url = f"{self.api_base_url}/projects/{project_id}/repository/tree"
        
        all_paths = []
        page = 1
        
        while True:
            params = {'ref': ref, 'recursive': True, 'per_page': 100, 'page': page}
            res = self._make_request("GET", url, params=params)
            res.raise_for_status()
            
            items = res.json()
            if not items:
                break
                
            all_paths.extend([item['path'] for item in items])
            
            next_page = res.headers.get('X-Next-Page')
            if not next_page:
                break
            page = int(next_page)

        return all_paths

    def get_file_diff(self, repo_path: str, base_ref: str, head_ref: str) -> Dict[str, Any]:
        """
        Compares two refs using GitLab's compare API and calculates addition/deletion counts.
        """
        project_id = self._get_project_id(repo_path)
        url = f"{self.api_base_url}/projects/{project_id}/repository/compare"
        params = {'from': base_ref, 'to': head_ref, 'straight': 'true'}

        res = self._make_request("GET", url, params=params)
        res.raise_for_status()
        data = res.json()

        files = []
        total_add = 0
        total_del = 0

        for diff in data.get('diffs', []):
            patch = diff.get('diff', '')
            # Heuristic calculation for GitLab's summarized diff
            add = patch.count('\n+') - patch.count('\n+++')
            del_ = patch.count('\n-') - patch.count('\n---')

            status = 'modified'
            if diff.get('new_file'): status = 'added'
            elif diff.get('deleted_file'): status = 'removed'
            elif diff.get('renamed_file'): status = 'renamed'

            files.append({
                'filename': diff['new_path'],
                'status': status,
                'additions': add,
                'deletions': del_,
                'patch': patch,
                'previous_filename': diff.get('old_path')
            })
            total_add += add
            total_del += del_

        return {
            'files': files,
            'total_additions': total_add,
            'total_deletions': total_del,
            'commits': len(data.get('commits', []))
        }

    def push_commit(self, repo_path: str, branch: str, commit_message: str, changes: List[Dict[str, Any]]) -> str:
        """
        Uses GitLab's Commits API to push multiple atomic changes in one call.
        """
        project_id = self._get_project_id(repo_path)
        url = f"{self.api_base_url}/projects/{project_id}/repository/commits"

        actions = []
        for c in changes:
            action_type = c.get('action', CommitActionEnum.CREATE.value)
            file_path = c['file_path']

            if action_type == CommitActionEnum.DELETE.value:
                actions.append({
                    'action': CommitActionEnum.DELETE.value,
                    'file_path': file_path
                })
            elif action_type == CommitActionEnum.UPDATE.value:
                actions.append({
                    'action': CommitActionEnum.UPDATE.value,
                    'file_path': file_path,
                    'content': c['content']
                })
            else:
                actions.append({
                    'action': CommitActionEnum.CREATE.value,
                    'file_path': file_path,
                    'content': c['content']
                })

        payload = {'branch': branch, 'commit_message': commit_message, 'actions': actions}
        res = self._make_request("POST", url, json=payload)
        
        if res.status_code == 400:
            raise GitLabClientError(f"Commit failed: {res.json().get('message')}")
        
        res.raise_for_status()
        return res.json()['id']

    def validate_event(self, event_type: str, repo_config: Any, payload: Dict[str, Any]) -> bool:
        """
        Validates GitLab events, checking branch monitoring and label additions for Merge Requests.
        """
        if event_type == GitEventTypeEnum.PUSH.value:
            ref = payload.get('ref', '')
            return repo_config.monitor_branch == ref.split('/')[-1]

        if event_type == GitEventTypeEnum.PR_LABEL.value:
            if payload.get("object_kind") != "merge_request" or "changes" not in payload:
                return False
            
            label_changes = payload["changes"].get("labels")
            if not label_changes:
                return False
            
            current_labels = {lbl["title"] for lbl in label_changes.get("current", [])}
            previous_labels = {lbl["title"] for lbl in label_changes.get("previous", [])}
            
            newly_added = current_labels - previous_labels
            return repo_config.triggers.get('pr_label') in newly_added

        return False

    def get_push_changed_files(self, payload: Dict[str, Any]) -> Tuple[List[str], List[str], List[str]]:
        """Extracts modified files from GitLab push events."""
        added, removed, modified = set(), set(), set()
        for commit in payload.get("commits", []):
            added.update(commit.get("added", []))
            removed.update(commit.get("removed", []))
            modified.update(commit.get("modified", []))
        return list(added), list(removed), list(modified)
