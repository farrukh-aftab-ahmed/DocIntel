"""Report generation and retrieval API routes."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from src.models.schemas import ReportFormat, ReportGenerateRequest, ReportGenerateResponse
from src.api.routes.documents import get_pipeline

router = APIRouter(prefix="/reports", tags=["Reports"])

# Track generated reports  (report_id -> file path)
_report_registry: dict[str, Path] = {}


@router.post("/generate", response_model=ReportGenerateResponse, status_code=201)
async def generate_report(request: ReportGenerateRequest) -> ReportGenerateResponse:
    """Generate a compliance report in the requested format (JSON or PDF)."""
    pipeline = get_pipeline()

    try:
        filepath = pipeline.generate_report(
            compliance_id=request.compliance_id,
            fmt=request.format.value,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    report_id = f"rpt_{uuid.uuid4().hex[:8]}"
    _report_registry[report_id] = filepath

    return ReportGenerateResponse(
        report_id=report_id,
        compliance_id=request.compliance_id,
        format=request.format,
        download_url=f"/api/v1/reports/{report_id}/download",
    )


@router.get("/{report_id}/download")
async def download_report(report_id: str) -> FileResponse:
    """Download a previously generated report file."""
    filepath = _report_registry.get(report_id)
    if filepath is None or not filepath.exists():
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")

    media_type = "application/pdf" if filepath.suffix == ".pdf" else "application/json"
    return FileResponse(
        path=str(filepath),
        filename=filepath.name,
        media_type=media_type,
    )


@router.get("/{report_id}")
async def get_report_metadata(report_id: str) -> dict:
    """Get metadata about a generated report."""
    filepath = _report_registry.get(report_id)
    if filepath is None:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")

    return {
        "report_id": report_id,
        "filename": filepath.name,
        "format": "pdf" if filepath.suffix == ".pdf" else "json",
        "size_bytes": filepath.stat().st_size if filepath.exists() else 0,
        "exists": filepath.exists(),
    }
