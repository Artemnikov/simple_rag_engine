"""Runtime configuration loaded from environment variables.

One Settings instance per process; injected explicitly into components that need it.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM endpoint (OpenAI-compatible). Set base_url to point at Ollama / vLLM /
    # any compatible local server; the api_key can be a placeholder for those.
    openai_api_key: str = Field("ollama", alias="OPENAI_API_KEY")
    openai_model: str = Field("gpt-5", alias="OPENAI_MODEL")
    openai_base_url: str | None = Field(None, alias="OPENAI_BASE_URL")
    # Ollama-only: enlarges the model's context window when serving via Ollama.
    # OpenAI proper ignores this. Set to 0 to omit.
    llm_num_ctx: int = Field(16384, alias="LLM_NUM_CTX")

    # Services
    qdrant_url: str = Field("http://localhost:6333", alias="QDRANT_URL")
    postgres_url: str = Field(..., alias="POSTGRES_URL")
    redis_url: str = Field("redis://localhost:6379/0", alias="REDIS_URL")

    # Storage
    data_dir: Path = Field(Path("./data"), alias="DATA_DIR")
    model_cache_dir: Path = Field(Path("./data/models"), alias="MODEL_CACHE_DIR")

    # Retrieval
    retrieval_top_k: int = Field(8, alias="RETRIEVAL_TOP_K")
    retrieval_prefetch: int = Field(50, alias="RETRIEVAL_PREFETCH")
    rerank_enabled: bool = Field(True, alias="RERANK_ENABLED")
    query_rewriting_enabled: bool = Field(True, alias="QUERY_REWRITING_ENABLED")

    # Inference
    embedding_model: str = Field("BAAI/bge-m3", alias="EMBEDDING_MODEL")
    reranker_model: str = Field("BAAI/bge-reranker-v2-m3", alias="RERANKER_MODEL")
    whisper_model: str = Field("distil-large-v3", alias="WHISPER_MODEL")
    device: str = Field("cuda", alias="DEVICE")

    # Chunking
    chunk_max_tokens: int = 512
    chunk_overlap_tokens: int = 64

    # Qdrant
    qdrant_collection: str = "chunks"
    dense_dim: int = 1024       # BGE-M3 dense dimension

    # Logging
    log_level: str = Field("INFO", alias="LOG_LEVEL")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
