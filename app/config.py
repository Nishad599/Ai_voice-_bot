import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App Settings
    APP_NAME: str = "AI Interviewer Platform"
    DEBUG: bool = True
    SECRET_KEY: str = "ai_interviewer_super_secret_access_key_2026_secure"
    REFRESH_SECRET_KEY: str = "ai_interviewer_super_secret_refresh_key_2026_secure"

    # Databases & Cache
    DATABASE_URL: str = "postgresql+asyncpg://ai_user:ai_pass@localhost:5432/ai_interviewer"
    REDIS_URL: str = "redis://localhost:6379/0"
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = "local-qdrant-dev-secret-key-123"

    # GPU AI Server Endpoints
    VLLM_BASE_URL: str = "http://localhost:8000/v1"
    VLLM_MODEL_NAME: str = "Qwen/Qwen3-32B-AWQ"
    WHISPER_API_URL: str = "http://localhost:8001/v1"
    TTS_API_URL: str = "http://localhost:8880/v1"
    EMBEDDING_API_URL: str = "http://localhost:7997/v1"
    RERANKER_API_URL: str = "http://localhost:8002"

    # Docker Sandbox Limits
    SANDBOX_CPU_LIMIT: float = 0.5
    SANDBOX_MEMORY_LIMIT: str = "256m"
    SANDBOX_TIMEOUT: int = 30

    # JWT Configs
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Load configuration settings from .env file if it exists
    model_config = SettingsConfigDict(
        env_file=os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )


# Instantiate the singleton settings instance
settings = Settings()
