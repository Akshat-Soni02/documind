#!/usr/bin/env python3
"""
Test script to demonstrate similarity threshold functionality.
Shows how different thresholds affect search results.
"""

import requests
import json

def test_similarity_thresholds():
    """Test different similarity thresholds and show results."""
    
    base_url = "http://localhost:5000"
    repo_id = "dc56f6b8492ef395ba66"
    query = "authentication middleware"
    
    # Test different similarity thresholds
    thresholds = [0.5, 0.7, 0.8, 0.9, 0.95, 0.99]
    
    print(f"🔍 Testing similarity thresholds for query: '{query}'")
    print(f"📁 Repository: {repo_id}")
    print("=" * 60)
    
    for threshold in thresholds:
        print(f"\n📊 Testing threshold: {threshold*100:.0f}%")
        
        data = {
            "query": query,
            "repo_id": repo_id,
            "top_k": 10,
            "similarity_threshold": threshold
        }
        
        try:
            response = requests.post(f"{base_url}/query", json=data, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                total_results = result.get("total_results", 0)
                
                print(f"  ✅ Found {total_results} chunks above {threshold*100:.0f}% similarity")
                
                if result.get("results"):
                    # Show top 3 results with similarity scores
                    for i, chunk in enumerate(result["results"][:3]):
                        filename = chunk.get("filename", "unknown")
                        similarity = chunk.get("similarity_percentage", "N/A")
                        chunk_type = chunk.get("chunk_type", "unknown")
                        print(f"    {i+1}. {filename} ({chunk_type}) - {similarity}% similarity")
                else:
                    print("    ❌ No results found")
            else:
                print(f"  ❌ Error: {response.status_code}")
                
        except Exception as e:
            print(f"  ❌ Exception: {e}")
    
    print("\n" + "=" * 60)
    print("💡 Tips:")
    print("  - Lower thresholds (50-70%) return more results but may include less relevant matches")
    print("  - Higher thresholds (90-99%) return fewer results but with higher relevance")
    print("  - Default threshold is 70% (0.7)")
    print("  - You can set SIMILARITY_THRESHOLD in your .env file")

if __name__ == "__main__":
    test_similarity_thresholds()
