import os
import base64
import requests
from typing import List, Dict, Any, Optional
from urllib.parse import quote
from .git_client import GitClient
from config import Config

from packages.enums import GitEventTypeEnum

import logging
import re
import subprocess

logger = logging.getLogger('DocuMind_Server')

class GitLabClientError(Exception):
    """Custom exception for GitLab client errors."""
    pass


class GitLabClient(GitClient):
    """
    GitLab-specific implementation of the GitClientInterface.
    Handles all GitLab API interactions.
    """

    def __init__(self, token: Optional[str] = None, gitlab_url: Optional[str] = None):
        """
        Initialize GitLab client.

        Args:
            token: GitLab personal access token (defaults to GITLAB_TOKEN env var)
            gitlab_url: GitLab instance URL (defaults to gitlab.com or GITLAB_URL env var)
        """
        self.token = token
        self.gitlab_url = gitlab_url or Config.gitlab_url

        # Remove trailing slash from URL
        self.gitlab_url = self.gitlab_url.rstrip('/')
        self.api_base_url = f"{self.gitlab_url}/api/v4"

        self.headers = {
            "PRIVATE-TOKEN": self.token,
            "Content-Type": "application/json"
        }

    def set_token(self, token: Optional[str]) -> None:
        """Set GitLab token."""
        self.token = token
        self.headers["PRIVATE-TOKEN"] = self.token


    def _make_request(self, method: str, url: str, **kwargs) -> requests.Response:
        """Make HTTP request with consistent error handling."""
        try:
            response = requests.request(method, url, headers=self.headers, **kwargs)
            return response
        except requests.exceptions.RequestException as e:
            raise GitLabClientError(f"Request failed: {e}")

    def _get_project_id(self, repo_path: str) -> str:
        """
        Get GitLab project ID from repo path.
        In GitLab, we can use URL-encoded path as project ID.
        """
        return quote(repo_path, safe='')
    
    def _parse_repo_path(self, repo_path: str) -> tuple:
        """Parse repo_path into owner and repo name."""
        parts = repo_path.split('/')
        if len(parts) != 2:
            raise GitLabClient(
                f"Invalid repo_path format: '{repo_path}'. Expected 'owner/repo'"
            )
        return parts[0], parts[1]
    
    def get_git_url(self, payload):
        """Get git url from payload"""
        return payload.get("project", {}).get("git_http_url")
    
    def get_repo_path(self, payload):
        """Get repo path from payload"""
        return payload.get("project", {}).get("path_with_namespace")
    
    def get_pr_branch(self, payload):
        """Get pull request branch"""
        return payload.get("object_attributes", {}).get("source_branch")
    
    def clone_repo(self, git_url: str, vector_repo_id: str):
        """Clone repository and return repo_id and whether it was already cloned."""

        repo_clone_path = os.path.join(Config.BASE_DIR, vector_repo_id)

        if not os.path.exists(repo_clone_path):
            os.makedirs(repo_clone_path, exist_ok=True)
            logger.info(f"Cloning fresh repo into {repo_clone_path}...")

            # Validate GitLab URL format
            pattern = r"^https://gitlab\.com/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+(?:\.git)?/?$"
            if not re.match(pattern, git_url):
                raise ValueError(f"Invalid GitLab URL format: {git_url}")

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
        """Fetch file or directory content from GitLab."""
        try:
            project_id = self._get_project_id(repo_path)
            
            # First, try to get content as a directory using the 'tree' endpoint.
            tree_url = f"{self.api_base_url}/projects/{project_id}/repository/tree"
            tree_params = {'path': path, 'ref': ref}
            
            tree_response = self._make_request("GET", tree_url, params=tree_params)

            if tree_response.status_code == 200 and tree_response.json():
                # It's a directory with content
                dir_content = []
                for item in tree_response.json():
                    item['type'] = 'dir' if item['type'] == 'tree' else 'file'
                    dir_content.append({
                        'name': item['name'],
                        'type': item['type'],
                        'path': item['path']
                    })
                return dir_content

            # If the tree endpoint fails or returns an empty list, it might be a file.
            # Now, try the 'files' endpoint.
            file_path_encoded = quote(path, safe='')
            file_url = f"{self.api_base_url}/projects/{project_id}/repository/files/{file_path_encoded}"
            file_params = {'ref': ref}

            file_response = self._make_request("GET", file_url, params=file_params)

            if file_response.status_code == 404:
                # If both endpoints fail, the path is not found.
                raise GitLabClientError(
                    f"Path '{path}' not found in '{repo_path}' at ref '{ref}'"
                )

            file_response.raise_for_status()
            data = file_response.json()
            content = base64.b64decode(data['content']).decode('utf-8')
            return content
        except GitLabClientError:
            logger.error(f"failed to fetch file/dir content for path '{path}' in repo '{repo_path}' at ref '{ref}'")
            return ""
        except Exception as e:
            logger.error(f"An unexpected error occurred while fetching file/dir content for path '{path}': {e}")
            return ""

    def get_tree(self, repo_path: str, ref: str) -> List[str]:
        """
        Fetch the complete repository file structure from GitLab, handling pagination.

        This function recursively fetches the tree to build a complete list of file paths.

        Args:
            repo_path: The full path to the repository (e.g., 'group/project').
            ref: The branch, tag, or commit SHA to get the tree for.

        Returns:
            A list of all file and directory paths in the repository.
        """
        project_id = self._get_project_id(repo_path)
        url = f"{self.api_base_url}/projects/{project_id}/repository/tree"
        
        all_paths = []
        page = 1
        
        while True:
            params = {
                'ref': ref,
                'recursive': True,
                'per_page': 100,  # Max items per page
                'page': page
            }
            
            response = self._make_request("GET", url, params=params)
            response.raise_for_status()
            
            items = response.json()
            if not items:
                break
                
            all_paths.extend([item['path'] for item in items])
                
            next_page_header = response.headers.get('X-Next-Page')
            if next_page_header:
                page = int(next_page_header)
            else:
                break

        return all_paths

    def get_file_diff(self, repo_path: str, base_ref: str, head_ref: str) -> Dict[str, Any]:
        """Get diff between two refs."""
        project_id = self._get_project_id(repo_path)
        url = f"{self.api_base_url}/projects/{project_id}/repository/compare"

        params = {
            'from': base_ref,
            'to': head_ref,
            'straight': 'true'
        }

        response = self._make_request("GET", url, params=params)
        response.raise_for_status()
        data = response.json()

        files = []
        total_additions = 0
        total_deletions = 0

        for diff in data.get('diffs', []):
            patch = diff.get('diff', '')
            additions = patch.count('\n+') - patch.count('\n+++')
            deletions = patch.count('\n-') - patch.count('\n---')

            status = 'modified'
            if diff.get('new_file'):
                status = 'added'
            elif diff.get('deleted_file'):
                status = 'removed'
            elif diff.get('renamed_file'):
                status = 'renamed'

            files.append({
                'filename': diff['new_path'],
                'status': status,
                'additions': additions,
                'deletions': deletions,
                'patch': patch,
                'previous_filename': diff.get('old_path')
            })

            total_additions += additions
            total_deletions += deletions

        return {
            'files': files,
            'total_additions': total_additions,
            'total_deletions': total_deletions,
            'commits': len(data.get('commits', []))
        }

    # def get_repository_tree(self, repo_path: str, ref: str, recursive: bool = False) -> List[Dict]:
    #     """Get repository file tree."""
    #     project_id = self._get_project_id(repo_path)
    #     url = f"{self.api_base_url}/projects/{project_id}/repository/tree"

    #     params = {
    #         'ref': ref,
    #         'recursive': str(recursive).lower(),
    #         'per_page': 100
    #     }

    #     all_items = []
    #     page = 1

    #     while True:
    #         params['page'] = page
    #         response = self._make_request("GET", url, params=params)
    #         response.raise_for_status()

    #         items = response.json()
    #         if not items:
    #             break

    #         for item in items:
    #             all_items.append({
    #                 'path': item['path'],
    #                 'type': item['type'],
    #                 'size': 0,
    #                 'sha': item['id'],
    #                 'mode': item['mode']
    #             })

    #         if 'x-next-page' not in response.headers or not response.headers['x-next-page']:
    #             break

    #         page += 1

    #     return all_items

    def push_commit(self, repo_path: str, branch: str, commit_message: str,
                    changes: List[Dict]) -> str:
        """
        Push multiple file changes as a single commit using GitLab's commit API.
        """
        project_id = self._get_project_id(repo_path)
        url = f"{self.api_base_url}/projects/{project_id}/repository/commits"

        actions = []
        for change in changes:
            action_type = change.get('action', 'create')
            file_path = change['file_path']

            if action_type == 'delete':
                actions.append({
                    'action': 'delete',
                    'file_path': file_path
                })
            elif action_type == 'update':
                actions.append({
                    'action': 'update',
                    'file_path': file_path,
                    'content': change['content']
                })
            else:
                actions.append({
                    'action': 'create',
                    'file_path': file_path,
                    'content': change['content']
                })

        payload = {
            'branch': branch,
            'commit_message': commit_message,
            'actions': actions
        }

        response = self._make_request("POST", url, json=payload)

        if response.status_code == 400:
            error_msg = response.json().get('message', 'Unknown error')
            raise GitLabClientError(f"Failed to create commit: {error_msg}")

        response.raise_for_status()
        commit_data = response.json()
        return commit_data['id']

    # def create_branch(self, repo_path: str, branch_name: str, from_ref: str) -> str:
    #     """Create a new branch."""
    #     project_id = self._get_project_id(repo_path)
    #     url = f"{self.api_base_url}/projects/{project_id}/repository/branches"

    #     params = {
    #         'branch': branch_name,
    #         'ref': from_ref
    #     }

    #     response = self._make_request("POST", url, params=params)

    #     if response.status_code == 400:
    #         raise GitLabClientError(f"Branch '{branch_name}' already exists or invalid ref")

    #     response.raise_for_status()
    #     return f"Successfully created branch '{branch_name}' from '{from_ref}'"

    # def list_branches(self, repo_path: str) -> List[str]:
    #     """List all branches."""
    #     project_id = self._get_project_id(repo_path)
    #     url = f"{self.api_base_url}/projects/{project_id}/repository/branches"

    #     all_branches = []
    #     page = 1

    #     while True:
    #         params = {'page': page, 'per_page': 100}
    #         response = self._make_request("GET", url, params=params)
    #         response.raise_for_status()

    #         branches = response.json()
    #         if not branches:
    #             break

    #         all_branches.extend([branch['name'] for branch in branches])

    #         if 'x-next-page' not in response.headers or not response.headers['x-next-page']:
    #             break

    #         page += 1

    #     return all_branches

    # def get_commit_history(self, repo_path: str, ref: str, limit: int = 10) -> List[Dict]:
    #     """Get commit history."""
    #     project_id = self._get_project_id(repo_path)
    #     url = f"{self.api_base_url}/projects/{project_id}/repository/commits"

    #     params = {
    #         'ref_name': ref,
    #         'per_page': min(limit, 100)
    #     }

    #     response = self._make_request("GET", url, params=params)
    #     response.raise_for_status()

    #     commits = response.json()
    #     result = []

    #     for commit in commits:
    #         result.append({
    #             'sha': commit['id'],
    #             'short_sha': commit['short_id'],
    #             'message': commit['message'],
    #             'author': commit['author_name'],
    #             'date': commit['created_at'],
    #             'url': commit['web_url']
    #         })

    #     return result

    # def create_pull_request(self, repo_path: str, title: str, body: str,
    #                        head_branch: str, base_branch: str) -> Dict[str, Any]:
    #     """
    #     Create a merge request (GitLab's equivalent of pull request).
    #     """
    #     project_id = self._get_project_id(repo_path)
    #     url = f"{self.api_base_url}/projects/{project_id}/merge_requests"

    #     payload = {
    #         "source_branch": head_branch,
    #         "target_branch": base_branch,
    #         "title": title,
    #         "description": body,
    #         "remove_source_branch": False
    #     }

    #     response = self._make_request("POST", url, json=payload)

    #     if response.status_code == 409:
    #         raise GitLabClientError(
    #             f"Could not create MR. A merge request from '{head_branch}' to '{base_branch}' "
    #             "may already exist"
    #         )

    #     if response.status_code == 400:
    #         error_msg = response.json().get('message', 'Unknown validation error')
    #         raise GitLabClientError(f"Could not create MR: {error_msg}")

    #     response.raise_for_status()
    #     mr_data = response.json()

    #     return {
    #         'number': mr_data['iid'],
    #         'url': mr_data['web_url'],
    #         'state': mr_data['state'],
    #         'title': mr_data['title']
    #     }

    # def get_repository_info(self, repo_path: str) -> Dict[str, Any]:
    #     """Get repository information."""
    #     project_id = self._get_project_id(repo_path)
    #     url = f"{self.api_base_url}/projects/{project_id}"

    #     response = self._make_request("GET", url)
    #     response.raise_for_status()
    #     data = response.json()

    #     return {
    #         'name': data['name'],
    #         'full_name': data['path_with_namespace'],
    #         'description': data.get('description'),
    #         'language': None,
    #         'stars': data['star_count'],
    #         'forks': data['forks_count'],
    #         'open_issues': data.get('open_issues_count', 0),
    #         'default_branch': data['default_branch'],
    #         'created_at': data['created_at'],
    #         'updated_at': data['last_activity_at'],
    #         'url': data['web_url'],
    #         'private': data['visibility'] == 'private'
    #     }

    # def get_merge_requests(self, repo_path: str, state: str = 'opened',
    #                       limit: int = 20) -> List[Dict]:
    #     """
    #     Get merge requests for the repository.

    #     Args:
    #         repo_path: Repository identifier
    #         state: 'opened', 'closed', 'merged', or 'all'
    #         limit: Maximum number of MRs to retrieve

    #     Returns:
    #         List of merge request dictionaries
    #     """
    #     project_id = self._get_project_id(repo_path)
    #     url = f"{self.api_base_url}/projects/{project_id}/merge_requests"

    #     params = {
    #         'state': state,
    #         'per_page': min(limit, 100)
    #     }

    #     response = self._make_request("GET", url, params=params)
    #     response.raise_for_status()

    #     mrs = response.json()
    #     result = []

    #     for mr in mrs:
    #         result.append({
    #             'id': mr['iid'],
    #             'title': mr['title'],
    #             'state': mr['state'],
    #             'author': mr['author']['name'],
    #             'source_branch': mr['source_branch'],
    #             'target_branch': mr['target_branch'],
    #             'url': mr['web_url'],
    #             'created_at': mr['created_at'],
    #             'updated_at': mr['updated_at']
    #         })

    #     return result

    # def get_pipelines(self, repo_path: str, ref: Optional[str] = None,
    #                  limit: int = 10) -> List[Dict]:
    #     """
    #     Get CI/CD pipelines for the repository.

    #     Args:
    #         repo_path: Repository identifier
    #         ref: Branch/tag name to filter by (optional)
    #         limit: Maximum number of pipelines to retrieve

    #     Returns:
    #         List of pipeline dictionaries
    #     """
    #     project_id = self._get_project_id(repo_path)
    #     url = f"{self.api_base_url}/projects/{project_id}/pipelines"

    #     params = {'per_page': min(limit, 100)}
    #     if ref:
    #         params['ref'] = ref

    #     response = self._make_request("GET", url, params=params)
    #     response.raise_for_status()

    #     pipelines = response.json()
    #     result = []

    #     for pipeline in pipelines:
    #         result.append({
    #             'id': pipeline['id'],
    #             'status': pipeline['status'],
    #             'ref': pipeline['ref'],
    #             'sha': pipeline['sha'],
    #             'url': pipeline['web_url'],
    #             'created_at': pipeline['created_at'],
    #             'updated_at': pipeline['updated_at']
    #         })

    #     return result

    def get_pr_base_sha(self, payload):
        source_branch = payload.get('object_attributes', {}).get('source_branch')
        target_branch = payload.get('object_attributes', {}).get('target_branch')
        project_id = payload.get('project', {}).get('id')

        url = f"{self.api_base_url}/projects/{project_id}/repository/compare"

        params = {
            'from': target_branch,
            'to': source_branch
        }

        response = self._make_request("GET", url, params=params)
        response.raise_for_status()
        data = response.json()

        base_sha = data.get('diff_refs', {}).get('base_sha')
        return base_sha

    def get_pr_head_sha(self, payload):
        head_sha = payload.get('object_attributes', {}).get('last_commit', {}).get('id')
        return head_sha

    def get_repo_path(self,payload):
        repo_path = payload.get('project', {}).get('path_with_namespace')
        return repo_path

    def validate_event(self, event_type: str, repo_config: dict, payload: dict) -> bool:
        if event_type == GitEventTypeEnum.PUSH.value:
            ref = payload.get('ref', 'N/A')
            if repo_config.monitor_branch == ref.split('/')[-1]:
                return True
            else:
                return False
        elif event_type == GitEventTypeEnum.PR_LABEL.value:
            if payload.get("object_kind") == "merge_request" and "changes" in payload:
                label_changes = payload["changes"].get("labels")
                if label_changes:
                    previous = {lbl["title"] for lbl in label_changes.get("previous", [])}
                    current = {lbl["title"] for lbl in label_changes.get("current", [])}

                    # Find newly added labels
                    added = current - previous
                    if added:
                        for label in added:
                            if label == repo_config.triggers.pr_label:
                                return True
            else:
                return False
        elif event_type == GitEventTypeEnum.BASELINE_COMMIT.value:
            # todo: incomplete logic
            return True
        else:
            return False
        
    def get_pr_changed_files(self):
        # todo: incomplete logic
        return
    
    def get_push_changed_files(self, payload):
        get_pr_changed_files()
        
        # divide into added, removed and modified lists and return them
        return
    
    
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
