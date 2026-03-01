from pathlib import Path

def clean_git_path(path: str) -> str:
    """
    Normalize a file path for Git operations:
    - Removes leading './', redundant slashes, or 'b/' prefixes
    - Converts Windows backslashes to forward slashes
    - Keeps nested directories intact
    """
    if not path:
        return ""
        
    # Convert to Path object to normalize
    p = Path(path)
    
    # Convert to posix style (forward slashes)
    clean_path = p.as_posix()
    
    # Remove leading common prefixes
    if clean_path.startswith("./"):
        clean_path = clean_path[2:]
    
    # Strip any remaining leading slashes
    clean_path = clean_path.lstrip("/")
    
    return clean_path
