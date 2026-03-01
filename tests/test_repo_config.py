"""
Tests for packages/dto/repo_config.py
Covers: RepoConfig init, _convert_features_to_agents, config_builder, get_monitoring_branch
"""
import pytest
from packages.dto.repo_config import RepoConfig
from packages.enums import AgentsEnum, FeaturesEnum


SAMPLE_YML = {
    "version": "1.0",
    "monitor_branch": "main",
    "triggers": {"push": True},
    "features": {
        FeaturesEnum.TEST_GEN.value: {"status": True, "added_prompt": "focus on edge cases"},
        FeaturesEnum.API_DOC.value: {"status": True, "added_prompt": ""},
        FeaturesEnum.README.value: {"status": False},
        FeaturesEnum.CODE_ARCH.value: {"status": True},
    }
}


class TestRepoConfigInit:
    def test_basic_fields_populated(self):
        config = RepoConfig(SAMPLE_YML, "GitHub")
        assert config.version == "1.0"
        assert config.monitor_branch == "main"
        assert config.provider == "GitHub"
        assert config.triggers == {"push": True}

    def test_defaults_when_keys_missing(self):
        config = RepoConfig({}, "GitHub")
        assert config.version == ""
        assert config.monitor_branch == ""
        assert config.triggers == {}
        assert config.agents == []


class TestConvertFeaturesToAgents:
    def test_only_active_features_become_agents(self):
        config = RepoConfig(SAMPLE_YML, "GitHub")
        agent_names = [a["name"] for a in config.agents]
        # TEST_GEN, API_DOC, CODE_ARCH are active; README is disabled
        assert AgentsEnum.TEST_GEN.value in agent_names
        assert AgentsEnum.API_DOC.value in agent_names
        assert AgentsEnum.CODE_ARCH.value in agent_names
        assert AgentsEnum.README.value not in agent_names

    def test_added_prompt_is_preserved(self):
        config = RepoConfig(SAMPLE_YML, "GitHub")
        test_gen = next(a for a in config.agents if a["name"] == AgentsEnum.TEST_GEN.value)
        assert test_gen["added_prompt"] == "focus on edge cases"

    def test_no_features_produces_empty_agents(self):
        yml = {"version": "1.0", "features": {}}
        config = RepoConfig(yml, "GitHub")
        assert config.agents == []

    def test_unknown_feature_is_skipped(self):
        yml = {"features": {"unknown_feature": {"status": True}}}
        config = RepoConfig(yml, "GitHub")
        assert config.agents == []

    def test_missing_status_defaults_to_false(self):
        """If 'status' key is absent, feature should not be activated."""
        yml = {"features": {FeaturesEnum.TEST_GEN.value: {}}}
        config = RepoConfig(yml, "GitHub")
        assert config.agents == []

    def test_all_features_enabled(self):
        yml = {
            "features": {
                FeaturesEnum.TEST_GEN.value: {"status": True},
                FeaturesEnum.API_DOC.value: {"status": True},
                FeaturesEnum.README.value: {"status": True},
                FeaturesEnum.CODE_ARCH.value: {"status": True},
            }
        }
        config = RepoConfig(yml, "GitLab")
        assert len(config.agents) == 4


class TestGetMonitoringBranch:
    def test_returns_configured_branch(self):
        config = RepoConfig({"monitor_branch": "develop"}, "GitHub")
        assert config.get_monitoring_branch() == "develop"

    def test_empty_when_not_set(self):
        config = RepoConfig({}, "GitHub")
        assert config.get_monitoring_branch() == ""


class TestConfigBuilder:
    def test_roundtrip_data(self):
        config = RepoConfig(SAMPLE_YML, "GitHub")
        built = config.config_builder()
        assert built["version"] == "1.0"
        assert built["monitor_branch"] == "main"
        assert built["provider"] == "GitHub"
        assert isinstance(built["agents"], list)
        assert len(built["agents"]) == 3  # TEST_GEN, API_DOC, CODE_ARCH


class TestRepoConfigRepr:
    def test_repr_contains_key_info(self):
        config = RepoConfig(SAMPLE_YML, "GitHub")
        r = repr(config)
        assert "version=1.0" in r
        assert "monitor_branch=main" in r
