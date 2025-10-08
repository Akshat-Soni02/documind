from enum import Enum

class GitClientEnum(Enum):
    GITHUB = "GitHub"
    GITLAB = "GitLab"

class GitEventTypeEnum(Enum):
    PUSH = "push"
    PR_LABEL = "pr_label"
    BASELINE_COMMIT = "baseline_commit"

class AgentsEnum(Enum):
    README = "readme_agent"
    CODE_ARCH = "code_arch_agent"
    API_DOC = "api_doc_agent"
    TEST_GEN = "test_gen_agent"

class FeaturesEnum(Enum):
    README = "readme"
    CODE_ARCH = "code_architecture"
    TEST_GEN = "test_gen"
    API_DOC = "api_doc"

# Create aliases for backward compatibility
agents = AgentsEnum
features = FeaturesEnum