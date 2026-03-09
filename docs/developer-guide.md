# Developer & Contributing Guide

## Table of Contents

- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Development Workflow](#development-workflow)
- [Testing](#testing)
- [Code Style](#code-style)
- [Adding a New LLM Provider](#adding-a-new-llm-provider)
- [Adding a New Embedding Provider](#adding-a-new-embedding-provider)
- [Extending the Review Pipeline](#extending-the-review-pipeline)
- [Design Decisions](#design-decisions)

---

## Development Setup

### Prerequisites

- Python 3.9+
- Git

### Clone and Install

```bash
git clone <repo-url>
cd ai-pr-reviewer

python3 -m venv .venv
source .venv/bin/activate

# Install with dev dependencies
pip install -e ".[dev]"
```

This installs the package in editable mode along with testing and linting tools.

### Verify Setup

```bash
# Run tests
pytest -v

# Check linting
ruff check src/ tests/

# Verify CLI
ai-pr-reviewer --version
```

---

## Project Structure

```
ai-pr-reviewer/
├── pyproject.toml                      # Build config, dependencies, tool settings
├── .env.example                        # Environment variable template
├── .gitignore
├── README.md                           # Project overview
├── docs/
│   ├── architecture.md                 # System design & architecture
│   ├── api-reference.md                # Complete API documentation
│   ├── usage-guide.md                  # Configuration & usage instructions
│   └── developer-guide.md             # This file
├── src/
│   └── ai_pr_reviewer/
│       ├── __init__.py                 # Package init, version
│       ├── cli.py                      # Click CLI commands
│       ├── config.py                   # Pydantic Settings
│       ├── models.py                   # Shared data models
│       ├── github_client.py            # GitHub API wrapper
│       ├── code_processor.py           # Diff parser & chunker
│       ├── embedding_service.py        # Embedding model factory
│       ├── vector_store.py             # ChromaDB operations
│       ├── llm_reviewer.py             # LLM prompt & response handling
│       ├── report_generator.py         # Output formatting
│       └── workflow.py                 # LangGraph pipeline
└── tests/
    ├── __init__.py
    ├── test_code_processor.py          # Chunking & language detection tests
    ├── test_config.py                  # Settings loading tests
    ├── test_llm_reviewer.py            # JSON parsing tests
    ├── test_models.py                  # Data model tests
    └── test_report_generator.py        # Report formatting tests
```

### Key Design Principle: Separation of Concerns

Each module has a single, well-defined responsibility:

| Layer | Modules | Responsibility |
|---|---|---|
| **Interface** | `cli.py` | User interaction, argument parsing |
| **Configuration** | `config.py` | Settings management |
| **Data** | `models.py` | Shared type definitions |
| **Integration** | `github_client.py` | External GitHub API |
| **Processing** | `code_processor.py` | Code analysis logic |
| **AI** | `embedding_service.py`, `llm_reviewer.py` | ML/AI operations |
| **Storage** | `vector_store.py` | Persistence layer |
| **Output** | `report_generator.py` | Presentation layer |
| **Orchestration** | `workflow.py` | Pipeline control flow |

---

## Development Workflow

### Making Changes

1. Create a feature branch
2. Make changes in `src/ai_pr_reviewer/`
3. Add or update tests in `tests/`
4. Run `pytest -v` to verify
5. Run `ruff check src/ tests/` for linting
6. Submit a pull request

### Running a Local Test Review

```bash
# Set up a .env with valid credentials
cp .env.example .env
# Edit .env...

# Run a review
ai-pr-reviewer review 1 -v
```

---

## Testing

### Running Tests

```bash
# All tests
pytest -v

# With coverage
pytest --cov=ai_pr_reviewer --cov-report=term-missing

# Specific test file
pytest tests/test_code_processor.py -v

# Specific test
pytest tests/test_models.py::TestReviewReport::test_severity_counts -v
```

### Test Structure

Tests are organized by module and use plain pytest (no fixtures required for most tests):

| Test File | What It Tests |
|---|---|
| `test_config.py` | Settings loading from env vars, overrides |
| `test_models.py` | Model creation, defaults, computed properties |
| `test_code_processor.py` | Patch parsing, chunking, language detection, line extraction |
| `test_llm_reviewer.py` | JSON response parsing (no actual LLM calls) |
| `test_report_generator.py` | Terminal and Markdown output generation |

### Writing Tests

Tests should:
- Be self-contained (no external API calls)
- Use `unittest.mock` for external dependencies
- Follow naming convention: `test_<module>.py` → `Test<Class>` → `test_<method>`

**Example — testing a new parser method:**

```python
# tests/test_code_processor.py

class TestCodeProcessor:
    def test_new_feature(self):
        processor = CodeProcessor()
        result = processor.some_new_method(input_data)
        assert result == expected_output
```

**Example — mocking external calls:**

```python
from unittest import mock

def test_github_fetch():
    with mock.patch("ai_pr_reviewer.github_client.Github") as mock_gh:
        # Configure mock
        mock_repo = mock.MagicMock()
        mock_gh.return_value.get_repo.return_value = mock_repo
        # ... test logic
```

---

## Code Style

### Tools

- **Ruff** for linting and formatting (configured in `pyproject.toml`)
- Line length: 100 characters
- Target: Python 3.9

### Run Linting

```bash
# Check for issues
ruff check src/ tests/

# Auto-fix fixable issues
ruff check --fix src/ tests/

# Format code
ruff format src/ tests/
```

### Conventions

- Use type annotations on all public methods
- Use `Optional[X]` instead of `X | None` in Pydantic models (Python 3.9 compatibility)
- Use `from __future__ import annotations` in non-Pydantic modules for modern syntax
- Docstrings on all public classes and methods (Google style)
- Module-level docstrings describing the module's purpose
- Use `logging` module — never `print()` in library code

---

## Adding a New LLM Provider

To add support for a new LLM provider (e.g., "anthropic"):

### Step 1: Update the enum

In `config.py`:

```python
class LLMProvider(str, Enum):
    GROQ = "groq"
    OPENROUTER = "openrouter"
    OLLAMA = "ollama"
    ANTHROPIC = "anthropic"  # Add this
```

### Step 2: Add settings fields

In `config.py`, add to the `Settings` class:

```python
# Anthropic
anthropic_api_key: SecretStr = Field(default=SecretStr(""), description="Anthropic API key")
anthropic_model: str = Field(default="claude-3.5-sonnet-20241022")
```

### Step 3: Update the factory

In `llm_reviewer.py`, add a branch to `create_llm()`:

```python
if provider == LLMProvider.ANTHROPIC:
    logger.info("Using Anthropic LLM: %s", settings.anthropic_model)
    from langchain_anthropic import ChatAnthropic

    return ChatAnthropic(
        api_key=settings.anthropic_api_key.get_secret_value(),
        model=settings.anthropic_model,
        temperature=0.1,
        max_tokens=4096,
    )
```

### Step 4: Add dependency

In `pyproject.toml`:

```toml
dependencies = [
    # ... existing
    "langchain-anthropic>=0.2.0",
]
```

### Step 5: Update documentation

- Add to `.env.example`
- Update `docs/usage-guide.md` LLM Providers section
- Update `docs/api-reference.md` tables

### Step 6: Add CLI choice

In `cli.py`, update the `--provider` option:

```python
@click.option("--provider", type=click.Choice(["groq", "openrouter", "ollama", "anthropic"]))
```

---

## Adding a New Embedding Provider

Follow the same pattern:

1. Add to `EmbeddingProvider` enum in `config.py`
2. Add setting fields to `Settings`
3. Add a branch in `embedding_service.py` → `create_embedding_model()`
4. Add dependency to `pyproject.toml`
5. Update docs

---

## Extending the Review Pipeline

### Adding a New Workflow Node

To add a new step to the review pipeline (e.g., a "complexity analysis" node):

### Step 1: Define the node function

In `workflow.py`:

```python
def _analyze_complexity(state: dict[str, Any]) -> dict[str, Any]:
    """Node: Calculate code complexity metrics."""
    chunks = state.get("chunks", [])
    # ... compute metrics
    return {"complexity_metrics": metrics}
```

### Step 2: Add to the state model

In `models.py`, add the field to `ReviewState`:

```python
class ReviewState(BaseModel):
    # ... existing fields
    complexity_metrics: Optional[Dict] = None
```

### Step 3: Wire into the graph

In `workflow.py` → `build_review_graph()`:

```python
# Add node
graph.add_node("analyze_complexity", _analyze_complexity)

# Update edges: insert between process_code and embed_and_store
graph.add_conditional_edges(
    "process_code",
    _should_continue,
    {"continue": "analyze_complexity", "abort": END},
)
graph.add_conditional_edges(
    "analyze_complexity",
    _should_continue,
    {"continue": "embed_and_store", "abort": END},
)
```

### Adding a New Review Category

1. Add to `ReviewCategory` enum in `models.py`
2. Update the system prompt in `llm_reviewer.py` to include the new category
3. Add styling in `report_generator.py` if needed

---

## Design Decisions

### Why LangGraph?

LangGraph provides:
- **Explicit state management** — every node receives and returns typed state
- **Conditional routing** — error handling via graph edges, not nested try/except
- **Observability** — built-in support for LangSmith tracing
- **Extensibility** — adding new nodes is a single `add_node` + `add_edge` call

### Why ChromaDB?

- Lightweight, embeddable, pure-Python
- Persistent storage without a separate server process
- Good integration with LangChain's document model
- Per-collection isolation maps naturally to per-PR isolation

### Why Pydantic for Models?

- Runtime validation of API responses and LLM outputs
- Automatic serialization/deserialization
- Self-documenting schemas with type annotations
- `pydantic-settings` provides zero-boilerplate config management

### Why `Optional[X]` Instead of `X | None`?

Pydantic evaluates type annotations at runtime (not just import time). On Python 3.9, `X | None` syntax fails even with `from __future__ import annotations` because Pydantic calls `typing.get_type_hints()` which evaluates the annotations. Using `Optional[X]` from the `typing` module ensures compatibility.

### Why Click Instead of argparse?

- Declarative command/option definitions via decorators
- Built-in help generation
- Easy sub-command grouping (`review`, `config`)
- Integrates well with Rich for styled output
