"""Pydantic models for the AI PR Reviewer data structures."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Pull Request Models
# ---------------------------------------------------------------------------


class PRFile(BaseModel):
    """Represents a single file changed in a pull request."""

    filename: str
    status: str  # added, removed, modified, renamed
    additions: int = 0
    deletions: int = 0
    changes: int = 0
    patch: Optional[str] = None
    previous_filename: Optional[str] = None


class PullRequest(BaseModel):
    """Represents a pull request with its metadata and changed files."""

    number: int
    title: str
    body: Optional[str] = None
    author: str
    base_branch: str
    head_branch: str
    created_at: Optional[datetime] = None
    files: List[PRFile] = Field(default_factory=list)
    url: str = ""


# ---------------------------------------------------------------------------
# Code Processing Models
# ---------------------------------------------------------------------------


class CodeChunk(BaseModel):
    """A chunk of code extracted from a PR patch."""

    chunk_id: str
    filename: str
    language: str
    content: str
    start_line: Optional[int] = None
    end_line: Optional[int] = None
    change_type: str = "modified"  # added, removed, modified
    metadata: Dict = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Review Models
# ---------------------------------------------------------------------------


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ReviewCategory(str, Enum):
    ARCHITECTURE = "architecture"
    SECURITY = "security"
    PERFORMANCE = "performance"
    SCALABILITY = "scalability"
    MAINTAINABILITY = "maintainability"
    CODE_QUALITY = "code_quality"
    BEST_PRACTICES = "best_practices"


class ReviewFinding(BaseModel):
    """A single review finding/issue identified by the LLM."""

    title: str
    description: str
    severity: Severity
    category: ReviewCategory
    filename: Optional[str] = None
    line_range: Optional[str] = None
    suggestion: Optional[str] = None
    code_snippet: Optional[str] = None


class ReviewReport(BaseModel):
    """Complete review report for a pull request."""

    pr_number: int
    pr_title: str
    pr_url: str = ""
    summary: str
    findings: List[ReviewFinding] = Field(default_factory=list)
    overall_risk: Severity = Severity.LOW
    reviewed_files: List[str] = Field(default_factory=list)
    skipped_files: List[str] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    review_duration_seconds: float = 0.0

    @property
    def critical_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.CRITICAL)

    @property
    def high_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.HIGH)

    @property
    def medium_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.MEDIUM)

    @property
    def low_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.LOW)


# ---------------------------------------------------------------------------
# Workflow State (for LangGraph)
# ---------------------------------------------------------------------------


class ReviewState(BaseModel):
    """State object passed through the LangGraph workflow."""

    pr_number: int
    pull_request: Optional[PullRequest] = None
    files: List[PRFile] = Field(default_factory=list)
    chunks: List[CodeChunk] = Field(default_factory=list)
    context_chunks: List[CodeChunk] = Field(default_factory=list)
    findings: List[ReviewFinding] = Field(default_factory=list)
    report: Optional[ReviewReport] = None
    errors: List[str] = Field(default_factory=list)
    start_time: float = 0.0
