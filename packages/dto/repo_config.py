# the repo config object will include documind.yml as well as repo info as well
# like provider, repo_id etc

class repo_config:
    def __init__(self, data: dict, provider: str, repo_id: str):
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
        self.repo_id = repo_id


    def _convert_features_to_agents(self, features: dict):
        """
        Convert the 'features' section of the YAML into 'agents' for the object.
        :param features: Dictionary of features from the YAML file.
        :return: List of agents with their prompts.
        """
        agents = []
        for feature, details in features.items():
            if details.get('state', 'off') == 'on':
                agents.append({
                    'name': feature,
                    'added_prompt': details.get('added_prompt', '')
                })
        return agents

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
            'provider': self.provider,
            'repo_id': self.repo_id
        }

    def __repr__(self):
        """
        String representation of the repo_config object for debugging.
        """
        return (f"repo_config(version={self.version}, monitor_branch={self.monitor_branch}, "
                f"triggers={self.triggers}, agents={self.agents})")