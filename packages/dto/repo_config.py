from packages.enums import AgentsEnum as workflow_agents, FeaturesEnum as repo_features

# the repo config object will include documind.yml as well as repo info as well
# like provider, repo_id etc

import logging

logger = logging.getLogger('DocuMind_Server')

class RepoConfig:
    def __init__(self, data: dict, provider: str):
        """
        Initialize the repo_config object using a dictionary.
        :param data: Dictionary containing the configuration data.
        :param provider: Provider of the repository.
        :param repo_id: ID of the repository.
        """
        self.version = data.get('version', '')
        self.monitor_branch = data.get('monitor_branch', '')
        self.triggers = data.get('triggers', {})
        self.agents = self._convert_features_to_agents(data.get('features', {}))
        self.provider = provider


    def _convert_features_to_agents(self, features: dict):
        """
        Convert the 'features' section of the YAML into 'agents' for the object.
        :param features: Dictionary of features from the YAML file.
        :return: List of agents with their prompts.
        """
        logger.info("converting features to agents👁️")
        agents = []
        for feature, details in features.items():
            logger.debug(f"feature {feature} is {details.get('status', False)}")
            if details.get('status', False):
                agent = None
                if feature == repo_features.README.value:
                    agent = workflow_agents.README.value
                elif feature == repo_features.CODE_ARCH.value:
                    agent = workflow_agents.CODE_ARCH.value
                elif feature == repo_features.TEST_GEN.value:
                    agent = workflow_agents.TEST_GEN.value
                elif feature == repo_features.API_DOC.value:
                    agent = workflow_agents.API_DOC.value
                else:
                    continue
                agents.append({
                    'name': agent,
                    'added_prompt': details.get('added_prompt', '')
                })
        return agents

    def get_monitoring_branch(self):
        return self.monitor_branch

    def config_builder(self):
        """
        Method to build a dictionary representation of the repo_config object.
        :return: Dictionary representation of the repo_config.
        """
        return {
            'version': self.version,
            'monitor_branch': self.monitor_branch,
            'triggers': self.triggers,
            'agents': self.agents,
            'provider': self.provider
        }

    def __repr__(self):
        """
        String representation of the repo_config object for debugging.
        """
        return (f"repo_config(version={self.version}, monitor_branch={self.monitor_branch}, "
                f"triggers={self.triggers}, agents={self.agents})")