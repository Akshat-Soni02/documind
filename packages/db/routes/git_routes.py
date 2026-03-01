"""
Git Tools API Routes: Exposes Git operations to external agents and tools.
Used by the ADK framework to contextually browse the repository during execution.
"""

import logging
from flask import Blueprint, request, jsonify
from packages.git_clients.factory import get_git_client, get_safe_content
from packages.git_clients.token_manager import set_git_client_token
from services.db_helper.repository_service import get_repository_details

logger = logging.getLogger('DocuMind_Server')
git_tools_bp = Blueprint('git_tools', __name__)


@git_tools_bp.route('/tools/git/get-content', methods=['POST'])
def get_file_or_dir_content_tool():
    """
    Retrieves the content of a file or directory for an agent.
    Expects JSON payload with 'repo_id', 'path', and 'ref'.
    """
    try:
        data = request.get_json()
        repo_id = data.get("repo_id")

        if not repo_id:
            return jsonify({'error': 'Missing repo_id'}), 400
        
        # 1. Fetch Auth and Identity
        repo_details = get_repository_details(int(repo_id))
        if not repo_details:
            return jsonify({"error": f"Repository {repo_id} not indexed"}), 404
        
        client = get_git_client(provider=repo_details["provider"])
        set_git_client_token(client, int(repo_id))

        # 2. Extract Request Params
        path = data.get("path")
        ref = data.get("ref")

        if not all([path, ref]):
            return jsonify({'error': 'Missing path or ref in query'}), 400
        
        # 3. Retrieve Content
        result = client.get_file_or_dir_content(repo_details["repo_path"], path, ref)
        
        # If result is file content (string), ensure safe encoding
        if isinstance(result, str):
            safe_content = get_safe_content(result, path)
            return jsonify({"content": safe_content}), 200

        return jsonify({"content": result}), 200

    except Exception as e:
        logger.error(f"Git Content Tool failure: {e}")
        return jsonify({"error": str(e)}), 500


@git_tools_bp.route('/tools/git/get-tree', methods=['POST'])
def get_tree_tool():
    """
    Returns the complete file tree of a repository.
    Used by agents to explore the codebase structure globally.
    """
    try:
        data = request.get_json()
        repo_id = data.get("repo_id")
        ref = data.get("ref")

        if not repo_id or not ref:
            return jsonify({'error': 'repo_id and ref are mandatory'}), 400
        
        # 1. Identity Verification
        repo_details = get_repository_details(int(repo_id))
        if not repo_details:
            return jsonify({"error": "Repository not found"}), 404
        
        client = get_git_client(provider=repo_details["provider"])
        set_git_client_token(client, int(repo_id))

        # 2. Tree Fetching
        tree = client.get_tree(repo_details["repo_path"], ref)
        return jsonify({"content": tree}), 200

    except Exception as e:
        logger.error(f"Git Tree Tool failure: {e}")
        return jsonify({"error": str(e)}), 500
