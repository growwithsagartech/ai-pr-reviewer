"""Tests for the LLM reviewer module (parsing logic – no actual LLM calls)."""

import json

from ai_pr_reviewer.llm_reviewer import LLMReviewer
from ai_pr_reviewer.models import Severity, ReviewCategory


class TestFindingParser:
    """Test the static _parse_findings method."""

    def test_parse_valid_json_array(self):
        raw = json.dumps(
            [
                {
                    "title": "SQL Injection Risk",
                    "description": "User input is not sanitized.",
                    "severity": "high",
                    "category": "security",
                    "filename": "app.py",
                    "line_range": "10-15",
                    "suggestion": "Use parameterized queries.",
                    "code_snippet": "cursor.execute(f'SELECT * FROM {table}')",
                }
            ]
        )
        findings = LLMReviewer._parse_findings(raw)
        assert len(findings) == 1
        assert findings[0].title == "SQL Injection Risk"
        assert findings[0].severity == Severity.HIGH
        assert findings[0].category == ReviewCategory.SECURITY

    def test_parse_json_in_markdown_code_block(self):
        raw = '```json\n[{"title":"T","description":"D","severity":"low","category":"code_quality"}]\n```'
        findings = LLMReviewer._parse_findings(raw)
        assert len(findings) == 1
        assert findings[0].severity == Severity.LOW

    def test_parse_empty_array(self):
        findings = LLMReviewer._parse_findings("[]")
        assert findings == []

    def test_parse_garbage_returns_empty(self):
        findings = LLMReviewer._parse_findings("This is not JSON at all.")
        assert findings == []

    def test_parse_single_object_wrapped(self):
        raw = json.dumps(
            {
                "title": "Single",
                "description": "D",
                "severity": "medium",
                "category": "performance",
            }
        )
        findings = LLMReviewer._parse_findings(raw)
        assert len(findings) == 1

    def test_malformed_finding_skipped(self):
        raw = json.dumps(
            [
                {
                    "title": "Good",
                    "description": "D",
                    "severity": "high",
                    "category": "security",
                },
                {
                    "title": "Bad",
                    "description": "D",
                    "severity": "INVALID",
                    "category": "security",
                },
            ]
        )
        findings = LLMReviewer._parse_findings(raw)
        assert len(findings) == 1  # second one should be skipped
