"""
Configuration constants for codebase loading and filtering.
"""

CODE_EXTENSIONS = {
    '.py', '.js', '.jsx', '.ts', '.tsx', '.java', '.go', '.c', '.cpp', 
    '.cc', '.cxx', '.h', '.hpp', '.rs', '.rb', '.php', '.swift', 
    '.cs', '.kt', '.scala', '.r', '.m', '.mm', '.sh', '.bash', '.zsh',
    '.sql', '.html', '.css', '.scss', '.sass', '.less', '.xml', '.json',
    '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf', '.md', '.txt',
    '.rst', '.tex', '.dockerfile', '.dockerignore', '.gitignore'
}

IGNORE_DIRS = {
    '.git', 'node_modules', '__pycache__', 'venv', 'env', 'build', 'dist',
    '.next', '.nuxt', 'coverage', 'migrations', 'static', 'media', 'uploads',
    '.vscode', '.idea', 'target', 'bin', 'obj', '.gradle', '.mvn'
}

IGNORE_PATTERNS = {
    '*.log', '*.tmp', '*.temp', '*.cache', '*.pid', '*.seed', '*.pid.lock',
    '*.DS_Store', '*.swp', '*.swo', '*~', '*.bak', '*.backup',
    '*.min.js', '*.min.css', '*.bundle.js', '*.chunk.js',
    'package-lock.json', 'yarn.lock', 'pnpm-lock.yaml',
    '*.pyc', '*.pyo', '*.pyd', '__pycache__/*',
    '*.class', '*.jar', '*.war', '*.ear',
    '*.o', '*.so', '*.dylib', '*.dll', '*.exe',
    '*.zip', '*.tar', '*.gz', '*.rar', '*.7z',
    '*.pdf', '*.doc', '*.docx', '*.xls', '*.xlsx', '*.ppt', '*.pptx',
    '*.jpg', '*.jpeg', '*.png', '*.gif', '*.bmp', '*.svg', '*.ico',
    '*.mp3', '*.mp4', '*.avi', '*.mov', '*.wav', '*.flac'
}

# Maximum file size for processing (1MB)
MAX_FILE_SIZE = 1024 * 1024
