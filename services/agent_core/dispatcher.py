"""
Dispatcher Service: Manages the high-level orchestration of agent workflows.
It determines which files to process, executes the requested agents, and
consolidates generated patches back into the repository.
"""

import logging
import json
from typing import List, Dict, Any, Tuple, Optional
from pathlib import Path

from packages.enums import AgentsEnum, CommitActionEnum
from packages.consolidation import group_diffs_by_file, process_llm_diffs
from packages.vector.vector_db import check_repo_exists, ingest_repository, update_vectors
from packages.utils.path_utils import clean_git_path
from services.agent_core.adk_service import execute_agent, create_session
from banners import BANNERS

logger = logging.getLogger('DocuMind_Server')


class Dispatcher:
    """
    Coordinates AI agent execution and repository state synchronization.
    """

    def __init__(self, git_client: Any, repo_config: Any):
        """
        Initializes the Dispatcher.
        
        Args:
            git_client: Provider-specific client (GitHub/GitLab).
            repo_config: Parsed configuration from documind.yml.
        """
        self.git_client = git_client
        self.repo_config = repo_config

    def label_dispatcher(self, payload: Dict[str, Any], repo_id: int, vector_repo_id: str) -> None:
        """
        Main entry point for Pull Request label events.
        Triggers indexing, agent processing, and commit generation.
        """
        logger.info(f"Starting label-driven workflow for repo {repo_id}")

        if not payload:
            logger.warning("Abort: Payload missing from request.")
            return

        # 1. Sync repository data with Vector DB
        self._sync_vector_db(payload, vector_repo_id)

        # 2. Extract Event Diffs
        base_sha = self.git_client.get_pr_base_sha(payload)
        head_sha = self.git_client.get_pr_head_sha(payload)
        repo_path = self.git_client.get_repo_path(payload)
        source_branch = self.git_client.get_pr_branch(payload)

        diff_data = self.git_client.get_file_diff(repo_path, base_sha, head_sha)
        changed_files = diff_data.get('files', [])

        # 3. Preparation: Fetch file contents for agents
        workflow_input = self._gather_content_for_changed_files(repo_path, changed_files, base_sha, head_sha)

        # 4. Execution Loop
        logger.info(BANNERS["AGENT_WORKFLOW"])
        agent_results = self._run_configured_agents(workflow_input, str(repo_id), vector_repo_id, source_branch)

        # 5. Application: Apply and Commit
        if agent_results:
            self._consolidate_and_commit(agent_results, repo_path, source_branch)

    def push_dispatcher(self, payload: Dict[str, Any], vector_repo_id: str) -> None:
        """
        Synchronizes the vector database following a push event.
        Ensures the indexed code remains up to date.
        """
        repo_path = self.git_client.get_repo_path(payload)
        before_sha = payload.get("before")
        after_sha = payload.get("after")

        if not all([repo_path, before_sha, after_sha]):
            logger.error("Incomplete push metadata.")
            return

        diff_info = self.git_client.get_file_diff(repo_path, before_sha, after_sha)
        changed_files = diff_info.get('files', [])
        
        updated_contents = []
        for file in changed_files:
            try:
                content = self.git_client.get_file_or_dir_content(repo_path, file['filename'], after_sha)
                updated_contents.append({'filename': file['filename'], 'content': content})
            except Exception as e:
                logger.warning(f"Failed to fetch content for {file['filename']} ({e})")

        if updated_contents:
            if not check_repo_exists(vector_repo_id):
                self._sync_vector_db(payload, vector_repo_id)
            else:
                update_vectors(vector_repo_id, updated_contents)
                logger.info(f"Vector Index Updated: {len(updated_contents)} files.")

    def run_agent(self, agent: str, files: List[Dict], repo_id: str, vector_repo_id: str, source_branch: str) -> Tuple[str, Dict]:
        """
        Wraps individual agent execution logic.
        """
        logger.info(f"==> Initiating Agent: {agent}")
        session_id = create_session(app_name=agent, user_id=vector_repo_id)

        input_payload = {
            "repo": {
                "repo_id": repo_id,
                "vector_repo_id": vector_repo_id,
                "branch_name": source_branch
            },
            "files": files
        }

        updates = execute_agent(
            app_name=agent, 
            user_id=vector_repo_id, 
            session_id=session_id, 
            agent_name=agent, 
            input_text=json.dumps(input_payload)
        )
        
        return agent, {"status": "success", "updates": updates}

    # --- Private Implementation Helpers ---

    def _sync_vector_db(self, payload: Dict, vector_repo_id: str) -> None:
        """Ensures the repository is present in the vector store."""
        if not check_repo_exists(vector_repo_id):
            logger.info(f"Indexing repository for the first time: {vector_repo_id}")
            git_url = self.git_client.get_git_url(payload)
            self.git_client.clone_repo(git_url, vector_repo_id)
            ingest_repository(vector_repo_id)

    def _gather_content_for_changed_files(self, repo_path: str, files: List[Dict], base: str, head: str) -> List[Dict]:
        """Fetches 'before' and 'after' snapshots for each changed file."""
        collected = []
        for f in files:
            try:
                before = self.git_client.get_file_or_dir_content(repo_path, f['filename'], base)
                after = self.git_client.get_file_or_dir_content(repo_path, f['filename'], head)
                collected.append({
                    'filename': f['filename'],
                    'before_content': before,
                    'after_content': after
                })
            except Exception as e:
                logger.error(f"Failed to sync context for {f['filename']}: {e}")
        return collected

    def _run_configured_agents(self, work_input: List[Dict], r_id: str, v_r_id: str, branch: str) -> Dict[str, Any]:
        """Iterates through configured agents and executes those with relevant files."""
        results = {}
        for agent_config in self.repo_config.agents:
            name = agent_config.get('name')
            filtered_files = self._filter_agent_files(name, work_input)

            if not filtered_files:
                continue

            try:
                agent, output = self.run_agent(name, filtered_files, r_id, v_r_id, branch)
                results[agent] = output
            except Exception as e:
                logger.error(f"Agent {name} failed: {e}")
                continue
        return results

    def _filter_agent_files(self, agent: str, files: List[Dict]) -> List[Dict]:
        """Applies configuration-based filtering to select relevant files for each agent."""
        if agent == AgentsEnum.TEST_GEN.value:
            # Tests typically aren't generated for config files
            return [f for f in files if not f['filename'].endswith(('.yml', '.json'))]
        
        if agent == AgentsEnum.API_DOC.value:
            # API docs ignore existing tests and generic config
            return [f for f in files if not ('.test.' in f['filename'] or f['filename'].endswith('.json'))]
            
        return files

    def _consolidate_and_commit(self, results: Dict[str, Any], path: str, branch: str) -> None:
        """Gathers all agent results and commits them to the branch."""
        combined_diffs = []
        for _, out in results.items():
            if out.get("status") == "success":
                combined_diffs.extend(out.get("updates", []))

        if not combined_diffs:
            return

        grouped = group_diffs_by_file(combined_diffs)
        applied = []

        for file_path, diffs in grouped.items():
            if self._apply_diffs_to_file(path, file_path, diffs, branch):
                applied.append(file_path)

        if applied:
            self._generate_commit(path, applied, branch)

    def _apply_diffs_to_file(self, repo_path: str, file_path: str, diffs: List[str], branch: str) -> bool:
        """Applies unified diff patches to a local file."""
        local_path = Path(repo_path) / file_path
        
        # Ensure base file exists locally before patching
        if not local_path.exists():
            content = self.git_client.get_file_or_dir_content(repo_path, file_path, branch) or ""
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_text(content)

        success_flag = False
        for d in diffs:
            if process_llm_diffs(d, repo_path):
                success_flag = True
        return success_flag

    def _generate_commit(self, repo_path: str, files: List[str], branch: str) -> None:
        """Batch and push all modified files as a single Git commit."""
        commit_payload = []
        for f in files:
            content_path = Path(repo_path) / f
            commit_payload.append({
                'file_path': clean_git_path(f),
                'content': content_path.read_text(encoding="utf-8"),
                'action': CommitActionEnum.UPDATE.value
            })
        
        msg = "Refined documentation & tests based on AI suggestion"
        self.git_client.push_commit(repo_path, branch, msg, commit_payload)
        logger.info(f"Workflow complete: {len(commit_payload)} files updated.")
