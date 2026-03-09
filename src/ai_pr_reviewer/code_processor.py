"""Code processor – parses patches and produces chunks for embedding & review."""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import PurePosixPath

from ai_pr_reviewer.models import CodeChunk, PRFile

logger = logging.getLogger(__name__)

# Mapping of file extensions to language names
EXTENSION_LANGUAGE_MAP: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".jsx": "javascript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
    ".php": "php",
    ".cs": "csharp",
    ".cpp": "cpp",
    ".c": "c",
    ".h": "c",
    ".hpp": "cpp",
    ".swift": "swift",
    ".kt": "kotlin",
    ".scala": "scala",
    ".sql": "sql",
    ".sh": "shell",
    ".bash": "shell",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".xml": "xml",
    ".html": "html",
    ".css": "css",
    ".scss": "scss",
    ".md": "markdown",
    ".tf": "terraform",
    ".dockerfile": "dockerfile",
}

# Max characters per chunk (tuned for LLM context limits)
DEFAULT_CHUNK_SIZE = 2000
DEFAULT_CHUNK_OVERLAP = 200


class CodeProcessor:
    """Parses PR file patches and produces code chunks."""

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ) -> None:
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process_files(self, files: list[PRFile]) -> list[CodeChunk]:
        """Convert a list of PR files into code chunks.

        Files without patches (e.g., binary files) are silently skipped.
        """
        chunks: list[CodeChunk] = []
        for pr_file in files:
            if not pr_file.patch:
                logger.debug("Skipping %s – no patch content", pr_file.filename)
                continue
            file_chunks = self._chunk_file(pr_file)
            chunks.extend(file_chunks)

        logger.info("Produced %d chunks from %d files", len(chunks), len(files))
        return chunks

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _chunk_file(self, pr_file: PRFile) -> list[CodeChunk]:
        """Split a single file's patch into chunks."""
        language = self._detect_language(pr_file.filename)
        hunks = self._parse_hunks(pr_file.patch or "")
        chunks: list[CodeChunk] = []

        for idx, hunk in enumerate(hunks):
            hunk_text = hunk["content"]

            # If hunk fits in a single chunk, keep it intact
            if len(hunk_text) <= self._chunk_size:
                chunk_id = self._make_id(pr_file.filename, idx, 0)
                chunks.append(
                    CodeChunk(
                        chunk_id=chunk_id,
                        filename=pr_file.filename,
                        language=language,
                        content=hunk_text,
                        start_line=hunk.get("start_line"),
                        end_line=hunk.get("end_line"),
                        change_type=pr_file.status,
                        metadata={
                            "hunk_index": idx,
                            "additions": pr_file.additions,
                            "deletions": pr_file.deletions,
                        },
                    )
                )
            else:
                # Split large hunks into overlapping sub-chunks
                sub_chunks = self._split_text(hunk_text)
                for sub_idx, sub_text in enumerate(sub_chunks):
                    chunk_id = self._make_id(pr_file.filename, idx, sub_idx)
                    chunks.append(
                        CodeChunk(
                            chunk_id=chunk_id,
                            filename=pr_file.filename,
                            language=language,
                            content=sub_text,
                            start_line=hunk.get("start_line"),
                            change_type=pr_file.status,
                            metadata={
                                "hunk_index": idx,
                                "sub_chunk_index": sub_idx,
                            },
                        )
                    )

        return chunks

    def _parse_hunks(self, patch: str) -> list[dict]:
        """Parse a unified diff patch into discrete hunks."""
        hunks: list[dict] = []
        current_hunk: list[str] = []
        start_line: int | None = None

        for line in patch.splitlines(keepends=True):
            if line.startswith("@@"):
                # Save previous hunk
                if current_hunk:
                    hunks.append(
                        {
                            "content": "".join(current_hunk),
                            "start_line": start_line,
                            "end_line": start_line + len(current_hunk) - 1
                            if start_line
                            else None,
                        }
                    )
                current_hunk = [line]
                # Try to extract line number from @@ -a,b +c,d @@
                start_line = self._extract_line_number(line)
            else:
                current_hunk.append(line)

        # Final hunk
        if current_hunk:
            hunks.append(
                {
                    "content": "".join(current_hunk),
                    "start_line": start_line,
                    "end_line": start_line + len(current_hunk) - 1
                    if start_line
                    else None,
                }
            )

        return hunks

    def _split_text(self, text: str) -> list[str]:
        """Split text into overlapping chunks."""
        parts: list[str] = []
        start = 0
        while start < len(text):
            end = start + self._chunk_size
            parts.append(text[start:end])
            start = end - self._chunk_overlap
        return parts

    @staticmethod
    def _detect_language(filename: str) -> str:
        """Best-effort language detection from file extension."""
        ext = PurePosixPath(filename).suffix.lower()
        # Handle Dockerfile specially
        base = os.path.basename(filename).lower()
        if base in ("dockerfile", "containerfile"):
            return "dockerfile"
        return EXTENSION_LANGUAGE_MAP.get(ext, "unknown")

    @staticmethod
    def _make_id(filename: str, hunk_idx: int, sub_idx: int) -> str:
        """Create a deterministic chunk identifier."""
        raw = f"{filename}:{hunk_idx}:{sub_idx}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    @staticmethod
    def _extract_line_number(hunk_header: str) -> int | None:
        """Extract the starting line from a @@ header."""
        try:
            # @@ -a,b +c,d @@ ...
            plus_part = hunk_header.split("+")[1].split("@@")[0]
            line_num = plus_part.split(",")[0].strip()
            return int(line_num)
        except (IndexError, ValueError):
            return None
