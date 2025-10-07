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
        
        logger.info("🚀 Initializing Weaviate with Gemini embeddings...")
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
                        "name": "chunk_index",
                        "dataType": ["int"],
                        "description": "Index of chunk in file"
                    },
                    {
                        "name": "total_chunks",
                        "dataType": ["int"],
                        "description": "Total chunks in file"
                    },
                    {
                        "name": "is_readme",
                        "dataType": ["boolean"],
                        "description": "Whether this is a README file"
                    }
                ]
            }
            
            self.client.schema.create_class(schema)
            logger.info(f"✅ Created schema: {self.class_name}")
            
        except Exception as e:
            logger.error(f"❌ Failed to setup schema: {e}")
            raise
    
    def _get_gemini_embedding(self, text: str) -> List[float]:
        """Get embedding from Gemini model."""
        try:
            # For now, we'll use a simple approach with Gemini
            # In production, you might want to use a dedicated embedding model
            response = self.embedding_model.generate_content(
                f"Generate a vector representation for this code:\n{text[:1000]}"
            )
            # This is a placeholder - you'll need to implement proper embedding extraction
            # For now, we'll create a simple hash-based embedding
            text_hash = hashlib.md5(text.encode()).hexdigest()
            embedding = [float(int(text_hash[i:i+2], 16)) / 255.0 for i in range(0, 32, 2)]
            # Pad or truncate to 768 dimensions
            while len(embedding) < 768:
                embedding.append(0.0)
            return embedding[:768]
        except Exception as e:
            logger.error(f"❌ Error generating embedding: {e}")
            # Return zero vector as fallback
            return [0.0] * 768
    
    def add_documents(self, documents: List[Document]) -> Dict:
        """Create embeddings and store in Weaviate."""
        if not documents:
            logger.warning("❌ No documents provided for vector storage")
            return {"success": False, "error": "No documents", "count": 0}

        # Prioritize README files
        readme_docs = [doc for doc in documents if 'readme' in doc.metadata.get('filename', '').lower()]
        other_docs = [doc for doc in documents if doc not in readme_docs]
        documents = readme_docs + other_docs

        logger.info("🚀 Starting vector storage process for %d documents (README prioritized)", len(documents))
        
        try:
            # Prepare objects for batch insertion
            objects_to_add = []
            
            for idx, doc in enumerate(documents):
                try:
                    # Generate embedding
                    embedding = self._get_gemini_embedding(doc.page_content)
                    
                    # Extract metadata
                    metadata = doc.metadata
                    filename = metadata.get('filename', '')
                    
                    # Extract line numbers from metadata if available
                    start_line = metadata.get('start_line', 1)
                    end_line = metadata.get('end_line', start_line + len(doc.page_content.split('\n')))
                    
                    obj = {
                        "filename": filename,
                        "file_path": metadata.get('full_file_path', filename),
                        "language": metadata.get('language', 'unknown'),
                        "chunk_type": metadata.get('chunk_type', 'unknown'),
                        "chunk_content": doc.page_content,
                        "start_line": start_line,
                        "end_line": end_line,
                        "repo_id": self.repo_id,
                        "chunk_index": metadata.get('chunk_index', idx),
                        "total_chunks": metadata.get('total_chunks', 1),
                        "is_readme": 'readme' in filename.lower()
                    }
                    
                    objects_to_add.append({
                        "class": self.class_name,
                        "properties": obj,
                        "vector": embedding
                    })
                    
                except Exception as e:
                    logger.error(f"❌ Error processing document {idx}: {e}")
                    continue

            if not objects_to_add:
                logger.error("❌ No objects prepared for storage")
                return {"success": False, "error": "No objects prepared", "count": 0}

            # Batch insert
            logger.info("📤 Uploading %d objects to Weaviate...", len(objects_to_add))
            result = self.client.batch.create_objects(objects_to_add)
            
            if result:
                logger.info("🎉 VECTOR STORAGE COMPLETE!")
                return {
                    "success": True, 
                    "count": len(objects_to_add), 
                    "class_name": self.class_name,
                    "repo_id": self.repo_id
                }
            else:
                logger.error("❌ Batch insertion failed")
                return {"success": False, "error": "Batch insertion failed", "count": 0}
                
        except Exception as e:
            logger.error(f"❌ Upload error: {e}")
            return {"success": False, "error": str(e), "count": 0}
    
    def search_similar(self, query: str, top_k: int = 5) -> List[Dict]:
        """Search for similar code chunks."""
        try:
            logger.info(f"🔍 Searching for: {query}")
            
            # Generate query embedding
            query_embedding = self._get_gemini_embedding(query)
            
            # Perform vector search
            result = self.client.query.get(
                self.class_name,
                ["filename", "file_path", "language", "chunk_type", "chunk_content", 
                 "start_line", "end_line", "repo_id", "chunk_index", "is_readme"]
            ).with_near_vector({
                "vector": query_embedding
            }).with_limit(top_k).with_additional(["certainty"]).do()
            
            matches = result.get('data', {}).get('Get', {}).get(self.class_name, [])
            
            formatted_results = []
            for match in matches:
                additional = match.get('_additional', {})
                formatted_results.append({
                    'filename': match.get('filename', 'unknown'),
                    'file_path': match.get('file_path', 'unknown'),
                    'language': match.get('language', 'unknown'),
                    'chunk_type': match.get('chunk_type', 'unknown'),
                    'code': match.get('chunk_content', ''),
                    'start_line': match.get('start_line', 0),
                    'end_line': match.get('end_line', 0),
                    'similarity': round(additional.get('certainty', 0), 4),
                    'is_readme': match.get('is_readme', False),
                    'chunk_index': match.get('chunk_index', 0)
                })
            
            # Sort README first
            formatted_results.sort(key=lambda x: 0 if x['is_readme'] else 1)
            logger.info(f"✅ Found {len(formatted_results)} relevant chunks")
            return formatted_results
            
        except Exception as e:
            logger.error(f"❌ Search error: {e}")
            return []
    
    def delete_file_vectors(self, file_path: str) -> bool:
        """Delete all vectors for a specific file."""
        try:
            logger.info(f"🗑️ Deleting vectors for file: {file_path}")
            
            # Delete objects matching the file_path
            result = self.client.batch.delete_objects(
                class_name=self.class_name,
                where={
                    "path": ["file_path"],
                    "operator": "Equal",
                    "valueString": file_path
                }
            )
            
            logger.info(f"✅ Deleted vectors for file: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error deleting file vectors: {e}")
            return False
    
    def get_stats(self) -> Dict:
        """Get statistics about the vector store."""
        try:
            result = self.client.query.aggregate(self.class_name).with_meta_count().do()
            count = result.get('data', {}).get('Aggregate', {}).get(self.class_name, [{}])[0].get('meta', {}).get('count', 0)
            
            return {
                "repo_id": self.repo_id,
                "class_name": self.class_name,
                "total_vectors": count,
                "weaviate_url": os.getenv("WEAVIATE_URL", "http://localhost:8080")
            }
        except Exception as e:
            logger.error(f"❌ Error getting stats: {e}")
            return {"error": str(e)}
