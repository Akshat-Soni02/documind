import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    DEFAULT_YML_PATH = os.getenv("DEFAULT_YML_PATH", "documind.yml")
    DEFAULT_YML_BRANCH = os.getenv("DEFAULT_YML_BRANCH", "main")

    # Git configurations
    github_url = os.getenv("GITHUB_URL", "https://api.github.com")
    gitlab_url = os.getenv("GITLAB_URL", "https://gitlab.com")
    github_pat = os.getenv("GITHUB_PAT", "default_secret")
    gitlab_pat = os.getenv("GITLAB_PAT", "default_secret")
    
    # Server configurations
    # HOST = os.getenv("HOST", '0.0.0.0')
    # PORT = int(os.getenv("PORT", "5000"))

    BASE_DIR = os.getenv("BASE_DIR", "repos")
    
    # Weaviate configurations
    WEAVIATE_URL = os.getenv("WEAVIATE_URL", "http://34.47.250.128:8080")

    GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID")
    GCP_LOCATION = os.getenv("GCP_LOCATION", "asia-south1")
    
    # Gemini configurations
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    
    # Repository configurations
    REPOS_BASE_DIR = os.getenv("REPOS_BASE_DIR", "repos")
    
    # Chunking configurations
    CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "2000"))
    CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))
    
    # Search configurations
    DEFAULT_TOP_K = int(os.getenv("DEFAULT_TOP_K", "5"))
    SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.7"))  # 70% similarity threshold
    GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "xxx")
    GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "xxx")
    GITLAB_CLIENT_ID = os.getenv("GITLAB_CLIENT_ID", "xxx")
    GITLAB_CLIENT_SECRET = os.getenv("GITLAB_CLIENT_SECRET", "xxx")
    HOST = os.getenv("HOST", '0.0.0.0')
    PORT = int(os.getenv("PORT", "8082"))
    SQLALCHEMY_DATABASE_URI = os.getenv("DB_CONNECTION_URI", "postgresql://myuser:mypass@localhost:5432/documind_db")
    SQLALCHEMY_TRACK_MODIFICATIONS = os.getenv("SQLALCHEMY_TRACK_MODIFICATIONS", "False") == "True"

    ADK_URL = os.getenv("ADK_URL", "http://localhost:8000")

