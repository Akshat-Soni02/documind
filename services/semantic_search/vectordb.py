import os
import logging
import json
import hashlib
from typing import List, Dict, Any
from datetime import datetime
import weaviate
import google.generativeai as genai
from langchain.docstore.document import Document
from .config import config
from .helper.indexing_tool import index_repository
from .helper.chunking import FixedSizeChunker, SemanticChunker
from .helper.ast_chunker import ASTChunker

logger = logging.getLogger(__name__)

class WeaviateVectorDB:
    """
    Weaviate-based vector database client for DocuMind semantic search.
    Integrates with Google's embedding model and provides repository indexing capabilities.
    """
    
    def __init__(self, 
                 weaviate_url: str = None,
                 google_api_key: str = None,
                 collection_name: str = None):
        """
        Initialize Weaviate client with Google embeddings.
        
        Args:
            weaviate_url: URL of the Weaviate instance (uses config if None)
            google_api_key: Google API key for embeddings (uses config if None)
            collection_name: Name of the Weaviate collection (uses config if None)
        """
        self.weaviate_url = weaviate_url or config.WEAVIATE_URL
        self.collection_name = collection_name or config.COLLECTION_NAME
        self.google_api_key = google_api_key or config.GOOGLE_API_KEY
        
        if not self.google_api_key:
            raise ValueError("Google API key is required. Set GOOGLE_API_KEY environment variable.")
        
        # Configure Google AI
        genai.configure(api_key=self.google_api_key)
        self.embedding_model = genai.embed_content
        
        # Initialize Weaviate client
        try:
            self.client = weaviate.Client(url=self.weaviate_url)
            logger.info(f"Connected to Weaviate at {self.weaviate_url}")
        except Exception as e:
            logger.error(f"Failed to connect to Weaviate: {e}")
            raise
        
        # Initialize chunkers with config values
        self.fixed_chunker = FixedSizeChunker(
            chunk_size=config.FIXED_CHUNK_SIZE, 
            overlap=config.FIXED_CHUNK_OVERLAP
        )
        self.semantic_chunker = SemanticChunker()
        self.ast_chunker = ASTChunker()
        
        # Create or get collection
        self._setup_collection()
    
    def _setup_collection(self):
        """Create or get the Weaviate collection with proper schema."""
        try:
            # Check if collection exists
            if self.client.schema.exists(self.collection_name):
                logger.info(f"Collection '{self.collection_name}' already exists")
                return
            
            # Create collection schema
            schema = {
                "class": self.collection_name,
                "description": "DocuMind repository code chunks for semantic search",
                "vectorizer": "none",  # We'll provide our own embeddings
                "properties": [
                    {
                        "name": "content",
                        "dataType": ["text"],
                        "description": "The actual code content/chunk"
                    },
                    {
                        "name": "repo_id",
                        "dataType": ["string"],
                        "description": "Repository identifier (e.g., GitHub URL)"
                    },
                    {
                        "name": "repo_name",
                        "dataType": ["string"],
                        "description": "Repository name"
                    },
                    {
                        "name": "file_path",
                        "dataType": ["string"],
                        "description": "Relative file path within repository"
                    },
                    {
                        "name": "file_extension",
                        "dataType": ["string"],
                        "description": "File extension (e.g., .py, .js)"
                    },
                    {
                        "name": "chunk_type",
                        "dataType": ["string"],
                        "description": "Type of chunk (fixed, semantic, ast)"
                    },
                    {
                        "name": "chunk_index",
                        "dataType": ["int"],
                        "description": "Index of this chunk within the file"
                    },
                    {
                        "name": "file_size",
                        "dataType": ["int"],
                        "description": "Size of the original file in bytes"
                    },
                    {
                        "name": "file_hash",
                        "dataType": ["string"],
                        "description": "MD5 hash of the file content"
                    },
                    {
                        "name": "created_at",
                        "dataType": ["date"],
                        "description": "When this chunk was indexed"
                    },
                    {
                        "name": "metadata",
                        "dataType": ["object"],
                        "description": "Additional metadata as JSON object"
                    }
                ]
            }
            
            self.client.schema.create_class(schema)
            logger.info(f"Created collection '{self.collection_name}' with schema")
            
        except Exception as e:
            logger.error(f"Failed to setup collection: {e}")
            raise
    
    def _get_google_embedding(self, text: str) -> List[float]:
        """Get embedding from Google's embedding model."""
        try:
            result = self.embedding_model(
                model=config.GOOGLE_EMBEDDING_MODEL,
                content=text,
                task_type="retrieval_document"
            )
            return result['embedding']
        except Exception as e:
            logger.error(f"Failed to get Google embedding: {e}")
            raise
    
    def _generate_document_id(self, repo_id: str, file_path: str, chunk_index: int, chunk_type: str) -> str:
        """Generate a unique document ID for Weaviate."""
        content = f"{repo_id}:{file_path}:{chunk_type}:{chunk_index}"
        return hashlib.md5(content.encode()).hexdigest()
    
    def add_repository(self, repo_id: str, repo_path: str, force_reindex: bool = False) -> Dict[str, Any]:
        """
        Add a complete repository to the vector database.
        
        Args:
            repo_id: Repository identifier (e.g., GitHub URL)
            repo_path: Local path to the cloned repository
            force_reindex: Whether to reindex even if already exists
            
        Returns:
            Dictionary with indexing statistics
        """
        try:
            repo_name = os.path.basename(repo_path)
            logger.info(f"🚀 Starting repository indexing: {repo_name} ({repo_id})")
            
            # Check if repository already exists
            if not force_reindex:
                existing_count = self._count_repository_chunks(repo_id)
                if existing_count > 0:
                    logger.info(f"Repository {repo_id} already indexed with {existing_count} chunks")
                    return {
                        "status": "already_indexed",
                        "repo_id": repo_id,
                        "repo_name": repo_name,
                        "existing_chunks": existing_count
                    }
            
            # Remove existing chunks if force reindex
            if force_reindex:
                self._delete_repository(repo_id)
            
            # Index repository using existing tools
            docs = index_repository(repo_path)
            logger.info(f"📦 Generated {len(docs)} document chunks")
            
            # Process and add to Weaviate
            added_chunks = 0
            errors = []
            
            for doc in docs:
                try:
                    # Generate embedding
                    embedding = self._get_google_embedding(doc.page_content)
                    
                    # Prepare metadata
                    metadata = doc.metadata.copy()
                    metadata['repo_id'] = repo_id
                    metadata['repo_name'] = repo_name
                    metadata['created_at'] = datetime.now().isoformat()
                    
                    # Generate unique ID
                    doc_id = self._generate_document_id(
                        repo_id, 
                        metadata['file_path'], 
                        metadata.get('chunk_index', 0),
                        metadata.get('chunk_type', 'unknown')
                    )
                    
                    # Add to Weaviate
                    self.client.data_object.create(
                        data_object={
                            "content": doc.page_content,
                            "repo_id": repo_id,
                            "repo_name": repo_name,
                            "file_path": metadata['file_path'],
                            "file_extension": metadata.get('file_extension', ''),
                            "chunk_type": metadata.get('chunk_type', 'unknown'),
                            "chunk_index": metadata.get('chunk_index', 0),
                            "file_size": metadata.get('file_size', 0),
                            "file_hash": metadata.get('file_hash', ''),
                            "created_at": metadata['created_at'],
                            "metadata": json.dumps(metadata)
                        },
                        class_name=self.collection_name,
                        uuid=doc_id,
                        vector=embedding
                    )
                    
                    added_chunks += 1
                    
                    if added_chunks % 100 == 0:
                        logger.info(f"📊 Added {added_chunks}/{len(docs)} chunks...")
                
                except Exception as e:
                    error_msg = f"Error adding chunk from {doc.metadata.get('file_path', 'unknown')}: {str(e)}"
                    logger.error(error_msg)
                    errors.append(error_msg)
            
            result = {
                "status": "success",
                "repo_id": repo_id,
                "repo_name": repo_name,
                "total_chunks": len(docs),
                "added_chunks": added_chunks,
                "errors": len(errors),
                "error_details": errors[:10]  # Limit error details
            }
            
            logger.info(f"✅ Repository indexing complete: {added_chunks} chunks added")
            return result
            
        except Exception as e:
            logger.error(f"Failed to add repository {repo_id}: {e}")
            raise
    
    def update_repository_files(self, repo_id: str, changed_files: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Update specific files in a repository.
        
        Args:
            repo_id: Repository identifier
            changed_files: List of file changes with 'filename' and 'content' keys
            
        Returns:
            Dictionary with update statistics
        """
        try:
            logger.info(f"🔄 Updating {len(changed_files)} files for repository {repo_id}")
            
            updated_chunks = 0
            errors = []
            
            for file_info in changed_files:
                try:
                    file_path = file_info['filename']
                    content = file_info['content']
                    
                    # Remove existing chunks for this file
                    self._delete_file_chunks(repo_id, file_path)
                    
                    # Process file with chunkers
                    file_hash = hashlib.md5(content.encode()).hexdigest()
                    _, ext = os.path.splitext(file_path)
                    
                    base_metadata = {
                        'repo_id': repo_id,
                        'file_path': file_path,
                        'file_extension': ext,
                        'file_size': len(content),
                        'file_hash': file_hash,
                        'created_at': datetime.now().isoformat()
                    }
                    
                    # Create chunks
                    chunks = []
                    
                    # Fixed-size chunks
                    fixed_chunks = self.fixed_chunker.chunk(content)
                    for i, chunk in enumerate(fixed_chunks):
                        chunks.append({
                            'content': chunk,
                            'metadata': {**base_metadata, 'chunk_type': 'fixed', 'chunk_index': i}
                        })
                    
                    # Semantic chunks
                    semantic_chunks = self.semantic_chunker.chunk(content, ext)
                    for i, chunk in enumerate(semantic_chunks):
                        chunks.append({
                            'content': chunk,
                            'metadata': {**base_metadata, 'chunk_type': 'semantic', 'chunk_index': i}
                        })
                    
                    # AST chunks
                    ast_chunks = self.ast_chunker.chunk(content, ext)
                    for i, chunk in enumerate(ast_chunks):
                        chunks.append({
                            'content': chunk,
                            'metadata': {**base_metadata, 'chunk_type': 'ast', 'chunk_index': i}
                        })
                    
                    # Add chunks to Weaviate
                    for chunk_data in chunks:
                        embedding = self._get_google_embedding(chunk_data['content'])
                        doc_id = self._generate_document_id(
                            repo_id, 
                            file_path, 
                            chunk_data['metadata']['chunk_index'],
                            chunk_data['metadata']['chunk_type']
                        )
                        
                        self.client.data_object.create(
                            data_object={
                                "content": chunk_data['content'],
                                "repo_id": repo_id,
                                "repo_name": os.path.basename(repo_id),
                                "file_path": file_path,
                                "file_extension": ext,
                                "chunk_type": chunk_data['metadata']['chunk_type'],
                                "chunk_index": chunk_data['metadata']['chunk_index'],
                                "file_size": len(content),
                                "file_hash": file_hash,
                                "created_at": chunk_data['metadata']['created_at'],
                                "metadata": json.dumps(chunk_data['metadata'])
                            },
                            class_name=self.collection_name,
                            uuid=doc_id,
                            vector=embedding
                        )
                        
                        updated_chunks += 1
                    
                    logger.info(f"✅ Updated file {file_path} with {len(chunks)} chunks")
                
                except Exception as e:
                    error_msg = f"Error updating file {file_info.get('filename', 'unknown')}: {str(e)}"
                    logger.error(error_msg)
                    errors.append(error_msg)
            
            return {
                "status": "success",
                "repo_id": repo_id,
                "updated_files": len(changed_files),
                "updated_chunks": updated_chunks,
                "errors": len(errors),
                "error_details": errors
            }
            
        except Exception as e:
            logger.error(f"Failed to update repository files: {e}")
            raise
    
    def search_repository(self, repo_id: str, query: str, limit: int = 10, 
                         chunk_types: List[str] = None) -> List[Dict[str, Any]]:
        """
        Search within a specific repository.
        
        Args:
            repo_id: Repository identifier
            query: Search query
            limit: Maximum number of results
            chunk_types: Filter by chunk types (fixed, semantic, ast)
            
        Returns:
            List of search results with content and metadata
        """
        try:
            # Get query embedding
            query_embedding = self._get_google_embedding(query)
            
            # Build where clause
            where_clause = {"path": ["repo_id"], "operator": "Equal", "valueString": repo_id}
            
            if chunk_types:
                where_clause = {
                    "operator": "And",
                    "operands": [
                        {"path": ["repo_id"], "operator": "Equal", "valueString": repo_id},
                        {"path": ["chunk_type"], "operator": "ContainsAny", "valueStringArray": chunk_types}
                    ]
                }
            
            # Perform vector search
            result = self.client.query.get(
                class_name=self.collection_name,
                properties=["content", "repo_id", "file_path", "chunk_type", "chunk_index", "metadata"]
            ).with_near_vector({
                "vector": query_embedding
            }).with_where(where_clause).with_limit(limit).with_additional([
                "id", "distance"
            ]).do()
            
            # Process results
            results = []
            for item in result['data']['Get'][self.collection_name]:
                results.append({
                    "content": item['content'],
                    "repo_id": item['repo_id'],
                    "file_path": item['file_path'],
                    "chunk_type": item['chunk_type'],
                    "chunk_index": item['chunk_index'],
                    "metadata": json.loads(item['metadata']) if item['metadata'] else {},
                    "similarity_score": 1 - item['_additional']['distance'],  # Convert distance to similarity
                    "id": item['_additional']['id']
                })
            
            logger.info(f"🔍 Found {len(results)} results for query in {repo_id}")
            return results
            
        except Exception as e:
            logger.error(f"Search failed for repository {repo_id}: {e}")
            raise
    
    def search_all_repositories(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Search across all repositories.
        
        Args:
            query: Search query
            limit: Maximum number of results
            
        Returns:
            List of search results
        """
        try:
            query_embedding = self._get_google_embedding(query)
            
            result = self.client.query.get(
                class_name=self.collection_name,
                properties=["content", "repo_id", "repo_name", "file_path", "chunk_type", "metadata"]
            ).with_near_vector({
                "vector": query_embedding
            }).with_limit(limit).with_additional([
                "id", "distance"
            ]).do()
            
            results = []
            for item in result['data']['Get'][self.collection_name]:
                results.append({
                    "content": item['content'],
                    "repo_id": item['repo_id'],
                    "repo_name": item['repo_name'],
                    "file_path": item['file_path'],
                    "chunk_type": item['chunk_type'],
                    "metadata": json.loads(item['metadata']) if item['metadata'] else {},
                    "similarity_score": 1 - item['_additional']['distance'],
                    "id": item['_additional']['id']
                })
            
            logger.info(f"🔍 Found {len(results)} results across all repositories")
            return results
            
        except Exception as e:
            logger.error(f"Global search failed: {e}")
            raise
    
    def _count_repository_chunks(self, repo_id: str) -> int:
        """Count chunks for a specific repository."""
        try:
            result = self.client.query.aggregate(
                class_name=self.collection_name
            ).with_where({
                "path": ["repo_id"],
                "operator": "Equal",
                "valueString": repo_id
            }).with_meta_count().do()
            
            return result['data']['Aggregate'][self.collection_name][0]['meta']['count']
        except Exception as e:
            logger.error(f"Failed to count chunks for {repo_id}: {e}")
            return 0
    
    def _delete_repository(self, repo_id: str) -> int:
        """Delete all chunks for a repository."""
        try:
            result = self.client.batch.delete_objects(
                class_name=self.collection_name,
                where={
                    "path": ["repo_id"],
                    "operator": "Equal",
                    "valueString": repo_id
                }
            )
            return result
        except Exception as e:
            logger.error(f"Failed to delete repository {repo_id}: {e}")
            return 0
    
    def _delete_file_chunks(self, repo_id: str, file_path: str) -> int:
        """Delete all chunks for a specific file."""
        try:
            result = self.client.batch.delete_objects(
                class_name=self.collection_name,
                where={
                    "operator": "And",
                    "operands": [
                        {"path": ["repo_id"], "operator": "Equal", "valueString": repo_id},
                        {"path": ["file_path"], "operator": "Equal", "valueString": file_path}
                    ]
                }
            )
            return result
        except Exception as e:
            logger.error(f"Failed to delete file chunks {file_path}: {e}")
            return 0
    
    def get_repository_stats(self, repo_id: str) -> Dict[str, Any]:
        """Get statistics for a repository."""
        try:
            total_chunks = self._count_repository_chunks(repo_id)
            
            # Get chunk type distribution
            result = self.client.query.aggregate(
                class_name=self.collection_name
            ).with_where({
                "path": ["repo_id"],
                "operator": "Equal",
                "valueString": repo_id
            }).with_group_by_filter(
                {"path": ["chunk_type"]}
            ).with_meta_count().do()
            
            chunk_types = {}
            if 'data' in result and 'Aggregate' in result['data']:
                for group in result['data']['Aggregate'][self.collection_name]:
                    chunk_type = group['groupedBy']['value']
                    count = group['meta']['count']
                    chunk_types[chunk_type] = count
            
            return {
                "repo_id": repo_id,
                "total_chunks": total_chunks,
                "chunk_types": chunk_types
            }
            
        except Exception as e:
            logger.error(f"Failed to get stats for {repo_id}: {e}")
            return {"repo_id": repo_id, "total_chunks": 0, "chunk_types": {}}
    
    def list_repositories(self) -> List[Dict[str, Any]]:
        """List all indexed repositories with their stats."""
        try:
            result = self.client.query.aggregate(
                class_name=self.collection_name
            ).with_group_by_filter(
                {"path": ["repo_id"]}
            ).with_meta_count().do()
            
            repositories = []
            if 'data' in result and 'Aggregate' in result['data']:
                for group in result['data']['Aggregate'][self.collection_name]:
                    repo_id = group['groupedBy']['value']
                    count = group['meta']['count']
                    repositories.append({
                        "repo_id": repo_id,
                        "chunk_count": count
                    })
            
            return repositories
            
        except Exception as e:
            logger.error(f"Failed to list repositories: {e}")
            return []


# Global instance for easy access
vector_db = None

def get_vector_db() -> WeaviateVectorDB:
    """Get or create the global vector database instance."""
    global vector_db
    if vector_db is None:
        vector_db = WeaviateVectorDB()
    return vector_db

def initialize_vector_db(weaviate_url: str = None, 
                        google_api_key: str = None) -> WeaviateVectorDB:
    """Initialize the global vector database instance."""
    global vector_db
    vector_db = WeaviateVectorDB(weaviate_url=weaviate_url, google_api_key=google_api_key)
    return vector_db
