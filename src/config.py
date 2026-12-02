import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root (two levels up from src/)
project_root = Path(__file__).resolve().parent.parent
load_dotenv(project_root / ".env")

class Settings:
    """Application settings loaded from environment variables."""

    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///data/company.db")
    MAX_ROWS: int = int(os.getenv("MAX_ROWS", "1000"))
    QUERY_TIMEOUT: int = int(os.getenv("QUERY_TIMEOUT", "10"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    USE_LOCAL_MODEL_FALLBACK: bool = os.getenv("USE_LOCAL_MODEL_FALLBACK", "false").lower() == "true"
    LOCAL_MODEL_NAME: str = os.getenv("LOCAL_MODEL_NAME", "google/flan-t5-base")

    # Derive DB path from DATABASE_URL if SQLite
    @property
    def db_path(self) -> str:
        if self.DATABASE_URL.startswith("sqlite:///"):
            return self.DATABASE_URL.replace("sqlite:///", "")
        return "data/company.db"

    def __repr__(self):
        return f"Settings(db_path={self.db_path}, max_rows={self.MAX_ROWS}, use_fallback={self.USE_LOCAL_MODEL_FALLBACK})"

# Singleton instance
settings = Settings()