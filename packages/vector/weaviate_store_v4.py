import os
import logging
import hashlib
import weaviate
from typing import List, Dict, Optional
from langchain_core.documents import Document
import google.generativeai as genai

logger = logging.getLogger(__name__)

class WeaviateVectorStore:
    """Manages Weaviate vector store for code embeddings using Gemini embeddings."""
    
    def __init__(self, repo_id: str):
        self.repo_id = repo_id
        self.class_name = f"CodeChunk_{repo_id.replace('-', '_')}"
        
        # Initialize Weaviate client (v4 API)
        self.client = weaviate.WeaviateClient(
            connection_params=weaviate.ConnectionParams.from_url(
                os.getenv("WEAVIATE_URL", "http://localhost:8080")
            )
        )
        
        # Initialize Gemini for embeddings
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in environment")
        
        genai.configure(api_key=api_key)
        self.embedding_model = genai.GenerativeModel('gemini-1.5-flash')
        
        # Setup schema
        self._setup_schema()
    
    def _setup_schema(self):
        """Create or update Weaviate schema for code chunks."""
        try:
            # Check if class exists
            if self.client.schema.exists(self.class_name):
                logger.info(f"✅ Using existing schema: {self.class_name}")
                return
            
            # Create schema
            schema = {
                "class": self.class_name,
                "description": f"Code chunks for repository {self.repo_id}",
                "vectorizer": "none",  # We'll provide our own embeddings
                "properties": [
                    {
                        "name": "filename",
                        "dataType": ["text"],
                        "description": "Name of the file"
                    },
                    {
                        "name": "file_path",
                        "dataType": ["text"],
                        "description": "Full path to the file"
                    },
                    {
                        "name": "language",
                        "dataType": ["text"],
                        "description": "Programming language"
                    },
                    {
                        "name": "chunk_type",
                        "dataType": ["text"],
                        "description": "Type of code chunk (function, class, etc.)"
                    },
                    {
                        "name": "chunk_content",
                        "dataType": ["text"],
                        "description": "The actual code content"
                    },
                    {
                        "name": "start_line",
                        "dataType": ["int"],
                        "description": "Starting line number of the chunk"
                    },
                    {
                        "name": "end_line",
                        "dataType": ["int"],
                        "description": "Ending line number of the chunk"
                    },
                    {
                        "name": "repo_id",
                        "dataType": ["text"],
                        "description": "Repository identifier"
                    },
                    {
                        "name": "chunk_id",
                        "dataType": ["text"],
                        "description": "Unique identifier for this chunk"
                    }
                ]
            }
            
            self.client.schema.create_class(schema)
            logger.info(f"✅ Created schema: {self.class_name}")
            
        except Exception as e:
            logger.error(f"❌ Schema setup failed: {e}")
            raise
    
    def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding using Gemini."""
        try:
            # Use Gemini to generate embeddings
            response = self.embedding_model.embed_content(text)
            return response['embedding']
        except Exception as e:
            logger.error(f"❌ Embedding generation failed: {e}")
            # Return a zero vector as fallback
            return [0.0] * 768  # Gemini embeddings are typically 768-dimensional
    
    def add_documents(self, documents: List[Document]) -> bool:
        """Add documents to Weaviate with embeddings."""
        try:
            if not documents:
                logger.warning("No documents to add")
                return True
            
            logger.info(f"Adding {len(documents)} documents to Weaviate...")
            
            # Prepare objects for batch insertion
            objects_to_add = []
            
            for doc in documents:
                # Generate embedding
                embedding = self._generate_embedding(doc.page_content)
                
                # Create object
                obj = {
                    "filename": doc.metadata.get("filename", ""),
                    "file_path": doc.metadata.get("file_path", ""),
                    "language": doc.metadata.get("language", ""),
                    "chunk_type": doc.metadata.get("chunk_type", ""),
                    "chunk_content": doc.page_content,
                    "start_line": doc.metadata.get("start_line", 0),
                    "end_line": doc.metadata.get("end_line", 0),
                    "repo_id": self.repo_id,
                    "chunk_id": doc.metadata.get("chunk_id", "")
                }
                
                objects_to_add.append({
                    "class": self.class_name,
                    "properties": obj,
                    "vector": embedding
                })
            
            # Batch insert
            result = self.client.batch.create_objects(objects_to_add)
            
            if result:
                logger.info(f"✅ Successfully added {len(documents)} documents")
                return True
            else:
                logger.error("❌ Failed to add documents")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error adding documents: {e}")
            return False
    
    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        """Search for similar documents using vector similarity."""
        try:
            # Generate query embedding
            query_embedding = self._generate_embedding(query)
            
            # Perform vector search
            result = self.client.query.get(
                class_name=self.class_name,
                properties=["filename", "file_path", "language", "chunk_type", 
                           "chunk_content", "start_line", "end_line", "repo_id", "chunk_id"]
            ).with_near_vector({
                "vector": query_embedding
            }).with_limit(top_k).with_additional(["certainty"]).do()
            
            if "data" in result and "Get" in result["data"]:
                chunks = result["data"]["Get"][self.class_name]
                logger.info(f"✅ Found {len(chunks)} similar chunks")
                return chunks
            else:
                logger.warning("No results found")
                return []
                
        except Exception as e:
            logger.error(f"❌ Search failed: {e}")
            return []
    
    def delete_by_file_path(self, file_path: str) -> bool:
        """Delete all chunks for a specific file."""
        try:
            # Delete objects matching the file_path
            result = self.client.batch.delete_objects(
                class_name=self.class_name,
                where={
                    "path": ["file_path"],
                    "operator": "Equal",
                    "valueText": file_path
                }
            )
            
            if result:
                logger.info(f"✅ Deleted chunks for file: {file_path}")
                return True
            else:
                logger.warning(f"No chunks found for file: {file_path}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Delete failed: {e}")
            return False
    
    def get_stats(self) -> Dict:
        """Get statistics about the vector store."""
        try:
            result = self.client.query.aggregate(self.class_name).with_meta_count().do()
            
            if "data" in result and "Aggregate" in result["data"]:
                count = result["data"]["Aggregate"][self.class_name][0]["meta"]["count"]
                return {
                    "total_chunks": count,
                    "repo_id": self.repo_id,
                    "class_name": self.class_name
                }
            else:
                return {
                    "total_chunks": 0,
                    "repo_id": self.repo_id,
                    "class_name": self.class_name
                }
                
        except Exception as e:
            logger.error(f"❌ Stats retrieval failed: {e}")
            return {
                "total_chunks": 0,
                "repo_id": self.repo_id,
                "class_name": self.class_name,
                "error": str(e)
            }
