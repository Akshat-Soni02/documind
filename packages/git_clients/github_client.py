from git_client import GitClientInterface
from typing import List, Dict, Any
from enums import event_type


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

    def get_pr_base_sha(payload):
        base_sha = payload.get("pull_request", {}).get("base", {}).get("sha")
        return base_sha

    def get_pr_head_sha(payload):
        head_sha = payload.get("pull_request", {}).get("head", {}).get("sha")
        return head_sha

    def get_repo_path(payload):
        repo_path = payload.get("repository", {}).get("full_name")
        return repo_path

    def validate_event(self, event_type: str, repo_config: dict, payload: dict) -> bool:
        if event_type == event_type.PUSH:
            ref = payload.get('ref', 'N/A')
            if repo_config.get('monitor_branch') == ref.split('/')[-1]:
                return True
            else:
                return False
        elif event_type == event_type.PR_LABEL:
            action = payload.get('action', 'N/A')
            if action == 'labeled' and payload.get('label', {}).get('name', 'N/A') == repo_config.get('triggers', {}).get('pr_label', 'N/A') and payload.get('pull_request', {}).get('base', {}).get('ref', 'N/A').split('/')[-1] == repo_config.get('monitor_branch'):
                return True
            else:
                return False
        elif event_type == event_type.BASELINE_COMMIT:
            # todo: incomplete logic
            return True
        else:
            return False
        

    def get_push_changed_files(payload):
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