# DocuMind

## Overview

DocuMind is a modular and scalable system designed to automate documentation workflows for repositories. It integrates with GitHub/GitLab to process repository events, trigger specific workflows, and update documentation dynamically. The system leverages serverless functions, Pub/Sub messaging, and specialized agents to handle various tasks such as README updates, architecture documentation, and test case generation.

---

## Getting Started

## Agentic Framework Api Doc

- visit /docs to see agentic api docs

### Prerequisites

- Python 3.8+
- `pip` for managing Python dependencies
- Google Cloud SDK (for Pub/Sub integration)
- Docker (for containerizing services)

### Installation

1. Clone the repository:

   ```bash
   git clone https://gitlab.com/aivolve1/DocuMind.git
   cd DocuMind
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Set up your environment variables:

   - Create a `.env` file in the root directory.
   - Add the necessary environment variables for your GitHub/GitLab integration and Pub/Sub configuration.

4. Configure your `documind.yml` file:
   - Define repository-specific configurations, including triggers and features.

---

## Project Structure

This is the recommended production project structure. It is designed to be modular, scalable, and compatible with Agent Development Kits (ADKs).

```bash
documind/
├── .github/
│   └── workflows/              # CI/CD pipelines (e.g., GitHub Actions)
├── infrastructure/
│   └── terraform/              # Infrastructure as Code (GCP resources)
├── packages/                   # Shared, reusable libraries
│   ├── common/                 # Shared data models (e.g., AST Patch object), logging configs
│   ├── git_clients/            # The adapter for GitHub/GitLab APIs
│   ├── llm_clients/            # A dedicated client for interacting with the Gemini API
│   ├── parsers/                # Language-specific AST Parsers (parser_js.py, parser_py.py)
│   └── patchers/               # Language-specific AST Patchers (patcher_js.py, patcher_py.py)
├── services/                   # Individual, deployable units of our system
│   ├── webhook_listener/       # Code for the simple serverless function trigger
│   │   └── main.py             # Processes incoming Pub/Sub messages
│   └── agent_core/             # The main application to be containerized
│       ├── main.py             # Service entry point
│       ├── dispatcher.py       # The Rule-Based Dispatcher logic
│       ├── context_fetcher.py  # The Context Fetcher logic
│       ├── consolidation.py    # The Consolidation Function
│       ├── file_updater.py     # The File Updater Tool (Orchestrator)
│       └── agents/             # The specialist agents
│           ├── base_agent.py   # Abstract base class for agents
│           ├── readme_agent.py
│           ├── testcase_agent.py
│           └── architecture_agent.py
├── tests/                      # All unit and integration tests
├── scripts/                    # Utility scripts for development/testing
├── Dockerfile                  # To containerize the `agent_core` service
└── documind.yml                # The example configuration file
```

---

## Key Components

### `webhook_listener`

- **Purpose**: Listens for Pub/Sub messages triggered by repository events.
- **Functionality**:
  - Processes `push` and `tag` events.
  - Validates events against the `documind.yml` configuration.
  - Triggers the appropriate dispatcher in the `agent_core` service.

### `agent_core`

- **Purpose**: The core service responsible for orchestrating workflows.
- **Key Modules**:
  - `dispatcher.py`: Routes events to the appropriate agents.
  - `context_fetcher.py`: Fetches the necessary context for processing events.
  - `file_updater.py`: Updates repository files based on agent outputs.
  - `agents/`: Specialized agents for handling specific documentation tasks.

### `repo_config`

- **Purpose**: Converts the `documind.yml` configuration file into an object for easy use across services.
- **Features**:
  - Parses repository-specific triggers and features.
  - Transforms `features` into `agents` for downstream processing.

---

## Workflow

1. **Event Trigger**:

   - A GitHub/GitLab event (e.g., `push`, `tag`) triggers a cloud function.
   - The cloud function validates the event and pushes it to a Pub/Sub topic.

2. **Message Processing**:

   - The `webhook_listener` subscribes to the Pub/Sub topic and processes the message.
   - The event type is identified, and the appropriate dispatcher is triggered.

3. **Agent Execution**:

   - The `dispatcher` routes the event to the relevant agents.
   - Agents process the event and generate outputs (e.g., updated README, architecture diagrams).

4. **File Updates**:
   - The `file_updater` applies the changes to the repository.

---

## Example `documind.yml`

```yaml
# Configuration for the DocuMind agent
version: 1.0
monitor_branch: main

# Defines the specific triggers for DocuMind's workflows
triggers:
  pr_label: "documind-review"
  baseline_commit: "documind:generate-baseline"

# Defines which documentation features are active for this repository.
features:
  readme:
    state: on
    added_prompt: "Focus more on the introduction and usage examples."
  architecture:
    state: on
    added_prompt: "Provide detailed architecture diagrams."
  test_cases:
    state: on
    added_prompt: "Include edge cases and performance tests."
  swagger:
    state: off
    added_prompt: ""
```

---

## Contributing

We welcome contributions to DocuMind! To get started:

1. Fork the repository.
2. Create a new branch for your feature or bug fix.
3. Submit a pull request with a detailed description of your changes.

---

## Authors and Acknowledgments

- **Contributors**: Akshat Soni, Atharva Lonhari, Manav Pandya and Kaushal Prajapati

---

## Project Status

DocuMind is actively maintained and under development. New features and improvements are added regularly.
