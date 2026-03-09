# 🤖 AI PR Reviewer

Automated, architect-level pull request review powered by LLMs, LangChain, LangGraph, and ChromaDB.

## Overview

AI PR Reviewer analyses GitHub pull requests and provides structured feedback covering:

- **Architecture** – design patterns, SOLID violations, coupling issues
- **Security** – injection risks, data exposure, auth concerns
- **Performance** – algorithmic complexity, N+1 queries, memory issues
- **Scalability** – bottlenecks, stateful design, resource contention
- **Maintainability** – clarity, naming, documentation, technical debt
- **Code Quality** – error handling, edge cases, type safety
- **Best Practices** – language idioms, framework conventions

## Architecture

```
GitHub PR → Code Extraction → Chunking → Embedding → Vector DB
                                                        ↓
                               Report ← LLM Review ← Context Retrieval
```

The system uses a **LangGraph** state-machine workflow with five nodes:

1. **fetch_pr** – pulls PR metadata and file diffs from GitHub
2. **process_code** – parses patches into semantic chunks
3. **embed_and_store** – generates embeddings and stores in ChromaDB
4. **llm_review** – sends code + context to the LLM for review
5. **generate_report** – assembles findings into a structured report

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.9+ |
| Orchestration | LangGraph |
| LLM Framework | LangChain |
| Vector Database | ChromaDB |
| Embeddings | HuggingFace sentence-transformers |
| LLM Providers | Groq, OpenRouter, Ollama |
| GitHub Integration | PyGithub |
| CLI | Click + Rich |

## Quick Start

### 1. Install

```bash
# Clone the repository
git clone <repo-url> && cd ai-pr-reviewer

# Create virtual environment
python3 -m venv .venv && source .venv/bin/activate

# Install the package
pip install -e ".[dev]"
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your GitHub token, LLM API key, etc.
```

Required environment variables:

| Variable | Description |
|---|---|
| `GITHUB_TOKEN` | GitHub personal access token |
| `GITHUB_REPO` | Repository in `owner/repo` format |
| `LLM_PROVIDER` | `groq`, `openrouter`, or `ollama` |
| `GROQ_API_KEY` | API key (if using Groq) |

### 3. Review a PR

```bash
# Basic review
ai-pr-reviewer review 42

# With options
ai-pr-reviewer review 42 --provider groq --verbose

# Post results as a PR comment
ai-pr-reviewer review 42 --post-comment

# Override repository
ai-pr-reviewer review 42 --repo owner/other-repo
```

### 4. Check Configuration

```bash
ai-pr-reviewer config
```

## Project Structure

```
ai-pr-reviewer/
├── pyproject.toml                 # Project metadata & dependencies
├── .env.example                   # Configuration template
├── src/
│   └── ai_pr_reviewer/
│       ├── __init__.py
│       ├── cli.py                 # Click CLI entry point
│       ├── config.py              # Pydantic settings
│       ├── models.py              # Data models (PR, chunks, findings)
│       ├── github_client.py       # GitHub API integration
│       ├── code_processor.py      # Patch parsing & chunking
│       ├── embedding_service.py   # Embedding model factory
│       ├── vector_store.py        # ChromaDB operations
│       ├── llm_reviewer.py        # LLM review engine
│       ├── report_generator.py    # Terminal & Markdown output
│       └── workflow.py            # LangGraph pipeline
└── tests/
    ├── test_code_processor.py
    ├── test_config.py
    ├── test_llm_reviewer.py
    ├── test_models.py
    └── test_report_generator.py
```

## Documentation

Detailed documentation is available in the `docs/` directory:

| Document | Description |
|---|---|
| [Architecture & Design](docs/architecture.md) | System overview, component design, data flow, LangGraph pipeline, security & scalability |
| [API Reference](docs/api-reference.md) | Complete reference for all classes, methods, and functions |
| [Usage Guide](docs/usage-guide.md) | Installation, configuration, CLI usage, LLM/embedding provider setup, troubleshooting |
| [Developer Guide](docs/developer-guide.md) | Dev setup, testing, code style, extending the pipeline, design decisions |

## Running Tests

```bash
# All tests
pytest -v

# With coverage
pytest --cov=ai_pr_reviewer --cov-report=term-missing
```

## LLM Providers

### Groq (default, recommended)
Fast inference with Llama models. Get an API key at [console.groq.com](https://console.groq.com).

### OpenRouter
Access to many models via a single API. See [openrouter.ai](https://openrouter.ai).

### Ollama
Run models locally. Install from [ollama.ai](https://ollama.ai) and pull a model:
```bash
ollama pull llama3
```

## Security

- API keys are stored as `SecretStr`, never logged or printed in plaintext
- GitHub token scopes should be limited to repository read access
- Code patches are size-limited before being sent to external LLM providers
- ChromaDB data is stored locally and isolated per PR
- Ollama option enables fully air-gapped operation

## License

MIT
