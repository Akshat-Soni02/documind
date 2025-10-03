import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    """Configuration class for DocuMind Semantic Search Service."""
    
    # Weaviate Configuration
    WEAVIATE_URL = os.getenv("WEAVIATE_URL", "http://localhost:8080")
    COLLECTION_NAME = os.getenv("COLLECTION_NAME", "documind_repositories")
    
    # Google API Configuration
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
    GOOGLE_EMBEDDING_MODEL = os.getenv("GOOGLE_EMBEDDING_MODEL", "models/embedding-001")
    
    # API Server Configuration
    VECTOR_API_HOST = os.getenv("VECTOR_API_HOST", "0.0.0.0")
    VECTOR_API_PORT = int(os.getenv("VECTOR_API_PORT", "5001"))
    VECTOR_API_DEBUG = os.getenv("VECTOR_API_DEBUG", "true").lower() == "true"
    
    # Repository Configuration
    REPOS_BASE_PATH = os.getenv("REPOS_BASE_PATH", os.path.join(os.path.dirname(__file__), "repos"))
    MAX_REPO_SIZE_MB = int(os.getenv("MAX_REPO_SIZE_MB", "100"))
    SUPPORTED_GIT_PROVIDERS =    ["github.com", "gitlab.com", "bitbucket.org"]
    
    # Chunking Configuration
    FIXED_CHUNK_SIZE = int(os.getenv("FIXED_CHUNK_SIZE", "1000"))
    FIXED_CHUNK_OVERLAP = int(os.getenv("FIXED_CHUNK_OVERLAP", "200"))
    MAX_FILE_SIZE_BYTES = int(os.getenv("MAX_FILE_SIZE_BYTES", "500000"))  # 500KB
    
    # Search Configuration
    DEFAULT_SEARCH_LIMIT = int(os.getenv("DEFAULT_SEARCH_LIMIT", "10"))
    MAX_SEARCH_LIMIT = int(os.getenv("MAX_SEARCH_LIMIT", "100"))
    DEFAULT_SIMILARITY_THRESHOLD = float(os.getenv("DEFAULT_SIMILARITY_THRESHOLD", "0.7"))
    
    # Logging Configuration
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = os.getenv("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    
    # File Processing Configuration
    SUPPORTED_EXTENSIONS = {
        '.py', '.js', '.jsx', '.ts', '.tsx', '.java', '.cpp', '.c', '.h', '.hpp',
        '.cs', '.go', '.rs', '.rb', '.php', '.swift', '.kt', '.scala', '.r',
        '.md', '.txt', '.json', '.yaml', '.yml', '.xml', '.html', '.css', '.scss',
        '.sql', '.sh', '.bash', '.zsh', '.ps1', '.dockerfile', '.tf', '.hcl',
        '.proto', '.graphql', '.vue', '.svelte', '.astro'
    }
    
    # Directories to skip during indexing
    SKIP_DIRECTORIES = {
        'node_modules', '.git', '__pycache__', '.pytest_cache', 
        'venv', 'env', '.venv', 'build', 'dist', '.next', '.nuxt',
        'coverage', '.coverage', 'htmlcov', '.tox', '.eggs',
        'migrations', 'static', 'media', 'uploads', '.vscode', '.idea'
    }
    
    # Files to skip during indexing
    SKIP_FILES = {
        '.gitignore', '.env', '.env.local', '.env.development',
        '.env.production', 'package-lock.json', 'yarn.lock',
        'poetry.lock', 'Pipfile.lock', 'yarn-error.log', '.DS_Store'
    }
    
    # Git Configuration
    GIT_CLONE_TIMEOUT = int(os.getenv("GIT_CLONE_TIMEOUT", "300"))  # 5 minutes
    GIT_DEPTH = int(os.getenv("GIT_DEPTH", "1"))  # Shallow clone
    
    # Validation
    @classmethod
    def validate(cls):
        """Validate configuration."""
        errors = []
        
        if not cls.GOOGLE_API_KEY:
            errors.append("GOOGLE_API_KEY is required")
        
        if not os.path.exists(cls.REPOS_BASE_PATH):
            try:
                os.makedirs(cls.REPOS_BASE_PATH, exist_ok=True)
            except Exception as e:
                errors.append(f"Cannot create repos directory: {e}")
        
        if cls.FIXED_CHUNK_SIZE <= 0:
            errors.append("FIXED_CHUNK_SIZE must be positive")
        
        if cls.FIXED_CHUNK_OVERLAP < 0:
            errors.append("FIXED_CHUNK_OVERLAP must be non-negative")
        
        if cls.FIXED_CHUNK_OVERLAP >= cls.FIXED_CHUNK_SIZE:
            errors.append("FIXED_CHUNK_OVERLAP must be less than FIXED_CHUNK_SIZE")
        
        if errors:
            raise ValueError("Configuration validation failed:\n" + "\n".join(f"- {error}" for error in errors))
        
        return True
    
    @classmethod
    def get_repo_path(cls, repo_url: str) -> str:
        """Get local path for a repository URL."""
        # Extract repo name from URL
        repo_name = repo_url.split('/')[-1].replace('.git', '')
        return os.path.join(cls.REPOS_BASE_PATH, repo_name)
    
    @classmethod
    def is_valid_repo_url(cls, url: str) -> bool:
        """Check if URL is a valid repository URL."""
        if not url or not isinstance(url, str):
            return False
        
        # Check if it's a valid git URL
        return any(provider in url.lower() for provider in cls.SUPPORTED_GIT_PROVIDERS)
    
    @classmethod
    def get_logging_config(cls):
        """Get logging configuration."""
        return {
            'version': 1,
            'disable_existing_loggers': False,
            'formatters': {
                'standard': {
                    'format': cls.LOG_FORMAT
                },
            },
            'handlers': {
                'default': {
                    'level': cls.LOG_LEVEL,
                    'formatter': 'standard',
                    'class': 'logging.StreamHandler',
                },
            },
            'loggers': {
                '': {
                    'handlers': ['default'],
                    'level': cls.LOG_LEVEL,
                    'propagate': False
                }
            }
        }

# Create global config instance
config = Config()

# Validate configuration on import
try:
    config.validate()
except ValueError as e:
    print(f"Configuration Error: {e}")
    print("Please check your environment variables and configuration.")
