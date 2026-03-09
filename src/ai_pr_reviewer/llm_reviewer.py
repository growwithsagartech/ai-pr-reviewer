"""LLM reviewer engine – generates architectural review feedback."""

from __future__ import annotations

import json
import logging

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from ai_pr_reviewer.config import LLMProvider, Settings
from ai_pr_reviewer.models import (
    CodeChunk,
    PullRequest,
    ReviewCategory,
    ReviewFinding,
    Severity,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompt for architectural review
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are a senior software architect conducting a thorough code review of a pull request.
Your task is to analyze the code changes and provide structured architectural feedback.

Focus on the following areas:
1. **Architecture**: Design patterns, SOLID principles, separation of concerns, coupling.
2. **Security**: Input validation, authentication, authorization, data exposure, injection risks.
3. **Performance**: Algorithmic complexity, N+1 queries, memory leaks, unnecessary computation.
4. **Scalability**: Bottlenecks, stateful design, resource contention, horizontal scaling readiness.
5. **Maintainability**: Code clarity, naming, documentation, test coverage, technical debt.
6. **Code Quality**: Error handling, logging, edge cases, type safety.
7. **Best Practices**: Language idioms, framework conventions, configuration management.

For each issue found, provide:
- A concise title
- A detailed description of the concern
- Severity: one of "low", "medium", "high", "critical"
- Category: one of "architecture", "security", "performance", "scalability", "maintainability", "code_quality", "best_practices"
- The filename where the issue was found (if applicable)
- Affected line range (if applicable)
- A concrete suggestion for improvement
- A short code snippet illustrating the fix (if applicable)

Respond ONLY with a JSON array of findings. If no issues are found, return an empty array [].
Each finding must follow this exact schema:
{
  "title": "string",
  "description": "string",
  "severity": "low|medium|high|critical",
  "category": "architecture|security|performance|scalability|maintainability|code_quality|best_practices",
  "filename": "string or null",
  "line_range": "string or null",
  "suggestion": "string or null",
  "code_snippet": "string or null"
}
"""


# ---------------------------------------------------------------------------
# LLM factory
# ---------------------------------------------------------------------------


def create_llm(settings: Settings) -> BaseChatModel:
    """Create the appropriate LLM based on the configured provider."""
    provider = settings.llm_provider

    if provider == LLMProvider.GROQ:
        logger.info("Using Groq LLM: %s", settings.groq_model)
        from langchain_groq import ChatGroq

        return ChatGroq(
            api_key=settings.groq_api_key.get_secret_value(),
            model_name=settings.groq_model,
            temperature=0.1,
            max_tokens=4096,
        )

    if provider == LLMProvider.OPENROUTER:
        logger.info("Using OpenRouter LLM: %s", settings.openrouter_model)
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            openai_api_key=settings.openrouter_api_key.get_secret_value(),
            openai_api_base="https://openrouter.ai/api/v1",
            model_name=settings.openrouter_model,
            temperature=0.1,
            max_tokens=4096,
        )

    if provider == LLMProvider.OLLAMA:
        logger.info("Using Ollama LLM: %s", settings.ollama_model)
        from langchain_community.chat_models import ChatOllama

        return ChatOllama(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            temperature=0.1,
        )

    raise ValueError(f"Unsupported LLM provider: {provider}")


# ---------------------------------------------------------------------------
# Reviewer
# ---------------------------------------------------------------------------


class LLMReviewer:
    """Uses an LLM to generate architectural review findings from code chunks."""

    def __init__(self, llm: BaseChatModel) -> None:
        self._llm = llm

    def review(
        self,
        pull_request: PullRequest,
        chunks: list[CodeChunk],
        context_chunks: list[CodeChunk] | None = None,
    ) -> list[ReviewFinding]:
        """Analyze code chunks and return structured findings.

        Args:
            pull_request: PR metadata for context.
            chunks: Primary code chunks from the PR diff.
            context_chunks: Additional relevant chunks from the vector store.

        Returns:
            List of ReviewFinding objects.
        """
        user_prompt = self._build_user_prompt(pull_request, chunks, context_chunks)
        logger.info("Sending review request to LLM (%d chars)", len(user_prompt))

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]

        response = self._llm.invoke(messages)
        raw = response.content if hasattr(response, "content") else str(response)

        findings = self._parse_findings(raw)
        logger.info("LLM returned %d findings", len(findings))
        return findings

    # ------------------------------------------------------------------
    # Prompt construction
    # ------------------------------------------------------------------

    @staticmethod
    def _build_user_prompt(
        pr: PullRequest,
        chunks: list[CodeChunk],
        context_chunks: list[CodeChunk] | None,
    ) -> str:
        parts: list[str] = [
            "## Pull Request Information",
            f"**Title:** {pr.title}",
            f"**Author:** {pr.author}",
            f"**Branch:** {pr.head_branch} → {pr.base_branch}",
        ]

        if pr.body:
            parts.append(f"\n**Description:**\n{pr.body[:2000]}")

        # Primary code changes
        parts.append("\n## Code Changes")
        for chunk in chunks:
            parts.append(
                f"\n### File: {chunk.filename} ({chunk.language})"
                f" [lines {chunk.start_line or '?'}–{chunk.end_line or '?'}]"
            )
            parts.append(f"```{chunk.language}\n{chunk.content}\n```")

        # Additional context from vector store
        if context_chunks:
            parts.append("\n## Related Code Context (from repository)")
            for ctx in context_chunks:
                parts.append(f"\n### Context: {ctx.filename} ({ctx.language})")
                parts.append(f"```{ctx.language}\n{ctx.content}\n```")

        parts.append(
            "\n\nAnalyze the above code changes and provide your architectural review "
            "as a JSON array of findings."
        )
        return "\n".join(parts)

    # ------------------------------------------------------------------
    # Response parsing
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_findings(raw: str) -> list[ReviewFinding]:
        """Parse the LLM's JSON response into ReviewFinding models."""
        # Try to extract JSON from the response (handle markdown code blocks)
        text = raw.strip()
        if "```json" in text:
            text = text.split("```json", 1)[1]
            text = text.split("```", 1)[0]
        elif "```" in text:
            text = text.split("```", 1)[1]
            text = text.split("```", 1)[0]

        text = text.strip()

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            logger.warning("Failed to parse LLM response as JSON, attempting recovery")
            # Try to find an array in the text
            start = text.find("[")
            end = text.rfind("]")
            if start != -1 and end != -1:
                try:
                    data = json.loads(text[start : end + 1])
                except json.JSONDecodeError:
                    logger.error("Could not parse LLM response:\n%s", text[:500])
                    return []
            else:
                logger.error("No JSON array found in LLM response")
                return []

        if not isinstance(data, list):
            data = [data]

        findings: list[ReviewFinding] = []
        for item in data:
            try:
                finding = ReviewFinding(
                    title=item.get("title", "Untitled Finding"),
                    description=item.get("description", ""),
                    severity=Severity(item.get("severity", "medium").lower()),
                    category=ReviewCategory(
                        item.get("category", "code_quality").lower()
                    ),
                    filename=item.get("filename"),
                    line_range=item.get("line_range"),
                    suggestion=item.get("suggestion"),
                    code_snippet=item.get("code_snippet"),
                )
                findings.append(finding)
            except (ValueError, KeyError) as exc:
                logger.warning("Skipping malformed finding: %s – %s", item, exc)

        return findings
