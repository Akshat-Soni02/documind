"""
Vector Database API Routes: Manages semantic search and index administration.
Exposes endpoints for agents to query the indexed codebase and for admins to manage metadata.
"""

import logging
from flask import Blueprint, request, jsonify
from config import Config
from packages.vector.weaviate_store import WeaviateVectorStore
from packages.vector.vector_db import (
    delete_repository, 
    query_codebase, 
    get_all_repositories
)

logger = logging.getLogger('DocuMind_Server')
vector_tools_bp = Blueprint('vector_tools', __name__)


@vector_tools_bp.route('/tools/vector/query', methods=['POST'])
def query_codebase_tool():
    """
    Performs a semantic search against the vector store.
    Used by agents to find relevant code snippets based on natural language queries.
    """
    try:
        data = request.get_json()
        if not data or 'query' not in data or 'vector_repo_id' not in data:
            return jsonify({"error": "Missing 'query' or 'vector_repo_id' in payload"}), 400
        
        # Dispatch to core vector search logic
        results = query_codebase(
            data['vector_repo_id'], 
            data['query'], 
            data.get('top_k', Config.DEFAULT_TOP_K), 
            data.get('similarity_threshold', Config.SIMILARITY_THRESHOLD)
        )
        return jsonify({"content": results}), 200

    except Exception as e:
        logger.exception(f"Semantic Query failure for {data.get('vector_repo_id')}")
        return jsonify({"error": "Internal search failure"}), 500


@vector_tools_bp.route('/vector/stats/<vector_repo_id>', methods=['GET'])
def get_repo_stats(vector_repo_id: str):
    """
    Returns high-level statistics about an indexed repository (e.g., chunk count, schema).
    """
    try:
        store = WeaviateVectorStore(vector_repo_id, create_if_missing=False)
        return jsonify({
            "success": True,
            "stats": store.get_stats(),
            "message": "Stats retrieved successfully"
        }), 200
    except Exception as e:
        logger.error(f"Stat retrieval failure for {vector_repo_id}: {e}")
        return jsonify({"error": str(e)}), 500


@vector_tools_bp.route('/vector/delete/<vector_repo_id>', methods=['DELETE'])
def delete_repository_route(vector_repo_id: str):
    """
    Completely removes a repository index from the vector database.
    Used for cleanup or manual re-indexing triggers.
    """
    try:
        res = delete_repository(vector_repo_id)
        return jsonify(res), 200 if res["success"] else 404
    except Exception as e:
        logger.error(f"Failed to delete vector index for {vector_repo_id}: {e}")
        return jsonify({"error": "Index deletion failed"}), 500


@vector_tools_bp.route('/vector/repositories', methods=['GET'])
def get_all_repositories_route():
    """
    Lists all repository identifiers currently present in the vector database.
    """
    try:
        res = get_all_repositories()
        return jsonify(res), 200 if res["success"] else 500
    except Exception as e:
        logger.error(f"Failed to list repositories: {e}")
        return jsonify({"error": "Internal metadata failure"}), 500
