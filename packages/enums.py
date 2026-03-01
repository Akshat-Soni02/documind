from enum import Enum

class GitClientEnum(Enum):
    """Supported Git providers."""
    GITHUB = "GitHub"
    GITLAB = "GitLab"

class GitEventTypeEnum(Enum):
    """Categorization of incoming Git events."""
    PUSH = "push"
    PR_LABEL = "pr_label"
    BASELINE_COMMIT = "baseline_commit"

class AgentsEnum(Enum):
    """Identifiers for special-purpose AI agents."""
    README = "readme_agent"
    CODE_ARCH = "arch_dia_agent"
    API_DOC = "api_doc_agent"
    TEST_GEN = "test_gen_agent"

class FeaturesEnum(Enum):
    """Configuration keys for enabling/disabling agent features."""
    README = "readme"
    CODE_ARCH = "architecture"
    TEST_GEN = "test_cases"
    API_DOC = "swagger"

class CommitActionEnum(Enum):
    """Valid actions for atomic Git commits."""
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"

class FileStatusEnum(Enum):
    """Status indicators for file changes in diffs."""
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"
    RENAMED = "renamed"

class ChunkingStrategyEnum(Enum):
    """Supported strategies for breaking code into vectors."""
    AST = "ast"
    SEMANTIC = "semantic"
    FIXED = "fixed"

class CodeStructureTypeEnum(Enum):
    """Types of code structures extracted by AST chunking."""
    FUNCTIONS = "functions"
    CLASSES = "classes"
    MODULES = "modules"
    INTERFACES = "interfaces"
    ENUMS = "enums"
    CONSTANTS = "constants"
    IMPORTS = "imports"
    COMMENTS = "comments"
    FALLBACK = "fallback"

# Create aliases for backward compatibility if needed
agents = AgentsEnum
features = FeaturesEnum