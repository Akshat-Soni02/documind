import base64
import json
import os
import re
import hashlib
import subprocess
import logging
from pathlib import Path
from flask import Flask, request, jsonify
from typing import Optional, Dict, Any
import requests

from config import Config
from packages.logger import logger_setup
from packages.git_clients.github_client import GitHubClient
from packages.git_clients.gitlab_client import GitLabClient
from packages.git_clients.factory import get_safe_content
from services.event_handler.main import event_handler
from packages.vector.weaviate_store import WeaviateVectorStore
from packages.vector.codebase_loader import CodebaseLoader
from packages.git_clients.factory import get_git_client
from packages.git_clients.token_manager import set_git_client_token

from packages.db.routes.repo_routes import repo_bp
from packages.db.db import db
from services.db_helper.repository_service import get_repository_details

# New workflow
# 2 things to cover - agentic interaction, auto improvements
# common - sync of vector db, consolidation, github interactions
# diff - agentic routes expose, agentic persistent state management 

app = Flask(__name__)
app.config.from_object(Config)

logger = logger_setup('DocuMind_Server', log_level=logging.DEBUG, log_file='logs/local.log')

# Repository management
BASE_DIR = Config.REPOS_BASE_DIR
IGNORE_DIRS = [
    ".git", "node_modules", "__pycache__", "venv", "env", "build", "dist",
    ".next", ".nuxt", "coverage", "migrations", "static", "media", "uploads",
    ".vscode", ".idea", "target", "bin", "obj", ".gradle", ".mvn"
]

def _get_repo_id(github_url: str, length: int = 20) -> str:
    """Generate deterministic repo ID from GitHub URL using SHA256."""
    sha = hashlib.sha256(github_url.encode("utf-8")).hexdigest()
    return sha[:length]

def clone_repo(github_url: str, token: Optional[str] = None) -> tuple[str, bool]:
    """Clone repository and return repo_id and whether it was already cloned."""
    repo_id = _get_repo_id(github_url)
    repo_path = os.path.join(BASE_DIR, repo_id)

    if not os.path.exists(repo_path):
        os.makedirs(repo_path, exist_ok=True)
        logger.info(f"Cloning fresh repo into {repo_path}...")

        # Validate GitHub URL format
        if not re.match(r"https://github\.com/[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+(\.git)?/?$", github_url):
            raise ValueError(f"Invalid GitHub URL format: {github_url}")

        # repo_api_url = github_url.replace("https://github.com/", "https://api.github.com/repos/")
        # headers = {'Authorization': f'token {token}'} if token else {}
        # response = requests.get(repo_api_url, headers=headers)
        # response.raise_for_status()

        clone_url = github_url
        if token:
            clone_url = github_url.replace("https://", f"https://oauth2:{token}@")

        subprocess.run(["git", "clone", clone_url, repo_path], check=True)
        logger.info("Repository cloned successfully.")
        return repo_id, False  # False = not already cloned
    else:
        logger.info(f"Repo already cloned at {repo_path}")
        return repo_id, True   # True = already cloned

def build_code_tree(root_path: str, ignore_dirs: list = None) -> Dict[str, Any]:
    """Build hierarchical tree structure of the repository."""
    if ignore_dirs is None:
        ignore_dirs = IGNORE_DIRS
    
    root = Path(root_path).resolve()
    
    def scan_dir(path: Path):
        structure = {}
        try:
            for item in path.iterdir():
                if item.name in ignore_dirs:
                    continue
                if item.is_dir():
                    structure[item.name] = scan_dir(item)
                else:
                    structure[item.name] = None
        except PermissionError:
            logger.warning(f"Permission denied accessing {path}")
        return structure

    return {root.name: scan_dir(root)}

# ============================================================================
# EXISTING ENDPOINTS (Preserved from original app.py)
# ============================================================================
db.init_app(app)

with app.app_context():
    db.create_all()

app.register_blueprint(repo_bp)

# health check endpoint
@app.route('/health', methods=['GET'])
def health_check():
    print("health hit")
    return 'OK', 200

# --- Main Pub/Sub Push Endpoint ---

@app.route('/workflow-call', methods=['POST'])
def workflow_call():
    """
    Receives and processes Pub/Sub push messages, routing them to the
    correct handler based on the embedded event type.
    
    Returns a 200 OK status to acknowledge the message, or a non-200
    status if the message processing fails and should be retried.
    """

    envelope = request.get_json()
    if not envelope or 'message' not in envelope:
        logger.error("Received an invalid Pub/Sub message format.")
        return 'Invalid Pub/Sub message format', 400
        
    try:
        message_data = envelope['message']['data']
        message_payload_str = base64.b64decode(message_data).decode('utf-8')
        event = json.loads(message_payload_str)
        event_handler(event)
        # Acknowledge the message by returning a 200 status code.
        # This tells Pub/Sub that the message has been successfully processed.
        return 'OK', 200

    except json.JSONDecodeError as e:
        logger.error(f"Could not decode JSON from message payload: {e}")
        return "Invalid JSON payload", 400
    except Exception as e:
        logger.error(f"An unexpected error occurred while processing message: {e}")
        # Pub/Sub will attempt to redeliver the message.
        return 'Internal Server Error', 500


# --- Tools exposing Endpoints ---

# @app.route('/tools/git/push-commit', methods=['POST'])
# def push_commit_tool():
#     payload = request.get_json()

#     provider = payload.get("provider", None)
#     repo_path = payload.get("repo_path", None)
#     branch = payload.get("branch", None)
#     commit_message = payload.get("commit_message", "added by DocuMind")
#     changes = payload.get("changes", [])

#     if repo_path == None:
#         return 'Invalid request. Missing repo_path', 400
#     if branch == None:
#         return 'Invalid request. Missing branch', 400
#     if len(changes) == 0:
#         return 'Invalid request. Missing changes', 400

#     active_git_client = get_git_client(provider=provider)
#     sha = active_git_client.push_commit(repo_path, branch, commit_message, changes)
#     return sha, 200

@app.route('/tools/git/get-content', methods=['POST'])
def get_file_or_dir_content_tool():
    payload = request.get_json()

    repo_id = payload.get("repo_id", None)

    if repo_id == None:
        return 'Invalid request. Missing repo_id', 400
    
    active_git_client = get_git_client(provider=provider)
    set_git_client_token(active_git_client, repo_id)

    repo_details = get_repository_details(repo_id)
    if not repo_details:
        return f"Repository with repo_id {repo_id} not found", 404
    

    provider = repo_details["provider"]
    repo_path = repo_details["repo_path"]
    path = payload.get("path", None) # comes from agent
    ref = payload.get("ref", None) # comes from agent , first we need to give it to agent

    if repo_path == None:
        return 'Invalid request. Missing repo_path', 400
    if path == None:
        return 'Invalid request. Missing file_path', 400
    if ref == None:
        return 'Invalid request. Missing ref', 400
    
    file_data = active_git_client.get_file_content(repo_path, path, ref)

    if isinstance(file_data, str):
        safe_data = get_safe_content(file_data, path)
        return safe_data, 200

    return file_data, 200

@app.route('/tools/git/get-tree', methods=['POST'])
def get_tree_tool():
    payload = request.get_json()
    repo_id = payload.get("repo_id", None)

    if repo_id == None:
        return 'Invalid request. Missing repo_id', 400
    
    active_git_client = get_git_client(provider=provider)
    set_git_client_token(active_git_client, repo_id)

    repo_details = get_repository_details(repo_id)
    if not repo_details:
        return f"Repository with repo_id {repo_id} not found", 404
    

    provider = repo_details["provider"]
    repo_path = repo_details["repo_path"]

    ref = payload.get("ref", None) # agent gives, first we give agent

    if repo_path == None:
        return 'Invalid request. Missing repo_path', 400
    if ref == None:
        return 'Invalid request. Missing ref', 400
    
    tree = active_git_client.get_tree(repo_path, ref)
    return tree, 200










# testing endpoints
@app.route('/gitlab/push', methods=['POST']) 
def inspect_gitlab_event():
    print("gitlab hit")
    payload = request.get_json()
    print(payload)
    return '', 200

@app.route('/github/push', methods=['POST']) 
def inspect_github_event():
    print("github hit")
    payload = request.get_json()
    print(payload)
    return '', 200

@app.route('/github/apis/get-file-content', methods=['POST'])
def github_get_file():
    active_git_client = GitHubClient()
    file_data = active_git_client.get_file_or_dir_content("Akshat-Soni02/events-test-repo","utils", "main")
    # safe_data = get_safe_content(file_data, "test.js")
    print("github apis hit")
    return file_data, 200

@app.route('/gitlab/apis/get-file-content', methods=['POST'])
def gitlab_get_file():
    active_git_client = GitLabClient()
    file_data = active_git_client.get_file_or_dir_content("akshat.soni3/test-gitlab","utils", "main")
    # safe_data = get_safe_content(file_data, "README.md")
    print("gitlab apis hit")
    return file_data, 200

@app.route('/github/apis/get-tree', methods=['POST'])
def github_get_tree():
    active_git_client = GitHubClient()
    tree = active_git_client.get_tree("Akshat-Soni02/events-test-repo","main")
    print("github apis hit")
    return tree, 200

@app.route('/gitlab/apis/get-tree', methods=['POST'])
def gitlab_get_tree():
    active_git_client = GitLabClient()
    tree = active_git_client.get_tree("akshat.soni3/test-gitlab","main")
    print("gitlab apis hit")
    return tree, 200

@app.route('/github/apis/get-diffs', methods=['POST'])
def github_file_diff():
    active_git_client = GitHubClient()
    data = active_git_client.get_file_diff("Akshat-Soni02/events-test-repo","27083127d1077e30c829825c1ebbbe739c9fae73", "8bae8611477c739171322d263831fd67629dbcf6")
    print("github apis hit")
    return data, 200

@app.route('/gitlab/apis/get-diffs', methods=['POST'])
def gitlab_file_diff():
    active_git_client = GitLabClient()
    data = active_git_client.get_file_diff("akshat.soni3/test-gitlab","e4151eef9633286916f7ebc7ffd8a26e96330de2", "e4151eef9633286916f7ebc7ffd8a26e96330de2")
    print("gitlab apis hit")
    return data, 200

@app.route('/github/apis/push-commit', methods=['POST'])
def github_push_commit():
    active_git_client = GitHubClient()
    changes = [
    {
"action": "update",
"file_path": "utils/math.js",
"content": """\
// Utility math functions

export function add(a, b) {
return a + b;
}

export function subtract(a, b) {
return a - b;
}

export function multiply(a, b) {
return a * b;
}

export function divide(a, b) {
if (b === 0) throw new Error("Cannot divide by zero");
return a / b;
}
"""
    }
]
    sha = active_git_client.push_commit("Akshat-Soni02/events-test-repo","main", "commiting changes via api", changes=changes)
    print("github apis hit")
    return sha, 200

@app.route('/gitlab/apis/push-commit', methods=['POST'])
def gitlab_push_commit():
    active_git_client = GitLabClient()
    changes = [
    {
"action": "create",
"file_path": "utils/math.js",
"content": """\
// Utility math functions

export function add(a, b) {
return a + b;
}

export function subtract(a, b) {
return a - b;
}

export function multiply(a, b) {
return a * b;
}

export function divide(a, b) {
if (b === 0) throw new Error("Cannot divide by zero");
return a / b;
}
"""
    }
]
    sha = active_git_client.push_commit("akshat.soni3/test-gitlab","main", "commiting changes via api", changes=changes)
    print("gitlab apis hit")
    return sha, 200

# required git operations in application
# get file's content, - checked for github, gitlab
# get a push's changed files diffs - checked for github, gitlab
# put a commit to remote  - checked for github, gitlab

# ============================================================================
# NEW VECTOR-BASED ENDPOINTS
# ============================================================================

# Code tree endpoint
@app.route('/code-tree', methods=['POST'])
def get_code_tree():
    """Return folder-wise hierarchical tree of the repository."""
    try:
        data = request.get_json()
        if not data or 'github_url' not in data:
            return jsonify({"error": "github_url is required"}), 400
        
        github_url = data['github_url']
        token = data.get('token')
        
        logger.info(f"Building code tree for: {github_url}")
        
        # Clone repository
        repo_id, _ = clone_repo(github_url, token)
        repo_path = os.path.join(BASE_DIR, repo_id)
        
        # Build tree structure
        tree = build_code_tree(repo_path, IGNORE_DIRS)
        
        return jsonify({
            "success": True,
            "repo_id": repo_id,
            "tree": tree,
            "message": "Code tree generated successfully"
        }), 200
        
    except Exception as e:
        logger.exception("Code tree generation error")
        return jsonify({"error": str(e)}), 500

# Ingest endpoint
@app.route('/ingest', methods=['POST'])
def ingest_repository():
    """Clone, parse, embed, and store repository in Weaviate."""
    try:
        data = request.get_json()
        if not data or 'github_url' not in data:
            return jsonify({"error": "github_url is required"}), 400
        
        github_url = data['github_url']
        token = data.get('token')
        chunking_strategy = data.get('chunking_strategy', 'ast')  # ast, semantic, or simple
        
        logger.info(f"Starting ingestion for: {github_url}")
        
        # Step 1: Clone repository
        repo_id, already_cloned = clone_repo(github_url, token)
        repo_path = os.path.join(BASE_DIR, repo_id)
        
        # if already_cloned:
        #     logger.info(f"Repository already cloned: {repo_id}")
        #     return jsonify({
        #         "success": True,
        #         "repo_id": repo_id,
        #         "status": "already_cloned",
        #         "message": "Repository already exists"
        #     }), 200
        
        # Step 2: Load and process codebase
        logger.info(f"Processing codebase for {repo_id}")
        codebase_loader = CodebaseLoader(chunking_strategy=chunking_strategy)
        documents = codebase_loader.load_codebase(repo_path)
        
        if not documents:
            logger.warning("No code files found in repository")
            return jsonify({"error": "No code files found"}), 400
        
        logger.info(f"Found {len(documents)} document chunks ready for processing")
        
        # Step 3: Store in Weaviate
        logger.info("Starting vector storage process...")
        vector_store = WeaviateVectorStore(repo_id)
        result = vector_store.add_documents(documents)
        
        if not result.get("success"):
            logger.error(f"Vector storage failed: {result.get('error')}")
            return jsonify({"error": f"Failed to store: {result.get('error')}"}), 500
        
        logger.info("Repository ingestion complete!")
        return jsonify({
            "success": True,
            "repo_id": repo_id,
            "status": "ingested",
            "files_processed": result["count"],
            "class_name": result["class_name"],
            "message": f"Successfully ingested {result['count']} document chunks"
        }), 200
        
    except Exception as e:
        logger.exception("Ingestion error")
        return jsonify({"error": str(e)}), 500

# Query endpoint
@app.route('/query', methods=['POST'])
def query_codebase():
    """Search for similar code chunks using vector similarity."""
    try:
        data = request.get_json()
        if not data or 'query' not in data or 'repo_id' not in data:
            return jsonify({"error": "query and repo_id are required"}), 400
        
        query = data['query']
        repo_id = data['repo_id']
        top_k = data.get('top_k', Config.DEFAULT_TOP_K)
        similarity_threshold = data.get('similarity_threshold', Config.SIMILARITY_THRESHOLD)
        
        logger.info(f"Querying: {query} (repo: {repo_id}, threshold: {similarity_threshold*100:.1f}%)")
        
        # Search in Weaviate
        vector_store = WeaviateVectorStore(repo_id)
        results = vector_store.search(query, top_k, similarity_threshold)
        
        if not results:
            return jsonify({
                "success": True,
                "results": [],
                "message": "No similar code found"
            }), 200
        
        return jsonify({
            "success": True,
            "results": results,
            "query": query,
            "repo_id": repo_id,
            "total_results": len(results),
            "similarity_threshold": f"{similarity_threshold*100:.1f}%",
            "message": f"Found {len(results)} similar code chunks above {similarity_threshold*100:.1f}% similarity"
        }), 200
        
    except Exception as e:
        logger.exception("Query error")
        return jsonify({"error": str(e)}), 500

# Update endpoint
@app.route('/update', methods=['POST'])
def update_file():
    """Update vectors for a specific file by deleting old vectors and adding new ones."""
    try:
        data = request.get_json()
        if not data or 'repo_id' not in data or 'file_path' not in data or 'content' not in data:
            return jsonify({"error": "repo_id, file_path, and content are required"}), 400
        
        repo_id = data['repo_id']
        file_path = data['file_path']
        content = data['content']
        chunking_strategy = data.get('chunking_strategy', 'ast')
        
        logger.info(f"Updating file: {file_path} in repo: {repo_id}")
        
        # Initialize vector store
        vector_store = WeaviateVectorStore(repo_id)
        
        # Step 1: Delete existing vectors for this file
        delete_success = vector_store.delete_by_file_path(file_path)
        if not delete_success:
            logger.warning(f"Failed to delete existing vectors for {file_path}")
        
        # Step 2: Process new content
        codebase_loader = CodebaseLoader(chunking_strategy=chunking_strategy)
        documents = codebase_loader.load_single_file(file_path, content)
        
        if not documents:
            return jsonify({"error": "No content to process"}), 400
        
        # Step 3: Add new vectors
        result = vector_store.add_documents(documents)
        
        if not result.get("success"):
            logger.error(f"Failed to add new vectors: {result.get('error')}")
            return jsonify({"error": f"Failed to add vectors: {result.get('error')}"}), 500
        
        logger.info(f"Successfully updated file: {file_path}")
        return jsonify({
            "success": True,
            "repo_id": repo_id,
            "file_path": file_path,
            "vectors_added": result["count"],
            "message": f"Successfully updated {file_path} with {result['count']} vectors"
        }), 200
        
    except Exception as e:
        logger.exception("Update error")
        return jsonify({"error": str(e)}), 500

# Stats endpoint
@app.route('/stats/<repo_id>', methods=['GET'])
def get_repo_stats(repo_id: str):
    """Get statistics about a repository's vector store."""
    try:
        vector_store = WeaviateVectorStore(repo_id)
        stats = vector_store.get_stats()
        
        return jsonify({
            "success": True,
            "stats": stats,
            "message": "Repository statistics retrieved successfully"
        }), 200
        
    except Exception as e:
        logger.exception("Stats error")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    # Create repos directory if it doesn't exist
    os.makedirs(BASE_DIR, exist_ok=True)
    
    logger.info("🚀 Starting DocuMind API Server...")
    logger.info(f"📁 Repositories directory: {BASE_DIR}")
    logger.info(f"🔮 Weaviate URL: {Config.WEAVIATE_URL}")
    logger.info(f"🎯 Default chunking strategy: AST")
    
    app.run(host=Config.HOST, port=Config.PORT, debug=True)