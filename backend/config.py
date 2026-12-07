"""
Central configuration module.
All settings are loaded from environment variables via .env file.
"""
import os
from pathlib import Path
from functools import lru_cache
from urllib.parse import urlparse
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve the project root (two levels up from this file)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- LLM ---
    llm_provider: str = "anthropic"
    anthropic_api_key: str = ""
    # Optional: route Anthropic calls through a proxy/gateway (must be https, or http on localhost).
    anthropic_base_url: str = ""
    openai_api_key: str = ""        # kept for backward compatibility
    llm_model: str = "claude-sonnet-4-5"
    # Optional per-tier overrides (blank = use llm_model). Use a smaller/faster model for
    # question generation + L1, and a stronger one for L2/L3.
    llm_model_fast: str = ""
    llm_model_smart: str = ""
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-02-01"

    # --- Embeddings ---
    # Anthropic has no embeddings API, so embeddings default to local HuggingFace.
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_provider: str = "local"

    # --- Database ---
    database_url: str = f"sqlite:///{PROJECT_ROOT}/artifacts/incidents.db"

    # --- Security ---
    secret_key: str = "change-this-to-a-secure-random-string"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 480

    # --- ChromaDB ---
    chroma_path: str = str(PROJECT_ROOT / "artifacts" / "chroma_db")
    chroma_collection_name: str = "incident_knowledge"

    # --- Knowledge Base ---
    knowledge_base_path: str = str(PROJECT_ROOT / "data" / "knowledge_base")

    # --- Admin Setup ---
    admin_username: str = "admin"
    admin_email: str = "admin@company.com"

    # --- Application ---
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_port: int = 8501
    log_level: str = "INFO"

    # --- DeepEval ---
    deepeval_api_key: str = ""

    # --- MCP Server ---
    mcp_server_url: str = "http://127.0.0.1:8001"
    mcp_server_host: str = "127.0.0.1"
    mcp_server_port: int = 8001

    # --- A2A Protocol ---
    a2a_base_url: str = "http://127.0.0.1:8000"

    # --- CrewAI ---
    crewai_verbose: bool = False

    @field_validator("anthropic_base_url")
    @classmethod
    def _validate_base_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not v:
            return v
        parsed = urlparse(v)
        local = parsed.hostname in ("localhost", "127.0.0.1")
        if parsed.scheme != "https" and not (parsed.scheme == "http" and local):
            raise ValueError("ANTHROPIC_BASE_URL must use https (http is allowed only for localhost)")
        return v

    def export_anthropic_env(self) -> None:
        """Expose Anthropic credentials to libraries that read them from the environment
        (CrewAI/LiteLLM, DeepEval, the Anthropic SDK)."""
        if self.anthropic_api_key:
            os.environ["ANTHROPIC_API_KEY"] = self.anthropic_api_key
        if self.anthropic_base_url:
            os.environ["ANTHROPIC_BASE_URL"] = self.anthropic_base_url
            os.environ["ANTHROPIC_API_BASE"] = self.anthropic_base_url  # LiteLLM name

    @property
    def absolute_chroma_path(self) -> str:
        """Return absolute path for ChromaDB."""
        p = Path(self.chroma_path)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        p.mkdir(parents=True, exist_ok=True)
        return str(p)

    @property
    def absolute_db_path(self) -> str:
        """Return the SQLite file path from database_url."""
        if self.database_url.startswith("sqlite:///"):
            raw = self.database_url[len("sqlite:///"):]
            p = Path(raw)
            if not p.is_absolute():
                p = PROJECT_ROOT / p
            p.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{p}"
        return self.database_url


@lru_cache()
def get_settings() -> Settings:
    return Settings()
