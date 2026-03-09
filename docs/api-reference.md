# API Reference

This document provides a detailed reference for all public classes, methods, and functions in the AI PR Reviewer package.

---

## Table of Contents

- [Configuration (`config.py`)](#configuration)
- [Data Models (`models.py`)](#data-models)
- [GitHub Client (`github_client.py`)](#github-client)
- [Code Processor (`code_processor.py`)](#code-processor)
- [Embedding Service (`embedding_service.py`)](#embedding-service)
- [Vector Store (`vector_store.py`)](#vector-store)
- [LLM Reviewer (`llm_reviewer.py`)](#llm-reviewer)
- [Report Generator (`report_generator.py`)](#report-generator)
- [Workflow (`workflow.py`)](#workflow)
- [CLI (`cli.py`)](#cli)

---

## Configuration

**Module:** `ai_pr_reviewer.config`

### Enums

#### `LLMProvider`
Supported LLM inference providers.

| Value | Description |
|---|---|
| `GROQ` | Groq cloud inference (fast, recommended) |
| `OPENROUTER` | OpenRouter multi-model gateway |
| `OLLAMA` | Local Ollama server |

#### `EmbeddingProvider`
Supported embedding providers.

| Value | Description |
|---|---|
| `HUGGINGFACE` | Local sentence-transformers (default, no API key needed) |
| `OPENAI` | OpenAI embedding API |

#### `SeverityThreshold`
Minimum severity level for filtering findings.

| Value |
|---|
| `LOW` |
| `MEDIUM` |
| `HIGH` |
| `CRITICAL` |

### `Settings`

**Inherits:** `pydantic_settings.BaseSettings`

Application settings loaded from environment variables or `.env` file.

| Field | Type | Default | Description |
|---|---|---|---|
| `github_token` | `SecretStr` | *required* | GitHub personal access token |
| `github_repo` | `str` | *required* | Repository in `owner/repo` format |
| `llm_provider` | `LLMProvider` | `groq` | LLM inference provider |
| `groq_api_key` | `SecretStr` | `""` | Groq API key |
| `groq_model` | `str` | `llama-3.3-70b-versatile` | Groq model name |
| `openrouter_api_key` | `SecretStr` | `""` | OpenRouter API key |
| `openrouter_model` | `str` | `meta-llama/llama-3.3-70b-instruct` | OpenRouter model |
| `ollama_base_url` | `str` | `http://localhost:11434` | Ollama server URL |
| `ollama_model` | `str` | `llama3` | Ollama model name |
| `embedding_provider` | `EmbeddingProvider` | `huggingface` | Embedding provider |
| `embedding_model` | `str` | `all-MiniLM-L6-v2` | Embedding model name |
| `chroma_persist_dir` | `Path` | `./data/chroma_db` | ChromaDB persistence directory |
| `max_files_per_pr` | `int` | `50` | Maximum files to process per PR |
| `max_patch_size` | `int` | `10000` | Maximum patch size in characters |
| `review_severity_threshold` | `SeverityThreshold` | `medium` | Minimum severity to report |
| `post_comments_to_pr` | `bool` | `false` | Auto-post review as PR comment |

### `get_settings(**overrides) → Settings`

Factory function that creates a `Settings` instance with optional keyword overrides.

```python
from ai_pr_reviewer.config import get_settings

settings = get_settings(llm_provider="ollama", max_files_per_pr=20)
```

---

## Data Models

**Module:** `ai_pr_reviewer.models`

### `PRFile`

Represents a single file changed in a pull request.

| Field | Type | Default | Description |
|---|---|---|---|
| `filename` | `str` | *required* | Path of the file |
| `status` | `str` | *required* | Change status: `added`, `removed`, `modified`, `renamed` |
| `additions` | `int` | `0` | Lines added |
| `deletions` | `int` | `0` | Lines deleted |
| `changes` | `int` | `0` | Total lines changed |
| `patch` | `Optional[str]` | `None` | Unified diff patch content |
| `previous_filename` | `Optional[str]` | `None` | Original filename (for renames) |

### `PullRequest`

Represents a pull request with metadata and changed files.

| Field | Type | Default | Description |
|---|---|---|---|
| `number` | `int` | *required* | PR number |
| `title` | `str` | *required* | PR title |
| `body` | `Optional[str]` | `None` | PR description |
| `author` | `str` | *required* | Author's GitHub login |
| `base_branch` | `str` | *required* | Target branch |
| `head_branch` | `str` | *required* | Source branch |
| `created_at` | `Optional[datetime]` | `None` | Creation timestamp |
| `files` | `List[PRFile]` | `[]` | Changed files |
| `url` | `str` | `""` | HTML URL of the PR |

### `CodeChunk`

A chunk of code extracted from a PR patch, suitable for embedding.

| Field | Type | Default | Description |
|---|---|---|---|
| `chunk_id` | `str` | *required* | Deterministic SHA-256 based identifier |
| `filename` | `str` | *required* | Source file path |
| `language` | `str` | *required* | Detected programming language |
| `content` | `str` | *required* | Code text content |
| `start_line` | `Optional[int]` | `None` | Starting line number |
| `end_line` | `Optional[int]` | `None` | Ending line number |
| `change_type` | `str` | `"modified"` | Type of change |
| `metadata` | `Dict` | `{}` | Additional metadata (hunk index, etc.) |

### `Severity`

Enum for finding severity levels.

| Value | Description |
|---|---|
| `LOW` | Minor suggestion, no risk |
| `MEDIUM` | Worth addressing, some risk |
| `HIGH` | Significant risk, should be fixed |
| `CRITICAL` | Blocking issue, must be fixed |

### `ReviewCategory`

Enum for finding categories.

| Value | Description |
|---|---|
| `ARCHITECTURE` | Design patterns, SOLID, coupling |
| `SECURITY` | Vulnerabilities, auth, data exposure |
| `PERFORMANCE` | Complexity, queries, memory |
| `SCALABILITY` | Bottlenecks, stateful design |
| `MAINTAINABILITY` | Clarity, naming, documentation |
| `CODE_QUALITY` | Error handling, edge cases |
| `BEST_PRACTICES` | Idioms, conventions |

### `ReviewFinding`

A single review finding identified by the LLM.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str` | *required* | Concise finding title |
| `description` | `str` | *required* | Detailed description |
| `severity` | `Severity` | *required* | Severity level |
| `category` | `ReviewCategory` | *required* | Finding category |
| `filename` | `Optional[str]` | `None` | Affected file |
| `line_range` | `Optional[str]` | `None` | Affected line range (e.g., `"10-25"`) |
| `suggestion` | `Optional[str]` | `None` | Improvement suggestion |
| `code_snippet` | `Optional[str]` | `None` | Example fix snippet |

### `ReviewReport`

Complete review report for a pull request.

| Field | Type | Default | Description |
|---|---|---|---|
| `pr_number` | `int` | *required* | PR number |
| `pr_title` | `str` | *required* | PR title |
| `pr_url` | `str` | `""` | PR URL |
| `summary` | `str` | *required* | Human-readable summary |
| `findings` | `List[ReviewFinding]` | `[]` | All findings |
| `overall_risk` | `Severity` | `LOW` | Highest severity across findings |
| `reviewed_files` | `List[str]` | `[]` | Files that were reviewed |
| `skipped_files` | `List[str]` | `[]` | Files skipped (binary/too large) |
| `timestamp` | `datetime` | *now* | Report generation time |
| `review_duration_seconds` | `float` | `0.0` | Total review wall-clock time |

**Properties:**

| Property | Returns | Description |
|---|---|---|
| `critical_count` | `int` | Number of CRITICAL findings |
| `high_count` | `int` | Number of HIGH findings |
| `medium_count` | `int` | Number of MEDIUM findings |
| `low_count` | `int` | Number of LOW findings |

### `ReviewState`

State object passed through the LangGraph workflow.

| Field | Type | Default | Description |
|---|---|---|---|
| `pr_number` | `int` | *required* | PR to review |
| `pull_request` | `Optional[PullRequest]` | `None` | Fetched PR data |
| `files` | `List[PRFile]` | `[]` | Changed files |
| `chunks` | `List[CodeChunk]` | `[]` | Processed code chunks |
| `context_chunks` | `List[CodeChunk]` | `[]` | Retrieved context chunks |
| `findings` | `List[ReviewFinding]` | `[]` | LLM review findings |
| `report` | `Optional[ReviewReport]` | `None` | Final report |
| `errors` | `List[str]` | `[]` | Accumulated error messages |
| `start_time` | `float` | `0.0` | Pipeline start timestamp |

---

## GitHub Client

**Module:** `ai_pr_reviewer.github_client`

### `GitHubClient`

```python
class GitHubClient(settings: Settings)
```

Wraps PyGithub to fetch PR metadata and file patches.

#### `fetch_pull_request(pr_number: int) → PullRequest`

Fetches pull request metadata and changed files from GitHub.

- **Parameters:** `pr_number` — The pull request number.
- **Returns:** `PullRequest` model with `files` populated.
- **Raises:** `GithubException` if the PR cannot be found or the API call fails.

Respects `max_files_per_pr` and `max_patch_size` from settings — files exceeding these limits are skipped with a log warning.

#### `post_review_comment(pr_number: int, body: str) → None`

Posts a review comment on a pull request.

- **Parameters:**
  - `pr_number` — PR number.
  - `body` — Markdown-formatted comment body.
- **Raises:** `GithubException` on API failure.

---

## Code Processor

**Module:** `ai_pr_reviewer.code_processor`

### Constants

| Constant | Default | Description |
|---|---|---|
| `DEFAULT_CHUNK_SIZE` | `2000` | Maximum characters per chunk |
| `DEFAULT_CHUNK_OVERLAP` | `200` | Character overlap between chunks |
| `EXTENSION_LANGUAGE_MAP` | dict | Maps 30+ file extensions to language names |

### `CodeProcessor`

```python
class CodeProcessor(chunk_size: int = 2000, chunk_overlap: int = 200)
```

Parses PR file patches and produces code chunks.

#### `process_files(files: list[PRFile]) → list[CodeChunk]`

Convert a list of PR files into code chunks. Files without patches (binary files, empty changes) are silently skipped.

- **Parameters:** `files` — List of PR files.
- **Returns:** List of code chunks with language tags and metadata.

#### Internal Methods

| Method | Description |
|---|---|
| `_chunk_file(pr_file)` | Split a single file's patch into chunks |
| `_parse_hunks(patch)` | Parse unified diff into discrete hunks |
| `_split_text(text)` | Split text into overlapping sub-chunks |
| `_detect_language(filename)` | Detect language from file extension |
| `_make_id(filename, hunk_idx, sub_idx)` | Generate deterministic chunk ID (SHA-256) |
| `_extract_line_number(hunk_header)` | Extract start line from `@@` header |

**Supported Languages:** Python, JavaScript, TypeScript, Java, Go, Rust, Ruby, PHP, C#, C/C++, Swift, Kotlin, Scala, SQL, Shell, YAML, JSON, XML, HTML, CSS, SCSS, Markdown, Terraform, Dockerfile.

---

## Embedding Service

**Module:** `ai_pr_reviewer.embedding_service`

### `create_embedding_model(settings: Settings) → Embeddings`

Factory function that returns the appropriate LangChain embedding model.

| Provider | Class | Notes |
|---|---|---|
| `huggingface` | `HuggingFaceEmbeddings` | Runs locally on CPU, uses `sentence-transformers` |
| `openai` | `OpenAIEmbeddings` | Requires `OPENAI_API_KEY` env var |

```python
from ai_pr_reviewer.embedding_service import create_embedding_model

embeddings = create_embedding_model(settings)
vectors = embeddings.embed_documents(["some code snippet"])
```

---

## Vector Store

**Module:** `ai_pr_reviewer.vector_store`

### `VectorStore`

```python
class VectorStore(settings: Settings, embeddings: Embeddings)
```

Manages a ChromaDB vector database for code chunk storage and retrieval. Creates per-PR collections to isolate data.

#### `store_chunks(chunks: list[CodeChunk], pr_number: int) → Chroma`

Embed and store code chunks in ChromaDB.

- **Parameters:**
  - `chunks` — Code chunks to store.
  - `pr_number` — PR number (used as collection name: `pr_{number}`).
- **Returns:** The `Chroma` vector store instance.

Each document's metadata includes: `chunk_id`, `filename`, `language`, `change_type`, `start_line`, `end_line`.

#### `retrieve_context(query: str, pr_number: int, k: int = 5) → list[CodeChunk]`

Retrieve the most relevant code chunks for a given query using similarity search.

- **Parameters:**
  - `query` — Natural-language query.
  - `pr_number` — PR collection to search.
  - `k` — Number of results (default: 5).
- **Returns:** List of `CodeChunk` models, ranked by relevance.

#### `cleanup(pr_number: int) → None`

Delete the ChromaDB collection for a PR to free storage.

---

## LLM Reviewer

**Module:** `ai_pr_reviewer.llm_reviewer`

### `create_llm(settings: Settings) → BaseChatModel`

Factory that creates the appropriate LangChain chat model.

| Provider | Class | Config |
|---|---|---|
| `groq` | `ChatGroq` | Uses `groq_api_key`, `groq_model` |
| `openrouter` | `ChatOpenAI` | Uses `openrouter_api_key`, `openrouter_model` with OpenRouter base URL |
| `ollama` | `ChatOllama` | Uses `ollama_base_url`, `ollama_model` |

All providers use `temperature=0.1` for deterministic results and `max_tokens=4096`.

### `LLMReviewer`

```python
class LLMReviewer(llm: BaseChatModel)
```

Uses an LLM to generate architectural review findings from code chunks.

#### `review(pull_request, chunks, context_chunks=None) → list[ReviewFinding]`

Analyze code chunks and return structured findings.

- **Parameters:**
  - `pull_request` — PR metadata for context.
  - `chunks` — Primary code chunks from the diff.
  - `context_chunks` — Additional relevant chunks from vector store (optional).
- **Returns:** List of `ReviewFinding` objects.

**Prompt Structure:**

The system prompt instructs the LLM to act as a senior software architect and review across 7 categories. The user prompt includes:
1. PR metadata (title, author, branch, description)
2. Code changes with language-tagged fenced code blocks
3. Related context chunks (if available)

The LLM responds with a JSON array of findings, which is parsed and validated.

#### `_parse_findings(raw: str) → list[ReviewFinding]` (static)

Parses the LLM's text response into structured findings. Handles:
- Clean JSON arrays
- JSON inside markdown code blocks (`` ```json ``)
- Single objects (wraps in array)
- Malformed responses (logs warning, returns empty or partial results)

---

## Report Generator

**Module:** `ai_pr_reviewer.report_generator`

### `ReportGenerator`

```python
class ReportGenerator()
```

Formats a `ReviewReport` for terminal display or GitHub PR comments.

#### `print_report(report: ReviewReport) → None`

Render a Rich-formatted report to the terminal. Includes:
- Header panel with PR info, risk badge, finding count, duration
- Summary paragraph
- Findings summary table (severity, category, title, file)
- Detailed findings with descriptions, suggestions, and code snippets
- File statistics (reviewed/skipped counts)

#### `format_github_comment(report: ReviewReport) → str`

Format the review report as a GitHub-flavored Markdown comment. Returns a string ready to be posted via `GitHubClient.post_review_comment()`.

Includes: header, severity counts, summary, detailed findings with code blocks, and a footer with timestamp.

---

## Workflow

**Module:** `ai_pr_reviewer.workflow`

### `build_review_graph(settings: Settings) → CompiledStateGraph`

Constructs and compiles the LangGraph workflow for PR review.

- **Parameters:** `settings` — Application settings.
- **Returns:** A compiled `StateGraph` ready to be invoked.

**Usage:**

```python
from ai_pr_reviewer.config import get_settings
from ai_pr_reviewer.workflow import build_review_graph

settings = get_settings()
graph = build_review_graph(settings)
result = graph.invoke({"pr_number": 42})

report = result.get("report")   # ReviewReport or None
errors = result.get("errors")   # list[str] or []
```

### Workflow Nodes

| Node | Function | Input | Output |
|---|---|---|---|
| `fetch_pr` | `_fetch_pr` | `pr_number` | `pull_request`, `files`, `start_time` |
| `process_code` | `_process_code` | `files` | `chunks` |
| `embed_and_store` | `_embed_and_store` | `chunks`, `pr_number` | `context_chunks` |
| `llm_review` | `_llm_review` | `pull_request`, `chunks`, `context_chunks` | `findings` |
| `generate_report` | `_generate_report` | `pull_request`, `findings`, `files` | `report` |

---

## CLI

**Module:** `ai_pr_reviewer.cli`

### Commands

#### `ai-pr-reviewer review PR_NUMBER`

Review a pull request by number.

| Option | Type | Default | Description |
|---|---|---|---|
| `--repo` | `str` | from `.env` | GitHub repo (overrides `GITHUB_REPO`) |
| `--post-comment` | flag | `false` | Post review as a PR comment |
| `-v, --verbose` | flag | `false` | Enable debug logging |
| `--provider` | choice | from `.env` | LLM provider: `groq`, `openrouter`, `ollama` |

**Examples:**

```bash
ai-pr-reviewer review 42
ai-pr-reviewer review 42 --provider groq --verbose
ai-pr-reviewer review 42 --post-comment --repo owner/repo
```

#### `ai-pr-reviewer config`

Display current configuration (with secrets masked).

#### `ai-pr-reviewer --version`

Show the package version.
