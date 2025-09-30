class gitlab_client():

    def get_pr_base_sha(payload):
        base_sha = ""
        return base_sha

    def get_pr_head_sha(payload):
        head_sha = ""
        return head_sha

    def get_repo_path(payload):
        repo_path = ""
        return repo_path

    def validate_event(self, event_type: str, repo_config: dict, payload: dict) -> bool:
        if event_type == event_type.PUSH:
            ref = payload.get('ref', 'N/A')
            if repo_config.get('monitor_branch') == ref.split('/')[-1]:
                return True
            else:
                return False
        elif event_type == event_type.PR_LABEL:
            if payload.get("object_kind") == "merge_request" and "changes" in payload:
                label_changes = payload["changes"].get("labels")
                if label_changes:
                    previous = {lbl["title"] for lbl in label_changes.get("previous", [])}
                    current = {lbl["title"] for lbl in label_changes.get("current", [])}

                    # Find newly added labels
                    added = current - previous
                    if added:
                        for label in added:
                            if label == repo_config.get('triggers', {}).get('pr_label', 'N/A'):
                                return True
            else:
                return False
        elif event_type == event_type.BASELINE_COMMIT:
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