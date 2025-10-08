import logging
from packages.enums import AgentsEnum
from concurrent.futures import ThreadPoolExecutor, as_completed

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
        consolidated_output = self.consolidate_outputs(agent_outputs)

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
        
