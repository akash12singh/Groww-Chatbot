from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables or `.env`.

    See `backend/.env.example` for the full list.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Required: startup fails fast with a ValidationError if this is absent.
    groq_api_key: str
    groq_model: str = "qwen/qwen3.8-27b"
    embedding_model: str = "all-MiniLM-L6-v2"
    chroma_dir: Path = Path("./data/chroma")
    top_k: int = 5
    min_similarity: float = 0.45
    max_sentences: int = 3
    request_timeout_s: float = 25.0


@lru_cache
def get_settings() -> Settings:
    """Return cached settings.

    Raises `pydantic.ValidationError` (naming the missing field) when
    `GROQ_API_KEY` is not set — that is the intended fail-fast behaviour.
    """
    return Settings()
