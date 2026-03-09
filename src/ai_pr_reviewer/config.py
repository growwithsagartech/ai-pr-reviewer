"""Configuration management using pydantic-settings."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMProvider(str, Enum):
    GROQ = "groq"
    OPENROUTER = "openrouter"
    OLLAMA = "ollama"


class EmbeddingProvider(str, Enum):
    HUGGINGFACE = "huggingface"
    OPENAI = "openai"


class SeverityThreshold(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # GitHub
    github_token: SecretStr = Field(..., description="GitHub personal access token")
    github_repo: str = Field(..., description="GitHub repository in owner/repo format")

    # LLM Provider
    llm_provider: LLMProvider = Field(default=LLMProvider.GROQ)

    # Groq
    groq_api_key: SecretStr = Field(default=SecretStr(""), description="Groq API key")
    groq_model: str = Field(default="llama-3.3-70b-versatile")

    # OpenRouter
    openrouter_api_key: SecretStr = Field(default=SecretStr(""), description="OpenRouter API key")
    openrouter_model: str = Field(default="meta-llama/llama-3.3-70b-instruct")

    # Ollama
    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="llama3")

    # Embeddings
    embedding_provider: EmbeddingProvider = Field(default=EmbeddingProvider.HUGGINGFACE)
    embedding_model: str = Field(default="all-MiniLM-L6-v2")

    # ChromaDB
    chroma_persist_dir: Path = Field(default=Path("./data/chroma_db"))

    # Review
    max_files_per_pr: int = Field(default=50, ge=1)
    max_patch_size: int = Field(default=10000, ge=100)
    review_severity_threshold: SeverityThreshold = Field(default=SeverityThreshold.MEDIUM)
    post_comments_to_pr: bool = Field(default=False)


def get_settings(**overrides) -> Settings:
    """Create and return application settings, with optional overrides."""
    return Settings(**overrides)
