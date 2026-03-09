"""Tests for the models module."""

from datetime import datetime

from ai_pr_reviewer.models import (
    CodeChunk,
    PRFile,
    PullRequest,
    ReviewCategory,
    ReviewFinding,
    ReviewReport,
    ReviewState,
    Severity,
)


class TestPRFile:
    def test_creation(self):
        f = PRFile(filename="test.py", status="modified")
        assert f.filename == "test.py"
        assert f.status == "modified"
        assert f.patch is None

    def test_with_patch(self):
        f = PRFile(filename="test.py", status="added", patch="@@ +1 @@\n+hello")
        assert f.patch is not None


class TestPullRequest:
    def test_creation(self):
        pr = PullRequest(
            number=1,
            title="Test PR",
            author="dev",
            base_branch="main",
            head_branch="feature",
        )
        assert pr.number == 1
        assert pr.files == []


class TestReviewReport:
    def test_severity_counts(self):
        findings = [
            ReviewFinding(
                title="A",
                description="d",
                severity=Severity.CRITICAL,
                category=ReviewCategory.SECURITY,
            ),
            ReviewFinding(
                title="B",
                description="d",
                severity=Severity.HIGH,
                category=ReviewCategory.ARCHITECTURE,
            ),
            ReviewFinding(
                title="C",
                description="d",
                severity=Severity.MEDIUM,
                category=ReviewCategory.PERFORMANCE,
            ),
            ReviewFinding(
                title="D",
                description="d",
                severity=Severity.LOW,
                category=ReviewCategory.MAINTAINABILITY,
            ),
        ]
        report = ReviewReport(
            pr_number=1,
            pr_title="Test",
            summary="summary",
            findings=findings,
        )
        assert report.critical_count == 1
        assert report.high_count == 1
        assert report.medium_count == 1
        assert report.low_count == 1


class TestReviewState:
    def test_default_state(self):
        state = ReviewState(pr_number=42)
        assert state.pr_number == 42
        assert state.pull_request is None
        assert state.chunks == []
        assert state.errors == []
