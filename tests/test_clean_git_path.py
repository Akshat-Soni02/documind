"""
Tests for clean_git_path (services/agent_core/dispatcher.py)
Covers: path normalization for GitHub commits
"""
import pytest
from services.agent_core.dispatcher import clean_git_path


class TestCleanGitPath:
    def test_removes_leading_dot_slash(self):
        assert clean_git_path("./src/main.py") == "src/main.py"

    def test_removes_leading_slash(self):
        assert clean_git_path("/src/main.py") == "src/main.py"

    def test_preserves_nested_path(self):
        assert clean_git_path("packages/vector/chunking.py") == "packages/vector/chunking.py"

    def test_forward_slash_paths_preserved(self):
        """Forward-slash paths should pass through cleanly."""
        result = clean_git_path("packages/vector/chunking.py")
        assert result == "packages/vector/chunking.py"

    def test_simple_filename(self):
        assert clean_git_path("README.md") == "README.md"

    def test_already_clean_path(self):
        assert clean_git_path("src/utils/helper.py") == "src/utils/helper.py"

    def test_double_dot_slash(self):
        result = clean_git_path("././src/file.py")
        assert not result.startswith(".")

    def test_b_prefix_path(self):
        """Diff paths often start with b/ — should be preserved as it's not './'."""
        result = clean_git_path("b/src/main.py")
        assert result == "b/src/main.py"
