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
    def __init__(self, repo_config, git_client):
        pass

    def label_dispatcher(self):
        """
        Method to handle operations triggered by a label event.
        """
        # Add logic for handling label events
        pass

    def baseline_commit_dispatcher(self):
        """
        Method to handle operations triggered by a baseline commit event.
        """
        # Add logic for handling baseline commit events
        pass

    def push_dispatcher(self):
        """
        Method to handle operations triggered by a push event.
        """
        # Add logic for handling push events
        pass
