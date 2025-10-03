from flask import Flask, request, jsonify
import logging
import os
import subprocess
import shutil
from .vectordb import get_vector_db, initialize_vector_db
from .config import config

logger = logging.getLogger(__name__)

def get_directory_size(directory):
    """Get the total size of a directory in bytes."""
    total_size = 0
    try:
        for dirpath, dirnames, filenames in os.walk(directory):
            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                if os.path.exists(filepath):
                    total_size += os.path.getsize(filepath)
    except Exception as e:
        logger.warning(f"Error calculating directory size: {e}")
    return total_size

def create_vector_api_app() -> Flask:
    """Create Flask app with vector database API endpoints."""
    app = Flask(__name__)
    
    # Initialize vector DB on startup
    @app.before_first_request
    def initialize_db():
        try:
            initialize_vector_db()
            logger.info("Vector database initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize vector database: {e}")
    
    @app.route('/health', methods=['GET'])
    def health_check():
        """Health check endpoint."""
        try:
            db = get_vector_db()
            # Try to get repository list to verify connection
            repos = db.list_repositories()
            return jsonify({
                "status": "healthy",
                "weaviate_url": db.weaviate_url,
                "collection_name": db.collection_name,
                "indexed_repositories": len(repos)
            }), 200
        except Exception as e:
            return jsonify({
                "status": "unhealthy",
                "error": str(e)
            }), 500
    
    @app.route('/repositories/clone', methods=['POST'])
    def clone_repository():
        """
        Clone a repository for testing purposes.
        
        Request body:
        {
            "repo_url": "https://github.com/user/repo",
            "branch": "main"  // optional, defaults to main
        }
        """
        try:
            data = request.get_json()
            if not data:
                return jsonify({"error": "Request body is required"}), 400
            
            repo_url = data.get('repo_url')
            branch = data.get('branch', 'main')
            
            if not repo_url:
                return jsonify({"error": "repo_url is required"}), 400
            
            if not config.is_valid_repo_url(repo_url):
                return jsonify({"error": "Invalid repository URL"}), 400
            
            # Get local path for the repository
            repo_path = config.get_repo_path(repo_url)
            
            # Check if repository already exists
            if os.path.exists(repo_path):
                return jsonify({
                    "error": f"Repository already exists at {repo_path}",
                    "repo_path": repo_path,
                    "repo_url": repo_url
                }), 409
            
            # Clone the repository
            logger.info(f"Cloning repository: {repo_url} to {repo_path}")
            
            clone_cmd = [
                "git", "clone",
                "--depth", str(config.GIT_DEPTH),
                "--branch", branch,
                repo_url,
                repo_path
            ]
            
            result = subprocess.run(
                clone_cmd,
                capture_output=True,
                text=True,
                timeout=config.GIT_CLONE_TIMEOUT
            )
            
            if result.returncode != 0:
                return jsonify({
                    "error": f"Failed to clone repository: {result.stderr}",
                    "repo_url": repo_url
                }), 500
            
            # Verify the clone was successful
            if not os.path.exists(repo_path):
                return jsonify({
                    "error": "Repository clone failed - directory not created",
                    "repo_url": repo_url
                }), 500
            
            # Get repository info
            repo_size = get_directory_size(repo_path)
            if repo_size > config.MAX_REPO_SIZE_MB * 1024 * 1024:
                # Clean up large repository
                shutil.rmtree(repo_path)
                return jsonify({
                    "error": f"Repository too large ({repo_size / (1024*1024):.1f}MB). Max allowed: {config.MAX_REPO_SIZE_MB}MB",
                    "repo_url": repo_url
                }), 413
            
            return jsonify({
                "message": "Repository cloned successfully",
                "repo_url": repo_url,
                "repo_path": repo_path,
                "branch": branch,
                "size_mb": round(repo_size / (1024 * 1024), 2)
            }), 200
            
        except subprocess.TimeoutExpired:
            return jsonify({
                "error": f"Repository clone timed out after {config.GIT_CLONE_TIMEOUT} seconds",
                "repo_url": repo_url
            }), 408
        except Exception as e:
            logger.error(f"Error cloning repository: {e}")
            return jsonify({"error": str(e)}), 500

    @app.route('/repositories', methods=['POST'])
    def add_repository():
        """
        Add a repository to the vector database.
        
        Request body:
        {
            "repo_id": "https://github.com/user/repo",
            "repo_path": "/path/to/cloned/repo",
            "force_reindex": false
        }
        """
        try:
            data = request.get_json()
            if not data:
                return jsonify({"error": "Request body is required"}), 400
            
            repo_id = data.get('repo_id')
            repo_path = data.get('repo_path')
            force_reindex = data.get('force_reindex', False)
            
            if not repo_id or not repo_path:
                return jsonify({
                    "error": "repo_id and repo_path are required"
                }), 400
            
            if not os.path.exists(repo_path):
                return jsonify({
                    "error": f"Repository path does not exist: {repo_path}"
                }), 400
            
            db = get_vector_db()
            result = db.add_repository(repo_id, repo_path, force_reindex)
            
            return jsonify(result), 200
            
        except Exception as e:
            logger.error(f"Error adding repository: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route('/repositories/<path:repo_id>/files', methods=['PUT'])
    def update_repository_files(repo_id: str):
        """
        Update specific files in a repository.
        
        Request body:
        {
            "files": [
                {
                    "filename": "src/main.py",
                    "content": "updated file content"
                }
            ]
        }
        """
        try:
            data = request.get_json()
            if not data or 'files' not in data:
                return jsonify({"error": "files array is required"}), 400
            
            files = data['files']
            if not isinstance(files, list) or not files:
                return jsonify({"error": "files must be a non-empty array"}), 400
            
            # Validate file structure
            for file_info in files:
                if 'filename' not in file_info or 'content' not in file_info:
                    return jsonify({
                        "error": "Each file must have 'filename' and 'content' fields"
                    }), 400
            
            db = get_vector_db()
            result = db.update_repository_files(repo_id, files)
            
            return jsonify(result), 200
            
        except Exception as e:
            logger.error(f"Error updating repository files: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route('/search', methods=['POST'])
    def search_repositories():
        """
        Search across all repositories.
        
        Request body:
        {
            "query": "what does this codebase do?",
            "limit": 10
        }
        """
        try:
            data = request.get_json()
            if not data or 'query' not in data:
                return jsonify({"error": "query is required"}), 400
            
            query = data['query']
            limit = data.get('limit', 20)
            
            if not isinstance(query, str) or not query.strip():
                return jsonify({"error": "query must be a non-empty string"}), 400
            
            db = get_vector_db()
            results = db.search_all_repositories(query, limit)
            
            return jsonify({
                "query": query,
                "results": results,
                "total_results": len(results)
            }), 200
            
        except Exception as e:
            logger.error(f"Error searching repositories: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route('/search/<path:repo_id>', methods=['POST'])
    def search_repository(repo_id: str):
        """
        Search within a specific repository.
        
        Request body:
        {
            "query": "what does this codebase do?",
            "limit": 10,
            "chunk_types": ["fixed", "semantic", "ast"]
        }
        """
        try:
            data = request.get_json()
            if not data or 'query' not in data:
                return jsonify({"error": "query is required"}), 400
            
            query = data['query']
            limit = data.get('limit', 10)
            chunk_types = data.get('chunk_types')
            
            if not isinstance(query, str) or not query.strip():
                return jsonify({"error": "query must be a non-empty string"}), 400
            
            db = get_vector_db()
            results = db.search_repository(repo_id, query, limit, chunk_types)
            
            return jsonify({
                "repo_id": repo_id,
                "query": query,
                "results": results,
                "total_results": len(results)
            }), 200
            
        except Exception as e:
            logger.error(f"Error searching repository {repo_id}: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route('/repositories', methods=['GET'])
    def list_repositories():
        """List all indexed repositories."""
        try:
            db = get_vector_db()
            repositories = db.list_repositories()
            
            # Get detailed stats for each repository
            detailed_repos = []
            for repo in repositories:
                stats = db.get_repository_stats(repo['repo_id'])
                detailed_repos.append({
                    **repo,
                    **stats
                })
            
            return jsonify({
                "repositories": detailed_repos,
                "total_repositories": len(detailed_repos)
            }), 200
            
        except Exception as e:
            logger.error(f"Error listing repositories: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route('/repositories/<path:repo_id>', methods=['GET'])
    def get_repository_stats(repo_id: str):
        """Get statistics for a specific repository."""
        try:
            db = get_vector_db()
            stats = db.get_repository_stats(repo_id)
            
            return jsonify(stats), 200
            
        except Exception as e:
            logger.error(f"Error getting repository stats: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route('/repositories/<path:repo_id>', methods=['DELETE'])
    def delete_repository(repo_id: str):
        """Delete a repository and all its chunks."""
        try:
            db = get_vector_db()
            deleted_count = db._delete_repository(repo_id)
            
            return jsonify({
                "message": f"Repository {repo_id} deleted",
                "deleted_chunks": deleted_count
            }), 200
            
        except Exception as e:
            logger.error(f"Error deleting repository {repo_id}: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": "Endpoint not found"}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({"error": "Internal server error"}), 500
    
    return app

# Create the app instance
vector_api_app = create_vector_api_app()

if __name__ == '__main__':
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Run the API server
    vector_api_app.run(
        host=config.VECTOR_API_HOST, 
        port=config.VECTOR_API_PORT, 
        debug=config.VECTOR_API_DEBUG
    )
