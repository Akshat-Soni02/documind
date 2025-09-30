import logging
from packages.enums import agents as workflow_agents, features as repo_features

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

class dispatcher:

    def __init__(self, git_client, repo_config):
        self.git_client = git_client
        self.repo_config = repo_config

    def label_dispatcher(self, payload):
        """
        Method to handle operations triggered by a label event.
        """
        # first it gets sha for base and pr's head and call
        # the git diff tool to get the changed files (from both
        # base and pr to get before and after files) and then
        # again uses the git tool to fetch those files, then uses
        # file extensions to appropriately form inputs for each agents

        if not payload:
            logger.warning("payload missing for dispatcher")
            return

        base_sha = self.git_client.get_pr_base_sha(payload)
        head_sha = self.git_client.get_pr_head_sha(payload)
        repo_path = self.git_client.get_repo_path(payload)

        logger.info(f"processing label dispatch for repo: {repo_path}, from base {base_sha} to head {head_sha}")

        # todo: implement get file diff
        changed_files = self.git_client.get_file_diff(repo_path, base_sha, head_sha)
        logger.info(f"found {len(changed_files)} changed files")

        workflow_input = []

        for file in changed_files:
            before_content = self.git_client.get_file_content(repo_path, file['filename'], base_sha)
            after_content = self.git_client.get_file_content(repo_path, file['filename'], head_sha)

            workflow_input.append({
                'filename': file['filename'],
                'before_content': before_content,
                'after_content': after_content
            })

        for agent in self.repo_config.get('agents', {}):
            if agent == workflow_agents.TEST_GEN:
                # include all files except the yml or json files
                test_gen_files = [file for file in workflow_input if not (file['filename'].endswith('.yml') or file['filename'].endswith('.json'))]
                # activate respective agent
            elif agent == workflow_agents.API_DOC:
                # include all files excpet the *.test.* files or json
                api_doc_files = [file for file in workflow_input if not (file['filename'].endswith('.test.*') or file['filename'].endswith('.json'))]
                # activate respective agent
            elif agent == workflow_agents.CODE_ARCH:
                # include all files except the *.test.* files or .yml files or .json files
                code_arch_files = [file for file in workflow_input if not (file['filename'].endswith('.test.*') or file['filename'].endswith('.json') or file['filename'].endswith('.yml'))]
                # activate respective agent

            # elif agent == workflow_agents.README:
                
        # somehow consolidation will be after this but don't know how

    # this on hold for now

    def baseline_commit_dispatcher(self):
        """
        Method to handle operations triggered by a baseline commit event.
        """
        pass

    def push_dispatcher(self):
        """
        Method to handle operations triggered by a push event.
        """
        # from the push it uses payload and git diff tool
        # to get the diff of files then it uses vector db tools
        # to update the diff content in db
        logger.info("processing push dispatch")

        # 1. Extract necessary info from the push payload
        repo_path = payload.get("repository", {}).get("full_name")
        before_sha = payload.get("before")
        after_sha = payload.get("after")

        if not all([repo_path, before_sha, after_sha]):
            print("ERROR: Missing repository path, before SHA, or after SHA in payload.")
            return

        print(f"INFO: Processing push for repo: {repo_path}, from commit {before_sha} to {after_sha}")

        # 2. Get the diff from the git client
        # changed_files = self.git_client.get_file_diff(repo_path, before_sha, after_sha)
        print("INFO: (Dummy) Calling git_client.get_file_diff...")
        changed_files = [{'filename': 'docs/index.md', 'status': 'modified', 'patch': '...'}]
        print(f"INFO: (Dummy) Found {len(changed_files)} changed files.")

        # 3. Update the vector database with the changes
        print("INFO: (Dummy) Preparing to update vector DB with file changes.")
        # e.g., vector_db_client.update(changed_files)
        print("INFO: (Dummy) Vector DB update process complete.")
