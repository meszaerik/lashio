from functools import lru_cache
from pathlib import Path
import os

from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "Lashio"
    app_env: str = "local"
    database_url: str = "sqlite:///./data/dreamlashes.sqlite3"
    file_storage_root: Path = Path("./data")
    uploads_dir: Path = Path("./data/uploads")
    rendered_pages_dir: Path = Path("./data/rendered-pages")
    exports_dir: Path = Path("./data/exports")
    openai_api_key: str | None = None
    openai_model: str = "gpt-5.5"
    openai_pdf_analysis_model: str = "gpt-5.4-mini"
    openai_eye_photo_analysis_model: str = "gpt-5.5"
    openai_timeout_seconds: float = 20.0
    openai_eye_photo_timeout_seconds: float = 90.0
    ai_monthly_credit_limit: int = 50
    cors_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3002",
        "http://127.0.0.1:3002",
    )
    secret_key: str = "change-me-in-local-development"


def _split_origins(value: str) -> tuple[str, ...]:
    origins = tuple(item.strip() for item in value.split(",") if item.strip())
    return origins or (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3002",
        "http://127.0.0.1:3002",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings(
        app_name=os.getenv("APP_NAME", "Lashio"),
        app_env=os.getenv("APP_ENV", "local"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///./data/dreamlashes.sqlite3"),
        file_storage_root=Path(os.getenv("FILE_STORAGE_ROOT", "./data")),
        uploads_dir=Path(os.getenv("UPLOADS_DIR", "./data/uploads")),
        rendered_pages_dir=Path(os.getenv("RENDERED_PAGES_DIR", "./data/rendered-pages")),
        exports_dir=Path(os.getenv("EXPORTS_DIR", "./data/exports")),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-5.5"),
        openai_pdf_analysis_model=os.getenv(
            "OPENAI_PDF_ANALYSIS_MODEL",
            "gpt-5.4-mini",
        ),
        openai_eye_photo_analysis_model=os.getenv(
            "OPENAI_EYE_PHOTO_ANALYSIS_MODEL",
            "gpt-5.5",
        ),
        openai_timeout_seconds=float(os.getenv("OPENAI_TIMEOUT_SECONDS", "20")),
        openai_eye_photo_timeout_seconds=float(
            os.getenv("OPENAI_EYE_PHOTO_TIMEOUT_SECONDS", "90")
        ),
        ai_monthly_credit_limit=int(os.getenv("AI_MONTHLY_CREDIT_LIMIT", "50")),
        cors_origins=_split_origins(
            os.getenv(
                "CORS_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3002,http://127.0.0.1:3002",
            )
        ),
        secret_key=os.getenv("SECRET_KEY", "change-me-in-local-development"),
    )
