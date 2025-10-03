#!/usr/bin/env python3
"""
Setup script for DocuMind Semantic Search Service.

This script helps with:
1. Installing dependencies
2. Starting Weaviate
3. Testing the setup
4. Running the API server
"""

import os
import sys
import subprocess
import time
import requests
import logging
from .config import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def run_command(command, description):
    """Run a shell command and handle errors."""
    logger.info(f"🔄 {description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        logger.info(f"✅ {description} completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"❌ {description} failed: {e.stderr}")
        return False

def check_weaviate():
    """Check if Weaviate is running."""
    try:
        response = requests.get(f"{config.WEAVIATE_URL}/v1/meta", timeout=5)
        if response.status_code == 200:
            logger.info("✅ Weaviate is running")
            return True
    except requests.exceptions.RequestException:
        pass
    
    logger.warning("❌ Weaviate is not running")
    return False

def check_google_api_key():
    """Check if Google API key is set."""
    if config.GOOGLE_API_KEY:
        logger.info("✅ Google API key is set")
        return True
    else:
        logger.warning("❌ Google API key not set. Set GOOGLE_API_KEY environment variable")
        return False

def install_dependencies():
    """Install Python dependencies."""
    return run_command("pip install -r requirements.txt", "Installing Python dependencies")

def start_weaviate():
    """Start Weaviate using Docker Compose."""
    if check_weaviate():
        logger.info("Weaviate is already running")
        return True
    
    logger.info("Starting Weaviate...")
    success = run_command("docker-compose -f weiver.yaml up -d", "Starting Weaviate")
    
    if success:
        # Wait for Weaviate to be ready
        logger.info("Waiting for Weaviate to be ready...")
        for i in range(30):  # Wait up to 30 seconds
            time.sleep(1)
            if check_weaviate():
                return True
            logger.info(f"Waiting... ({i+1}/30)")
        
        logger.error("Weaviate failed to start within 30 seconds")
        return False
    
    return False

def test_setup():
    """Test the setup by running a simple import test."""
    logger.info("🧪 Testing setup...")
    
    try:
        # Test imports
        import weaviate
        import google.generativeai as genai
        from langchain.docstore.document import Document
        logger.info("✅ All imports successful")
        
        # Test Weaviate connection
        if check_weaviate():
            client = weaviate.Client(url=config.WEAVIATE_URL)
            logger.info("✅ Weaviate connection successful")
        
        # Test Google API (if key is set)
        if check_google_api_key():
            try:
                genai.configure(api_key=config.GOOGLE_API_KEY)
                # Test embedding
                result = genai.embed_content(
                    model=config.GOOGLE_EMBEDDING_MODEL,
                    content="test",
                    task_type="retrieval_document"
                )
                logger.info("✅ Google API connection successful")
            except Exception as e:
                logger.warning(f"⚠️  Google API test failed: {e}")
        
        logger.info("✅ Setup test completed successfully")
        return True
        
    except ImportError as e:
        logger.error(f"❌ Import test failed: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Setup test failed: {e}")
        return False

def run_api_server():
    """Run the API server."""
    logger.info("🚀 Starting API server...")
    try:
        from api import vector_api_app
        port = int(os.getenv('VECTOR_API_PORT', '5001'))
        vector_api_app.run(host='0.0.0.0', port=port, debug=True)
    except Exception as e:
        logger.error(f"❌ Failed to start API server: {e}")

def main():
    """Main setup function."""
    logger.info("🎯 DocuMind Semantic Search Setup")
    logger.info("=" * 50)
    
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
    else:
        command = "setup"
    
    if command == "setup":
        logger.info("Running full setup...")
        
        # Check prerequisites
        if not check_google_api_key():
            logger.error("Please set GOOGLE_API_KEY environment variable")
            return False
        
        # Install dependencies
        if not install_dependencies():
            logger.error("Failed to install dependencies")
            return False
        
        # Start Weaviate
        if not start_weaviate():
            logger.error("Failed to start Weaviate")
            return False
        
        # Test setup
        if not test_setup():
            logger.error("Setup test failed")
            return False
        
        logger.info("🎉 Setup completed successfully!")
        logger.info("\nNext steps:")
        logger.info("1. Run: python setup.py server")
        logger.info("2. Or run: python api.py")
        logger.info("3. Test with: curl http://localhost:5001/health")
        
    elif command == "deps":
        install_dependencies()
        
    elif command == "weaviate":
        start_weaviate()
        
    elif command == "test":
        test_setup()
        
    elif command == "server":
        run_api_server()
        
    elif command == "status":
        logger.info("📊 System Status:")
        check_weaviate()
        check_google_api_key()
        test_setup()
        
    else:
        logger.info("Usage: python setup.py [command]")
        logger.info("Commands:")
        logger.info("  setup     - Full setup (install deps, start weaviate, test)")
        logger.info("  deps      - Install dependencies only")
        logger.info("  weaviate  - Start Weaviate only")
        logger.info("  test      - Test setup only")
        logger.info("  server    - Run API server")
        logger.info("  status    - Check system status")

if __name__ == "__main__":
    main()
