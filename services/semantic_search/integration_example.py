#!/usr/bin/env python3
"""
Integration example showing how to use the Weaviate vector database
with the existing DocuMind system.

This script demonstrates:
1. Adding a repository to the vector database
2. Searching for code content
3. Updating repository files
4. Integration with the dispatcher
"""

import os
import sys
import logging
from typing import List, Dict, Any

# Add the parent directory to the path so we can import from DocuMind
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.semantic_search.vectordb import WeaviateVectorDB, initialize_vector_db
from services.semantic_search.api import create_vector_api_app

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def example_repository_indexing():
    """Example of indexing a repository."""
    logger.info("🚀 Example: Repository Indexing")
    
    # Initialize vector database
    db = initialize_vector_db()
    
    # Example repository data
    repo_id = "https://github.com/Prayag2003/multi-tenant-next-app"
    repo_path = "/path/to/cloned/repo"  # Replace with actual path
    
    try:
        # Add repository to vector database
        result = db.add_repository(repo_id, repo_path, force_reindex=False)
        logger.info(f"Repository indexing result: {result}")
        
        # Get repository statistics
        stats = db.get_repository_stats(repo_id)
        logger.info(f"Repository stats: {stats}")
        
    except Exception as e:
        logger.error(f"Error indexing repository: {e}")

def example_search():
    """Example of searching the vector database."""
    logger.info("🔍 Example: Vector Search")
    
    db = get_vector_db()
    
    # Example search queries
    queries = [
        "what does this codebase do in detail?",
        "how does authentication work?",
        "find database connection code",
        "show me the API endpoints"
    ]
    
    repo_id = "https://github.com/Prayag2003/multi-tenant-next-app"
    
    for query in queries:
        try:
            logger.info(f"\n🔍 Searching: '{query}'")
            
            # Search within specific repository
            results = db.search_repository(repo_id, query, limit=5)
            
            logger.info(f"Found {len(results)} results:")
            for i, result in enumerate(results[:3]):  # Show top 3
                logger.info(f"  {i+1}. {result['file_path']} ({result['chunk_type']})")
                logger.info(f"     Similarity: {result['similarity_score']:.3f}")
                logger.info(f"     Content: {result['content'][:100]}...")
            
        except Exception as e:
            logger.error(f"Error searching: {e}")

def example_file_update():
    """Example of updating repository files."""
    logger.info("🔄 Example: File Updates")
    
    db = get_vector_db()
    repo_id = "https://github.com/Prayag2003/multi-tenant-next-app"
    
    # Example file changes
    changed_files = [
        {
            "filename": "src/auth.js",
            "content": """
// Updated authentication module
import jwt from 'jsonwebtoken';

export function authenticateUser(token) {
    try {
        return jwt.verify(token, process.env.JWT_SECRET);
    } catch (error) {
        throw new Error('Invalid token');
    }
}

export function generateToken(user) {
    return jwt.sign({ userId: user.id }, process.env.JWT_SECRET, { expiresIn: '24h' });
}
"""
        },
        {
            "filename": "src/api/users.js",
            "content": """
// User API endpoints
import express from 'express';
import { authenticateUser } from '../auth.js';

const router = express.Router();

router.get('/users', authenticateUser, async (req, res) => {
    try {
        const users = await User.findAll();
        res.json(users);
    } catch (error) {
        res.status(500).json({ error: error.message });
    }
});

export default router;
"""
        }
    ]
    
    try:
        result = db.update_repository_files(repo_id, changed_files)
        logger.info(f"File update result: {result}")
        
    except Exception as e:
        logger.error(f"Error updating files: {e}")

def example_dispatcher_integration():
    """Example of how to integrate with the DocuMind dispatcher."""
    logger.info("🔗 Example: Dispatcher Integration")
    
    # This shows how the dispatcher would use the vector database
    class EnhancedDispatcher:
        def __init__(self, git_client, repo_config):
            self.git_client = git_client
            self.repo_config = repo_config
            self.vector_db = get_vector_db()
        
        def push_dispatcher(self, payload):
            """Enhanced push dispatcher with vector DB integration."""
            logger.info("Processing push dispatch with vector DB integration")
            
            # Get repository info
            repo_path = self.git_client.get_repo_path(payload)
            before_sha = payload.get("before")
            after_sha = payload.get("after")
            
            # Get changed files
            changed_files_dic = self.git_client.get_file_diff(repo_path, before_sha, after_sha)
            changed_files = changed_files_dic.get('files', [])
            
            # Prepare files for vector DB update
            updated_files = []
            for file in changed_files:
                updated_content = self.git_client.get_file_content(repo_path, file['filename'], after_sha)
                updated_files.append({
                    'filename': file['filename'],
                    'content': updated_content
                })
            
            # Update vector database
            try:
                vector_result = self.vector_db.update_repository_files(repo_path, updated_files)
                logger.info(f"Vector DB update: {vector_result}")
            except Exception as e:
                logger.error(f"Vector DB update failed: {e}")
            
            # Continue with existing dispatcher logic...
            logger.info("Push dispatch completed")
        
        def query_repository_knowledge(self, repo_path, query, context_type=None):
            """Allow agents to query repository knowledge."""
            try:
                results = self.vector_db.search_repository(repo_path, query, limit=10)
                return results
            except Exception as e:
                logger.error(f"Knowledge query failed: {e}")
                return []
    
    logger.info("Enhanced dispatcher class created with vector DB integration")

def example_api_usage():
    """Example of using the API endpoints."""
    logger.info("🌐 Example: API Usage")
    
    # This shows how to use the API endpoints
    api_examples = {
        "add_repository": {
            "method": "POST",
            "url": "/repositories",
            "body": {
                "repo_id": "https://github.com/Prayag2003/multi-tenant-next-app",
                "repo_path": "/path/to/cloned/repo",
                "force_reindex": False
            }
        },
        "search_repository": {
            "method": "POST",
            "url": "/search/https://github.com/Prayag2003/multi-tenant-next-app",
            "body": {
                "query": "what does this codebase do in detail?",
                "limit": 10,
                "chunk_types": ["fixed", "semantic", "ast"]
            }
        },
        "search_all": {
            "method": "POST",
            "url": "/search",
            "body": {
                "query": "authentication implementation",
                "limit": 20
            }
        },
        "update_files": {
            "method": "PUT",
            "url": "/repositories/https://github.com/Prayag2003/multi-tenant-next-app/files",
            "body": {
                "files": [
                    {
                        "filename": "src/auth.js",
                        "content": "// Updated authentication code"
                    }
                ]
            }
        }
    }
    
    for name, example in api_examples.items():
        logger.info(f"\n📡 {name}:")
        logger.info(f"  {example['method']} {example['url']}")
        logger.info(f"  Body: {example['body']}")

def main():
    """Run all examples."""
    logger.info("🎯 DocuMind Vector Database Integration Examples")
    logger.info("=" * 60)
    
    try:
        # Note: These examples require actual repository paths and Weaviate running
        # Uncomment the ones you want to test
        
        # example_repository_indexing()
        # example_search()
        # example_file_update()
        example_dispatcher_integration()
        example_api_usage()
        
        logger.info("\n✅ Examples completed successfully!")
        logger.info("\nTo run the vector API server:")
        logger.info("  python services/semantic_search/api.py")
        logger.info("\nTo start Weaviate:")
        logger.info("  docker-compose -f services/semantic_search/weiver.yaml up -d")
        
    except Exception as e:
        logger.error(f"Example failed: {e}")

if __name__ == "__main__":
    main()
