from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):

    # Application
    APP_NAME: str = "Admin Project API"

    # MongoDB
    MONGODB_URL: str
    MONGODB_DATABASE: str = "adminproject0003"

    # JWT Authentication
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Email verification
    VERIFICATION_TOKEN_EXPIRE_MINUTES: int = 30

    # Password reset
    RESET_TOKEN_EXPIRE_MINUTES: int = 15

    # SMTP configuration
    SMTP_HOST: str
    SMTP_PORT: int = 587
    SMTP_USERNAME: str
    SMTP_PASSWORD: str
    SMTP_FROM_EMAIL: str
    SMTP_USE_TLS: bool = True

    # Frontend
    FRONTEND_URL: str = "http://localhost:5173"

    # AI Chatbot Providers
    DEFAULT_AI_PROVIDER: str = "gemini"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # Knowledge Base / RAG
    EMBEDDING_MODEL: str = "gemini-embedding-001"
    KNOWLEDGE_MAX_FILE_MB: int = 10
    RAG_CHUNK_SIZE: int = 800
    RAG_CHUNK_OVERLAP: int = 150
    RAG_TOP_K: int = 5
    LLM_MODEL: str = "gpt-4o-mini"
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

