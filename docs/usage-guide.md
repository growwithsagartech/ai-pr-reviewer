# Configuration & Usage Guide

## Table of Contents

- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [LLM Providers](#llm-providers)
- [Embedding Providers](#embedding-providers)
- [Tuning Parameters](#tuning-parameters)
- [Output Formats](#output-formats)
- [Troubleshooting](#troubleshooting)

---

## Installation

### Prerequisites

- Python 3.9 or higher
- A GitHub personal access token
- An API key for your chosen LLM provider (or a local Ollama installation)

### Install from Source

```bash
# Clone the repository
git clone <repo-url>
cd ai-pr-reviewer

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate     # macOS/Linux
# .venv\Scripts\activate      # Windows

# Install the package with dependencies
pip install -e .

# (Optional) Install development dependencies
pip install -e ".[dev]"
```

### Verify Installation

```bash
ai-pr-reviewer --version
ai-pr-reviewer --help
```

---

## Configuration

The application reads configuration from **environment variables** or a **`.env` file** in the working directory. A template is provided in `.env.example`.

### Quick Setup

```bash
cp .env.example .env
```

Edit `.env` with your values:

```dotenv
# Required
GITHUB_TOKEN=ghp_your_token_here
GITHUB_REPO=owner/repo-name

# Required: pick one LLM provider and set its key
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_your_groq_key_here
```

### Complete Configuration Reference

#### GitHub Settings

| Variable | Required | Default | Description |
|---|---|---|---|
| `GITHUB_TOKEN` | **Yes** | — | GitHub personal access token. Needs `repo` read scope. Write scope needed only for posting comments. |
| `GITHUB_REPO` | **Yes** | — | Target repository in `owner/repo` format. Can be overridden with `--repo` on the CLI. |

#### LLM Provider Settings

| Variable | Required | Default | Description |
|---|---|---|---|
| `LLM_PROVIDER` | No | `groq` | LLM provider: `groq`, `openrouter`, or `ollama`. |

**Groq:**

| Variable | Required | Default | Description |
|---|---|---|---|
| `GROQ_API_KEY` | If provider=groq | — | API key from [console.groq.com](https://console.groq.com) |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Model identifier |

**OpenRouter:**

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPENROUTER_API_KEY` | If provider=openrouter | — | API key from [openrouter.ai](https://openrouter.ai) |
| `OPENROUTER_MODEL` | No | `meta-llama/llama-3.3-70b-instruct` | Model identifier |

**Ollama:**

| Variable | Required | Default | Description |
|---|---|---|---|
| `OLLAMA_BASE_URL` | No | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | No | `llama3` | Model name (must be pulled locally) |

#### Embedding Settings

| Variable | Required | Default | Description |
|---|---|---|---|
| `EMBEDDING_PROVIDER` | No | `huggingface` | Embedding model: `huggingface` or `openai` |
| `EMBEDDING_MODEL` | No | `all-MiniLM-L6-v2` | Model name for embeddings |

#### Storage Settings

| Variable | Required | Default | Description |
|---|---|---|---|
| `CHROMA_PERSIST_DIR` | No | `./data/chroma_db` | Directory for ChromaDB vector database |

#### Review Settings

| Variable | Required | Default | Description |
|---|---|---|---|
| `MAX_FILES_PER_PR` | No | `50` | Maximum number of files to process per PR |
| `MAX_PATCH_SIZE` | No | `10000` | Maximum patch size in characters (larger files skipped) |
| `REVIEW_SEVERITY_THRESHOLD` | No | `medium` | Minimum severity to include in report |
| `POST_COMMENTS_TO_PR` | No | `false` | Automatically post review as a PR comment |

### Verify Configuration

```bash
ai-pr-reviewer config
```

This displays all current settings with secrets masked.

---

## Usage

### Basic Review

```bash
ai-pr-reviewer review <PR_NUMBER>
```

Example:
```bash
ai-pr-reviewer review 42
```

### CLI Options

```bash
ai-pr-reviewer review 42 [OPTIONS]
```

| Option | Description |
|---|---|
| `--repo owner/repo` | Override the `GITHUB_REPO` setting |
| `--provider groq\|openrouter\|ollama` | Override the `LLM_PROVIDER` setting |
| `--post-comment` | Post the review as a comment on the PR |
| `-v, --verbose` | Enable debug logging output |

### Examples

```bash
# Review PR #123 with verbose output
ai-pr-reviewer review 123 -v

# Review using a specific provider
ai-pr-reviewer review 42 --provider ollama

# Review a different repository
ai-pr-reviewer review 15 --repo myorg/other-repo

# Review and post results as a PR comment
ai-pr-reviewer review 42 --post-comment

# Combine options
ai-pr-reviewer review 42 --provider groq --post-comment -v
```

### Programmatic Usage

The package can be used as a Python library:

```python
from ai_pr_reviewer.config import get_settings
from ai_pr_reviewer.workflow import build_review_graph
from ai_pr_reviewer.report_generator import ReportGenerator

# Load settings
settings = get_settings()

# Build and run the review pipeline
graph = build_review_graph(settings)
result = graph.invoke({"pr_number": 42})

# Access the report
report = result["report"]
print(f"Found {len(report.findings)} issues")
print(f"Overall risk: {report.overall_risk.value}")

# Print to terminal
reporter = ReportGenerator()
reporter.print_report(report)

# Get GitHub markdown
markdown = reporter.format_github_comment(report)
```

---

## LLM Providers

### Groq (Recommended)

Groq provides extremely fast inference using specialized hardware. Best for quick iteration.

**Setup:**
1. Sign up at [console.groq.com](https://console.groq.com)
2. Create an API key
3. Set `GROQ_API_KEY` in your `.env`

**Available Models:**
- `llama-3.3-70b-versatile` (default, recommended)
- `llama-3.1-8b-instant` (faster, less detailed reviews)
- `mixtral-8x7b-32768` (good alternative)

### OpenRouter

OpenRouter provides access to many models through a single API, including OpenAI, Anthropic, and open-source models.

**Setup:**
1. Sign up at [openrouter.ai](https://openrouter.ai)
2. Add credits and create an API key
3. Set `OPENROUTER_API_KEY` in your `.env`

**Available Models:**
- `meta-llama/llama-3.3-70b-instruct` (default)
- `anthropic/claude-3.5-sonnet` (strong reasoning)
- `google/gemini-pro` (good value)

### Ollama (Local / Air-Gapped)

Ollama runs models locally on your machine. No API key needed; no data leaves your network.

**Setup:**
1. Install from [ollama.ai](https://ollama.ai)
2. Pull a model:
   ```bash
   ollama pull llama3
   ```
3. Set `LLM_PROVIDER=ollama` in your `.env`

**Notes:**
- Requires significant RAM (8GB+ for 7B models, 32GB+ for 70B)
- Slower than cloud providers but fully private
- Good for sensitive codebases

---

## Embedding Providers

### HuggingFace (Default)

Uses `sentence-transformers` models locally. No API key required, runs entirely on CPU.

**Default Model:** `all-MiniLM-L6-v2`
- Fast and lightweight
- Good quality for code similarity
- ~80MB download on first run

**Alternative Models:**
- `all-mpnet-base-v2` — Higher quality, larger
- `multi-qa-MiniLM-L6-cos-v1` — Optimized for search
- `codeBERTa-small-v1` — Specialized for code

### OpenAI

Uses OpenAI's embedding API. Requires `OPENAI_API_KEY` as an environment variable.

Set `EMBEDDING_PROVIDER=openai` to use.

---

## Tuning Parameters

### Handling Large PRs

For PRs with many files or very large diffs:

```dotenv
# Increase file limit
MAX_FILES_PER_PR=100

# Increase patch size limit (characters)
MAX_PATCH_SIZE=20000
```

> **Warning:** Very large patches may exceed LLM context windows and increase review time/cost.

### Chunk Size

The code processor splits patches into chunks of `2000` characters with `200` character overlap. These are currently configured as constants in `code_processor.py`. To customize for your use case:

```python
from ai_pr_reviewer.code_processor import CodeProcessor

processor = CodeProcessor(chunk_size=3000, chunk_overlap=300)
```

### Vector Search Results

The number of context chunks retrieved from the vector store defaults to `k=5`. This balances relevance with LLM context usage.

---

## Output Formats

### Terminal Output

The CLI produces Rich-formatted output including:

```
╭──────────── AI PR Review Report ────────────╮
│ PR #42: Add caching layer                   │
│ Risk: 🟠 HIGH  |  Findings: 3  |  12.5s    │
╰─────────────────────────────────────────────╯

Summary: Reviewed 5 file(s) with 3 finding(s).

┌───┬──────────┬──────────────┬──────────────────┬──────────────┐
│ # │ Severity │ Category     │ Title            │ File         │
├───┼──────────┼──────────────┼──────────────────┼──────────────┤
│ 1 │ 🟠 high  │ security     │ SQL Injection    │ src/db.py    │
│ 2 │ 🟡 medium│ architecture │ Tight Coupling   │ src/svc.py   │
│ 3 │ 🟢 low   │ code_quality │ Missing Docstr.  │ src/util.py  │
└───┴──────────┴──────────────┴──────────────────┴──────────────┘
```

### GitHub Comment

When `--post-comment` is used, a Markdown comment is posted to the PR:

```markdown
## 🤖 AI PR Review Report

**PR:** #42 – Add caching layer
**Overall Risk:** 🟠 HIGH
**Findings:** 3 (🔴 0 · 🟠 1 · 🟡 1 · 🟢 1)

---

### Summary
Reviewed 5 file(s) with 3 finding(s).

### Findings
#### 1. 🟠 [HIGH] SQL Injection Risk
**Category:** security
**Description:** User input concatenated directly into SQL query.
**Location:** `src/db.py` (lines 15-20)
**💡 Suggestion:** Use parameterized queries.
```

---

## Troubleshooting

### Common Issues

**"Configuration error: ... GITHUB_TOKEN ..."**
- Ensure you have a `.env` file or the `GITHUB_TOKEN` environment variable set.
- Run `ai-pr-reviewer config` to verify.

**"Failed to fetch PR #N"**
- Check that the PR number exists in the specified repository.
- Verify your GitHub token has read access to the repository.
- Check the `GITHUB_REPO` value is in `owner/repo` format.

**"Failed to post comment"**
- Your GitHub token needs write access (Issues or PRs) to the repository.

**LLM timeout or connection error**
- For Groq/OpenRouter: check your API key and network connection.
- For Ollama: ensure the server is running (`ollama serve`).

**"No JSON array found in LLM response"**
- The LLM response couldn't be parsed. Try a different model or provider.
- Use `--verbose` to see the raw LLM response for debugging.

**Large PR taking too long**
- Reduce `MAX_FILES_PER_PR` or `MAX_PATCH_SIZE`.
- Use a faster provider (Groq) or smaller model.

### Debug Mode

Use `-v` / `--verbose` for detailed logging:

```bash
ai-pr-reviewer review 42 -v
```

This shows:
- GitHub API calls and response sizes
- Chunk processing details
- Embedding generation progress
- LLM prompt size and response
- Timing for each pipeline stage
