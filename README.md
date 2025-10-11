# DocuMind 🤖📚

**Intelligent Documentation Automation Platform**

DocuMind is a sophisticated AI-powered system that automatically generates, updates, and maintains documentation for software repositories. It integrates seamlessly with GitHub and GitLab to process repository events, trigger specialized AI agents, and dynamically update documentation including README files, API documentation, test cases, and architecture diagrams.

---

## ✨ Key Features

- **🤖 Multi-Agent AI System**: Specialized agents for README generation, API documentation, test case creation, and architecture diagrams
- **🔄 Real-time Automation**: Automatically processes webhook events from GitHub/GitLab pushes and pull requests
- **🧠 Semantic Code Understanding**: Advanced AST-based code parsing with vector database for intelligent context retrieval
- **📊 Vector Database Integration**: Local Weaviate instance for secure, private semantic search across codebases
- **🔧 Multi-Platform Support**: Native integration with both GitHub and GitLab APIs
- **⚡ Event-Driven Architecture**: Pub/Sub messaging with Google Cloud Functions for scalable processing
- **🎯 Configurable Workflows**: Repository-specific configuration via `documind.yml` files
- **🔒 Secure Token Management**: OAuth integration with secure token storage and management
- **📈 Intelligent Diff Processing**: Advanced patch application with conflict resolution
- **🌐 RESTful API**: Comprehensive API for agent interactions and repository management
- **🔍 Advanced Code Parsing**: Tree-sitter based AST parsing for 15+ programming languages
- **☁️ Cloud-Native**: Google Cloud Functions with Pub/Sub for scalable webhook processing

---

## ⚙️ Architecture Overview

```mermaid
graph TB
    subgraph "External Services"
        GH[GitHub/GitLab]
        GCP[Google Cloud Functions]
        PS[Pub/Sub]
    end
    
    subgraph "DocuMind Core"
        WH[Webhook Listener]
        EH[Event Handler]
        DISP[Dispatcher]
        ADK[Agent Development Kit]
    end
    
    subgraph "AI Agents"
        README[README Agent]
        API[API Doc Agent]
        TEST[Test Gen Agent]
        ARCH[Architecture Agent]
    end
    
    subgraph "Data Layer"
        VDB[(Weaviate Vector DB)]
        PG[(PostgreSQL)]
        FS[File System]
    end
    
    subgraph "Tools & Services"
        GC[Git Clients]
        CS[Codebase Loader]
        AST[AST Chunker]
        CON[Consolidation]
    end
    
    GH --> GCP
    GCP --> PS
    PS --> WH
    WH --> EH
    EH --> DISP
    DISP --> ADK
    ADK --> README
    ADK --> API
    ADK --> TEST
    ADK --> ARCH
    
    DISP --> GC
    DISP --> CS
    CS --> AST
    CS --> VDB
    
    README --> CON
    API --> CON
    TEST --> CON
    ARCH --> CON
    
    CON --> GC
    GC --> GH
    
    EH --> PG
    DISP --> FS
```

### System Components

**🔧 Core Services:**
- **Event Handler**: Processes incoming webhook events and validates repository configurations
- **Dispatcher**: Orchestrates agent execution based on repository settings and file changes
- **Agent Development Kit (ADK)**: Manages AI agent sessions and execution
- **Consolidation Engine**: Merges outputs from multiple agents and applies changes

**🤖 AI Agents:**
- **README Agent**: Generates and updates project documentation
- **API Documentation Agent**: Creates and maintains OpenAPI/Swagger specifications
- **Test Generation Agent**: Automatically generates test cases for code changes
- **Architecture Diagram Agent**: Creates Mermaid diagrams showing system architecture

**🗄️ Data Management:**
- **Weaviate Vector Database**: Stores code embeddings for semantic search
- **PostgreSQL**: Manages user accounts, repository configurations, and tokens
- **File System**: Local repository clones for processing

---

## 🧠 Agents and Tools Description

### 🤖 AI Agents

#### **README Agent** (`readme_agent`)
- **Purpose**: Automatically generates and updates project README files
- **Input**: Repository file changes, existing documentation
- **Output**: Updated README with project overview, installation instructions, usage examples
- **Features**: Context-aware documentation, maintains project history

#### **API Documentation Agent** (`api_doc_agent`)
- **Purpose**: Creates and maintains OpenAPI/Swagger specifications
- **Input**: API endpoints, request/response schemas, code changes
- **Output**: Complete OpenAPI 3.0 specifications with examples
- **Features**: Automatic endpoint discovery, schema generation, example creation

#### **Test Generation Agent** (`test_gen_agent`)
- **Purpose**: Generates comprehensive test cases for code changes
- **Input**: Modified code files, existing test patterns
- **Output**: Unit tests, integration tests, edge case coverage
- **Features**: Multi-language support, follows project testing conventions

#### **Architecture Diagram Agent** (`arch_dia_agent`)
- **Purpose**: Creates visual architecture diagrams using Mermaid
- **Input**: Codebase structure, dependencies, component relationships
- **Output**: Mermaid diagrams showing system architecture
- **Features**: Automatic component detection, relationship mapping

### 🛠️ Core Tools

#### **Semantic Search Tool**
- **Technology**: Weaviate vector database with Vertex AI embeddings
- **Purpose**: Provides intelligent context retrieval for agents
- **Features**: 
  - AST-based code chunking for precise semantic understanding
  - Configurable similarity thresholds (default: 70%)
  - Support for multiple programming languages
  - Local processing for data privacy

#### **Git Integration Tools**
- **GitHub Client**: Full API integration with OAuth authentication
- **GitLab Client**: Complete GitLab API support with token management
- **Features**:
  - Repository cloning and management
  - File content retrieval and diff processing
  - Atomic commit creation with multiple file changes
  - Branch and reference management

#### **Code Processing Pipeline**
- **AST Chunker**: Tree-sitter based parsing for 15+ programming languages
- **Codebase Loader**: Intelligent file filtering and processing
- **Consolidation Engine**: Advanced diff merging with conflict resolution

---

## 🧰 Tech Stack

- **🧑‍💻 Backend**: Python 3.9+ with Flask framework
- **🤖 AI/ML**: Google Vertex AI, Gemini API, LangChain
- **🗄️ Vector Database**: Weaviate (local instance)
- **📊 Relational Database**: PostgreSQL with SQLAlchemy ORM
- **☁️ Cloud Infrastructure**: Google Cloud Functions, Pub/Sub messaging
- **🔧 Code Processing**: Tree-sitter parsers for 15+ languages
- **📡 API Integration**: GitHub API v4, GitLab API v4
- **🐳 Containerization**: Docker with multi-stage builds
- **📝 Documentation**: Auto-generated OpenAPI specifications

---

## 🚀 Workflow

### 1. **Repository Setup**
```yaml
# documind.yml configuration
version: 1.0
monitor_branch: main

triggers:
  pr_label: "documind-review"
  baseline_commit: "documind:generate-baseline"

features:
  readme:
    state: on
    added_prompt: "Focus on installation and usage examples"
  architecture:
    state: on
    added_prompt: "Include detailed component diagrams"
  test_cases:
    state: on
    added_prompt: "Generate comprehensive test coverage"
  swagger:
    state: on
    added_prompt: "Auto-generate API documentation"
```

### 2. **Event Processing Flow**

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant GH as GitHub/GitLab
    participant GCF as Cloud Function
    participant PS as Pub/Sub
    participant DM as DocuMind
    participant Agents as AI Agents
    participant VDB as Vector DB
    
    Dev->>GH: Push code / Add PR label
    GH->>GCF: Webhook event
    GCF->>PS: Publish message
    PS->>DM: Push notification
    DM->>DM: Validate event & config
    DM->>VDB: Query semantic context
    DM->>Agents: Execute relevant agents
    Agents->>DM: Return generated content
    DM->>DM: Consolidate outputs
    DM->>GH: Commit changes
    GH->>Dev: Updated documentation
```

### 3. **Agent Execution Process**

1. **Event Validation**: Check repository configuration and event type
2. **Context Retrieval**: Query vector database for relevant code context
3. **Agent Selection**: Determine which agents to run based on file changes
4. **Parallel Execution**: Run selected agents concurrently
5. **Output Consolidation**: Merge agent outputs and resolve conflicts
6. **Change Application**: Apply patches and commit to repository

---

## ⚙️ Configuration

### Environment Variables

```bash
# Database Configuration
DB_CONNECTION_URI=postgresql://user:pass@localhost:5432/documind_db
SQLALCHEMY_TRACK_MODIFICATIONS=False

# Vector Database
WEAVIATE_URL=http://localhost:8080

# Google Cloud Platform
GCP_PROJECT_ID=your-project-id
GCP_LOCATION=us-central1

# AI Services
GEMINI_API_KEY=your-gemini-key

# Git Integration
GITHUB_CLIENT_ID=your-github-client-id
GITHUB_CLIENT_SECRET=your-github-client-secret
GITLAB_CLIENT_ID=your-gitlab-client-id
GITLAB_CLIENT_SECRET=your-gitlab-client-secret

# Agent Development Kit
ADK_URL=http://localhost:8000

# Server Configuration
HOST=0.0.0.0
PORT=8082
```

### Repository Configuration (`documind.yml`)

```yaml
version: 1.0
monitor_branch: main

# Event triggers
triggers:
  pr_label: "documind-review"           # PR label to trigger agents
  baseline_commit: "documind:generate-baseline"  # Commit message trigger

# Agent configurations
features:
  readme:
    state: on
    added_prompt: "Focus on getting started guide"
  architecture:
    state: on
    added_prompt: "Include deployment architecture"
  test_cases:
    state: on
    added_prompt: "Generate edge case tests"
  swagger:
    state: on
    added_prompt: "Include authentication examples"
```

---

## 🧩 Setup and Installation

### Prerequisites

- Python 3.9+
- PostgreSQL 12+
- Docker and Docker Compose
- Google Cloud SDK (for Pub/Sub integration)
- Git

### Installation Steps

1. **Clone the repository:**
   ```bash
   git clone https://github.com/aivolve/DocuMind.git
   cd DocuMind
   ```

2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

4. **Start Weaviate vector database:**
   ```bash
   docker-compose up -d weaviate
   ```

5. **Initialize PostgreSQL database:**
   ```bash
   createdb documind_db
   python -c "from packages.db.db import db; db.create_all()"
   ```

6. **Start the DocuMind server:**
   ```bash
   python app.py
   ```

### Docker Deployment

```bash
# Build and run with Docker Compose
docker-compose up -d

# Or build manually
docker build -t documind .
docker run -p 8082:8082 --env-file .env documind
```

---

## 🧪 Testing

DocuMind includes comprehensive testing capabilities:

### Running Tests
```bash
# Run all tests
python -m pytest tests/

# Run specific test categories
python -m pytest tests/test_vector_endpoints.py
python -m pytest tests/test_similarity_threshold.py

# Run with coverage
python -m pytest --cov=packages tests/
```

### Test Categories
- **Unit Tests**: Individual component testing
- **Integration Tests**: API endpoint testing
- **Vector Database Tests**: Semantic search functionality
- **Agent Tests**: AI agent output validation
- **Git Integration Tests**: GitHub/GitLab API interactions

---

## 📘 API Documentation

DocuMind provides a comprehensive REST API for all operations:

### Core Endpoints

#### **Webhook Processing**
```http
POST /workflow-call
Content-Type: application/json

{
  "message": {
    "data": "base64-encoded-event-data"
  }
}
```

#### **Git Operations**
```http
POST /tools/git/get-content
Content-Type: application/json

{
  "repo_id": "12345",
  "path": "src/main.py",
  "ref": "main"
}
```

#### **Vector Database Operations**
```http
POST /tools/vector/query
Content-Type: application/json

{
  "vector_repo_id": "repo_123_main",
  "query": "authentication middleware",
  "top_k": 5,
  "similarity_threshold": 0.7
}
```

#### **Repository Management**
```http
GET /vector/repositories
GET /vector/stats/{vector_repo_id}
DELETE /vector/delete/{vector_repo_id}
```

### Interactive API Documentation
Visit `/docs` when running the server to access the complete OpenAPI specification with interactive testing capabilities.

---

## 🧩 Architecture Diagram

The system architecture is automatically documented and updated by the Architecture Diagram Agent. The current architecture diagram can be found at `/docs/architecture.mmd` and shows:

- **Component Relationships**: How different services interact
- **Data Flow**: Information flow through the system
- **External Integrations**: GitHub, GitLab, and cloud services
- **Agent Interactions**: How AI agents collaborate

---

## 🧍‍♂️ User Flow

### Developer Experience

1. **Repository Setup**:
   - Add `documind.yml` configuration to repository
   - Connect DocuMind to GitHub/GitLab via OAuth
   - Select repositories for automation

2. **Automatic Processing**:
   - Push code changes trigger webhook events
   - DocuMind analyzes changes and context
   - Relevant agents generate documentation updates
   - Changes are automatically committed

3. **Manual Triggers**:
   - Add specific labels to pull requests
   - Use commit message triggers
   - Access API endpoints for custom workflows

### Example Scenario

> **Scenario**: A developer pushes new API endpoints to their repository
> 
> 1. **Event Trigger**: GitHub webhook notifies DocuMind of the push
> 2. **Context Analysis**: System queries vector database for related code
> 3. **Agent Execution**: API Documentation Agent generates OpenAPI spec
> 4. **Content Generation**: README Agent updates installation instructions
> 5. **Test Generation**: Test Agent creates unit tests for new endpoints
> 6. **Commit**: All changes are automatically committed to the repository
> 
> **Result**: Complete documentation update without developer intervention

---

## 🔐 Security & Privacy

### Data Protection
- **Local Vector Database**: All code embeddings stored locally in Weaviate
- **No External Data Sharing**: Code never sent to external AI services
- **Token Security**: OAuth tokens encrypted and securely stored
- **Repository Access**: Granular permissions per repository

### Authentication
- **OAuth Integration**: Secure GitHub/GitLab authentication
- **Token Management**: Automatic token refresh and validation
- **Access Control**: Repository-level permission management

### Privacy Features
- **Local Processing**: All AI processing happens on your infrastructure
- **Configurable Agents**: Enable/disable specific agents per repository
- **Audit Logging**: Complete activity tracking and logging

---

## 🧰 Folder Structure

```
DocuMind/
├── 📁 packages/                    # Core libraries and utilities
│   ├── 📁 db/                     # Database models and routes
│   │   ├── 📁 models/             # SQLAlchemy models
│   │   └── 📁 routes/             # API route definitions
│   ├── 📁 git_clients/            # GitHub/GitLab API clients
│   ├── 📁 vector/                 # Vector database and chunking
│   │   ├── 📄 weaviate_store.py   # Weaviate integration
│   │   ├── 📄 codebase_loader.py  # Code processing pipeline
│   │   └── 📄 ast_chunker.py     # AST-based code parsing
│   ├── 📁 dto/                    # Data transfer objects
│   └── 📄 enums.py               # System enumerations
├── 📁 services/                   # Business logic services
│   ├── 📁 agent_core/             # Agent orchestration
│   │   ├── 📄 dispatcher.py       # Event routing and agent execution
│   │   └── 📄 adk_service.py      # Agent Development Kit integration
│   ├── 📁 event_handler/          # Webhook event processing
│   └── 📁 db_helper/              # Database service layer
├── 📁 cloud function/             # Google Cloud Function deployment
├── 📁 webhook_responses_samples/  # Sample webhook payloads
├── 📄 app.py                      # Main Flask application
├── 📄 config.py                   # Configuration management
├── 📄 requirements.txt            # Python dependencies
├── 📄 Dockerfile                 # Container configuration
└── 📄 docker-compose.yml         # Multi-service deployment
```

---

## 🧩 Future Enhancements

### Planned Features
- **🌐 Multi-Language Support**: Extended language support for documentation generation
- **📊 Analytics Dashboard**: Repository documentation metrics and insights
- **🔄 CI/CD Integration**: Native GitHub Actions and GitLab CI support
- **🎨 Custom Templates**: Repository-specific documentation templates
- **📱 Mobile Documentation**: Responsive documentation generation
- **🔍 Advanced Search**: Enhanced semantic search with filtering
- **🤝 Collaboration Features**: Team-based documentation workflows
- **📈 Performance Monitoring**: Agent execution metrics and optimization

<!-- ### Roadmap
- **Q1 2024**: Enhanced agent collaboration and conflict resolution
- **Q2 2024**: Real-time documentation preview and validation
- **Q3 2024**: Multi-repository documentation aggregation
- **Q4 2024**: Advanced AI model integration and customization -->

---

## 🧑‍💼 Contributing

We welcome contributions to DocuMind! Here's how to get started:

### Development Setup
1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Install development dependencies: `pip install -r requirements-dev.txt`
4. Run tests: `python -m pytest tests/`
5. Make your changes and ensure tests pass
6. Commit your changes: `git commit -m 'Add amazing feature'`
7. Push to your branch: `git push origin feature/amazing-feature`
8. Open a Pull Request

### Contribution Guidelines
- Follow PEP 8 style guidelines
- Add tests for new functionality
- Update documentation for API changes
- Ensure all tests pass before submitting
- Use conventional commit messages

### Development Tools
- **Linting**: `flake8 packages/ services/`
- **Type Checking**: `mypy packages/ services/`
- **Testing**: `pytest tests/ --cov=packages`
- **Documentation**: `sphinx-build docs/ docs/_build/`

---

## 🪪 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---
<!-- 
## 📅 Last Updated

> **This README was auto-generated by Cursor AI on December 19, 2024** based on the current repository state and comprehensive codebase analysis.

--- -->

<!-- ## 🤝 Support

- **Documentation**: Visit `/docs` when running the server
- **Issues**: Report bugs and feature requests on GitHub Issues
- **Discussions**: Join community discussions on GitHub Discussions
- **Email**: Contact the development team at support@aivolve.com -->

<!-- --- -->

**Built with ❤️ by the Aivolve Team**

*DocuMind - Making documentation effortless through intelligent automation*