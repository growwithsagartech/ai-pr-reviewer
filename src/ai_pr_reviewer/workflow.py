"""LangGraph workflow – orchestrates the full PR review pipeline."""

from __future__ import annotations

import logging
import time
from typing import Any, List, Optional, TypedDict

from langgraph.graph import END, StateGraph

from ai_pr_reviewer.code_processor import CodeProcessor
from ai_pr_reviewer.config import Settings
from ai_pr_reviewer.embedding_service import create_embedding_model
from ai_pr_reviewer.github_client import GitHubClient
from ai_pr_reviewer.llm_reviewer import LLMReviewer, create_llm
from ai_pr_reviewer.models import (
    CodeChunk,
    PRFile,
    PullRequest,
    ReviewFinding,
    ReviewReport,
    ReviewState,
    Severity,
)
from ai_pr_reviewer.vector_store import VectorStore

logger = logging.getLogger(__name__)


class GraphState(TypedDict, total=False):
    """Schema for the review pipeline state graph."""

    pr_number: int
    pull_request: Optional[PullRequest]
    files: List[PRFile]
    chunks: List[CodeChunk]
    context_chunks: List[CodeChunk]
    findings: List[ReviewFinding]
    report: Optional[ReviewReport]
    errors: List[str]
    start_time: float


# ---------------------------------------------------------------------------
# Node functions – each receives and returns a ReviewState-compatible dict
# ---------------------------------------------------------------------------


def _fetch_pr(state: dict[str, Any], *, github_client: GitHubClient) -> dict[str, Any]:
    """Node 1: Fetch pull request metadata and files from GitHub."""
    pr_number = state["pr_number"]
    logger.info("[node] fetch_pr: PR #%d", pr_number)
    try:
        pr = github_client.fetch_pull_request(pr_number)
        return {
            "pull_request": pr,
            "files": pr.files,
            "start_time": time.time(),
        }
    except Exception as exc:
        logger.error("Failed to fetch PR #%d: %s", pr_number, exc)
        return {"errors": state.get("errors", []) + [f"Fetch error: {exc}"]}


def _process_code(state: dict[str, Any], *, processor: CodeProcessor) -> dict[str, Any]:
    """Node 2: Parse patches and produce code chunks."""
    files: list[PRFile] = state.get("files", [])
    if not files:
        return {"errors": state.get("errors", []) + ["No files to process"]}

    logger.info("[node] process_code: %d files", len(files))
    chunks = processor.process_files(files)
    return {"chunks": chunks}


def _embed_and_store(
    state: dict[str, Any], *, vector_store: VectorStore
) -> dict[str, Any]:
    """Node 3: Generate embeddings and store in vector database."""
    chunks: list[CodeChunk] = state.get("chunks", [])
    pr_number = state["pr_number"]

    if not chunks:
        return {"errors": state.get("errors", []) + ["No chunks to embed"]}

    logger.info("[node] embed_and_store: %d chunks", len(chunks))
    vector_store.store_chunks(chunks, pr_number)

    # Retrieve contextually relevant chunks for broader review
    query = "architecture design patterns security performance scalability"
    context_chunks = vector_store.retrieve_context(query, pr_number, k=5)
    return {"context_chunks": context_chunks}


def _llm_review(
    state: dict[str, Any], *, reviewer: LLMReviewer
) -> dict[str, Any]:
    """Node 4: Send code to LLM for architectural review."""
    pull_request: PullRequest | None = state.get("pull_request")
    chunks: list[CodeChunk] = state.get("chunks", [])
    context_chunks: list[CodeChunk] = state.get("context_chunks", [])

    if not pull_request or not chunks:
        return {"errors": state.get("errors", []) + ["Missing data for review"]}

    logger.info("[node] llm_review: %d chunks + %d context", len(chunks), len(context_chunks))
    findings = reviewer.review(pull_request, chunks, context_chunks)
    return {"findings": findings}


def _generate_report(state: dict[str, Any]) -> dict[str, Any]:
    """Node 5: Assemble the final review report."""
    pull_request: PullRequest | None = state.get("pull_request")
    findings: list[ReviewFinding] = state.get("findings", [])
    files: list[PRFile] = state.get("files", [])
    start_time: float = state.get("start_time", time.time())

    if not pull_request:
        return {"errors": state.get("errors", []) + ["No PR data for report"]}

    logger.info("[node] generate_report: %d findings", len(findings))

    # Determine overall risk
    overall_risk = Severity.LOW
    if any(f.severity == Severity.CRITICAL for f in findings):
        overall_risk = Severity.CRITICAL
    elif any(f.severity == Severity.HIGH for f in findings):
        overall_risk = Severity.HIGH
    elif any(f.severity == Severity.MEDIUM for f in findings):
        overall_risk = Severity.MEDIUM

    # Build summary
    summary_parts = [f"Reviewed {len(files)} file(s) with {len(findings)} finding(s)."]
    cats = {}
    for f in findings:
        cats[f.category.value] = cats.get(f.category.value, 0) + 1
    if cats:
        summary_parts.append(
            "Categories: " + ", ".join(f"{k} ({v})" for k, v in sorted(cats.items()))
        )

    reviewed = [f.filename for f in files if f.patch]
    skipped = [f.filename for f in files if not f.patch]

    report = ReviewReport(
        pr_number=pull_request.number,
        pr_title=pull_request.title,
        pr_url=pull_request.url,
        summary=" ".join(summary_parts),
        findings=findings,
        overall_risk=overall_risk,
        reviewed_files=reviewed,
        skipped_files=skipped,
        review_duration_seconds=time.time() - start_time,
    )

    return {"report": report}


# ---------------------------------------------------------------------------
# Should-continue check
# ---------------------------------------------------------------------------


def _should_continue(state: dict[str, Any]) -> str:
    """Decide whether to proceed or abort based on errors."""
    errors = state.get("errors", [])
    if errors:
        logger.warning("Aborting workflow due to errors: %s", errors)
        return "abort"
    return "continue"


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------


def build_review_graph(settings: Settings) -> StateGraph:
    """Construct and compile the LangGraph workflow for PR review.

    Returns a compiled StateGraph ready to be invoked with
    ``{"pr_number": <int>}``.
    """
    # Instantiate components
    github_client = GitHubClient(settings)
    processor = CodeProcessor()
    embeddings = create_embedding_model(settings)
    vector_store = VectorStore(settings, embeddings)
    llm = create_llm(settings)
    reviewer = LLMReviewer(llm)

    # Build the state graph with typed schema for proper state merging
    graph = StateGraph(GraphState)

    # Add nodes (bind dependencies via closures)
    graph.add_node("fetch_pr", lambda s: _fetch_pr(s, github_client=github_client))
    graph.add_node("process_code", lambda s: _process_code(s, processor=processor))
    graph.add_node("embed_and_store", lambda s: _embed_and_store(s, vector_store=vector_store))
    graph.add_node("llm_review", lambda s: _llm_review(s, reviewer=reviewer))
    graph.add_node("generate_report", _generate_report)

    # Define edges
    graph.set_entry_point("fetch_pr")

    graph.add_conditional_edges(
        "fetch_pr",
        _should_continue,
        {"continue": "process_code", "abort": END},
    )
    graph.add_conditional_edges(
        "process_code",
        _should_continue,
        {"continue": "embed_and_store", "abort": END},
    )
    graph.add_conditional_edges(
        "embed_and_store",
        _should_continue,
        {"continue": "llm_review", "abort": END},
    )
    graph.add_conditional_edges(
        "llm_review",
        _should_continue,
        {"continue": "generate_report", "abort": END},
    )
    graph.add_edge("generate_report", END)

    return graph.compile()
