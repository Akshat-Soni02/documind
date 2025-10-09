from .github_client import GitHubClient
from .gitlab_client import GitLabClient
from packages.enums import GitClientEnum
from typing import Optional
import re

def get_git_client(provider: str) -> GitClientEnum:
    """
    Returns an instance of the appropriate GitClient based on the provider.
    """
    if provider == GitClientEnum.GITHUB.value:
        return GitHubClient()
    elif provider == GitClientEnum.GITLAB.value:
        return GitLabClient()
    else:
        raise ValueError(f"Unknown provider: {provider}")
    


def get_safe_content(content: str, file_path: Optional[str] = None) -> str:
    """
    Redacts sensitive information (like API keys or tokens) from the content
    and formats it as a fenced code block based on the file extension.

    Args:
        content (str): The original content of the file.
        file_path (Optional[str]): The path of the file, used to determine the language for the code block.

    Returns:
        str: The redacted and formatted content.
    """

    content = re.sub(r"['\"]?[A-Za-z0-9_\-]{20,}['\"]?", '"[REDACTED]"', content)

    if file_path and file_path.endswith('.md'):
        safe_content = f"```markdown\n{content}\n```"
    elif file_path and file_path.endswith('.js'):
        safe_content = f"```javascript\n{content}\n```"
    elif file_path and file_path.endswith('.py'):
        safe_content = f"```python\n{content}\n```"
    elif file_path and file_path.endswith('.html'):
        safe_content = f"```html\n{content}\n```"
    elif file_path and file_path.endswith('.css'):
        safe_content = f"```css\n{content}\n```"
    elif file_path and file_path.endswith('.json'):
        safe_content = f"```json\n{content}\n```"
    elif file_path and file_path.endswith('.txt'):
        safe_content = f"```text\n{content}\n```"
    elif file_path and file_path.endswith('.java'):
        safe_content = f"```java\n{content}\n```"
    elif file_path and file_path.endswith('.yml'):
        safe_content = f"```yaml\n{content}\n```"
    elif file_path and file_path.endswith('.sh'):
        safe_content = f"```shell\n{content}\n"
    else:
        safe_content = f"```\n{content}\n"

    return safe_content


def get_repo_id(event, source):
    if source == GitClientEnum.GITHUB.value:
        return event.get("repository").get("id")
    elif source == GitClientEnum.GITLAB.value:
        return event.get("project").get("id")
    else:
        return None


    
