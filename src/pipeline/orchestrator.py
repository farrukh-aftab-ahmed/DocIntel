"""Pipeline orchestrator -- chains OCR, NER, validation, and reporting.

The :class:`PipelineOrchestrator` is the single entry point that drives a
document through every processing stage and returns a unified result.
"""

from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path
from typing import Any, BinaryIO

from src.config.settings import settings
from src.models.document_types import DocumentType, detect_document_type
from src.models.schemas import (
    ComplianceResult,
    DocumentRecord,
    ExtractionResult,
    ProcessingStatus,
)
from src.pipeline.entity_extractor import EntityExtractor
from src.pipeline.ocr_engine import OCREngine
from src.pipeline.report_generator import ReportGenerator
from src.pipeline.validators.field_validator import FieldValidator
from src.pipeline.validators.ucp600 import UCP600Validator

logger = logging.getLogger(__name__)


class PipelineOrchestrator:
    """End-to-end document intelligence pipeline.

    Stages
    ------
    1. **OCR** -- extract text from PDF / image.
    2. **NER** -- extract trade-finance entities from the raw text.
    3. **Validation** -- run compliance rules against extracted data.
    4. **Reporting** -- produce JSON / PDF audit reports.
    """

    def __init__(self) -> None:
        self.ocr = OCREngine()
        self.extractor = EntityExtractor()
        self.ucp600_validator = UCP600Validator()
        self.field_validator = FieldValidator()
        self.reporter = ReportGenerator()

        # In-memory document store (swap for a database in production)
        self._documents: dict[str, DocumentRecord] = {}

    # ------------------------------------------------------------------
    # Full pipeline
    # ------------------------------------------------------------------

    def process_document(
        self,
        file_path: str | Path | None = None,
        file_data: bytes | BinaryIO | None = None,
        filename: str = "document.pdf",
        document_type: DocumentType | None = None,
        lc_terms: dict[str, Any] | None = None,
    ) -> DocumentRecord:
        """Run the complete pipeline on a single document.

        Parameters
        ----------
        file_path:
            Path to the document on disk.
        file_data:
            Raw bytes or file-like object (used for API uploads).
        filename:
            Original filename (needed when using *file_data*).
        document_type:
            Explicit document type.  If ``None``, the pipeline will
            attempt automatic detection from the extracted text.
        lc_terms:
            LC terms to validate against (optional).

        Returns
        -------
        DocumentRecord
            Complete processing result with extraction and compliance data.
        """
        start = time.perf_counter()
        doc_id = f"doc_{uuid.uuid4().hex[:8]}"

        record = DocumentRecord(
            document_id=doc_id,
            filename=filename,
            status=ProcessingStatus.PROCESSING,
        )

        try:
            # --- Stage 1: OCR ---
            logger.info("[%s] Stage 1: OCR", doc_id)
            if file_path:
                ocr_result = self.ocr.process_file(file_path)
                record.file_path = str(file_path)
            elif file_data:
                saved_path = self._save_upload(file_data, filename, doc_id)
                ocr_result = self.ocr.process_file(saved_path)
                record.file_path = str(saved_path)
            else:
                raise ValueError("Either file_path or file_data must be provided.")

            # --- Stage 2: Entity Extraction ---
            logger.info("[%s] Stage 2: NER  (text length=%d)", doc_id, len(ocr_result.full_text))
            if document_type is None:
                document_type = detect_document_type(ocr_result.full_text)
            record.document_type = document_type

            extraction = self.extractor.extract(
                text=ocr_result.full_text,
                document_type=document_type,
                document_id=doc_id,
            )
            extraction.ocr_confidence = ocr_result.mean_confidence
            record.extraction = extraction

            # --- Stage 3: Validation ---
            logger.info("[%s] Stage 3: Validation", doc_id)
            compliance = self._run_validation(extraction, lc_terms)
            record.compliance = compliance

            # --- Done ---
            record.status = ProcessingStatus.PROCESSED

        except Exception:
            logger.exception("[%s] Pipeline failed", doc_id)
            record.status = ProcessingStatus.FAILED

        record.processing_time_ms = round((time.perf_counter() - start) * 1000, 2)
        self._documents[doc_id] = record
        logger.info(
            "[%s] Pipeline complete -- status=%s  time=%.0fms",
            doc_id,
            record.status.value,
            record.processing_time_ms,
        )
        return record

    # ------------------------------------------------------------------
    # Compliance-only (for documents already extracted)
    # ------------------------------------------------------------------

    def run_compliance(
        self,
        document_id: str,
        lc_terms: dict[str, Any] | None = None,
        ruleset: str = "ucp600",
    ) -> ComplianceResult:
        """Run compliance checks on a previously processed document."""
        record = self._documents.get(document_id)
        if record is None or record.extraction is None:
            raise ValueError(f"Document '{document_id}' not found or not yet extracted.")

        compliance = self._run_validation(record.extraction, lc_terms, ruleset)
        record.compliance = compliance
        return compliance

    # ------------------------------------------------------------------
    # Report generation
    # ------------------------------------------------------------------

    def generate_report(
        self, compliance_id: str, fmt: str = "json"
    ) -> Path:
        """Generate a report for a given compliance result."""
        for record in self._documents.values():
            if record.compliance and record.compliance.compliance_id == compliance_id:
                return self.reporter.generate(
                    record.compliance, record.extraction, fmt=fmt
                )
        raise ValueError(f"Compliance result '{compliance_id}' not found.")

    # ------------------------------------------------------------------
    # Document look-up
    # ------------------------------------------------------------------

    def get_document(self, document_id: str) -> DocumentRecord | None:
        return self._documents.get(document_id)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _run_validation(
        self,
        extraction: ExtractionResult,
        lc_terms: dict[str, Any] | None = None,
        ruleset: str = "ucp600",
    ) -> ComplianceResult:
        """Execute validators and merge results."""
        all_discrepancies = []

        if ruleset in ("ucp600", "all"):
            all_discrepancies.extend(
                self.ucp600_validator.validate(extraction, lc_terms)
            )

        if ruleset in ("field_consistency", "all"):
            all_discrepancies.extend(
                self.field_validator.validate(extraction, lc_terms)
            )

        # Always run field consistency as supplementary
        if ruleset == "ucp600":
            all_discrepancies.extend(
                self.field_validator.validate(extraction, lc_terms)
            )

        return self.ucp600_validator.validate_full(extraction, lc_terms)

    def _save_upload(
        self, data: bytes | BinaryIO, filename: str, doc_id: str
    ) -> Path:
        """Persist uploaded file bytes to the storage directory."""
        settings.ensure_directories()
        suffix = Path(filename).suffix
        dest = settings.storage_path / f"{doc_id}{suffix}"
        raw = data.read() if hasattr(data, "read") else data
        dest.write_bytes(raw)
        return dest
