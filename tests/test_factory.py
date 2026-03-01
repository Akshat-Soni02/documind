"""
Tests for packages/git_clients/factory.py
Covers: get_git_client, get_safe_content, get_repo_id
"""
import pytest
from packages.git_clients.factory import get_git_client, get_safe_content, get_repo_id
from packages.git_clients.github_client import GitHubClient
from packages.git_clients.gitlab_client import GitLabClient
from packages.enums import GitClientEnum


# ─── get_git_client ────────────────────────────────────────────────────

class TestGetGitClient:
    def test_returns_github_client(self):
        client = get_git_client(GitClientEnum.GITHUB.value)
        assert isinstance(client, GitHubClient)

    def test_returns_gitlab_client(self):
        client = get_git_client(GitClientEnum.GITLAB.value)
        assert isinstance(client, GitLabClient)

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown provider"):
            get_git_client("Bitbucket")

    def test_empty_string_raises(self):
        with pytest.raises(ValueError):
            get_git_client("")

    def test_none_raises(self):
        with pytest.raises((ValueError, TypeError)):
            get_git_client(None)


# ─── get_safe_content ──────────────────────────────────────────────────

class TestGetSafeContent:
    def test_python_file_wrapping(self):
        result = get_safe_content("x = 1", "main.py")
        assert result.startswith("```python\n")
        assert result.endswith("\n```")

    def test_javascript_file_wrapping(self):
        result = get_safe_content("const x = 1;", "app.js")
        assert result.startswith("```javascript\n")

    def test_markdown_file_wrapping(self):
        result = get_safe_content("# Title", "README.md")
        assert result.startswith("```markdown\n")

    def test_json_file_wrapping(self):
        result = get_safe_content('{"key": "value"}', "data.json")
        assert result.startswith("```json\n")

    def test_html_file_wrapping(self):
        result = get_safe_content("<div></div>", "index.html")
        assert result.startswith("```html\n")

    def test_css_file_wrapping(self):
        result = get_safe_content("body{}", "style.css")
        assert result.startswith("```css\n")

    def test_java_file_wrapping(self):
        result = get_safe_content("class A{}", "Main.java")
        assert result.startswith("```java\n")

    def test_yml_file_wrapping(self):
        result = get_safe_content("key: val", "config.yml")
        assert result.startswith("```yaml\n")

    def test_shell_file_wrapping(self):
        result = get_safe_content("echo hi", "run.sh")
        assert result.startswith("```shell\n")

    def test_txt_file_wrapping(self):
        result = get_safe_content("hello", "notes.txt")
        assert result.startswith("```text\n")

    def test_unknown_extension_uses_generic_block(self):
        result = get_safe_content("data", "file.xyz")
        assert result.startswith("```\n")

    def test_none_filepath_uses_generic_block(self):
        result = get_safe_content("data")
        assert result.startswith("```\n")

    def test_redacts_long_token_like_strings(self):
        """Strings ≥20 alphanumeric chars should be redacted."""
        secret = "AAAAAABBBBBBCCCCCCDDDDDD"
        result = get_safe_content(f'token = "{secret}"', "config.py")
        assert secret not in result
        assert "[REDACTED]" in result

    def test_short_strings_not_redacted(self):
        """Strings shorter than 20 chars should survive."""
        result = get_safe_content('name = "hello"', "app.py")
        assert "hello" in result


# ─── get_repo_id ───────────────────────────────────────────────────────

class TestGetRepoId:
    def test_github_event(self):
        event = {"repository": {"id": 12345}}
        result = get_repo_id(event, GitClientEnum.GITHUB.value)
        assert result == 12345

    def test_gitlab_event(self):
        event = {"project": {"id": 67890}}
        result = get_repo_id(event, GitClientEnum.GITLAB.value)
        assert result == 67890

    def test_unknown_source_returns_none(self):
        event = {"repository": {"id": 1}}
        result = get_repo_id(event, "Bitbucket")
        assert result is None

    def test_github_event_missing_repo_key_raises(self):
        """If the event payload is malformed, it should raise."""
        with pytest.raises((KeyError, TypeError, AttributeError)):
            get_repo_id({}, GitClientEnum.GITHUB.value)

    def test_gitlab_event_missing_project_key_raises(self):
        with pytest.raises((KeyError, TypeError, AttributeError)):
            get_repo_id({}, GitClientEnum.GITLAB.value)
