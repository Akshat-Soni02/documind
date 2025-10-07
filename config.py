import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    github_url = os.getenv("GITHUB_URL", "https://api.github.com")
    gitlab_url = os.getenv("GITLAB_URL", "https://gitlab.com")
    github_pat = os.getenv("GITHUB_PAT", "default_secret")
    gitlab_pat = os.getenv("GITLAB_PAT", "default_secret")
    GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "xxx")
    GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "xxx")
    GITLAB_CLIENT_ID = os.getenv("GITLAB_CLIENT_ID", "xxx")
    GITLAB_CLIENT_SECRET = os.getenv("GITLAB_CLIENT_SECRET", "xxx")
    HOST = os.getenv("HOST", '0.0.0.0')
    PORT = int(os.getenv("PORT", "8080"))
    SQLALCHEMY_DATABASE_URI = os.getenv("DB_CONNECTION_URI", "postgresql://myuser:mypass@localhost:5432/documind_db")
    SQLALCHEMY_TRACK_MODIFICATIONS = os.getenv("SQLALCHEMY_TRACK_MODIFICATIONS", "False") == "True"
