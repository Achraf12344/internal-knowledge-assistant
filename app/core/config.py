from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="Internal Knowledge Assistant")
    app_env: str = Field(default="development")
    app_host: str = Field(default="0.0.0.0")
    app_port: int = Field(default=8000)
    log_level: str = Field(default="INFO")
    api_prefix: str = Field(default="/api/v1")
    data_dir: Path = Field(default=Path("data"))
    uploads_dir: Path = Field(default=Path("data/uploads"))
    chroma_dir: Path = Field(default=Path("data/chroma"))
    database_path: Path = Field(default=Path("data/app.db"))
    max_upload_size_bytes: int = Field(default=10 * 1024 * 1024)
    chunk_size: int = Field(default=500)
    chunk_overlap: int = Field(default=75)
    embedding_dimensions: int = Field(default=256)
    chroma_collection_name: str = Field(default="document_chunks")
    retrieval_default_top_k: int = Field(default=4)
    retrieval_score_threshold: Optional[float] = Field(default=None)
    retrieval_candidate_multiplier: int = Field(default=3)
    retrieval_semantic_weight: float = Field(default=0.7)
    retrieval_lexical_weight: float = Field(default=0.3)
    openai_api_key: str | None = Field(default=None)
    embedding_model: str = Field(default="text-embedding-3-small")
    llm_provider: str = Field(default="openai")
    llm_model_name: str = Field(default="gpt-5")
    openai_timeout_seconds: float = Field(default=30.0)
    openai_max_retries: int = Field(default=2)
    generation_min_similarity_score: float = Field(default=0.45)
    auth_secret_key: str = Field(default="change-me-in-production")
    auth_algorithm: str = Field(default="HS256")
    auth_access_token_expire_minutes: int = Field(default=60)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
