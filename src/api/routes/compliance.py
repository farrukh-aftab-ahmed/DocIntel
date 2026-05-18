"""Compliance check API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from src.models.schemas import (
    ComplianceCheckRequest,
    ComplianceCheckResponse,
    DiscrepancySeverity,
)
from src.api.routes.documents import get_pipeline

router = APIRouter(prefix="/compliance", tags=["Compliance"])


@router.post("/check", response_model=ComplianceCheckResponse, status_code=200)
async def run_compliance_check(request: ComplianceCheckRequest) -> ComplianceCheckResponse:
    """Run a compliance check on a previously uploaded document.

    Applies the specified ruleset (default: ``ucp600``) against the
    document's extracted data and the provided LC terms.
    """
    pipeline = get_pipeline()
    record = pipeline.get_document(request.document_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Document '{request.document_id}' not found.")

    if record.extraction is None:
        raise HTTPException(
            status_code=422,
            detail=f"Document '{request.document_id}' has not been processed yet.",
        )

    try:
        result = pipeline.run_compliance(
            document_id=request.document_id,
            lc_terms=request.lc_terms,
            ruleset=request.ruleset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return ComplianceCheckResponse(
        compliance_id=result.compliance_id,
        document_id=result.document_id,
        overall_status=result.overall_status,
        discrepancies=result.discrepancies,
        passed_rules=result.passed_rules,
        failed_rules=result.failed_rules,
        warnings=result.warnings,
    )


@router.get("/{document_id}/summary")
async def get_compliance_summary(document_id: str) -> dict:
    """Get a quick compliance summary for a document."""
    pipeline = get_pipeline()
    record = pipeline.get_document(document_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")

    if record.compliance is None:
        return {
            "document_id": document_id,
            "status": "not_checked",
            "message": "No compliance check has been run for this document.",
        }

    c = record.compliance
    critical_count = sum(
        1 for d in c.discrepancies if d.severity == DiscrepancySeverity.CRITICAL
    )

    return {
        "document_id": document_id,
        "compliance_id": c.compliance_id,
        "status": c.overall_status.value,
        "passed": c.passed_rules,
        "failed": c.failed_rules,
        "warnings": c.warnings,
        "critical_discrepancies": critical_count,
    }
