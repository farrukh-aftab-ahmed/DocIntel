"""Pydantic models for API request/response schemas and internal data transfer."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from src.models.document_types import DocumentType


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"


class ComplianceStatus(str, Enum):
    COMPLIANT = "compliant"
    DISCREPANCIES_FOUND = "discrepancies_found"
    REVIEW_REQUIRED = "review_required"
    NOT_CHECKED = "not_checked"


class DiscrepancySeverity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    WARNING = "warning"


class ReportFormat(str, Enum):
    JSON = "json"
    PDF = "pdf"


# ---------------------------------------------------------------------------
# Entity Extraction
# ---------------------------------------------------------------------------

class ExtractedField(BaseModel):
    """A single field extracted by the NER / pattern engine."""

    field_name: str
    value: Any
    confidence: float = Field(ge=0.0, le=1.0)
    source_text: str | None = None
    bounding_box: list[int] | None = None  # [x, y, w, h] from OCR


class ExtractionResult(BaseModel):
    """Full entity extraction output for a document."""

    document_id: str
    document_type: DocumentType
    fields: dict[str, ExtractedField] = Field(default_factory=dict)
    raw_text: str = ""
    ocr_confidence: float = 0.0
    extraction_time_ms: float = 0.0


# ---------------------------------------------------------------------------
# Compliance / Validation
# ---------------------------------------------------------------------------

class Discrepancy(BaseModel):
    """A single compliance discrepancy detected by the validation engine."""

    rule_id: str
    article: str = ""
    severity: DiscrepancySeverity
    field: str
    expected: Any = None
    found: Any = None
    message: str


class ComplianceResult(BaseModel):
    """Outcome of a compliance check against one or more rulesets."""

    compliance_id: str = Field(default_factory=lambda: f"comp_{uuid.uuid4().hex[:8]}")
    document_id: str
    overall_status: ComplianceStatus = ComplianceStatus.NOT_CHECKED
    discrepancies: list[Discrepancy] = Field(default_factory=list)
    passed_rules: int = 0
    failed_rules: int = 0
    warnings: int = 0
    checked_at: datetime = Field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# Document
# ---------------------------------------------------------------------------

class DocumentRecord(BaseModel):
    """Persistent record of an uploaded document."""

    document_id: str = Field(default_factory=lambda: f"doc_{uuid.uuid4().hex[:8]}")
    filename: str
    document_type: DocumentType = DocumentType.UNKNOWN
    status: ProcessingStatus = ProcessingStatus.PENDING
    file_path: str = ""
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    extraction: ExtractionResult | None = None
    compliance: ComplianceResult | None = None
    processing_time_ms: float = 0.0


# ---------------------------------------------------------------------------
# API Request / Response Models
# ---------------------------------------------------------------------------

class DocumentUploadResponse(BaseModel):
    document_id: str
    status: ProcessingStatus
    document_type: DocumentType
    extracted_entities: dict[str, Any] = Field(default_factory=dict)
    processing_time_ms: float = 0.0


class ComplianceCheckRequest(BaseModel):
    document_id: str
    ruleset: str = "ucp600"
    lc_terms: dict[str, Any] = Field(default_factory=dict)


class ComplianceCheckResponse(BaseModel):
    compliance_id: str
    document_id: str
    overall_status: ComplianceStatus
    discrepancies: list[Discrepancy] = Field(default_factory=list)
    passed_rules: int = 0
    failed_rules: int = 0
    warnings: int = 0


class ReportGenerateRequest(BaseModel):
    compliance_id: str
    format: ReportFormat = ReportFormat.JSON


class ReportGenerateResponse(BaseModel):
    report_id: str
    compliance_id: str
    format: ReportFormat
    download_url: str


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str
    ocr_engine: str
    spacy_model: str
