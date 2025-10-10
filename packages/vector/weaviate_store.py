import os
import logging
import hashlib
import weaviate
from typing import List, Dict, Optional
from langchain_core.documents import Document
import google.generativeai as genai
from config import Config

import vertexai
from vertexai.language_models import TextEmbeddingModel, TextEmbeddingInput


# Import sentence transformers as fallback
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False

logger = logging.getLogger('DocuMind_Server')

class WeaviateVectorStore:
    """Manages Weaviate vector store for code embeddings using Gemini embeddings."""
    
    def __init__(self, repo_id: str, create_if_missing: bool = True):
        self.repo_id = repo_id
        self.class_name = f"CodeChunk_{repo_id.replace('-', '_')}"

        logger.info("Initializing WeaviateVectorStore...")
        logger.info("weaviate url: {Config.WEAVIATE_URL}")

        weaviate_url = Config.WEAVIATE_URL
        if not weaviate_url:
            raise ValueError("WEAVIATE_URL not found in environment")
        
        # Initialize Weaviate client (v3 API - compatible with Weaviate 1.21.7)
        self.client = weaviate.Client(
            url=Config.WEAVIATE_URL
        )

        self.embedding_model = None
        if Config.GCP_PROJECT_ID and Config.GCP_LOCATION:
            try:
                # This automatically uses the credentials set in the
                # GOOGLE_APPLICATION_CREDENTIALS environment variable.
                # No API key is needed here!
                vertexai.init(project=Config.GCP_PROJECT_ID, location=Config.GCP_LOCATION)
                
                # Load the specific model for generating text embeddings
                self.embedding_model = TextEmbeddingModel.from_pretrained("text-embedding-004")
                
                logger.info("✅ Successfully initialized Vertex AI embedding model.")
                
            except Exception as e:
                logger.error(f"⚠️ Failed to initialize Vertex AI: {e}")
                logger.warning("Falling back to sentence transformers.")
                self.embedding_model = None
        else:
            logger.warning("⚠️ GCP_PROJECT_ID or GCP_LOCATION not found in environment.")
            logger.warning("Falling back to sentence transformers.")

        # --- Fallback to Sentence Transformers (No changes here) ---
        if not self.embedding_model:
            if SENTENCE_TRANSFORMERS_AVAILABLE:
                try:
                    self.sentence_model = SentenceTransformer('all-MiniLM-L6-v2')
                    logger.info("✅ Loaded sentence transformer model")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to load sentence transformer: {e}")
                    self.sentence_model = None
            else:
                self.sentence_model = None
        
        # Initialize Gemini for embeddings
        # api_key = Config.GEMINI_API_KEY
        # if not api_key:
        #     raise ValueError("GEMINI_API_KEY not found in environment")
        
        # genai.configure(api_key=api_key)
        # self.embedding_model = genai.GenerativeModel('gemini-1.5-flash')
        if create_if_missing:
            # so it doesn't create schemas each time
            self._setup_schema()

        # if api_key:
        #     genai.configure(api_key=api_key)
        #     self.embedding_model = genai.GenerativeModel('gemini-2.0-flash-lite-001')
        # else:
        #     logger.warning("⚠️ GEMINI_API_KEY not found, using sentence transformers")
        #     self.embedding_model = None
        
        # Initialize sentence transformers as fallback
        

    
    def _setup_schema(self):
        """Create or update Weaviate schema for code chunks."""
        try:
            # Check if class exists (v3 API)
            if self.client.schema.exists(self.class_name):
                logger.info(f"✅ Using existing schema: {self.class_name}")
                return
            
            # Create schema (v4 API)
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
    
    # genai setup here

    # def _generate_embedding(self, text: str) -> List[float]:
    #     """Generate embedding using Gemini."""
    #     try:
    #         # For now, create a simple hash-based embedding as fallback
    #         # In production, you would use a proper embedding model
    #         import hashlib
    #         text_hash = hashlib.md5(text.encode()).hexdigest()
    #         embedding = [float(int(text_hash[i:i+2], 16)) / 255.0 for i in range(0, 32, 2)]
    #         # Pad or truncate to 768 dimensions
    #         while len(embedding) < 768:
    #             embedding.append(0.0)
    #         return embedding[:768]
    #     except Exception as e:
    #         logger.error(f"❌ Embedding generation failed: {e}")
    #         # Return a zero vector as fallback
    #         return [0.0] * 768
    # def _generate_query_embedding(self, text: str) -> List[float]:
    #     """Generate embedding for search queries using Gemini or sentence transformers."""
    #     # Try Gemini first if available
    #     if self.embedding_model:
    #         try:
    #             response = genai.embed_content(
    #                 model="models/embedding-001",
    #                 content=text,
    #                 task_type="retrieval_query"  # Specific task type for queries
    #             )
                
    #             if hasattr(response, 'embedding') and response.embedding:
    #                 embedding = response.embedding
    #                 logger.debug(f"✅ Generated Gemini query embedding: {len(embedding)} dimensions")
    #                 return embedding
    #         except Exception as e:
    #             logger.warning(f"⚠️ Gemini query embedding failed: {e}, trying sentence transformers")
        
    #     # Try sentence transformers as fallback
    #     if self.sentence_model:
    #         try:
    #             embedding = self.sentence_model.encode(text).tolist()
    #             logger.debug(f"✅ Generated sentence transformer query embedding: {len(embedding)} dimensions")
    #             return embedding
    #         except Exception as e:
    #             logger.warning(f"⚠️ Sentence transformer query failed: {e}, using hash fallback")
        
    #     # Final fallback to hash-based embedding
    #     return self._generate_fallback_embedding(text)
        
    # def _generate_fallback_embedding(self, text: str) -> List[float]:
    #     """Generate fallback hash-based embedding."""
    #     try:
    #         import hashlib
    #         text_hash = hashlib.md5(text.encode()).hexdigest()
    #         embedding = [float(int(text_hash[i:i+2], 16)) / 255.0 for i in range(0, 32, 2)]
    #         # Pad or truncate to 768 dimensions
    #         while len(embedding) < 768:
    #             embedding.append(0.0)
    #         return embedding[:768]
    #     except Exception as e:
    #         logger.error(f"❌ Fallback embedding generation failed: {e}")
    #         return [0.0] * 768

    def _generate_document_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generates embeddings for a list of documents using the Vertex AI model.
        This is designed for batch processing.
        """
        if not self.embedding_model:
            logger.warning("Vertex AI model not available, attempting to use fallback.")
            if self.sentence_model:
                try:
                    # Use the fallback model for batching
                    return self.sentence_model.encode(texts).tolist()
                except Exception as e:
                    logger.error(f"❌ Sentence transformer fallback failed for documents: {e}")
                    # Return a list of zero vectors matching the batch size
                    return [[0.0] * 768 for _ in texts]
            else:
                logger.error("❌ No embedding model available for documents.")
                return [[0.0] * 768 for _ in texts]

        try:
            logger.info(f"Generating embeddings for {len(texts)} documents using Vertex AI.")
            # Create a list of TextEmbeddingInput objects for the API
            inputs = [TextEmbeddingInput(text, "RETRIEVAL_DOCUMENT") for text in texts]
            
            # Call the get_embeddings method with the list of inputs
            embeddings = self.embedding_model.get_embeddings(inputs)
            
            # Extract the vector values from the response
            return [embedding.values for embedding in embeddings]

        except Exception as e:
            logger.error(f"❌ Vertex AI document embedding failed: {e}. Returning zero vectors.")
            return [[0.0] * 768 for _ in texts]


    def _generate_query_embedding(self, text: str) -> List[float]:
        """
        Generates an embedding for a single search query.
        """
        # Try Vertex AI first if available
        if self.embedding_model:
            try:
                # The input object specifies the task type for the query
                input = TextEmbeddingInput(text, "RETRIEVAL_QUERY")
                
                # The get_embeddings method expects a list, even for a single item
                embeddings = self.embedding_model.get_embeddings([input])
                
                logger.debug("✅ Generated Vertex AI query embedding.")
                # Return the first (and only) embedding's values
                return embeddings[0].values
            except Exception as e:
                logger.warning(f"⚠️ Vertex AI query embedding failed: {e}, trying sentence transformers.")

        # Try sentence transformers as fallback
        if self.sentence_model:
            try:
                embedding = self.sentence_model.encode(text).tolist()
                logger.debug("✅ Generated sentence transformer query embedding.")
                return embedding
            except Exception as e:
                logger.error(f"❌ Sentence transformer query failed: {e}, returning zero vector.")
        
        # Final fallback if no models are available
        logger.error("❌ No embedding models available. Returning zero vector for query.")
        return [0.0] * 768
    
    # def add_documents(self, documents: List[Document]) -> Dict:
    #     """Add documents to Weaviate with embeddings."""
    #     try:
    #         if not documents:
    #             logger.warning("No documents to add")
    #             return {"success": True, "count": 0}
            
    #         logger.info(f"Adding {len(documents)} documents to Weaviate...")
            
    #         # Configure batch for v3 API
    #         self.client.batch.configure(batch_size=50)
            
    #         # Add documents to batch
    #         for doc in documents:
    #             # Generate embedding
    #             embedding = self._generate_query_embedding(doc.page_content)
                
    #             # Create object properties
    #             obj_properties = {
    #                 "filename": doc.metadata.get("filename", ""),
    #                 "file_path": doc.metadata.get("file_path", ""),
    #                 "language": doc.metadata.get("language", ""),
    #                 "chunk_type": doc.metadata.get("chunk_type", ""),
    #                 "chunk_content": doc.page_content,
    #                 "start_line": doc.metadata.get("start_line", 0),
    #                 "end_line": doc.metadata.get("end_line", 0),
    #                 "repo_id": self.repo_id,
    #                 "chunk_id": doc.metadata.get("chunk_id", "")
    #             }
                
    #             # Add to batch with vector
    #             self.client.batch.add_data_object(
    #                 data_object=obj_properties,
    #                 class_name=self.class_name,
    #                 vector=embedding
    #             )
            
    #         # Execute batch insert (v3 API)
    #         result = self.client.batch.create_objects()
            
    #         if result:
    #             logger.info(f"✅ Successfully added {len(documents)} documents")
    #             return {"success": True, "count": len(documents), "class_name": self.class_name}
    #         else:
    #             logger.error("❌ Failed to add documents")
    #             return {"success": False, "error": "Batch insertion failed", "count": 0}
                
    #     except Exception as e:
    #         logger.error(f"❌ Error adding documents: {e}")
    #         return {"success": False, "error": str(e), "count": 0}


    def add_documents(self, documents: List[Document]) -> Dict:
        """Add documents to Weaviate with embeddings in a single efficient batch."""
        try:
            if not documents:
                logger.warning("No documents to add")
                return {"success": True, "count": 0}
            
            logger.info(f"Adding {len(documents)} documents to Weaviate...")
            
            # --- CHANGE 1: Prepare all texts for embedding ---
            texts_to_embed = [doc.page_content for doc in documents]
            
            # --- CHANGE 2: Generate all embeddings in a SINGLE API call ---
            # Use the correct method for storing documents.
            all_embeddings = self._generate_document_embeddings(texts_to_embed)
            
            # Configure Weaviate batch
            self.client.batch.configure(batch_size=50)
            
            # --- CHANGE 3: Loop over documents AND their embeddings together ---
            for doc, embedding in zip(documents, all_embeddings):
                # The 'embedding' is now ready. No API call inside the loop!
                
                # Create object properties (this part is unchanged)
                obj_properties = {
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
                
                # Add to batch with vector (this part is unchanged)
                self.client.batch.add_data_object(
                    data_object=obj_properties,
                    class_name=self.class_name,
                    vector=embedding
                )
            
            # Execute batch insert (this part is unchanged)
            # Note: In Weaviate v3, create_objects() returns None on success and raises an exception on failure.
            self.client.batch.create_objects()
            
            logger.info(f"✅ Successfully added {len(documents)} documents")
            return {"success": True, "count": len(documents), "class_name": self.class_name}
                
        except Exception as e:
            logger.error(f"❌ Error adding documents: {e}")
            # It's helpful to see the full traceback for debugging
            import traceback
            logger.error(traceback.format_exc())
            return {"success": False, "error": str(e), "count": 0}
    
    def search(self, query: str, top_k: int = 5, similarity_threshold: float = None) -> List[Dict]:
        """Search for similar documents using vector similarity."""
        try:
            # Use config threshold if not provided
            if similarity_threshold is None:
                similarity_threshold = Config.SIMILARITY_THRESHOLD
            
            # Generate query embedding
            query_embedding = self._generate_query_embedding(query)
            
            # Perform vector search (v3 API)
            result = self.client.query.get(
                class_name=self.class_name,
                properties=["filename", "file_path", "language", "chunk_type", 
                           "chunk_content", "start_line", "end_line", "repo_id", "chunk_id"]
            ).with_near_vector({
                "vector": query_embedding
            }).with_limit(top_k).with_additional(["certainty"]).do()
            
            if "data" in result and "Get" in result["data"]:
                chunks = result["data"]["Get"][self.class_name]
                
                # Filter by similarity threshold
                filtered_chunks = []
                for chunk in chunks:
                    certainty = chunk.get('_additional', {}).get('certainty', 0)
                    similarity_percentage = certainty * 100
                    
                    if certainty >= similarity_threshold:
                        # Add similarity percentage to chunk metadata
                        chunk['similarity_percentage'] = round(similarity_percentage, 2)
                        filtered_chunks.append(chunk)
                        logger.debug(f"✅ Chunk passed threshold: {similarity_percentage:.2f}% >= {similarity_threshold*100:.2f}%")
                    else:
                        logger.debug(f"❌ Chunk below threshold: {similarity_percentage:.2f}% < {similarity_threshold*100:.2f}%")
                
                logger.info(f"✅ Found {len(filtered_chunks)} chunks above {similarity_threshold*100:.1f}% similarity threshold (from {len(chunks)} total)")
                return filtered_chunks
            else:
                logger.warning("No results found")
                return []
                
        except Exception as e:
            logger.error(f"❌ Search failed: {e}")
            return []
    
    def delete_by_file_path(self, file_path: str) -> bool:
        """Delete all chunks for a specific file."""
        try:
            # Delete objects matching the file_path (v4 API)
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
        
        
    def delete_by_repo_id(self, repo_id: str) -> bool:
        """Delete all chunks for a specific repository."""
        try:
            # Delete objects matching the repo_id
            result = self.client.batch.delete_objects(
                class_name=self.class_name,
                where={
                    "path": ["repo_id"],
                    "operator": "Equal",
                    "valueText": repo_id
                }
            )
            
            if result:
                logger.info(f"✅ Deleted all chunks for repo_id: {repo_id}")
                return True
            else:
                logger.warning(f"No chunks found for repo_id: {repo_id}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Delete by repo_id failed: {e}")
            return False
        
    def delete_repo_class(self):
        """Delete the entire Weaviate class for this repo."""
        try:
            if self.client.schema.exists(self.class_name):
                self.client.schema.delete_class(self.class_name)
                logger.info(f"✅ Deleted class: {self.class_name}")
                return True
            else:
                logger.warning(f"Class does not exist: {self.class_name}")
                return False
        except Exception as e:
            logger.error(f"❌ Delete class failed: {e}")
            return False

        

    def get_all_repos(self) -> List[str]:
        """
        Get all repo IDs currently present in Weaviate.
        """
        try:
            schema = self.client.schema.get()
            classes = schema.get("classes", [])
            repo_ids = []

            for cls in classes:
                class_name = cls.get("class", "")
                if class_name.startswith("CodeChunk_"):
                    repo_id = class_name.replace("CodeChunk_", "").replace("_", "-")
                    repo_ids.append(repo_id)

            logger.info(f"✅ Found {len(repo_ids)} repos: {repo_ids}")
            return repo_ids

        except Exception as e:
            logger.error(f"❌ Failed to retrieve repo list: {e}")
            return []

