# DocuMind Semantic Search Service

This service provides vector database functionality for DocuMind using Weaviate and Google's embedding model. It enables semantic search across repository codebases and integrates with the existing DocuMind agent system.

## Features

- **Repository Indexing**: Index complete repositories with multiple chunking strategies
- **Semantic Search**: Search across repositories using natural language queries
- **Real-time Updates**: Update vector database when repository files change
- **Multiple Chunking Types**: Fixed-size, semantic, and AST-based chunking
- **Google Embeddings**: Uses Google's `embedding-001` model for high-quality embeddings
- **REST API**: Complete API for all vector database operations

## Architecture

```
semantic_search/
├── vectordb.py              # Main Weaviate client and vector operations
├── api.py                   # Flask API endpoints
├── parser.py                # Legacy parser (compatibility)
├── weiver.yaml              # Weaviate Docker Compose configuration
├── requirements.txt         # Python dependencies
├── integration_example.py   # Usage examples
├── helper/
│   ├── chunking.py          # Fixed-size and semantic chunking
│   ├── ast_chunker.py       # AST-based chunking for 17 languages
│   └── indexing_tool.py     # Repository indexing utilities
└── README.md               # This file
```

## Quick Start

### 1. Start Weaviate

```bash
# Start Weaviate using Docker Compose
docker-compose -f services/semantic_search/weiver.yaml up -d

# Verify Weaviate is running
curl http://localhost:8080/v1/meta
```

### 2. Install Dependencies

```bash
cd services/semantic_search
pip install -r requirements.txt
```

### 3. Set Environment Variables

```bash
# Copy the example environment file
cp env.example .env

# Edit the .env file with your values
export GOOGLE_API_KEY="your-google-api-key"
export VECTOR_API_PORT=5001  # Optional, defaults to 5001
```

Or create a `.env` file with the following variables:
```bash
GOOGLE_API_KEY=your_google_api_key_here
WEAVIATE_URL=http://localhost:8080
VECTOR_API_PORT=5001
REPOS_BASE_PATH=./repos
```

### 4. Run the API Server

```bash
python api.py
```

The API will be available at `http://localhost:5001`

### 5. Test the Setup

```bash
# Run the test script
python test_api.py

# Or test manually
curl http://localhost:5001/health
```

## API Endpoints

### Health Check
```bash
GET /health
```

### Clone Repository
```bash
POST /repositories/clone
Content-Type: application/json

{
  "repo_url": "https://github.com/user/repo",
  "branch": "main"
}
```

### Add Repository
```bash
POST /repositories
Content-Type: application/json

{
  "repo_id": "https://github.com/user/repo",
  "repo_path": "/path/to/cloned/repo",
  "force_reindex": false
}
```

### Search Repository
```bash
POST /search/{repo_id}
Content-Type: application/json

{
  "query": "what does this codebase do in detail?",
  "limit": 10,
  "chunk_types": ["fixed", "semantic", "ast"]
}
```

### Search All Repositories
```bash
POST /search
Content-Type: application/json

{
  "query": "authentication implementation",
  "limit": 20
}
```

### Update Repository Files
```bash
PUT /repositories/{repo_id}/files
Content-Type: application/json

{
  "files": [
    {
      "filename": "src/auth.js",
      "content": "// Updated file content"
    }
  ]
}
```

### List Repositories
```bash
GET /repositories
```

### Get Repository Stats
```bash
GET /repositories/{repo_id}
```

### Delete Repository
```bash
DELETE /repositories/{repo_id}
```

## Integration with DocuMind

### 1. Update Dispatcher

Modify `services/agent_core/dispatcher.py` to include vector database operations:

```python
from services.semantic_search.vectordb import get_vector_db

class Dispatcher:
    def __init__(self, git_client, repo_config):
        self.git_client = git_client
        self.repo_config = repo_config
        self.vector_db = get_vector_db()
    
    def push_dispatcher(self, payload):
        # ... existing code ...
        
        # Update vector database with changed files
        try:
            vector_result = self.vector_db.update_repository_files(repo_path, updated_files)
            logger.info(f"Vector DB update: {vector_result}")
        except Exception as e:
            logger.error(f"Vector DB update failed: {e}")
    
    def query_repository_knowledge(self, repo_path, query):
        """Allow agents to query repository knowledge."""
        return self.vector_db.search_repository(repo_path, query, limit=10)
```

### 2. Agent Integration

Agents can now query the vector database for context:

```python
class ReadmeAgent:
    def __init__(self, dispatcher):
        self.dispatcher = dispatcher
    
    def process(self, files):
        # Query vector DB for relevant context
        context = self.dispatcher.query_repository_knowledge(
            repo_path, 
            "what is the main functionality of this codebase?"
        )
        
        # Use context to generate better README
        return self.generate_readme(files, context)
```

## Chunking Strategies

### 1. Fixed-Size Chunking
- Splits text into fixed-size chunks (1000 chars) with overlap (200 chars)
- Good for general text processing
- Preserves local context

### 2. Semantic Chunking
- Uses tree-sitter parsers for language-aware chunking
- Extracts functions, classes, and logical code blocks
- Better for code understanding

### 3. AST Chunking
- Advanced syntax tree analysis for 17 programming languages
- Extracts meaningful code structures
- Best for complex code analysis

## Configuration

### Weaviate Configuration
The `weiver.yaml` file configures Weaviate with:
- Anonymous access enabled
- No default vectorizer (we provide our own)
- Persistent data storage
- Port 8080

### Environment Variables
- `GOOGLE_API_KEY`: Required for Google embeddings
- `VECTOR_API_PORT`: API server port (default: 5001)
- `WEAVIATE_URL`: Weaviate instance URL (default: http://localhost:8080)

## Usage Examples

See `integration_example.py` for complete usage examples including:
- Repository indexing
- Semantic search
- File updates
- Dispatcher integration
- API usage

## Error Handling

The service includes comprehensive error handling:
- Connection failures to Weaviate
- Google API errors
- File processing errors
- Invalid input validation

All errors are logged and returned as appropriate HTTP status codes.

## Performance Considerations

- **Batch Operations**: Use batch operations for large repositories
- **Chunking Strategy**: Choose appropriate chunking strategy based on use case
- **Embedding Caching**: Consider caching embeddings for frequently accessed content
- **Index Optimization**: Monitor Weaviate performance and adjust settings as needed

## Troubleshooting

### Common Issues

1. **Weaviate Connection Failed**
   - Ensure Weaviate is running: `docker ps`
   - Check URL: `curl http://localhost:8080/v1/meta`

2. **Google API Key Error**
   - Verify API key is set: `echo $GOOGLE_API_KEY`
   - Check API key permissions

3. **Import Errors**
   - Install dependencies: `pip install -r requirements.txt`
   - Check Python path and imports

4. **Memory Issues**
   - Reduce chunk size for large repositories
   - Process files in batches
   - Monitor Weaviate memory usage

### Logs

Enable debug logging:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Contributing

1. Follow existing code style
2. Add tests for new features
3. Update documentation
4. Test with various repository types

## License

Part of the DocuMind project.
