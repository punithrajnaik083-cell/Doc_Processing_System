from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    DATABASE_URL: Optional[str] = None
    SUPABASE_URL: Optional[str] = None
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None
    STORAGE_BUCKET: str = "documents"
    ANTHROPIC_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    FIREBASE_SERVICE_ACCOUNT_PATH: Optional[str] = None
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: Optional[str] = None
    SMTP_FROM_NAME: str = "QlamAI"

    CLAUDE_MODEL: str = "claude-sonnet-5-5"
    AI_ENABLED: bool = True
    MAX_UPLOAD_MB: int = 20
    MAX_PAGES: int = 10
    WORKER_CONCURRENCY: int = 2
    FRONTEND_ORIGIN: str = "http://localhost:3000"
    TESSERACT_CMD: Optional[str] = None
    EVALUATOR_USER_ID: str = "00000000-0000-0000-0000-000000000099"
    DEV_USER_ID: str = "00000000-0000-0000-0000-000000000001"
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    EVALUATOR_EMAIL: Optional[str] = None
    EVALUATOR_PASSWORD: Optional[str] = None

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
