import logging
from pathlib import Path
from packages.enums import AgentsEnum
from concurrent.futures import ThreadPoolExecutor, as_completed
from packages.consolidation import  group_diffs_by_file, process_llm_diffs

from packages.vector.vector_db import check_repo_exists, ingest_repository, update_vectors
from services.db_helper.repository_service import get_repository_details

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
        self.git_client = git_client
        self.repo_config = repo_config

    def label_dispatcher(self, payload, vector_repo_id: str):
        """
        Method to handle operations triggered by a label event.
        Executes all agents in parallel and consolidates their outputs.
        """
        if not payload:
            logger.warning("Payload missing for dispatcher")
            return
        
        if not check_repo_exists(vector_repo_id):
            # clone in local
            # ingest local code
            git_url = self.git_client.get_git_url(payload)
            self.git_client.clone_repo(git_url, vector_repo_id)
            ingest_repository(vector_repo_id)

        base_sha = self.git_client.get_pr_base_sha(payload)
        head_sha = self.git_client.get_pr_head_sha(payload)
        repo_path = self.git_client.get_repo_path(payload)

        logger.info(f"Processing label dispatch for repo: {repo_path}, from base {base_sha} to head {head_sha}")

        changed_files_obj = self.git_client.get_file_diff(repo_path, base_sha, head_sha)
        changed_files = changed_files_obj.get('files', [])

        logger.info(f"Found {len(changed_files)} changed files")

        workflow_input = []

        for file in changed_files:
            before_content = self.git_client.get_file_content(repo_path, file['filename'], base_sha)
            after_content = self.git_client.get_file_content(repo_path, file['filename'], head_sha)

            workflow_input.append({
                'filename': file['filename'],
                'before_content': before_content,
                'after_content': after_content
            })

        # Simulating agent processing
        def run_agent(agent, files):
            logger.info(f"Running agent: {agent}")
            result = agent.process(files)
            logger.info(f"Agent {agent} completed")
            return agent, result

        # Prepare agents and their respective file filters
        agent_tasks = []
        with ThreadPoolExecutor() as executor:
            for agent in self.repo_config.get('agents', {}):
                if agent == AgentsEnum.TEST_GEN:
                    # Include all files except YAML or JSON files
                    test_gen_files = [file for file in workflow_input if not (file['filename'].endswith('.yml') or file['filename'].endswith('.json'))]
                    agent_tasks.append(executor.submit(run_agent, agent, test_gen_files))
                elif agent == AgentsEnum.API_DOC:
                    # Include all files except *.test.* files or JSON files
                    api_doc_files = [file for file in workflow_input if not (file['filename'].endswith('.test.*') or file['filename'].endswith('.json'))]
                    agent_tasks.append(executor.submit(run_agent, agent, api_doc_files))
                elif agent == AgentsEnum.CODE_ARCH:
                    # Include all files except *.test.* files, YAML files, or JSON files
                    code_arch_files = [file for file in workflow_input if not (file['filename'].endswith('.test.*') or file['filename'].endswith('.json') or file['filename'].endswith('.yml'))]
                    agent_tasks.append(executor.submit(run_agent, agent, code_arch_files))
                elif agent == AgentsEnum.README:
                    # Include all files (example logic, adjust as needed)
                    readme_files = workflow_input
                    agent_tasks.append(executor.submit(run_agent, agent, readme_files))

            # Wait for all agents to complete and collect their outputs
            agent_outputs = {}
            for future in as_completed(agent_tasks):
                try:
                    agent, result = future.result()
                    agent_outputs[agent] = result
                except Exception as e:
                    logger.error(f"Error while running agent: {e}")

        # Consolidate outputs from all agents
        logger.info("Consolidating outputs from all agents")
        consolidated_output = self.consolidate_outputs(agent_outputs,repo_path,self.repo_config.monitor_branch)

        # Perform any final actions with the consolidated output
        logger.info("Consolidation complete")
        return consolidated_output

    # this on hold for now

    def baseline_commit_dispatcher(self, payload, vector_repo_id: str):
        """
        Method to handle operations triggered by a baseline commit event.
        """
        pass

    def push_dispatcher(self, payload, vector_repo_id: str):
        """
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

        if not all([repo_path, before_sha, after_sha]):
            print("ERROR: Missing repository path, before SHA, or after SHA in payload.")
            return

        logger.info(f"Processing push dispatch for repo: {repo_path}, comparing between {before_sha} to head {after_sha}")

        changed_files_dic = self.git_client.get_file_diff(repo_path, before_sha, after_sha)
        changed_files = changed_files_dic.get('files', [])

        logger.info(f"Found {len(changed_files)} changed files")

        updated_files = []

        for file in changed_files:
            updated_content = self.git_client.get_file_or_dir_content(repo_path, file['filename'], after_sha)
            updated_files.append({
                'filename': file['filename'],
                'content': updated_content,

            })

        # vector db update call
        if not check_repo_exists(vector_repo_id):
            # clone in local
            # ingest local code
            git_url = self.git_client.get_git_url(payload)
            self.git_client.clone_repo(git_url, vector_repo_id)
            ingest_repository(vector_repo_id)
        else:
            # update the db by sending diff
            # file_name, file_path, content
            update_vectors(vector_repo_id, updated_files)




    def consolidate_outputs(self, agent_outputs,repo_path,monitor_branch):
        """
        Processes unified diff outputs from multiple agents and commits the applied changes.

        Args:
            agent_outputs: Dictionary containing outputs from agents (TEST_GEN, API_DOC, README, etc.)
            commit_message: Commit message to use when committing the changes.
        """
        modified_files = []

        logger.info("\n Starting diff processing...\n")

        # Iterate through each agent's output
        for agent_name, output in agent_outputs.items():
            logger.info(f" Processing output from agent: {agent_name}")

            # Skip agents with no diff or failed status
            if output.get("status") != "success":
                logger.info(f"Skipping {agent_name}: status = {output.get('status')}")
                continue

            # Extract potential diff content depending on agent type
            diffs = []

            # --- Handle Swagger or OpenAPI diffs
            if agent_name == "API_DOC":
                swagger_update = output.get("swagger_updates", {})
                if swagger_update.get("output_mode") == "diff" and swagger_update.get("content"):
                    diffs.append(swagger_update["content"])

            # --- Handle test generation diffs
            elif agent_name == "TEST_GEN" and output.get("diff"):
                diffs.append(output["diff"])

            # --- Handle README or documentation diffs
            elif agent_name == "README" and output.get("diff"):
                diffs.append(output["diff"])

            # --- Other agents might not produce diffs (e.g., CODE_ARCH)
            else:
                logger.info(f"No diff output detected for {agent_name}.")
                continue

            # --- Apply each diff to corresponding files
        grouped = group_diffs_by_file(diffs)

        # --- Process all diffs using process_llm_diffs
        applied_files = []
        for file_path_str, file_diffs in grouped.items():
            file_path = Path(file_path_str)
            
            # Create file if it doesn't exist locally
            if not file_path.exists():
                content = self.git_client.get_file_or_dir_content(repo_path, file_path,monitor_branch);
                content = "print('Hello')\n"  # Dummy content for example
                file_path.parent.mkdir(parents=True, exist_ok=True)
                with open(file_path, "w") as f:
                    f.write(content)


            

            # 2. Process each diff using process_llm_diffs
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
                # Read the current content of the file after applying patches
                try:
                    file_path = Path(file_path_str)
                    with open(file_path, 'r') as f:
                        file_content = f.read()
                    
                    changes.append({
                        'file_path': file_path_str,
                        'content': file_content,
                        'action': 'update'  # Since we're applying patches to existing files
                    })
                except Exception as e:
                    logger.error(f"Error reading file {file_path_str} for commit: {e}")
                    continue
            
            success = self.git_client.push_commit(repo_path, monitor_branch, "Applied LLM-generated patch", changes)
            if success:
                logger.info(f"\nCommitted {len(changes)} files to repository.")
            else:
                logger.info(f"\nFailed to commit {len(changes)} files to repository.") 
        else:
            logger.info("\nNo file changes detected — nothing to commit.")
        
