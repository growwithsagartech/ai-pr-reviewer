"""Tests for the configuration module."""

import os
from unittest import mock

from ai_pr_reviewer.config import LLMProvider, Settings, get_settings


class TestSettings:
    def test_defaults_with_required_fields(self):
        with mock.patch.dict(
            os.environ,
            {
                "GITHUB_TOKEN": "ghp_test123",
                "GITHUB_REPO": "owner/repo",
            },
            clear=False,
        ):
            s = get_settings()
            assert s.github_repo == "owner/repo"
            assert s.llm_provider == LLMProvider.GROQ
            assert s.max_files_per_pr == 50

    def test_override_via_kwargs(self):
        with mock.patch.dict(
            os.environ,
            {
                "GITHUB_TOKEN": "ghp_test123",
                "GITHUB_REPO": "owner/repo",
            },
            clear=False,
        ):
            s = get_settings(llm_provider="ollama")
            assert s.llm_provider == LLMProvider.OLLAMA
