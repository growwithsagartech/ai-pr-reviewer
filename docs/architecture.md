# Architecture & Design Document

## 1. System Overview

The AI PR Reviewer is an automated code review system that analyses GitHub pull request changes and generates architect-level feedback using a Large Language Model (LLM) pipeline. It identifies design issues, security vulnerabilities, performance risks, and maintainability concerns — providing structured, actionable findings.

The system follows a **pipeline architecture** orchestrated by [LangGraph](https://github.com/langchain-ai/langgraph), with each stage performing a discrete responsibility: data extraction, processing, embedding, review, and report generation.

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          CLI (click)                                │
│                      ai-pr-reviewer review 42                       │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    LangGraph State Machine                          │
│                                                                     │
│  ┌──────────┐   ┌──────────────┐   ┌───────────────┐               │
│  │ fetch_pr  │──▶│ process_code │──▶│embed_and_store│               │
│  └──────────┘   └──────────────┘   └───────┬───────┘               │
│                                            │                        │
│                                            ▼                        │
│                ┌─────────────────┐   ┌────────────┐                 │
│                │ generate_report │◀──│ llm_review  │                │
│                └────────┬────────┘   └────────────┘                 │
│                         │                                           │
│              ┌──────────┴──────────┐                                │
│              ▼                     ▼                                │
│        Terminal Output      GitHub PR Comment                       │
└─────────────────────────────────────────────────────────────────────┘
```

Each node has a **conditional error edge** — if any node encounters an error, the workflow aborts early and surfaces the error to the user rather than propagating bad data downstream.

---

## 3. Component Design

### 3.1 Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         ai_pr_reviewer                          │
│                                                                 │
│  ┌────────────┐  ┌────────────────┐  ┌───────────────────────┐  │
│  │   cli.py   │  │   config.py    │  │      models.py        │  │
│  │ (Click CLI)│  │(Pydantic Conf) │  │  (Data Models)        │  │
│  └─────┬──────┘  └───────┬────────┘  └───────────────────────┘  │
│        │                 │                                       │
│  ┌─────▼─────────────────▼──────────────────────────────────┐   │
│  │                    workflow.py                            │   │
│  │              (LangGraph State Machine)                    │   │
│  └──┬──────────┬──────────┬──────────┬──────────┬───────────┘   │
│     │          │          │          │          │                │
│  ┌──▼───┐  ┌──▼────┐  ┌──▼────┐  ┌──▼────┐  ┌─▼──────────┐    │
│  │GitHub │  │ Code  │  │Embed- │  │Vector │  │  LLM       │    │
│  │Client │  │Proces-│  │ding   │  │Store  │  │ Reviewer   │    │
│  │       │  │sor    │  │Service│  │       │  │            │    │
│  └───────┘  └───────┘  └───────┘  └───────┘  └────────────┘    │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │              report_generator.py                        │    │
│  │       (Rich Terminal + GitHub Markdown output)          │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

### 3.2 Component Descriptions

| Component | Source File | Responsibility |
|---|---|---|
| **CLI** | `cli.py` | Click-based command-line interface. Parses arguments, loads settings, initiates the workflow, and displays results. |
| **Config** | `config.py` | Pydantic-settings based configuration. Reads from environment variables and `.env` files. Validates all settings at startup. |
| **Models** | `models.py` | Pydantic data models shared across all components: `PullRequest`, `PRFile`, `CodeChunk`, `ReviewFinding`, `ReviewReport`, `ReviewState`. |
| **GitHub Client** | `github_client.py` | Wraps PyGithub to fetch PR metadata, file diffs, and post review comments. Respects max file count and patch size limits. |
| **Code Processor** | `code_processor.py` | Parses unified diff patches into semantic code chunks. Supports language detection for 30+ file types. Splits large patches with configurable overlap. |
| **Embedding Service** | `embedding_service.py` | Factory that creates the appropriate embedding model (HuggingFace sentence-transformers or OpenAI). |
| **Vector Store** | `vector_store.py` | ChromaDB-backed storage. Creates per-PR collections, stores document embeddings, and performs similarity search for context retrieval. |
| **LLM Reviewer** | `llm_reviewer.py` | Constructs the review prompt from PR metadata + code chunks + contextual chunks. Sends to the LLM and parses the structured JSON response into `ReviewFinding` objects. |
| **Report Generator** | `report_generator.py` | Formats review findings for two outputs: Rich-formatted terminal display and GitHub-flavored Markdown for PR comments. |
| **Workflow** | `workflow.py` | LangGraph `StateGraph` that wires all components into a five-node pipeline with conditional error-abort edges. |

---

## 4. Data Flow

```
Step 1: User invokes `ai-pr-reviewer review <PR_NUMBER>`
            │
Step 2: CLI loads Settings, builds the LangGraph pipeline
            │
Step 3: fetch_pr ─── GitHub API ──▶ PullRequest + list[PRFile]
            │
Step 4: process_code ──▶ list[CodeChunk]  (parsed patches, language-tagged)
            │
Step 5: embed_and_store ──▶ ChromaDB  (embeddings stored)
         │                    │
         │               similarity_search() ──▶ list[CodeChunk] (context)
         │
Step 6: llm_review ──▶ LLM API call  ──▶ list[ReviewFinding]
            │
Step 7: generate_report ──▶ ReviewReport
            │
Step 8: CLI displays report (Rich terminal) and optionally posts to GitHub
```

### State Object

The entire pipeline passes a single `dict` state through all nodes. Key fields:

| Field | Type | Set By |
|---|---|---|
| `pr_number` | `int` | User input |
| `pull_request` | `PullRequest` | `fetch_pr` |
| `files` | `list[PRFile]` | `fetch_pr` |
| `chunks` | `list[CodeChunk]` | `process_code` |
| `context_chunks` | `list[CodeChunk]` | `embed_and_store` |
| `findings` | `list[ReviewFinding]` | `llm_review` |
| `report` | `ReviewReport` | `generate_report` |
| `errors` | `list[str]` | Any node (on failure) |
| `start_time` | `float` | `fetch_pr` |

---

## 5. LangGraph Workflow Detail

The pipeline is modeled as a **directed acyclic graph** with conditional edges:

```
                    ┌──────────┐
            ┌──────│ fetch_pr  │──────┐
            │error └──────────┘  ok   │
            ▼                         ▼
          [END]              ┌──────────────┐
                      ┌──────│ process_code │──────┐
                      │error └──────────────┘  ok  │
                      ▼                            ▼
                    [END]              ┌───────────────┐
                                ┌─────│embed_and_store│─────┐
                                │error└───────────────┘ ok  │
                                ▼                           ▼
                              [END]               ┌────────────┐
                                          ┌───────│ llm_review │───────┐
                                          │error  └────────────┘  ok   │
                                          ▼                            ▼
                                        [END]              ┌─────────────────┐
                                                           │ generate_report │
                                                           └────────┬────────┘
                                                                    │
                                                                  [END]
```

Each conditional edge calls `_should_continue(state)` which checks for the presence of `errors` in the state dict. If errors exist, the workflow short-circuits to `END`.

---

## 6. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Language** | Python 3.9+ | Core runtime |
| **Orchestration** | LangGraph | State-machine workflow engine |
| **LLM Framework** | LangChain | Provider-agnostic LLM integration |
| **Vector Database** | ChromaDB | Semantic code search and context retrieval |
| **Embeddings** | HuggingFace sentence-transformers | Local, zero-cost embedding generation |
| **LLM Providers** | Groq / OpenRouter / Ollama | Pluggable inference backends |
| **GitHub** | PyGithub | REST API v3 integration |
| **Configuration** | Pydantic Settings | Type-safe config from env vars / `.env` |
| **CLI** | Click | Command-line argument parsing |
| **Output** | Rich | Formatted terminal display |
| **Testing** | pytest | Unit and integration testing |
| **Linting** | Ruff | Fast Python linting |

---

## 7. Security Design

| Concern | Mitigation |
|---|---|
| **API key storage** | All secrets use `pydantic.SecretStr`; never logged or printed in plaintext. Loaded from environment variables or `.env` files (excluded from VCS via `.gitignore`). |
| **GitHub token scope** | Only read access to repository contents is required. Write access needed only if `POST_COMMENTS_TO_PR=true`. |
| **Code sanitization** | Patch content is size-limited (`MAX_PATCH_SIZE`) before being sent to external LLM providers. Binary files are automatically skipped. |
| **Data isolation** | ChromaDB creates a separate collection per PR (`pr_{number}`), preventing cross-PR data leakage. Collections can be cleaned up after review. |
| **Network** | All API calls use HTTPS. Ollama option allows fully local, air-gapped operation. |

---

## 8. Error Handling Strategy

The system implements a **fail-fast, error-accumulating** pattern:

1. **Per-node try/except**: Each workflow node catches exceptions and appends human-readable error messages to `state["errors"]`.
2. **Conditional edges**: After every node, the `_should_continue` function checks for errors. If present, the workflow routes to `END` instead of the next node.
3. **CLI error display**: The CLI inspects the final state for errors and displays them with proper formatting and exit codes.
4. **Graceful degradation**: Missing patches or binary files are silently skipped rather than failing the entire review.

---

## 9. Scalability Strategy

| Strategy | Implementation |
|---|---|
| **Configurable limits** | `MAX_FILES_PER_PR` and `MAX_PATCH_SIZE` prevent runaway processing on very large PRs. |
| **Embedding cache** | ChromaDB persists embeddings to disk, avoiding recomputation for repeated analyses. |
| **Chunked processing** | Large patches are split into overlapping chunks to fit LLM context windows. |
| **Pluggable LLM** | Can switch between fast cloud inference (Groq) and local models (Ollama) based on requirements. |
| **Per-PR isolation** | Separate ChromaDB collections per PR enable parallel processing without contention. |

---

## 10. Future Enhancements

- Multi-repository support with a single configuration
- CI/CD integration (GitHub Actions, GitLab CI)
- Custom architecture rule engine (user-defined patterns to detect)
- Jira/ticketing system integration for auto-creating issues
- Incremental review (only re-review changed files on PR update)
- Web dashboard for review history and analytics
- Queue-based PR processing with worker pools for enterprise scale
