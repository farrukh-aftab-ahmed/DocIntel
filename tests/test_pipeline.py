import pytest
from src.pipeline.orchestrator import PipelineOrchestrator
from src.models.schemas import DocumentInput, ProcessingResult
from src.models.document_types import DocumentType


class TestPipelineIntegration:
    def test_document_input_creation(self):
        doc = DocumentInput(
            filename="invoice_001.pdf",
            document_type=DocumentType.COMMERCIAL_INVOICE,
            content_base64="dGVzdA==",
        )
        assert doc.filename == "invoice_001.pdf"
        assert doc.document_type == DocumentType.COMMERCIAL_INVOICE

    def test_document_type_enum(self):
        assert DocumentType.BILL_OF_LADING.value == "bill_of_lading"
        assert DocumentType.LETTER_OF_CREDIT.value == "letter_of_credit"
        assert DocumentType.COMMERCIAL_INVOICE.value == "commercial_invoice"

    def test_orchestrator_instantiation(self):
        orch = PipelineOrchestrator()
        assert orch is not None
