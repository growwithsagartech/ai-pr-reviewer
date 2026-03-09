"""Tests for the report generator module."""

from datetime import datetime

from ai_pr_reviewer.models import ReviewCategory, ReviewFinding, ReviewReport, Severity
from ai_pr_reviewer.report_generator import ReportGenerator


def _sample_report() -> ReviewReport:
    return ReviewReport(
        pr_number=42,
        pr_title="Add caching layer",
        pr_url="https://github.com/org/repo/pull/42",
        summary="Reviewed 3 files with 2 findings.",
        findings=[
            ReviewFinding(
                title="Missing error handling",
                description="The cache access does not handle connection failures.",
                severity=Severity.HIGH,
                category=ReviewCategory.CODE_QUALITY,
                filename="src/cache.py",
                line_range="15-20",
                suggestion="Wrap cache calls in try/except.",
            ),
            ReviewFinding(
                title="Hard-coded TTL",
                description="Cache TTL is hard-coded instead of configurable.",
                severity=Severity.LOW,
                category=ReviewCategory.MAINTAINABILITY,
                filename="src/cache.py",
                suggestion="Use a configuration parameter.",
            ),
        ],
        overall_risk=Severity.HIGH,
        reviewed_files=["src/cache.py", "src/service.py", "tests/test_cache.py"],
        review_duration_seconds=12.5,
    )


class TestReportGenerator:
    def test_print_report_runs_without_error(self):
        gen = ReportGenerator()
        gen.print_report(_sample_report())

    def test_format_github_comment(self):
        gen = ReportGenerator()
        md = gen.format_github_comment(_sample_report())
        assert "## 🤖 AI PR Review Report" in md
        assert "#42" in md
        assert "Missing error handling" in md
        assert "Hard-coded TTL" in md

    def test_empty_findings(self):
        gen = ReportGenerator()
        report = ReviewReport(
            pr_number=1,
            pr_title="Clean PR",
            summary="All good.",
            findings=[],
        )
        md = gen.format_github_comment(report)
        assert "No issues found" in md
