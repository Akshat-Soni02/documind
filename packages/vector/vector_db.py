"""
Vector DB Orchestrator: High-level API for managing repository indices.
Coordinates between the local filesystem, chunkers, and the Weaviate vector store.
"""

import os
import logging
from typing import Dict, List, Optional, Any

from config import Config
from packages.enums import ChunkingStrategyEnum
from packages.vector.weaviate_store import WeaviateVectorStore
from packages.vector.codebase_loader import CodebaseLoader

logger = logging.getLogger('DocuMind_Server')


def ingest_repository(vector_repo_id: str, strategy: str = ChunkingStrategyEnum.AST.value) -> Optional[Dict[str, Any]]:
    """
    Scans a local repository, generates embeddings, and stores them in Weaviate.
    
    Args:
        vector_repo_id: Unique identifier for the repository + branch.
        strategy: Strategy for chunking ('ast', 'fixed', etc).
        
    Returns:
        Metadata about the ingestion if successful, else None.
    """
    try:
        repo_path = os.path.join(Config.BASE_DIR, vector_repo_id)
        logger.info(f"==> Initiating ingestion: {vector_repo_id} (Strategy: {strategy})")
        
        # 1. Load and Chunk Codebase
        loader = CodebaseLoader(strategy=strategy)
        documents = loader.load_codebase(repo_path)
        
        if not documents:
            logger.warning(f"Abort: No indexable files found in {repo_path}")
            return None
        
        # 2. Vectorize and Store
        store = WeaviateVectorStore(vector_repo_id)
        result = store.add_documents(documents)
        
        if not result.get("success"):
            logger.error(f"Failed to store vectors: {result.get('error')}")
            return None
        
        logger.info(f"✅ Ingestion Complete: {result['count']} chunks stored in class '{result['class_name']}'")
        return {
            "success": True,
            "repo_id": vector_repo_id,
            "status": "ingested",
            "chunks_count": result["count"],
            "class_name": result["class_name"]
        }
        
    except Exception as e:
        logger.error(f"Critical failure during ingestion for {vector_repo_id}: {e}", exc_info=True)
        return None


def update_vectors(vector_repo_id: str, files: List[Dict[str, str]]) -> None:
    """
    Batch updates vectors for multiple modified files.
    
    Args:
        vector_repo_id: Identifier for the repository.
        files: List of dicts containing 'filename' and 'content'.
    """
    if not files:
        return

    logger.info(f"Batch updating {len(files)} files in repository {vector_repo_id}")
    for f_data in files:
        try:
            update_vector(vector_repo_id, f_data['filename'], f_data['content'])
        except Exception as e:
            logger.error(f"Failed to update file {f_data.get('filename')}: {e}")


def update_vector(vector_repo_id: str, path: str, content: str, strategy: str = ChunkingStrategyEnum.AST.value) -> bool:
    """
    Updates vectors for a specific file by replacing all its existing chunks.
    """
    try:
        store = WeaviateVectorStore(vector_repo_id)
        
        # Remove stale data first
        if not store.delete_by_file_path(path):
            logger.debug(f"Note: No old vectors found for {path} to remove.")

        # Re-chunk and Re-index
        loader = CodebaseLoader(strategy=strategy)
        docs = loader.load_single_file(path, content)
        
        if not docs:
            logger.debug(f"File {path} is now empty or unindexable. Cleanup complete.")
            return True
        
        res = store.add_documents(docs)
        return res.get("success", False)
        
    except Exception as e:
        logger.error(f"Update failed for {path} in {vector_repo_id}: {e}")
        return False


def query_codebase(vector_repo_id: str, query: str, top_k: int = Config.DEFAULT_TOP_K, threshold: float = Config.SIMILARITY_THRESHOLD) -> Dict[str, Any]:
    """
    Semantic search across the repository.
    """
    try:
        store = WeaviateVectorStore(vector_repo_id)
        results = store.search(query, top_k, threshold)
        
        return {
            "success": True,
            "results": results,
            "vector_repo_id": vector_repo_id,
            "total": len(results),
            "threshold": f"{threshold*100:.1f}%"
        }
    except Exception as e:
        logger.error(f"Search query failed in {vector_repo_id}: {e}")
        return {"success": False, "error": str(e)}


def check_repo_exists(vector_repo_id: str) -> bool:
    """Determines if a repository already has an active index."""
    try:
        store = WeaviateVectorStore(vector_repo_id)
        stats = store.get_stats()
        return stats.get("total_chunks", 0) > 0
    except Exception:
        return False


def delete_repository(vector_repo_id: str) -> Dict[str, Any]:
    """Wipes all data associated with a repository from the vector store."""
    try:
        store = WeaviateVectorStore(vector_repo_id)
        success = store.delete_repo_class()
        
        return {
            "success": success,
            "repo_id": vector_repo_id,
            "message": "Repository index deleted" if success else "Repository class not found"
        }
    except Exception as e:
        logger.error(f"Failed to delete index {vector_repo_id}: {e}")
        return {"success": False, "error": str(e)}


def get_all_repositories() -> Dict[str, Any]:
    """Lists all active repository identifiers in the database."""
    try:
        store = WeaviateVectorStore(repo_id="list_manager", create_if_missing=False)
        repos = store.get_all_repos()
        return {"success": True, "repositories": repos}
    except Exception as e:
        return {"success": False, "error": str(e)}