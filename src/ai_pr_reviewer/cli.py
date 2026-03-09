"""CLI entry-point for the AI PR Reviewer."""

from __future__ import annotations

import logging
import sys

import click
from dotenv import load_dotenv
from rich.console import Console
from rich.logging import RichHandler

from ai_pr_reviewer.config import get_settings
from ai_pr_reviewer.report_generator import ReportGenerator
from ai_pr_reviewer.workflow import build_review_graph

console = Console()


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True, console=console)],
    )


@click.group()
@click.version_option(package_name="ai-pr-reviewer")
def cli():
    """🤖 AI PR Reviewer – Automated architectural code review."""
    pass


@cli.command()
@click.argument("pr_number", type=int)
@click.option("--repo", default=None, help="GitHub repo (owner/repo). Overrides .env.")
@click.option("--post-comment", is_flag=True, default=False, help="Post review as PR comment.")
@click.option("--verbose", "-v", is_flag=True, default=False, help="Enable debug logging.")
@click.option("--provider", type=click.Choice(["groq", "openrouter", "ollama"]), default=None)
def review(
    pr_number: int,
    repo: str | None,
    post_comment: bool,
    verbose: bool,
    provider: str | None,
):
    """Review a pull request by number.

    Example: ai-pr-reviewer review 42
    """
    load_dotenv()
    _setup_logging(verbose)
    logger = logging.getLogger(__name__)

    # Build settings with CLI overrides
    overrides: dict = {}
    if repo:
        overrides["github_repo"] = repo
    if post_comment:
        overrides["post_comments_to_pr"] = True
    if provider:
        overrides["llm_provider"] = provider

    try:
        settings = get_settings(**overrides)
    except Exception as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        console.print("Make sure you have a .env file or environment variables set.")
        console.print("See .env.example for required variables.")
        sys.exit(1)

    console.print(f"\n[bold blue]🤖 AI PR Reviewer[/bold blue]")
    console.print(f"Reviewing PR #{pr_number} in {settings.github_repo}")
    console.print(f"LLM Provider: {settings.llm_provider.value}\n")

    # Build and run the LangGraph workflow
    try:
        graph = build_review_graph(settings)
    except Exception as exc:
        console.print(f"[red]Failed to initialize pipeline:[/red] {exc}")
        sys.exit(1)

    console.print("[dim]Running review pipeline...[/dim]\n")

    try:
        result = graph.invoke({"pr_number": pr_number})
    except Exception as exc:
        console.print(f"[red]Pipeline error:[/red] {exc}")
        logger.exception("Pipeline failed")
        sys.exit(1)

    # Check for errors
    errors = result.get("errors", [])
    if errors:
        console.print("[red]Review completed with errors:[/red]")
        for err in errors:
            console.print(f"  • {err}")
        sys.exit(1)

    report = result.get("report")
    if not report:
        console.print("[red]No report generated.[/red]")
        sys.exit(1)

    # Display the report
    reporter = ReportGenerator()
    reporter.print_report(report)

    # Optionally post to GitHub
    if settings.post_comments_to_pr:
        try:
            from ai_pr_reviewer.github_client import GitHubClient

            gh = GitHubClient(settings)
            comment = reporter.format_github_comment(report)
            gh.post_review_comment(pr_number, comment)
            console.print("\n[green]✓ Review posted to PR.[/green]")
        except Exception as exc:
            console.print(f"\n[red]Failed to post comment:[/red] {exc}")


@cli.command()
def config():
    """Show current configuration (masks secrets)."""
    load_dotenv()
    try:
        settings = get_settings()
        console.print("\n[bold]Current Configuration:[/bold]\n")
        console.print(f"  GitHub Repo:       {settings.github_repo}")
        console.print(f"  LLM Provider:      {settings.llm_provider.value}")
        console.print(f"  Embedding:         {settings.embedding_provider.value} ({settings.embedding_model})")
        console.print(f"  ChromaDB Dir:      {settings.chroma_persist_dir}")
        console.print(f"  Max Files/PR:      {settings.max_files_per_pr}")
        console.print(f"  Max Patch Size:    {settings.max_patch_size}")
        console.print(f"  Severity Threshold:{settings.review_severity_threshold.value}")
        console.print(f"  Post Comments:     {settings.post_comments_to_pr}")
        console.print()
    except Exception as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        sys.exit(1)


def main():
    """Entry point."""
    cli()


if __name__ == "__main__":
    main()
