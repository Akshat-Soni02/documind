import logging
import json
from pathlib import Path
from packages.enums import AgentsEnum
from concurrent.futures import ThreadPoolExecutor, as_completed
from packages.consolidation import group_diffs_by_file, process_llm_diffs

from packages.vector.vector_db import check_repo_exists, ingest_repository, update_vectors
from services.db_helper.repository_service import get_repository_details

from services.agent_core.adk_service import execute_agent, create_session

logger = logging.getLogger('DocuMind_Server')

# using git client we do ->
# read yml of repo
# prepare list of all the files changed in input format as specified
# pass appropriate files to agents activated in yml file

# also its important to prevent another baseline commit if we already have things mapped (vector db) for a repo as its expensive
# we also need to give user a method to remove their entire mapping when they want (could be a cloud function since we are not writing the http)

# test edges like all agents are false

# repo -> not all repos of user
# github oauth -> gives access to all user repos -> wrong
# access to a particular repo + anytime user can give or remove access to another repo

# user oauth using extention
# user comes to the extension again and checkmark those repos which he needs our agent to have access

# ab repo -> yes
# bc repo -> yes

class Dispatcher:

    def __init__(self, git_client, repo_config):
        """
        Initializes the Dispatcher with a Git client and repository configuration.

        Args:
            git_client: An instance of a GitClient (e.g., GitHubClient, GitLabClient).
            repo_config: A dictionary or object containing repository configuration.
        """
        self.git_client = git_client
        self.repo_config = repo_config

    def label_dispatcher(self, payload, repo_id: str, vector_repo_id: str):
        logger.info(f"Starting label_dispatcher for repo_id: {repo_id}, vector_repo_id: {vector_repo_id}")

        """
        Method to handle operations triggered by a label event.
        Executes all agents in parallel and consolidates their outputs.
        """
        if not payload:
            logger.warning("Payload missing for dispatcher")
            return

        if not check_repo_exists(vector_repo_id):
            logger.info(f"Repository {vector_repo_id} not found in vector DB. Cloning and ingesting.")
            try:
                git_url = self.git_client.get_git_url(payload)
                self.git_client.clone_repo(git_url, vector_repo_id)
                ingest_repository(vector_repo_id)
                logger.info(f"Successfully cloned and ingested {vector_repo_id}.")
            except Exception as e:
                logger.error(f"Error cloning or ingesting repository {vector_repo_id}: {e}")
                return

        base_sha = self.git_client.get_pr_base_sha(payload)
        head_sha = self.git_client.get_pr_head_sha(payload)
        repo_path = self.git_client.get_repo_path(payload)

        logger.info(f"Processing label dispatch for repo: {repo_path}, from base {base_sha} to head {head_sha}")

        changed_files_obj = self.git_client.get_file_diff(repo_path, base_sha, head_sha)
        changed_files = changed_files_obj.get('files', [])

        logger.info(f"Found {len(changed_files)} changed files between {base_sha} and {head_sha}.")

        workflow_input = []

        for file in changed_files:
            try:
                before_content = self.git_client.get_file_or_dir_content(repo_path, file['filename'], base_sha)
                after_content = self.git_client.get_file_or_dir_content(repo_path, file['filename'], head_sha)
            except Exception as e:
                logger.warning(f"Could not retrieve content for file {file['filename']}: {e}. Skipping this file.")
                continue

            workflow_input.append({
                'filename': file['filename'],
                'before_content': before_content,
                'after_content': after_content
            })

        source_branch = self.git_client.get_pr_branch(payload)
        logger.info(f"Source branch: {source_branch}")
        
        # for file in workflow_input:
        #     logger.info(f"File: {file['filename']}")
        #     logger.info(f"Before content: {file['before_content']}")
        #     logger.info(f"After content: {file['after_content']}")
        

        logger.info(f"Configured agents: {self.repo_config.agents}")
        # Prepare agents and their respective file filters
        agent_tasks = []
        try:
            with ThreadPoolExecutor() as executor:
                for agent_config in self.repo_config.agents:
                    agent_name = agent_config.get('name')
                    if agent_name == AgentsEnum.TEST_GEN.value:
                        # Include all files except YAML or JSON files
                        test_gen_files = [file for file in workflow_input if not (file['filename'].endswith('.yml') or file['filename'].endswith('.json'))]
                        if test_gen_files:
                            agent_tasks.append(executor.submit(self.run_agent, agent_name, test_gen_files, repo_id, vector_repo_id, source_branch))
                    elif agent_name == AgentsEnum.API_DOC.value:
                        # Include all files except *.test.* files or JSON files
                        api_doc_files = [file for file in workflow_input if not (file['filename'].endswith('.test.*') or file['filename'].endswith('.json'))]
                        if api_doc_files:
                            agent_tasks.append(executor.submit(self.run_agent, agent_name, api_doc_files, repo_id, vector_repo_id, source_branch))
                    elif agent_name == AgentsEnum.CODE_ARCH.value:
                        # Include all files except *.test.* files, YAML files, or JSON files
                        code_arch_files = [file for file in workflow_input if not (file['filename'].endswith('.test.*') or file['filename'].endswith('.json') or file['filename'].endswith('.yml'))]
                        if code_arch_files:
                            agent_tasks.append(executor.submit(self.run_agent, agent_name, code_arch_files, repo_id, vector_repo_id, source_branch))
                    # elif agent_name == AgentsEnum.README.value:
                    #     readme_files = workflow_input # README agent might need all files
                    #     if readme_files:
                    #         agent_tasks.append(executor.submit(self.run_agent, agent_name, readme_files, repo_id, vector_repo_id))
        except Exception as e:
            logger.error(f"Error preparing agent tasks: {e}")

        # Wait for all agents to complete and collect their outputs
        agent_outputs = {}
        for future in as_completed(agent_tasks):
            try:
                agent, result = future.result()
                agent_outputs[agent] = result
            except Exception as e:
                logger.error(f"Error during agent execution: {e}")

        # Consolidate outputs from all agents
        logger.info("Consolidating outputs from all agents")
        logger.info(f"Agent outputs: {agent_outputs}")
        self.consolidate_outputs(agent_outputs, repo_path, source_branch)

        # # Perform any final actions with the consolidated output
        logger.info(f"Label dispatch completed for repo: {repo_path}.")
        logger.info("Consolidation complete")

    # this on hold for now

    def baseline_commit_dispatcher(self, payload, vector_repo_id: str):
        """
        Method to handle operations triggered by a baseline commit event.
        """
        pass

    def push_dispatcher(self, payload, vector_repo_id: str):
        """
        Handles operations triggered by a push event.
        It extracts changed files, updates the vector database, and potentially triggers agents.
        
        Args:
            payload: The webhook payload from the Git provider.
        Method to handle operations triggered by a push event.
        """
        # from the push it uses payload and git diff tool
        # to get the diff of files then it uses vector db tools
        # to update the diff content in db
        logger.info("processing push dispatch")

        # 1. Extract necessary info from the push payload
        repo_path = self.git_client.get_repo_path(payload)
        before_sha = payload.get("before")
        after_sha = payload.get("after")

        if not all([repo_path, before_sha, after_sha]): # type: ignore
            print("ERROR: Missing repository path, before SHA, or after SHA in payload.")
            return

        logger.info(f"Processing push dispatch for repo: {repo_path}, comparing between {before_sha} to head {after_sha}")

        changed_files_dic = self.git_client.get_file_diff(repo_path, before_sha, after_sha)
        changed_files = changed_files_dic.get('files', [])

        logger.info(f"Found {len(changed_files)} changed files in push event.")

        updated_files = []

        for file in changed_files:
            try:
                updated_content = self.git_client.get_file_or_dir_content(repo_path, file['filename'], after_sha)
                updated_files.append({
                    'filename': file['filename'],
                    'content': updated_content,
                })
            except Exception as e:
                logger.warning(f"Could not retrieve content for file {file['filename']} at {after_sha}: {e}. Skipping.")
                
                
        for file in updated_files:
            logger.info(f"File: {file['filename']}")
            logger.info(f"Updated content: {file['content']}")

        # vector db update call
        if not check_repo_exists(vector_repo_id):
            logger.info(f"Repository {vector_repo_id} not found in vector DB. Cloning and ingesting.")
            try:
                git_url = self.git_client.get_git_url(payload)
                self.git_client.clone_repo(git_url, vector_repo_id)
                ingest_repository(vector_repo_id)
                logger.info(f"Successfully cloned and ingested {vector_repo_id}.")
            except Exception as e:
                logger.error(f"Error cloning or ingesting repository {vector_repo_id}: {e}")
                return
        else:
            logger.info(f"Updating vectors for {len(updated_files)} changed files in {vector_repo_id}.")
            try:
                update_vectors(vector_repo_id, updated_files)
                logger.info("Vector database updated successfully.")
            except Exception as e:
                logger.error(f"Error updating vectors for {vector_repo_id}: {e}")

        logger.info(f"Push dispatch completed for repo: {repo_path}.")


     # Simulating agent processing
    def run_agent(self, agent: str, files: list, repo_id: str, vector_repo_id: str, source_branch: str) -> tuple[str, list[str]]:
        """
        Runs a specific agent with the given files and repository information.
        
        Returns:
            A tuple containing the agent name and its output.
        """
        logger.info(f"Running agent: {agent}")

        session_id = create_session(app_name=agent, user_id=vector_repo_id)

        input_agent = {
            "repo": {
                "repo_id": repo_id,
                "vector_repo_id": vector_repo_id,
                "branch_name": source_branch
            },
            "files": files
        }

        input_text = json.dumps(input_agent)
        logger.info(f"Agent input: {input_text}")
        logger.info(f"String input: {str(input_text)}")

        updates = execute_agent(app_name=agent, user_id=vector_repo_id, session_id=session_id, agent_name=agent, input_text=input_text)
        logger.info(f"Agent {agent} completed for session: {session_id}")

        logger.info(f"Agent {agent} output: {updates}")
        return agent, {"status": "success", "updates": updates}


    def consolidate_outputs(self, agent_outputs: dict, repo_path: str, source_branch: str):
        """
        Processes unified diff outputs from multiple agents and commits the applied changes.

        Args:
            agent_outputs: Dictionary containing outputs from agents (TEST_GEN, API_DOC, README, etc.)
            repo_path: The full path to the repository (e.g., 'owner/repo').
            source_branch: The branch to which changes should be committed.
        """
        all_diffs = []

        logger.info("\n Starting diff processing...\n")

        # Iterate through each agent's output
        for agent_name, output in agent_outputs.items():
            logger.info(f" Processing output from agent: {agent_name}")

            if not output or output.get("status") != "success":
                logger.warning(f"Skipping {agent_name}: status is not 'success' or output is empty.")
                continue

            # Extract potential diff content depending on agent type
            agent_updates = output.get("updates", [])
            if not agent_updates:
                logger.info(f"Agent {agent_name} returned no updates.")
                continue

            for update in agent_updates:
                # --- Handle Swagger or OpenAPI diffs
                if agent_name == AgentsEnum.API_DOC.value:
                    all_diffs.append(update)
                    logger.info(f"----Collected API_DOC diff----")

                # --- Handle test generation diffs
                elif agent_name == AgentsEnum.TEST_GEN.value:
                    all_diffs.append(update)
                    logger.info(f"----Collected TEST_GEN diff----")

                # --- Handle README or documentation diffs
                elif agent_name == AgentsEnum.CODE_ARCH.value:
                    all_diffs.append(update)
                    logger.info(f"----Collected CODE_ARCH diff----")

                # --- Other agents might not produce diffs (e.g., CODE_ARCH)
                else:
                    logger.info(f"No diff output detected for {agent_name}.")
                    continue

            # --- Apply each diff to corresponding files
        grouped = group_diffs_by_file(all_diffs)

        # --- Process all diffs using process_llm_diffs
        applied_files = []
        logger.info(f"grouped diffs size: {len(grouped)}")
        for file_path_str, file_diffs in grouped.items():
            file_path = Path(file_path_str)
            logger.info(f"Processing file from grouped items: {file_path_str}")
            
            # Create file if it doesn't exist locally
            if not file_path.exists():
                content = self.git_client.get_file_or_dir_content(repo_path, file_path, source_branch);
                if not content:
                    content = ""
                file_path.parent.mkdir(parents=True, exist_ok=True)
                with open(file_path, "w") as f:
                    f.write(content)


            

            # 2. Process each diff using process_llm_diffs
            logger.info(f"Processing {len(file_diffs)} diffs for file: {file_path_str}")
            logger.info(f"File diffs: {file_diffs}")

            for diff in file_diffs:
                try:
                    success = process_llm_diffs(diff)
                    if success:
                        applied_files.append(file_path_str)  # Store as string for consistency
                        print(f"✅ Successfully applied patch to {file_path_str}")
                    else:
                        print(f"❌ Failed to apply patch to {file_path_str}")
                except Exception as e:
                    print(f"❌ Error applying patch to {file_path_str}: {e}")
                    continue

        # Commit only if at least one file changed
        if applied_files:
            # Convert applied_files to changes format required by push_commit
            changes = []
            for file_path_str in applied_files:
                try:
                    file_path = Path(file_path_str)
                    with open(file_path, 'r', encoding="utf-8") as f:
                        file_content = f.read()

                    changes.append({
                        'file_path': clean_git_path(file_path_str),
                        'content': file_content,
                        'action': 'update'  # Since we're applying patches to existing files
                        # TODO: Handle 'create' and 'delete' actions based on diff analysis
                    })
                except Exception as e:
                    logger.error(f"Error reading file {file_path_str} for commit: {e}")
                    continue
            
            logger.info(f"Changes to commit: {changes}, now committing...")

            success = self.git_client.push_commit(repo_path, source_branch, "Applied LLM-generated patch", changes)

            logger.info(f"successfully committed: {success} to remote")

            if success:
                logger.info(f"\nCommitted {len(changes)} files to repository.")
            else:
                logger.info(f"\nFailed to commit {len(changes)} files to repository.") 
        else:
            logger.info("\nNo file changes detected — nothing to commit.")


def clean_git_path(path: str) -> str:
    """
    Normalize a file path for GitHub commits:
    - Removes leading './' or redundant slashes
    - Keeps nested directories intact
    - Converts Windows backslashes to forward slashes
    """
    # Convert to Path object to normalize
    p = Path(path)
    
    # Make relative path and remove leading '.' if present
    clean_path = p.as_posix().lstrip("./")
    
    return clean_path
        
