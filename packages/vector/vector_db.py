from typing import Dict, Optional
import logging
from packages.git_clients.git_client import GitClient
from config import Config

from packages.vector.weaviate_store import WeaviateVectorStore
from packages.vector.codebase_loader import CodebaseLoader

import os

logger = logging.getLogger('DocuMind_Server')

# add to db
# update to db
# query to db

# checks if repo + branch already exists in vector if not adds the [repo+branch]
def ingest_repository(vector_repo_id: str, chunking_strategy: str = 'ast'):
    """Clone, parse, embed, and store repository in Weaviate."""
    try:
        repo_path = os.path.join(Config.BASE_DIR, vector_repo_id)

        logger.info(f"Ingesting repository: {vector_repo_id} with chunking strategy: {chunking_strategy}")
        
        # Load and process codebase
        logger.info(f"Starting ingestion for: {vector_repo_id}")
       
        logger.info(f"Processing codebase for {vector_repo_id}")
        codebase_loader = CodebaseLoader(chunking_strategy=chunking_strategy)
        documents = codebase_loader.load_codebase(repo_path)
        
        if not documents:
            logger.warning("No code files found in repository")
            return None
        
        logger.info(f"Found {len(documents)} document chunks ready for processing")
        
        # Store in Weaviate
        logger.info("Starting vector storage process...")
        vector_store = WeaviateVectorStore(vector_repo_id)
        result = vector_store.add_documents(documents)
        
        if not result.get("success"):
            logger.error(f"Vector storage failed: {result.get('error')}")
            return None
        
        logger.info("Repository ingestion complete!")
        return {
            "success": True,
            "repo_id": vector_repo_id,
            "status": "ingested",
            "files_processed": result["count"],
            "class_name": result["class_name"],
            "message": f"Successfully ingested {result['count']} document chunks"
        }
        
    except Exception as e:
        logger.exception("Ingestion error: {e}")
        return None
    

def update_vectors(vector_repo_id: str, files: list):
    """Update vectors for a list of files."""
    try:
        logger.info(f"Updating vectors for {len(files)} files in repo: {vector_repo_id}")

        for file in files:
            try:
                file_path = file['filename']
                content = file['content']
                update_vector(vector_repo_id, file_path, content)
            except Exception as e:
                logger.exception("Update error: {e}")

        logger.info(f"Successfully updated vectors for {len(files)} files")
    except Exception as e:
        logger.exception("Update error: {e}")
        return None
    

def update_vector(vector_repo_id: str, file_path: str, content: str, chunking_strategy: str = 'ast'):
    """Update vectors for a specific file by deleting old vectors and adding new ones."""
    try:
        logger.info(f"Updating file: {file_path} in repo: {vector_repo_id}")
        
        # Initialize vector store
        vector_store = WeaviateVectorStore(vector_repo_id)
        
        # Delete existing vectors for this file
        delete_success = vector_store.delete_by_file_path(file_path)
        if not delete_success:
            logger.warning(f"Failed to delete existing vectors for {file_path}")
            return None
        
        logger.info(f"Successfully deleted existing vectors for {file_path}")

        # Process new content
        codebase_loader = CodebaseLoader(chunking_strategy=chunking_strategy)
        documents = codebase_loader.load_single_file(file_path, content)
        
        if not documents:
            logger.warning(f"No code files found in file: {file_path}")
            return None
        
        # Add new vectors
        result = vector_store.add_documents(documents)
        
        if not result.get("success"):
            logger.error(f"Failed to add new vectors: {result.get('error')}")
            return None
        
        logger.info(f"Successfully updated file: {file_path}")
        return vector_repo_id
        
    except Exception as e:
        logger.exception("Update error: {e}")

def query_codebase(vector_repo_id: str, query: str, top_k: int = Config.DEFAULT_TOP_K, similarity_threshold: float = Config.SIMILARITY_THRESHOLD):
    """Search for similar code chunks using vector similarity."""
    try:
        logger.info(f"Querying: {query} (repo: {vector_repo_id}, threshold: {similarity_threshold*100:.1f}%)")
        
        # Search in Weaviate
        vector_store = WeaviateVectorStore(vector_repo_id)
        results = vector_store.search(query, top_k, similarity_threshold)
        
        if not results:
            return {
                "success": True,
                "results": [],
                "message": "No similar code found"
            }
        
        return {
            "success": True,
            "results": results,
            "query": query,
            "vector_repo_id": vector_repo_id,
            "total_results": len(results),
            "similarity_threshold": f"{similarity_threshold*100:.1f}%",
            "message": f"Found {len(results)} similar code chunks above {similarity_threshold*100:.1f}% similarity"
        }
        
    except Exception as e:
        logger.exception("Query error: {e}")
    
# check if [repo_id+branch] exists in vectordb
# here repo_id = repo_id+branch
def check_repo_exists(repo_id: str) -> bool:
    """
    checks if repo already exists in vectordb
    """
    vector_store = WeaviateVectorStore(repo_id)

    return vector_store.get_stats().get("total_chunks", 0) > 0
    

def delete_repository(vector_repo_id: str) -> Dict:
    """Delete all data for a specific repository in the vector database."""
    try:
        logger.info(f"Deleting all data for repository: {vector_repo_id}")
        
        # Initialize vector store
        vector_store = WeaviateVectorStore(vector_repo_id)
        
        # Delete all data for the repository
        delete_success = vector_store.delete_by_repo_id(vector_repo_id)
        
        if delete_success:
            logger.info(f"✅ Successfully deleted all data for repository: {vector_repo_id}")
            return {
                "success": True,
                "repo_id": vector_repo_id,
                "message": f"Successfully deleted all data for repository: {vector_repo_id}"
            }
        else:
            logger.warning(f"⚠️ No data found for repository: {vector_repo_id}")
            return {
                "success": False,
                "repo_id": vector_repo_id,
                "message": f"No data found for repository: {vector_repo_id}"
            }
    except Exception as e:
        logger.exception(f"❌ Error deleting repository {vector_repo_id}: {e}")
        return {
            "success": False,
            "repo_id": vector_repo_id,
            "error": str(e),
            "message": f"Error deleting repository: {vector_repo_id}"
        }
    
def delete_repository_record(vector_repo_id: str) -> Dict:
    """Deletes the entire Weaviate class for this repo."""
    try:
        logger.info(f"Deleting repository record: {vector_repo_id}")

        vector_store = WeaviateVectorStore(vector_repo_id)
        delete_success = vector_store.delete_repo_class()

        if delete_success:
            logger.info(f"✅ Successfully deleted repository record: {vector_repo_id}")
            return {
                "success": True,
                "repo_id": vector_repo_id,
                "message": f"Successfully deleted repository record: {vector_repo_id}"
            }
        
    except Exception as e:
        logger.exception(f"❌ Error deleting repository record {vector_repo_id}: {e}")
        return {
            "success": False,
            "repo_id": vector_repo_id,
            "error": str(e),
            "message": f"Error deleting repository record: {vector_repo_id}"
        }

    
def get_all_repositories() -> Dict:
    """
    Retrieve all repository IDs currently present in the vector database.
    """
    try:
        logger.info("Fetching all repositories from the vector database...")
        
        # Initialize a WeaviateVectorStore instance (repo_id is not needed for this operation)
        vector_store = WeaviateVectorStore(repo_id="")
        
        # Get all repository IDs
        repo_ids = vector_store.get_all_repos()
        
        logger.info(f"✅ Retrieved {len(repo_ids)} repositories")
        return {
            "success": True,
            "repositories": repo_ids,
            "message": f"Successfully retrieved {len(repo_ids)} repositories"
        }
    except Exception as e:
        logger.exception("❌ Error fetching repositories")
        return {
            "success": False,
            "error": str(e),
            "message": "Error fetching repositories"
        }