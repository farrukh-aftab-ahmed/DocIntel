"""Application configuration using Pydantic Settings."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """DocIntel application settings.

    All values can be overridden via environment variables prefixed with
    ``DOCINTEL_``.  A ``.env`` file in the project root is loaded
    automatically when present.
    """

    model_config = SettingsConfigDict(
        env_prefix="DOCINTEL_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # --- Application ---
    app_name: str = "DocIntel"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # --- OCR ---
    ocr_engine: Literal["tesseract"] = "tesseract"
    tesseract_path: str = "/usr/bin/tesseract"
    ocr_dpi: int = 300
    ocr_language: str = "eng"

    # --- NLP ---
    spacy_model: str = "en_core_web_lg"
    confidence_threshold: float = 0.75

    # --- Storage ---
    storage_path: Path = Path("./data/documents")
    reports_path: Path = Path("./data/reports")
    max_upload_size_mb: int = 50

    # --- Redis (optional task queue) ---
    redis_url: str = "redis://localhost:6379/0"

    # --- API ---
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = ["*"]

    def ensure_directories(self) -> None:
        """Create storage directories if they do not exist."""
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.reports_path.mkdir(parents=True, exist_ok=True)


# Singleton instance
settings = Settings()
