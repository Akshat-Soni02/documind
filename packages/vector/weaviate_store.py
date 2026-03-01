"""
Weaviate Vector Store: Manages code embeddings and metadata storage.
Interfaces with Weaviate DB using the v3 API and utilizes Vertex AI (or fallbacks) for embeddings.
"""

import logging
import weaviate
import vertexai
from typing import List, Dict, Optional, Any
from langchain_core.documents import Document
from vertexai.language_models import TextEmbeddingModel, TextEmbeddingInput

from config import Config

# Dynamic import for fallback model
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False

logger = logging.getLogger('DocuMind_Server')


class WeaviateVectorStore:
    """
    Handles all interactions with Weaviate, including schema management,
    batch embedding generation, and semantic search.
    """
    
    def __init__(self, repo_id: str, create_if_missing: bool = True):
        """
        Initializes the Weaviate client and embedding models.
        """
        self.repo_id = repo_id
        # Weaviate class names must be alphanumeric and start with a capital letter
        self.class_name = f"CodeChunk_{repo_id.replace('-', '_')}"
        
        self._init_weaviate_client()
        self._init_embedding_models()
        
        if create_if_missing:
            self._ensure_schema_exists()

    def _init_weaviate_client(self):
        """Standard Weaviate v3 client initialization."""
        url = Config.WEAVIATE_URL
        if not url:
            raise ValueError("WEAVIATE_URL is not configured in the environment.")
        
        logger.debug(f"Connecting to Weaviate at: {url}")
        self.client = weaviate.Client(url=url)

    def _init_embedding_models(self):
        """
        Loads the primary Vertex AI model or falls back to local SentenceTransformers.
        """
        self.vertex_model = None
        self.sentence_model = None

        # 1. Attempt Vertex AI Initialization
        if Config.GCP_PROJECT_ID and Config.GCP_LOCATION:
            try:
                vertexai.init(project=Config.GCP_PROJECT_ID, location=Config.GCP_LOCATION)
                self.vertex_model = TextEmbeddingModel.from_pretrained("text-embedding-004")
                logger.info("✅ Vertex AI Embedding Model (text-embedding-004) initialized.")
            except Exception as e:
                logger.warning(f"Vertex AI initialization failed: {e}. Checking for local fallback...")

        # 2. Fallback to Sentence Transformers
        if not self.vertex_model and SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                self.sentence_model = SentenceTransformer('all-MiniLM-L6-v2')
                logger.info("✅ Fallback: SentenceTransformer (all-MiniLM-L6-v2) loaded.")
            except Exception as e:
                logger.error(f"Failed to load any embedding model: {e}")

    def _ensure_schema_exists(self):
        """Creates the repository-specific class in Weaviate if it doesn't exist."""
        try:
            if self.client.schema.exists(self.class_name):
                return
            
            schema = {
                "class": self.class_name,
                "description": f"Semantic code chunks for {self.repo_id}",
                "vectorizer": "none",  # External embeddings provided by this store
                "properties": [
                    {"name": "filename", "dataType": ["text"]},
                    {"name": "file_path", "dataType": ["text"]},
                    {"name": "language", "dataType": ["text"]},
                    {"name": "chunk_type", "dataType": ["text"]},
                    {"name": "chunk_content", "dataType": ["text"]},
                    {"name": "start_line", "dataType": ["int"]},
                    {"name": "end_line", "dataType": ["int"]},
                    {"name": "repo_id", "dataType": ["text"]},
                    {"name": "chunk_id", "dataType": ["text"]}
                ]
            }
            self.client.schema.create_class(schema)
            logger.info(f"Successfully created Weaviate class: {self.class_name}")
        except Exception as e:
            logger.error(f"Schema setup failed: {e}")

    # --- Batch Operations ---

    def add_documents(self, documents: List[Document]) -> Dict[str, Any]:
        """
        Efficiently batches document embeddings and stores them in Weaviate.
        """
        try:
            if not documents:
                return {"success": True, "count": 0}

            logger.info(f"Indexing {len(documents)} chunks for {self.repo_id}...")
            
            # Extract and embed all texts in a single batch
            texts = [doc.page_content for doc in documents]
            embeddings = self._generate_batch_embeddings(texts)
            
            # Batch objects to Weaviate
            self.client.batch.configure(batch_size=100)
            for doc, vector in zip(documents, embeddings):
                meta = doc.metadata
                properties = {
                    "filename": meta.get("filename", ""),
                    "file_path": meta.get("file_path", ""),
                    "language": meta.get("language", ""),
                    "chunk_type": meta.get("chunk_type", ""),
                    "chunk_content": doc.page_content,
                    "start_line": int(meta.get("start_line", 0)),
                    "end_line": int(meta.get("end_line", 0)),
                    "repo_id": self.repo_id,
                    "chunk_id": meta.get("chunk_id", "")
                }
                self.client.batch.add_data_object(
                    data_object=properties, 
                    class_name=self.class_name, 
                    vector=vector
                )
            
            self.client.batch.create_objects()
            return {"success": True, "count": len(documents), "class_name": self.class_name}
        except Exception as e:
            logger.error(f"Batch index failed: {e}", exc_info=True)
            return {"success": False, "error": str(e), "count": 0}

    def _generate_batch_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Internal helper for calculating embeddings for multiple strings."""
        # Vertex AI (Primary)
        if self.vertex_model:
            try:
                inputs = [TextEmbeddingInput(t, "RETRIEVAL_DOCUMENT") for t in texts]
                res = self.vertex_model.get_embeddings(inputs)
                return [e.values for e in res]
            except Exception as e:
                logger.warning(f"Vertex batch embedding failed: {e}. Falling back...")

        # Sentence Transformers (Secondary)
        if self.sentence_model:
            return self.sentence_model.encode(texts).tolist()

        # Final Fallback: Return zero vectors to prevent crash
        logger.critical("No embedding model available for processing. Data will be unsearchable.")
        return [[0.0] * 768 for _ in texts]

    # --- Search & Retrieval ---

    def search(self, query: str, top_k: int = 5, threshold: float = None) -> List[Dict]:
        """
        Vector similarity search with threshold filtering.
        """
        try:
            threshold = threshold or Config.SIMILARITY_THRESHOLD
            query_vector = self._generate_single_embedding(query)
            
            result = self.client.query.get(
                class_name=self.class_name,
                properties=["filename", "file_path", "language", "chunk_type", "chunk_content", "start_line", "end_line"]
            ).with_near_vector({
                "vector": query_vector
            }).with_limit(top_k).with_additional(["certainty"]).do()
            
            if "data" not in result or "Get" not in result["data"]:
                return []

            raw_chunks = result["data"]["Get"].get(self.class_name, [])
            
            # Filter and add scoring metadata
            hits = []
            for chunk in raw_chunks:
                cert = chunk.get('_additional', {}).get('certainty', 0)
                if cert >= threshold:
                    chunk['similarity_score'] = round(cert * 100, 2)
                    hits.append(chunk)

            logger.info(f"Search successful: found {len(hits)} matches above {threshold*100}% certainty.")
            return hits
        except Exception as e:
            logger.error(f"Semantic search failed for '{query}': {e}")
            return []

    def _generate_single_embedding(self, text: str) -> List[float]:
        """Helper for query embedding."""
        if self.vertex_model:
            try:
                inp = TextEmbeddingInput(text, "RETRIEVAL_QUERY")
                return self.vertex_model.get_embeddings([inp])[0].values
            except Exception:
                pass
        
        if self.sentence_model:
            return self.sentence_model.encode(text).tolist()
            
        return [0.0] * 768

    # --- Maintenance Operations ---

    def delete_by_file_path(self, path: str) -> bool:
        """Removes all chunks associated with a specific file path."""
        try:
            self.client.batch.delete_objects(
                class_name=self.class_name,
                where={"path": ["file_path"], "operator": "Equal", "valueText": path}
            )
            return True
        except Exception as e:
            logger.error(f"Delete file operation failed for {path}: {e}")
            return False

    def get_stats(self) -> Dict[str, Any]:
        """Returns metadata about the currently selected repository class."""
        try:
            res = self.client.query.aggregate(self.class_name).with_meta_count().do()
            count = 0
            if "data" in res and "Aggregate" in res["data"]:
                data = res["data"]["Aggregate"].get(self.class_name)
                if data:
                    count = data[0]["meta"]["count"]
            return {"total_chunks": count, "repo_id": self.repo_id, "class_name": self.class_name}
        except Exception:
            return {"total_chunks": 0, "repo_id": self.repo_id, "error": "Class not found"}

    def delete_repo_class(self) -> bool:
        """Drops the entire Weaviate class for this repository."""
        try:
            if self.client.schema.exists(self.class_name):
                self.client.schema.delete_class(self.class_name)
                return True
            return False
        except Exception as e:
            logger.error(f"Class deletion failed: {e}")
            return False

    def get_all_repos(self) -> List[str]:
        """Scans Weaviate schema for any classes following our CodeChunk convention."""
        try:
            schema = self.client.schema.get()
            classes = schema.get("classes", [])
            return [
                cls["class"].replace("CodeChunk_", "").replace("_", "-")
                for cls in classes if cls["class"].startswith("CodeChunk_")
            ]
        except Exception as e:
            logger.error(f"Failed to fetch repository list: {e}")
            return []
