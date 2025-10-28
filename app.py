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
from banners import BANNERS
from concurrent.futures import ThreadPoolExecutor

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

from packages.vector.vector_db import delete_repository, delete_repository_record, query_codebase, get_all_repositories

from packages.db.routes.repo_routes import repo_bp
from packages.db.db import db
from services.db_helper.repository_service import get_repository_details

# New workflow
# 2 things to cover - agentic interaction, auto improvements
# common - sync of vector db, consolidation, github interactions
# diff - agentic routes expose, agentic persistent state management 

app = Flask(__name__)
app.config.from_object(Config)
executor = ThreadPoolExecutor(max_workers=10)

logger = logger_setup('DocuMind_Server', log_level=logging.DEBUG, log_file='logs/local.log')

# Repository management
BASE_DIR = Config.REPOS_BASE_DIR
IGNORE_DIRS = [
    ".git", "node_modules", "__pycache__", "venv", "env", "build", "dist",
    ".next", ".nuxt", "coverage", "migrations", "static", "media", "uploads",
    ".vscode", ".idea", "target", "bin", "obj", ".gradle", ".mvn"
]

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

def process_event_async(event):
    try:
        with app.app_context():  # push app context
            event_handler(event)
        logger.info(BANNERS["WORKFLOW_SUCCESS"])
    except Exception as e:
        logger.error(f"Error processing event asynchronously: {e}")


@app.route('/workflow-call', methods=['POST'])
def workflow_call():
    """
    Receives and processes Pub/Sub push messages, routing them to the
    correct handler based on the embedded event type.
    
    Returns a 200 OK status to acknowledge the message, or a non-200
    status if the message processing fails and should be retried.
    """

    logger.info(f"Recieved a message from Pub/Sub, running workflow")

    envelope = request.get_json()
    if not envelope or 'message' not in envelope:
        logger.error("Received an invalid Pub/Sub message format.")
        return 'Invalid Pub/Sub message format', 400
    
    logger.debug(f"Valid pub/sub message, running workflow")

    message_data = envelope['message']['data']
    try:
        message_payload_str = base64.b64decode(message_data).decode('utf-8')
        event = json.loads(message_payload_str)
    except Exception as e:
        logger.error(f"Failed to decode message: {e}")
        return 'Invalid payload', 400
    
    # ENQUEUE asynchronously
    executor.submit(process_event_async, event)

    # ACK immediately
    return 'OK', 200
        
    # try:
    #     message_data = envelope['message']['data']
    #     message_payload_str = base64.b64decode(message_data).decode('utf-8')
    #     event = json.loads(message_payload_str)
    #     event_handler(event)
    #     logger.info(BANNERS["WORKFLOW_SUCCESS"])
    #     # Acknowledge the message by returning a 200 status code.
    #     # This tells Pub/Sub that the message has been successfully processed.
    #     return 'OK', 200

    # except json.JSONDecodeError as e:
    #     logger.error(f"Could not decode JSON from message payload: {e}")
    #     return "Invalid JSON payload", 400
    # except Exception as e:
    #     logger.error(f"An unexpected error occurred while processing message: {e}")
    #     # Pub/Sub will attempt to redeliver the message.
    #     return 'Internal Server Error', 500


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
    """
    API endpoint for agents to retrieve the content of a file or directory from a Git repository.
    It uses the appropriate Git client (GitHub or GitLab) to fetch the content.
    """
    try:
        payload = request.get_json()

        repo_id = payload.get("repo_id", None)

        logger.info(f"get file or dir content tool hit with repo_id: {repo_id}")

        if repo_id == None:
            return jsonify({'error': 'Invalid request. Missing repo_id'}), 400
        
        try:
            repo_id = int(repo_id)
        except ValueError:
            logger.error(f"Invalid repo_id: {repo_id} in file or dir content tool")
            return jsonify({'error': 'Invalid repo_id. Must be exactly as provided in input'}), 400
        
        repo_details = get_repository_details(repo_id)
        if not repo_details:
            return jsonify({"error": f"Repository with repo_id {repo_id} not found"}), 404
        

        provider = repo_details["provider"]
        
        active_git_client = get_git_client(provider=provider)
        set_git_client_token(active_git_client, repo_id)

        
        repo_path = repo_details["repo_path"]
        path = payload.get("path", None) # comes from agent
        ref = payload.get("ref", None) # comes from agent , first we need to give it to agent

        if repo_path == None:
            return jsonify({'error': 'Invalid request. Missing repo_path'}), 400
        if path == None:
            return jsonify({'error': 'Invalid request. Missing file_path'}), 400
        if ref == None:
            return jsonify({'error': 'Invalid request. Missing ref'}), 400
        
        file_data = active_git_client.get_file_or_dir_content(repo_path, path, ref)

        if isinstance(file_data, str):
            safe_data = get_safe_content(file_data, path)
            return jsonify({"content": safe_data}), 200

        return jsonify({"content": file_data}), 200
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/tools/git/get-tree', methods=['POST'])
def get_tree_tool():
    """
    API endpoint for agents to retrieve the file tree of a Git repository.

    This endpoint expects a JSON payload with 'repo_id' and 'ref'.
    It uses the appropriate Git client to fetch the repository's file tree.

    Request JSON:
        repo_id (str): The ID of the repository.
        ref (str): The Git reference (branch, tag, or commit SHA).

    Returns:
        tuple: A JSON response containing the file tree or an error message, and an HTTP status code.
    """
    try:
        payload = request.get_json()
        repo_id = payload.get("repo_id", None)

        if repo_id is None:
            return jsonify({'error': 'Invalid request. Missing repo_id'}), 400
        
        logger.info(f"get tree tool hit with repo_id: {repo_id}")
        
        try:
            repo_id = int(repo_id)
        except ValueError:
            logger.error(f"Invalid repo_id: {repo_id} in get tree tool")
            return jsonify({'error': 'Invalid repo_id. Must be exactly as provided in input'}), 400
        
        repo_details = get_repository_details(repo_id)
        if not repo_details:
            return jsonify({"error": f"Repository with repo_id {repo_id} not found"}), 404
        
        provider = repo_details["provider"]
        active_git_client = get_git_client(provider=provider)
        set_git_client_token(active_git_client, repo_id)

        repo_path = repo_details["repo_path"]
        ref = payload.get("ref", None)

        if repo_path is None or ref is None:
            return jsonify({'error': 'Invalid request. Missing repo_path or ref'}), 400
        
        tree = active_git_client.get_tree(repo_path, ref)
        return jsonify({"content": tree}), 200
    except Exception as e:
        logger.error(f"Error getting repository tree: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/tools/vector/query', methods=['POST'])
def query_codebase_tool():
    """Search for similar code chunks using vector similarity."""
    try:
        data = request.get_json()
        if not data or 'query' not in data or 'vector_repo_id' not in data:
            return jsonify({"error": "query and vector_repo_id are required"}), 400
        
        query = data['query']
        vector_repo_id = data['vector_repo_id']
        top_k = data.get('top_k', Config.DEFAULT_TOP_K)
        similarity_threshold = data.get('similarity_threshold', Config.SIMILARITY_THRESHOLD)

        logger.info(f"query_codebase_tool hit with vector_repo_id: {vector_repo_id} and query: {query}")

        response = query_codebase(vector_repo_id, query, top_k, similarity_threshold)
        return jsonify({"content": response}), 200
        
    except Exception as e:
        logger.exception("Query error")
        return jsonify({"error": str(e)}), 500










# testing endpoints
@app.route('/pubsub/test', methods=['POST'])
def pubsub_test():
    envelope = request.get_json()
    if not envelope or 'message' not in envelope:
        logger.error("Received an invalid Pub/Sub message format.")
        return 'Invalid Pub/Sub message format', 400
        
    try:
        message_data = envelope['message']['data']
        message_payload_str = base64.b64decode(message_data).decode('utf-8')
        event = json.loads(message_payload_str)
        print(event)
        print("pubsub hit")
        return 'OK', 200
    except Exception as e:
        logger.error(f"An unexpected error occurred while processing message: {e}")
        # Pub/Sub will attempt to redeliver the message.
        return 'Internal Server Error', 500
    

@app.route('/auth', methods=['GET'])
def github_callback():
    code = request.args.get('code')
    if not code:
        return jsonify({"error": "Authorization code not provided"}), 400

    # Exchange code for token
    token_url = "https://github.com/login/oauth/access_token"
    headers = {
        "Accept": "application/json"
    }
    data = {
        "client_id": Config.GITHUB_CLIENT_ID,
        "client_secret": Config.GITHUB_CLIENT_SECRET,
        "code": code
    }
    
    try:
        response = requests.post(token_url, headers=headers, data=data)
        response.raise_for_status()
        token_info = response.json()
        
        access_token = token_info.get("access_token")
        if not access_token:
            return jsonify({"error": "Failed to get access token from GitHub"}), 500

        # Here you would typically store the access_token securely
        # and associate it with a user session or database.
        # For this example, we'll just return it.
        logger.info("GitHub authentication successful access_token: {access_token}")
        return jsonify({"message": "GitHub authentication successful", "access_token": access_token}), 200

    except requests.exceptions.RequestException as e:
        logger.error(f"Error during GitHub OAuth token exchange: {e}")
        return jsonify({"error": f"Failed to exchange code for token: {e}"}), 500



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


# Stats endpoint
@app.route('/vector/stats/<vector_repo_id>', methods=['GET'])
def get_repo_stats(vector_repo_id: str):
    """Get statistics about a repository's vector store."""
    try:
        vector_store = WeaviateVectorStore(vector_repo_id, create_if_missing=False)
        stats = vector_store.get_stats()
        
        return jsonify({
            "success": True,
            "stats": stats,
            "message": "Repository statistics retrieved successfully"
        }), 200
        
    except Exception as e:
        logger.exception("Stats error")
        return jsonify({"error": str(e)}), 500
    
@app.route('/vector/delete/<vector_repo_id>', methods=['DELETE'])
def delete_repository_route(vector_repo_id: str):
    """Delete all data for a specific repository in the vector database."""
    try:
        logger.info(f"Delete repository route hit for vector_repo_id: {vector_repo_id}")
        
        # Call the delete_repository function
        response = delete_repository(vector_repo_id)
        
        if response["success"]:
            return jsonify({
                "success": True,
                "message": response["message"]
            }), 200
        else:
            return jsonify({
                "success": False,
                "message": response["message"]
            }), 404
        
    except Exception as e:
        logger.exception(f"Error deleting repository: {vector_repo_id}")
        return jsonify({"error": str(e)}), 500
    
@app.route('/vector/delete-record/<vector_repo_id>', methods=['DELETE'])
def delete_repository_record_route(vector_repo_id: str):
    """Deletes the entire Weaviate class for this repo."""
    try:
        logger.info(f"Delete repository record route hit for vector_repo_id: {vector_repo_id}")

        response = delete_repository_record(vector_repo_id)

        if response["success"]:
            return jsonify({
                "success": True,
                "message": response["message"]
            }), 200
        else:
            return jsonify({
                "success": False,
                "message": response["message"]
            }), 404
    except Exception as e:
        logger.exception(f"Error deleting repository record: {vector_repo_id}")
        return jsonify({"error": str(e)}), 500


@app.route('/vector/repositories', methods=['GET'])
def get_all_repositories_route():
    """Retrieve all repository IDs currently present in the vector database."""
    try:
        logger.info("Get all repositories route hit")
        
        # Call the get_all_repositories function
        response = get_all_repositories()
        
        if response["success"]:
            return jsonify({
                "success": True,
                "repositories": response["repositories"],
                "message": response["message"]
            }), 200
        else:
            return jsonify({
                "success": False,
                "message": response["message"],
                "error": response.get("error", "Unknown error")
            }), 500
        
    except Exception as e:
        logger.exception("Error fetching all repositories")
        return jsonify({"error": str(e)}), 500



if __name__ == '__main__':
    # Create repos directory if it doesn't exist
    os.makedirs(BASE_DIR, exist_ok=True)
    
    logger.info(BANNERS["DocuMind_Server"])
    logger.info(f"Repositories will be locally written at: {BASE_DIR}")
    logger.info(f"Weaviate is running at: {Config.WEAVIATE_URL}")
    logger.info(f"Chunking strategy: AST")
    
    app.run(host=Config.HOST, port=Config.PORT, debug=True)