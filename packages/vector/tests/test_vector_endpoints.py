#!/usr/bin/env python3
"""
Test script for DocuMind Vector API endpoints
"""

import requests
import json
import time
import subprocess
import os
import sys

def test_health():
    """Test health check endpoint"""
    print("🔍 Testing health check...")
    try:
        response = requests.get("http://localhost:8080/health", timeout=5)
        if response.status_code == 200:
            print("✅ Health check passed")
            print(f"   Response: {response.text}")
            return True
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Health check error: {e}")
        return False

def test_code_tree():
    """Test code tree generation"""
    print("🌳 Testing code tree generation...")
    try:
        data = {
            "github_url": "https://github.com/octocat/Hello-World"
        }
        response = requests.post("http://localhost:8080/code-tree", json=data, timeout=30)
        if response.status_code == 200:
            result = response.json()
            print("✅ Code tree generation passed")
            print(f"   Repo ID: {result.get('repo_id', 'N/A')}")
            return result.get('repo_id')
        else:
            print(f"❌ Code tree generation failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return None
    except Exception as e:
        print(f"❌ Code tree generation error: {e}")
        return None

def test_ingest(repo_id):
    """Test repository ingestion"""
    print("📦 Testing repository ingestion...")
    try:
        data = {
            "github_url": "https://github.com/octocat/Hello-World",
            "chunking_strategy": "ast"
        }
        response = requests.post("http://localhost:8080/ingest", json=data, timeout=60)
        if response.status_code == 200:
            result = response.json()
            print("✅ Repository ingestion passed")
            print(f"   Files processed: {result.get('files_processed', 'N/A')}")
            return True
        else:
            print(f"❌ Repository ingestion failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Repository ingestion error: {e}")
        return False

def test_query(repo_id):
    """Test code search"""
    print("🔍 Testing code search...")
    try:
        data = {
            "query": "hello world",
            "repo_id": repo_id,
            "top_k": 3
        }
        response = requests.post("http://localhost:8080/query", json=data, timeout=30)
        if response.status_code == 200:
            result = response.json()
            print("✅ Code search passed")
            print(f"   Results found: {result.get('total_results', 0)}")
            if result.get('results'):
                print(f"   First result: {result['results'][0].get('filename', 'N/A')}")
            return True
        else:
            print(f"❌ Code search failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Code search error: {e}")
        return False

def test_update(repo_id):
    """Test file update"""
    print("🔄 Testing file update...")
    try:
        data = {
            "repo_id": repo_id,
            "file_path": "hello.py",
            "content": "def hello_world():\n    print('Hello, World!')\n    return 'success'",
            "chunking_strategy": "ast"
        }
        response = requests.post("http://localhost:8080/update", json=data, timeout=30)
        if response.status_code == 200:
            result = response.json()
            print("✅ File update passed")
            print(f"   Vectors added: {result.get('vectors_added', 'N/A')}")
            return True
        else:
            print(f"❌ File update failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
    except Exception as e:
        print(f"❌ File update error: {e}")
        return False

def test_stats(repo_id):
    """Test repository statistics"""
    print("📊 Testing repository statistics...")
    try:
        response = requests.get(f"http://localhost:8080/stats/{repo_id}", timeout=10)
        if response.status_code == 200:
            result = response.json()
            print("✅ Repository statistics passed")
            stats = result.get('stats', {})
            print(f"   Total vectors: {stats.get('total_vectors', 'N/A')}")
            return True
        else:
            print(f"❌ Repository statistics failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Repository statistics error: {e}")
        return False

def main():
    """Run all tests"""
    print("🚀 Starting DocuMind Vector API Tests...")
    print("=" * 60)
    
    # Test health check
    if not test_health():
        print("❌ Health check failed. Make sure the API is running.")
        print("   Run: python app.py")
        return
    
    # Test code tree generation
    repo_id = test_code_tree()
    if not repo_id:
        print("❌ Code tree generation failed. Stopping tests.")
        return
    
    # Wait a bit for processing
    print("⏳ Waiting for processing...")
    time.sleep(2)
    
    # Test ingestion
    if not test_ingest(repo_id):
        print("❌ Repository ingestion failed. Stopping tests.")
        return
    
    # Wait for ingestion to complete
    print("⏳ Waiting for ingestion to complete...")
    time.sleep(5)
    
    # Test query
    if not test_query(repo_id):
        print("❌ Code search failed.")
    
    # Test update
    if not test_update(repo_id):
        print("❌ File update failed.")
    
    # Test stats
    if not test_stats(repo_id):
        print("❌ Repository statistics failed.")
    
    print("=" * 60)
    print("🎉 Tests completed!")
    print(f"📝 Repo ID for manual testing: {repo_id}")

if __name__ == "__main__":
    main()
