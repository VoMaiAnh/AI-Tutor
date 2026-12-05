"""
Core configuration settings for AI Tutor application.
"""

from pathlib import Path
from typing import Any, List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
    
    # Application
    APP_NAME: str = "AI Tutor"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    SQL_ECHO: bool = False  # log every SQL statement; independent of DEBUG
    SECRET_KEY: str = "your-secret-key-change-this-in-production"
    
    # API
    API_V1_PREFIX: str = "/api/v1"
    ALLOWED_ORIGINS: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:3001,http://127.0.0.1:3001,"
        "http://localhost:8000,http://127.0.0.1:8000"
    )
    
    # LLM Configuration
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen3-1.7b-instruct-q4km"
    OLLAMA_EMBED_MODEL: str = "bge-m3"
    OLLAMA_FAST_MODEL: str = "qwen3-1.7b-instruct-q4km"
    OLLAMA_TIMEOUT: int = 300
    OLLAMA_NUM_CTX: int = 2048
    OLLAMA_NUM_PREDICT: int = 384
    OLLAMA_NUM_THREAD: int = 4
    # Send "think": false so Qwen3-style models answer directly instead of spending
    # the num_predict budget on hidden reasoning.
    OLLAMA_DISABLE_THINKING: bool = True

    # Embeddings: must match OLLAMA_EMBED_MODEL (bge-m3: 1024, nomic-embed-text: 768).
    # Changing the model requires re-ingesting documents.
    EMBED_VECTOR_SIZE: int = 1024

    # Chat
    CHAT_HISTORY_MESSAGES: int = 8  # previous turns sent to the model
    CHAT_HISTORY_CHAR_BUDGET: int = 2400  # keeps history inside OLLAMA_NUM_CTX
    RETRIEVAL_TOP_K: int = 5
    RETRIEVAL_SCORE_THRESHOLD: float = 0.35  # drop weakly related chunks
    
    # Vector Database (Qdrant)
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = ""
    QDRANT_COLLECTION_NAME: str = "documents"
    
    # Relational Database (PostgreSQL)
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/aitutor"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "aitutor"
    
    # Cache (Redis)
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_PASSWORD: str = ""
    
    # Authentication
    JWT_SECRET_KEY: str = "your-jwt-secret-key-change-this-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440  # 24 hours
    
    # Document Processing
    MAX_UPLOAD_SIZE_MB: int = 25
    INGESTION_CHUNK_SIZE: int = 500
    INGESTION_CHUNK_OVERLAP: int = 50
    INGESTION_BATCH_SIZE: int = 10
    
    # Web Search
    SEARXNG_URL: str = "http://localhost:8080"
    WEB_SEARCH_MAX_RESULTS: int = 5
    WEB_SEARCH_TIMEOUT: int = 10
    
    # Observability
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "http://localhost:3000"
    ENABLE_TRACING: bool = False
    
    # File Storage
    UPLOAD_DIR: str = "./uploads"
    TEMP_DIR: str = "./temp"

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug_flag(cls, value: Any) -> Any:
        """Accept common environment labels accidentally supplied as DEBUG."""
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"release", "prod", "production", "false", "0", "no", "off"}:
                return False
            if normalized in {"debug", "dev", "development", "true", "1", "yes", "on"}:
                return True
        return value

    @model_validator(mode="after")
    def reject_placeholder_secrets(self) -> "Settings":
        """Refuse to run outside development with the example secret keys."""
        if self.ENVIRONMENT.strip().lower() in {"development", "dev", "local", "test"}:
            return self
        for name in ("JWT_SECRET_KEY", "SECRET_KEY"):
            if getattr(self, name).startswith("your-"):
                raise ValueError(
                    f"{name} still has its placeholder value. Set a random secret in .env, "
                    "e.g. python -c \"import secrets; print(secrets.token_urlsafe(48))\""
                )
        return self
    
    @property
    def allowed_origins_list(self) -> List[str]:
        """Parse allowed origins from comma-separated string."""
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]
    
    @property
    def upload_dir_path(self) -> Path:
        """Get upload directory as Path object."""
        path = Path(self.UPLOAD_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @property
    def temp_dir_path(self) -> Path:
        """Get temp directory as Path object."""
        path = Path(self.TEMP_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path


# Global settings instance
settings = Settings()
