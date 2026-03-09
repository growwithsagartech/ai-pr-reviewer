"""Embedding service – generates vector embeddings for code chunks."""

from __future__ import annotations

import logging

from langchain_core.embeddings import Embeddings

from ai_pr_reviewer.config import EmbeddingProvider, Settings

logger = logging.getLogger(__name__)


def create_embedding_model(settings: Settings) -> Embeddings:
    """Factory: return an embedding model based on the configured provider.

    Supports:
      - ``huggingface`` – local sentence-transformers (default, no API key needed)
      - ``openai`` – OpenAI embeddings (requires OPENAI_API_KEY env var)
    """
    provider = settings.embedding_provider

    if provider == EmbeddingProvider.HUGGINGFACE:
        logger.info("Using HuggingFace embeddings: %s", settings.embedding_model)
        from langchain_huggingface import HuggingFaceEmbeddings

        return HuggingFaceEmbeddings(
            model_name=settings.embedding_model,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )

    if provider == EmbeddingProvider.OPENAI:
        logger.info("Using OpenAI embeddings")
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings()

    raise ValueError(f"Unsupported embedding provider: {provider}")
