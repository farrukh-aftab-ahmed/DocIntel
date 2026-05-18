"""Document upload and processing API routes."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from src.models.document_types import DocumentType
from src.models.schemas import DocumentRecord, DocumentUploadResponse, ProcessingStatus
from src.pipeline.orchestrator import PipelineOrchestrator

router = APIRouter(prefix="/documents", tags=["Documents"])

# Shared pipeline instance
_pipeline = PipelineOrchestrator()


def get_pipeline() -> PipelineOrchestrator:
    """Return the shared pipeline orchestrator."""
    return _pipeline


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/upload", response_model=DocumentUploadResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(..., description="PDF or image file to process"),
    document_type: str = Form(
        default="auto",
        description="Document type hint (e.g. letter_of_credit, commercial_invoice). Use 'auto' for detection.",
    ),
) -> DocumentUploadResponse:
    """Upload a trade-finance document for OCR, entity extraction, and compliance analysis."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")

    allowed_extensions = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif"}
    suffix = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if suffix not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Allowed: {', '.join(sorted(allowed_extensions))}",
        )

    doc_type: DocumentType | None = None
    if document_type != "auto":
        try:
            doc_type = DocumentType(document_type)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown document_type '{document_type}'. Use one of: {[t.value for t in DocumentType]}",
            )

    contents = await file.read()
    record = _pipeline.process_document(
        file_data=contents,
        filename=file.filename,
        document_type=doc_type,
    )

    extracted = {}
    if record.extraction:
        extracted = {
            name: {"value": f.value, "confidence": f.confidence}
            for name, f in record.extraction.fields.items()
        }

    return DocumentUploadResponse(
        document_id=record.document_id,
        status=record.status,
        document_type=record.document_type,
        extracted_entities=extracted,
        processing_time_ms=record.processing_time_ms,
    )


@router.get("/{document_id}", response_model=DocumentRecord)
async def get_document(document_id: str) -> DocumentRecord:
    """Retrieve a previously processed document by ID."""
    record = _pipeline.get_document(document_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")
    return record


@router.get("/{document_id}/status")
async def get_document_status(document_id: str) -> dict:
    """Check the processing status of a document."""
    record = _pipeline.get_document(document_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")
    return {
        "document_id": record.document_id,
        "status": record.status.value,
        "processing_time_ms": record.processing_time_ms,
    }
