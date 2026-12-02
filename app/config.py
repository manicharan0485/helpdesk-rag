"""Application settings, read from environment variables and the local .env file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# nomic-embed-text produces vectors of this length. The database column must match.
EMBEDDING_DIM = 768


class Settings(BaseSettings):
    """All configuration in one place. Values come from the environment or .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://helpdesk:helpdesk@127.0.0.1:5432/helpdesk"
    # Only used by pytest. None means "database tests are skipped".
    test_database_url: str | None = None

    llm_provider: str = "ollama"  # "ollama" or "anthropic"

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_embed_model: str = "nomic-embed-text"
    ollama_chat_model: str = "llama3.1"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"

    # Stage 4: tool calling
    devices_path: str = "data/devices.json"
    tool_log_path: str = "logs/tool_calls.jsonl"

    top_k: int = 3
    # Chosen in Stage 3 (ADR-003): just below the lowest covered best-score measured
    # (0.645 over 30 covered questions), so valid questions are never blocked by the guardrail.
    similarity_threshold: float = 0.60
    chunk_max_chars: int = 1200
    chunk_overlap_chars: int = 200


@lru_cache
def get_settings() -> Settings:
    """Return the settings, created once and then reused."""
    return Settings()
