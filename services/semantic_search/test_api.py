#!/usr/bin/env python3
"""
Test script for the DocuMind Semantic Search API.

This script demonstrates:
1. Cloning a repository
2. Adding it to the vector database
3. Searching the repository
4. Updating files
"""

import requests
import json
import time
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# API configuration
API_BASE_URL = "http://localhost:5001"

def test_health():
    """Test the health endpoint."""
    logger.info("🔍 Testing health endpoint...")
    try:
        response = requests.get(f"{API_BASE_URL}/health")
        if response.status_code == 200:
            data = response.json()
            logger.info(f"✅ Health check passed: {data}")
            return True
        else:
            logger.error(f"❌ Health check failed: {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"❌ Health check error: {e}")
        return False

def test_clone_repository():
    """Test cloning a repository."""
    logger.info("📥 Testing repository cloning...")
    
    # Test repository (small, public repository)
    test_repo = "https://github.com/octocat/Hello-World"
    
    payload = {
        "repo_url": test_repo,
        "branch": "main"
    }
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/repositories/clone",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            data = response.json()
            logger.info(f"✅ Repository cloned successfully: {data}")
            return data.get("repo_path")
        else:
            logger.error(f"❌ Clone failed: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        logger.error(f"❌ Clone error: {e}")
        return None

def test_add_repository(repo_path):
    """Test adding a repository to the vector database."""
    logger.info("📚 Testing repository indexing...")
    
    payload = {
        "repo_id": "https://github.com/octocat/Hello-World",
        "repo_path": repo_path,
        "force_reindex": False
    }
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/repositories",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            data = response.json()
            logger.info(f"✅ Repository indexed successfully: {data}")
            return True
        else:
            logger.error(f"❌ Indexing failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ Indexing error: {e}")
        return False

def test_search_repository():
    """Test searching the repository."""
    logger.info("🔍 Testing repository search...")
    
    queries = [
        "what is this repository about?",
        "show me the main functionality",
        "what files are in this project?"
    ]
    
    repo_id = "https://github.com/octocat/Hello-World"
    
    for query in queries:
        logger.info(f"  Searching: '{query}'")
        
        payload = {
            "query": query,
            "limit": 5
        }
        
        try:
            response = requests.post(
                f"{API_BASE_URL}/search/{repo_id}",
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                data = response.json()
                results = data.get("results", [])
                logger.info(f"    ✅ Found {len(results)} results")
                
                # Show top result
                if results:
                    top_result = results[0]
                    logger.info(f"    📄 Top result: {top_result['file_path']} (score: {top_result['similarity_score']:.3f})")
                    logger.info(f"    📝 Content: {top_result['content'][:100]}...")
            else:
                logger.error(f"    ❌ Search failed: {response.status_code} - {response.text}")
        except Exception as e:
            logger.error(f"    ❌ Search error: {e}")

def test_update_files():
    """Test updating repository files."""
    logger.info("🔄 Testing file updates...")
    
    repo_id = "https://github.com/octocat/Hello-World"
    
    # Create a test file update
    payload = {
        "files": [
            {
                "filename": "test_update.py",
                "content": """
# Test file for DocuMind
def hello_world():
    \"\"\"A simple hello world function.\"\"\"
    print("Hello, World!")
    return "Hello, World!"

def main():
    \"\"\"Main function to run the hello world example.\"\"\"
    result = hello_world()
    return result

if __name__ == "__main__":
    main()
"""
            }
        ]
    }
    
    try:
        response = requests.put(
            f"{API_BASE_URL}/repositories/{repo_id}/files",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            data = response.json()
            logger.info(f"✅ Files updated successfully: {data}")
            return True
        else:
            logger.error(f"❌ File update failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ File update error: {e}")
        return False

def test_list_repositories():
    """Test listing repositories."""
    logger.info("📋 Testing repository listing...")
    
    try:
        response = requests.get(f"{API_BASE_URL}/repositories")
        
        if response.status_code == 200:
            data = response.json()
            repos = data.get("repositories", [])
            logger.info(f"✅ Found {len(repos)} repositories:")
            for repo in repos:
                logger.info(f"  📁 {repo['repo_id']} - {repo['total_chunks']} chunks")
            return True
        else:
            logger.error(f"❌ List failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ List error: {e}")
        return False

def main():
    """Run all tests."""
    logger.info("🎯 DocuMind Semantic Search API Test")
    logger.info("=" * 50)
    
    # Test 1: Health check
    if not test_health():
        logger.error("❌ Health check failed. Make sure the API server is running.")
        return
    
    # Test 2: Clone repository
    repo_path = test_clone_repository()
    if not repo_path:
        logger.error("❌ Repository cloning failed. Cannot continue.")
        return
    
    # Wait a moment for the clone to complete
    time.sleep(2)
    
    # Test 3: Add repository to vector database
    if not test_add_repository(repo_path):
        logger.error("❌ Repository indexing failed. Cannot continue.")
        return
    
    # Wait for indexing to complete
    logger.info("⏳ Waiting for indexing to complete...")
    time.sleep(5)
    
    # Test 4: Search repository
    test_search_repository()
    
    # Test 5: Update files
    test_update_files()
    
    # Test 6: List repositories
    test_list_repositories()
    
    logger.info("🎉 All tests completed!")
    logger.info("\nTo run the API server:")
    logger.info("  python api.py")
    logger.info("\nTo start Weaviate:")
    logger.info("  docker-compose -f weiver.yaml up -d")

if __name__ == "__main__":
    main()
