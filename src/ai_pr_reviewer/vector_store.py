"""Vector store module – ChromaDB-backed storage and retrieval of code chunks."""

from __future__ import annotations

import logging
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from ai_pr_reviewer.config import Settings
from ai_pr_reviewer.models import CodeChunk

logger = logging.getLogger(__name__)

# Collection name template – one collection per PR
_COLLECTION_FMT = "pr_{pr_number}"


class VectorStore:
    """Manages a Chroma vector database for code chunk storage and retrieval."""

    def __init__(self, settings: Settings, embeddings: Embeddings) -> None:
        self._persist_dir = str(settings.chroma_persist_dir)
        self._embeddings = embeddings

        # Ensure directory exists
        Path(self._persist_dir).mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def store_chunks(self, chunks: list[CodeChunk], pr_number: int) -> Chroma:
        """Embed and store code chunks in ChromaDB.

        A separate collection is created per PR so data stays isolated.

        Returns:
            The Chroma vector store instance for later retrieval.
        """
        collection = _COLLECTION_FMT.format(pr_number=pr_number)
        logger.info(
            "Storing %d chunks in collection '%s'", len(chunks), collection
        )

        documents = [
            Document(
                page_content=chunk.content,
                metadata={
                    "chunk_id": chunk.chunk_id,
                    "filename": chunk.filename,
                    "language": chunk.language,
                    "change_type": chunk.change_type,
                    "start_line": chunk.start_line or 0,
                    "end_line": chunk.end_line or 0,
                },
            )
            for chunk in chunks
        ]

        vectordb = Chroma.from_documents(
            documents=documents,
            embedding=self._embeddings,
            collection_name=collection,
            persist_directory=self._persist_dir,
        )

        logger.info("Stored %d documents in vector store", len(documents))
        return vectordb

    def retrieve_context(
        self,
        query: str,
        pr_number: int,
        k: int = 5,
    ) -> list[CodeChunk]:
        """Retrieve the most relevant code chunks for a given query.

        Args:
            query: Natural-language query describing the review concern.
            pr_number: PR number to look up the correct collection.
            k: Number of results to return.

        Returns:
            List of CodeChunk models ranked by relevance.
        """
        collection = _COLLECTION_FMT.format(pr_number=pr_number)
        vectordb = Chroma(
            collection_name=collection,
            persist_directory=self._persist_dir,
            embedding_function=self._embeddings,
        )

        results = vectordb.similarity_search(query, k=k)

        chunks: list[CodeChunk] = []
        for doc in results:
            meta = doc.metadata
            chunks.append(
                CodeChunk(
                    chunk_id=meta.get("chunk_id", ""),
                    filename=meta.get("filename", ""),
                    language=meta.get("language", "unknown"),
                    content=doc.page_content,
                    start_line=meta.get("start_line"),
                    end_line=meta.get("end_line"),
                    change_type=meta.get("change_type", "modified"),
                )
            )

        logger.info(
            "Retrieved %d context chunks for query (collection=%s)",
            len(chunks),
            collection,
        )
        return chunks

    def cleanup(self, pr_number: int) -> None:
        """Delete the collection for a PR to free storage."""
        collection = _COLLECTION_FMT.format(pr_number=pr_number)
        try:
            import chromadb

            client = chromadb.PersistentClient(path=self._persist_dir)
            client.delete_collection(collection)
            logger.info("Deleted collection '%s'", collection)
        except Exception as exc:
            logger.warning("Failed to delete collection '%s': %s", collection, exc)
