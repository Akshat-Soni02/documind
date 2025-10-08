import logging
from packages.enums import AgentsEnum
from concurrent.futures import ThreadPoolExecutor, as_completed
from packages.consolidation import apply_patch, group_diffs_by_file, detect_conflicts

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

    def label_dispatcher(self, payload):
        """
        Method to handle operations triggered by a label event.
        Executes all agents in parallel and consolidates their outputs.
        """
        if not payload:
            logger.warning("Payload missing for dispatcher")
            return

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
        consolidated_output = self.consolidate_outputs(agent_outputs)

        # Perform any final actions with the consolidated output
        logger.info("Consolidation complete")
        return consolidated_output

    # this on hold for now

    def baseline_commit_dispatcher(self, payload):
        """
        Method to handle operations triggered by a baseline commit event.
        """
        pass

    def push_dispatcher(self, payload):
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
            updated_content = self.git_client.get_file_content(repo_path, file['filename'], after_sha)
            updated_files.append({
                'filename': file['filename'],
                'content': updated_content
            })

        # vector db update call

    def consolidate_outputs(self, agent_outputs):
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

        # --- Iterate over each file and apply patches
        for file_path, file_diffs in grouped.items():
            print(f"\n📄 Processing diff for: {file_path}")

            # 1. Conflict check
            if detect_conflicts(file_diffs):
                print(f"⚠️ Conflict detected in {file_path}. Skipping...")
                continue

            # 2. Fetch original file content
            original_content = get_file_content(file_path)

            # 3. Apply patch
            try:
                # If multiple hunks exist for the same file, apply them in order
                new_content = original_content
                for diff in file_diffs:
                    new_content = apply_patch(new_content, diff)
            except Exception as e:
                print(f"❌ Error applying patch to {file_path}: {e}")
                continue

            # 4. Save updated file locally
            save_file(file_path, new_content)
            modified_files.append(file_path)
            print(f"✅ Successfully applied patch to {file_path}")

        # --- Commit all modified files together
        if modified_files:
            git_commit(modified_files)
            logger.info(f"\nCommitted {len(modified_files)} files to repository.")
        else:
            logger.info("\nNo file changes detected — nothing to commit.")

        
