"""FastAPI application entry point for the DocIntel service."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config.settings import settings
from src.models.schemas import HealthResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

app = FastAPI(
    title=settings.app_name,
    description=(
        "AI-Powered Document Intelligence & Compliance Engine for Trade Finance. "
        "Combines OCR, NLP-based entity extraction, and rule-based validation "
        "against UCP 600 standards."
    ),
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

from src.api.routes.documents import router as documents_router  # noqa: E402
from src.api.routes.compliance import router as compliance_router  # noqa: E402
from src.api.routes.reports import router as reports_router  # noqa: E402

app.include_router(documents_router, prefix=settings.api_prefix)
app.include_router(compliance_router, prefix=settings.api_prefix)
app.include_router(reports_router, prefix=settings.api_prefix)

# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check() -> HealthResponse:
    """Return service health status and configuration summary."""
    return HealthResponse(
        status="healthy",
        version=settings.app_version,
        ocr_engine=settings.ocr_engine,
        spacy_model=settings.spacy_model,
    )


# ---------------------------------------------------------------------------
# Startup / shutdown hooks
# ---------------------------------------------------------------------------


@app.on_event("startup")
async def on_startup() -> None:
    settings.ensure_directories()
    logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO))
    logger.info(
        "DocIntel v%s starting -- OCR=%s  NLP=%s",
        settings.app_version,
        settings.ocr_engine,
        settings.spacy_model,
    )


@app.on_event("shutdown")
async def on_shutdown() -> None:
    logger.info("DocIntel shutting down.")
