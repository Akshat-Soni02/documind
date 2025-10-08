# DocuMind Vector Processing Module

This module contains all the vector processing components for DocuMind, including AST-based chunking, Weaviate integration, and codebase loading functionality.

## 🚀 **Quick Setup Guide**

### 1. Virtual Environment Setup
```bash
# Navigate to DocuMind directory
cd /Users/manav.pandya/DocuMind/DocuMind

# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate  # On macOS/Linux
# OR
venv\Scripts\activate     # On Windows

# Upgrade pip
pip install --upgrade pip

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration
```bash
# Copy environment template
cp env.sample .env

# Edit .env file with your configuration
nano .env
```

**Required Environment Variables:**
```env
GEMINI_API_KEY=your_gemini_api_key_here
WEAVIATE_URL=http://localhost:8080
HOST=0.0.0.0
PORT=8080
REPOS_BASE_DIR=repos
DEFAULT_TOP_K=5
```

### 3. Start Weaviate
```bash
# Start Weaviate vector database
cd packages/vector/weiver
docker compose up -d

# Verify Weaviate is running
curl http://localhost:8080/v1/meta
```

### 4. Run the Application
```bash
# From DocuMind root directory
python app.py
```

## 🔧 **API Endpoints (Postman Collection)**

### Base URL: `http://localhost:8080`

### 1. Health Check
```http
GET /health
```
**Response:**
```json
{
  "status": "OK",
  "message": "DocuMind API is running"
}
```

### 2. Code Tree Generation
```http
POST /code-tree
Content-Type: application/json

{
  "github_url": "https://github.com/octocat/Hello-World",
  "token": "optional_github_token"
}
```

**Response:**
```json
{
  "success": true,
  "repo_id": "abc123def456...",
  "tree": {
    "Hello-World": {
      "src": {
        "main.py": null,
        "utils": {
          "helper.py": null
        }
      },
      "README.md": null
    }
  },
  "message": "Code tree generated successfully"
}
```

### 3. Repository Ingestion
```http
POST /ingest
Content-Type: application/json

{
  "github_url": "https://github.com/octocat/Hello-World",
  "token": "optional_github_token",
  "chunking_strategy": "ast"
}
```

**Chunking Strategies:**
- `ast`: AST-based parsing (recommended)
- `semantic`: Semantic chunking (commented out)
- `simple`: Fixed-size text chunking

**Response:**
```json
{
  "success": true,
  "repo_id": "abc123def456...",
  "status": "ingested",
  "files_processed": 150,
  "class_name": "CodeChunk_abc123def456",
  "message": "Successfully ingested 150 document chunks"
}
```

### 4. Code Search
```http
POST /query
Content-Type: application/json

{
  "query": "authentication function",
  "repo_id": "abc123def456...",
  "top_k": 5
}
```

**Response:**
```json
{
  "success": true,
  "results": [
    {
      "filename": "auth.py",
      "file_path": "src/auth.py",
      "language": "python",
      "chunk_type": "function",
      "code": "def authenticate_user(username, password):\n    # Authentication logic\n    return user",
      "start_line": 10,
      "end_line": 25,
      "similarity": 0.95,
      "is_readme": false,
      "chunk_index": 0
    }
  ],
  "query": "authentication function",
  "repo_id": "abc123def456...",
  "total_results": 1,
  "message": "Found 1 similar code chunks"
}
```

### 5. File Update
```http
POST /update
Content-Type: application/json

{
  "repo_id": "abc123def456...",
  "file_path": "src/auth.py",
  "content": "def authenticate_user(username, password):\n    # Updated authentication logic\n    return user",
  "chunking_strategy": "ast"
}
```

**Response:**
```json
{
  "success": true,
  "repo_id": "abc123def456...",
  "file_path": "src/auth.py",
  "vectors_added": 3,
  "message": "Successfully updated src/auth.py with 3 vectors"
}
```

### 6. Repository Statistics
```http
GET /stats/{repo_id}
```

**Response:**
```json
{
  "success": true,
  "stats": {
    "repo_id": "abc123def456...",
    "class_name": "CodeChunk_abc123def456",
    "total_vectors": 150,
    "weaviate_url": "http://localhost:8080"
  },
  "message": "Repository statistics retrieved successfully"
}
```

## 🌳 **AST Chunking Language Support**

### ✅ **Supported Languages (17 total)**
| Language | Extensions | Parser |
|----------|------------|--------|
| Python | `.py` | tree-sitter-python |
| JavaScript | `.js`, `.jsx` | tree-sitter-javascript |
| TypeScript | `.ts`, `.tsx` | tree-sitter-typescript |
| Java | `.java` | tree-sitter-java |
| Go | `.go` | tree-sitter-go |
| C/C++ | `.c`, `.cpp`, `.cc`, `.cxx`, `.h`, `.hpp` | tree-sitter-c, tree-sitter-cpp |
| Rust | `.rs` | tree-sitter-rust |
| Ruby | `.rb` | tree-sitter-ruby |
| PHP | `.php` | tree-sitter-php |
| Swift | `.swift` | tree-sitter-swift |

### 🔄 **Fallback for Unsupported Languages**
- **Automatic fallback** to fixed-size text chunking
- **No files are skipped** - every file gets processed
- **Line number metadata** still included
- **Supported file types**: `.txt`, `.md`, `.json`, `.yaml`, `.xml`, `.sql`, `.html`, `.css`, etc.

## 🧪 **Testing with Postman**

### Import Collection
1. Open Postman
2. Click "Import"
3. Create new collection: "DocuMind Vector API"
4. Add the following requests:

### Test Sequence
1. **Health Check** → Verify API is running
2. **Code Tree** → Generate repository structure
3. **Ingest** → Process repository with AST chunking
4. **Query** → Search for code patterns
5. **Update** → Update specific file
6. **Stats** → Check repository statistics

### Sample Test Data
```json
// Test Repository
{
  "github_url": "https://github.com/octocat/Hello-World"
}

// Test Query
{
  "query": "hello world function",
  "repo_id": "your_repo_id_here",
  "top_k": 3
}

// Test File Update
{
  "repo_id": "your_repo_id_here",
  "file_path": "hello.py",
  "content": "def hello_world():\n    print('Hello, World!')",
  "chunking_strategy": "ast"
}
```

## 🔍 **How File Updates Work**

### Process Flow
1. **Delete Old Vectors**: Remove existing vectors for the specific file
2. **Process New Content**: Apply AST chunking to new content
3. **Generate Embeddings**: Create Gemini embeddings for each chunk
4. **Store in Weaviate**: Add new vectors to the vector database

### Key Features
- ✅ **File-specific updates** - Only affects the specified file
- ✅ **Preserves other vectors** - Other files remain unchanged
- ✅ **Unique file identification** - Uses file path for identification
- ✅ **Atomic operations** - Either all vectors updated or none

## 🚨 **Troubleshooting**

### Common Issues

1. **Weaviate Connection Error**
   ```bash
   # Check if Weaviate is running
   curl http://localhost:8080/v1/meta
   
   # Restart Weaviate
   cd packages/vector/weiver
   docker-compose down && docker-compose up -d
   ```

2. **Gemini API Error**
   ```bash
   # Check API key in .env file
   echo $GEMINI_API_KEY
   
   # Verify API key is valid
   curl -H "Authorization: Bearer $GEMINI_API_KEY" \
        https://generativelanguage.googleapis.com/v1beta/models
   ```

3. **AST Parsing Errors**
   - Check if tree-sitter packages are installed
   - Verify file extension is supported
   - Check logs for specific error messages

4. **Memory Issues**
   - Increase Docker memory limit
   - Reduce chunk size in configuration
   - Process smaller repositories

### Logs
```bash
# Check application logs
python app.py

# Check Weaviate logs
docker compose logs weaviate
```

## 📊 **Performance Metrics**

### Typical Performance
- **Small repo** (< 100 files): 30-60 seconds
- **Medium repo** (100-1000 files): 2-5 minutes
- **Large repo** (> 1000 files): 5-15 minutes

### Memory Usage
- **Weaviate**: ~2GB RAM
- **Python app**: ~500MB RAM
- **Total**: ~2.5GB RAM

## 🔧 **Configuration Options**

### Chunking Configuration
```python
# In config.py
CHUNK_SIZE = 2000          # Size of text chunks
CHUNK_OVERLAP = 200        # Overlap between chunks
DEFAULT_TOP_K = 5          # Default search results
```

### Weaviate Configuration
```yaml
# In weiver.yaml
QUERY_MAXIMUM_RESULTS: 10000
QUERY_DEFAULTS_LIMIT: 25
QUERY_MAXIMUM_BATCH_SIZE: 200
GOMEMLIMIT: '2GiB'
```
