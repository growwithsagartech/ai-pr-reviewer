"""Report generator – formats review findings for display and PR comments."""

from __future__ import annotations

import logging
from datetime import datetime

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from ai_pr_reviewer.models import ReviewFinding, ReviewReport, Severity

logger = logging.getLogger(__name__)

# Severity → colour / emoji mapping
_SEVERITY_STYLES: dict[Severity, tuple[str, str]] = {
    Severity.CRITICAL: ("bold red", "🔴"),
    Severity.HIGH: ("red", "🟠"),
    Severity.MEDIUM: ("yellow", "🟡"),
    Severity.LOW: ("green", "🟢"),
}


class ReportGenerator:
    """Formats a ReviewReport for terminal display or GitHub PR comments."""

    def __init__(self) -> None:
        self._console = Console()

    # ------------------------------------------------------------------
    # Terminal output
    # ------------------------------------------------------------------

    def print_report(self, report: ReviewReport) -> None:
        """Render a rich-formatted report to the terminal."""
        self._console.print()
        self._console.print(
            Panel(
                f"[bold]PR #{report.pr_number}[/bold]: {report.pr_title}\n"
                f"Risk: {self._severity_badge(report.overall_risk)}  |  "
                f"Findings: {len(report.findings)}  |  "
                f"Duration: {report.review_duration_seconds:.1f}s",
                title="[bold blue]AI PR Review Report[/bold blue]",
                border_style="blue",
            )
        )

        # Summary
        self._console.print(f"\n[bold]Summary:[/bold] {report.summary}\n")

        # Findings table
        if report.findings:
            table = Table(title="Findings", show_lines=True)
            table.add_column("#", style="dim", width=4)
            table.add_column("Severity", width=10)
            table.add_column("Category", width=16)
            table.add_column("Title", min_width=30)
            table.add_column("File", style="cyan", width=30)

            for i, finding in enumerate(report.findings, 1):
                style, emoji = _SEVERITY_STYLES[finding.severity]
                table.add_row(
                    str(i),
                    f"{emoji} [{style}]{finding.severity.value}[/{style}]",
                    finding.category.value,
                    finding.title,
                    finding.filename or "—",
                )

            self._console.print(table)

            # Detailed findings
            self._console.print("\n[bold]Detailed Findings:[/bold]\n")
            for i, finding in enumerate(report.findings, 1):
                self._print_finding(i, finding)
        else:
            self._console.print("[green]✓ No issues found![/green]\n")

        # File stats
        if report.reviewed_files:
            self._console.print(
                f"\n[dim]Reviewed {len(report.reviewed_files)} file(s).[/dim]"
            )
        if report.skipped_files:
            self._console.print(
                f"[dim]Skipped {len(report.skipped_files)} file(s) "
                "(too large or binary).[/dim]"
            )

    def _print_finding(self, index: int, finding: ReviewFinding) -> None:
        style, emoji = _SEVERITY_STYLES[finding.severity]
        header = (
            f"{emoji} [{style}][{finding.severity.value.upper()}][/{style}] "
            f"**{finding.title}** ({finding.category.value})"
        )
        self._console.print(Markdown(f"### {index}. {header}"))
        self._console.print(f"  {finding.description}")

        if finding.filename:
            loc = finding.filename
            if finding.line_range:
                loc += f" (lines {finding.line_range})"
            self._console.print(f"  [cyan]📄 {loc}[/cyan]")

        if finding.suggestion:
            self._console.print(f"  [bold]💡 Suggestion:[/bold] {finding.suggestion}")

        if finding.code_snippet:
            self._console.print(Markdown(f"```\n{finding.code_snippet}\n```"))

        self._console.print()

    @staticmethod
    def _severity_badge(severity: Severity) -> str:
        _, emoji = _SEVERITY_STYLES[severity]
        return f"{emoji} {severity.value.upper()}"

    # ------------------------------------------------------------------
    # GitHub comment (Markdown format)
    # ------------------------------------------------------------------

    def format_github_comment(self, report: ReviewReport) -> str:
        """Format the review report as a GitHub-flavored Markdown comment."""
        lines: list[str] = [
            "## 🤖 AI PR Review Report",
            "",
            f"**PR:** #{report.pr_number} – {report.pr_title}",
            f"**Overall Risk:** {self._severity_badge(report.overall_risk)}",
            f"**Findings:** {len(report.findings)} "
            f"(🔴 {report.critical_count} · 🟠 {report.high_count} · "
            f"🟡 {report.medium_count} · 🟢 {report.low_count})",
            f"**Review Duration:** {report.review_duration_seconds:.1f}s",
            "",
            "---",
            "",
            f"### Summary",
            "",
            report.summary,
            "",
        ]

        if report.findings:
            lines.append("### Findings")
            lines.append("")

            for i, finding in enumerate(report.findings, 1):
                _, emoji = _SEVERITY_STYLES[finding.severity]
                lines.append(
                    f"#### {i}. {emoji} [{finding.severity.value.upper()}] "
                    f"{finding.title}"
                )
                lines.append("")
                lines.append(f"**Category:** {finding.category.value}")
                lines.append(f"**Description:** {finding.description}")

                if finding.filename:
                    loc = f"`{finding.filename}`"
                    if finding.line_range:
                        loc += f" (lines {finding.line_range})"
                    lines.append(f"**Location:** {loc}")

                if finding.suggestion:
                    lines.append(f"**💡 Suggestion:** {finding.suggestion}")

                if finding.code_snippet:
                    lines.append("")
                    lines.append("```")
                    lines.append(finding.code_snippet)
                    lines.append("```")

                lines.append("")
        else:
            lines.append("✅ **No issues found!** The code looks good.")
            lines.append("")

        lines.extend(
            [
                "---",
                "",
                f"<sub>Reviewed {len(report.reviewed_files)} file(s). "
                f"Generated at {report.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')} "
                f"by AI PR Reviewer.</sub>",
            ]
        )

        return "\n".join(lines)
