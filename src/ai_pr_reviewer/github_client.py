"""GitHub client for fetching pull request details and changed files."""

from __future__ import annotations

import logging

from github import Github, GithubException

from ai_pr_reviewer.config import Settings
from ai_pr_reviewer.models import PRFile, PullRequest

logger = logging.getLogger(__name__)


class GitHubClient:
    """Wraps PyGithub to fetch PR metadata and file patches."""

    def __init__(self, settings: Settings) -> None:
        self._token = settings.github_token.get_secret_value()
        self._repo_name = settings.github_repo
        self._max_files = settings.max_files_per_pr
        self._max_patch_size = settings.max_patch_size
        self._gh = Github(self._token)
        self._repo = self._gh.get_repo(self._repo_name)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch_pull_request(self, pr_number: int) -> PullRequest:
        """Fetch pull request metadata and changed files.

        Args:
            pr_number: The pull request number to fetch.

        Returns:
            A PullRequest model with files populated.

        Raises:
            GithubException: If the PR cannot be found or the API call fails.
        """
        logger.info("Fetching PR #%d from %s", pr_number, self._repo_name)

        try:
            gh_pr = self._repo.get_pull(pr_number)
        except GithubException as exc:
            logger.error("Failed to fetch PR #%d: %s", pr_number, exc)
            raise

        pr = PullRequest(
            number=gh_pr.number,
            title=gh_pr.title,
            body=gh_pr.body or "",
            author=gh_pr.user.login if gh_pr.user else "unknown",
            base_branch=gh_pr.base.ref,
            head_branch=gh_pr.head.ref,
            created_at=gh_pr.created_at,
            url=gh_pr.html_url,
        )

        pr.files = self._fetch_files(gh_pr)
        logger.info(
            "Fetched PR #%d: '%s' with %d files", pr.number, pr.title, len(pr.files)
        )
        return pr

    def post_review_comment(self, pr_number: int, body: str) -> None:
        """Post a review comment on a pull request.

        Args:
            pr_number: The pull request number.
            body: Markdown-formatted comment body.
        """
        logger.info("Posting review comment to PR #%d", pr_number)
        try:
            gh_pr = self._repo.get_pull(pr_number)
            gh_pr.create_issue_comment(body)
            logger.info("Successfully posted comment to PR #%d", pr_number)
        except GithubException as exc:
            logger.error("Failed to post comment to PR #%d: %s", pr_number, exc)
            raise

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _fetch_files(self, gh_pr) -> list[PRFile]:
        """Extract changed files from a GitHub PR object."""
        files: list[PRFile] = []
        skipped = 0

        for gh_file in gh_pr.get_files():
            if len(files) >= self._max_files:
                logger.warning(
                    "Reached max file limit (%d), skipping remaining files",
                    self._max_files,
                )
                break

            patch = gh_file.patch or ""

            # Skip very large patches that may exceed LLM context
            if len(patch) > self._max_patch_size:
                logger.warning(
                    "Skipping %s: patch size %d exceeds limit %d",
                    gh_file.filename,
                    len(patch),
                    self._max_patch_size,
                )
                skipped += 1
                continue

            files.append(
                PRFile(
                    filename=gh_file.filename,
                    status=gh_file.status,
                    additions=gh_file.additions,
                    deletions=gh_file.deletions,
                    changes=gh_file.changes,
                    patch=patch if patch else None,
                    previous_filename=gh_file.previous_filename,
                )
            )

        if skipped:
            logger.info("Skipped %d files due to size limits", skipped)

        return files
