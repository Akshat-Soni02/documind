"""
Utility for mapping file extensions to programming languages.
Shared across chunkers and loaders.
"""

from typing import Dict

LANGUAGE_MAP: Dict[str, str] = {
    '.py': 'python',
    '.js': 'javascript',
    '.jsx': 'javascript',
    '.ts': 'typescript',
    '.tsx': 'typescript',
    '.java': 'java',
    '.go': 'go',
    '.c': 'c',
    '.cpp': 'cpp',
    '.cc': 'cpp',
    '.cxx': 'cpp',
    '.h': 'c',
    '.hpp': 'cpp',
    '.rs': 'rust',
    '.rb': 'ruby',
    '.php': 'php',
    '.swift': 'swift',
    '.cs': 'csharp',
    '.kt': 'kotlin',
    '.scala': 'scala',
    '.r': 'r',
    '.m': 'objective-c',
    '.mm': 'objective-cpp',
    '.sh': 'bash',
    '.bash': 'bash',
    '.zsh': 'zsh',
    '.sql': 'sql',
    '.html': 'html',
    '.css': 'css',
    '.scss': 'scss',
    '.sass': 'sass',
    '.less': 'less',
    '.xml': 'xml',
    '.json': 'json',
    '.yaml': 'yaml',
    '.yml': 'yaml',
    '.toml': 'toml',
    '.ini': 'ini',
    '.cfg': 'ini',
    '.conf': 'ini',
    '.md': 'markdown',
    '.txt': 'text',
    '.rst': 'rst',
    '.tex': 'latex',
    '.dockerfile': 'dockerfile',
    '.dockerignore': 'text',
    '.gitignore': 'text'
}

def get_language_from_extension(extension: str) -> str:
    """
    Returns the programming language identifier for a given file extension.
    
    Args:
        extension: File extension starting with dot (e.g., '.py')
        
    Returns:
        A string representing the language name. Defaults to 'text'.
    """
    if not extension:
        return 'text'
    return LANGUAGE_MAP.get(extension.lower(), 'text')
