"""Supported document type definitions for the DocIntel pipeline."""

from __future__ import annotations

from enum import Enum
from typing import Any


class DocumentType(str, Enum):
    """Trade finance document types supported by DocIntel."""

    LETTER_OF_CREDIT = "letter_of_credit"
    COMMERCIAL_INVOICE = "commercial_invoice"
    BILL_OF_LADING = "bill_of_lading"
    PACKING_LIST = "packing_list"
    CERTIFICATE_OF_ORIGIN = "certificate_of_origin"
    INSURANCE_CERTIFICATE = "insurance_certificate"
    DRAFT_BILL_OF_EXCHANGE = "draft_bill_of_exchange"
    INSPECTION_CERTIFICATE = "inspection_certificate"
    UNKNOWN = "unknown"


# Fields expected per document type -- drives extraction and validation
DOCUMENT_FIELD_SPECS: dict[DocumentType, dict[str, Any]] = {
    DocumentType.LETTER_OF_CREDIT: {
        "label": "Letter of Credit",
        "required_fields": [
            "lc_number",
            "issuing_bank",
            "beneficiary",
            "applicant",
            "amount",
            "currency",
            "expiry_date",
            "issue_date",
        ],
        "optional_fields": [
            "advising_bank",
            "latest_shipment_date",
            "port_of_loading",
            "port_of_discharge",
            "goods_description",
            "incoterms",
            "partial_shipments",
            "transhipment",
        ],
        "keywords": [
            "letter of credit",
            "irrevocable",
            "documentary credit",
            "l/c",
            "lc no",
        ],
    },
    DocumentType.COMMERCIAL_INVOICE: {
        "label": "Commercial Invoice",
        "required_fields": [
            "invoice_number",
            "invoice_date",
            "seller",
            "buyer",
            "amount",
            "currency",
            "goods_description",
        ],
        "optional_fields": [
            "lc_reference",
            "incoterms",
            "payment_terms",
            "line_items",
            "tax_amount",
            "total_amount",
        ],
        "keywords": [
            "commercial invoice",
            "invoice no",
            "invoice number",
            "tax invoice",
        ],
    },
    DocumentType.BILL_OF_LADING: {
        "label": "Bill of Lading",
        "required_fields": [
            "bl_number",
            "shipper",
            "consignee",
            "carrier",
            "port_of_loading",
            "port_of_discharge",
            "shipment_date",
        ],
        "optional_fields": [
            "vessel_name",
            "voyage_number",
            "container_numbers",
            "gross_weight",
            "measurement",
            "notify_party",
            "freight_terms",
            "clean_on_board",
        ],
        "keywords": [
            "bill of lading",
            "b/l",
            "shipped on board",
            "ocean bill",
        ],
    },
    DocumentType.PACKING_LIST: {
        "label": "Packing List",
        "required_fields": [
            "reference_number",
            "shipper",
            "consignee",
            "package_count",
            "gross_weight",
        ],
        "optional_fields": [
            "net_weight",
            "dimensions",
            "marks_and_numbers",
            "line_items",
        ],
        "keywords": [
            "packing list",
            "package list",
            "packing specification",
        ],
    },
    DocumentType.CERTIFICATE_OF_ORIGIN: {
        "label": "Certificate of Origin",
        "required_fields": [
            "certificate_number",
            "exporter",
            "consignee",
            "country_of_origin",
            "goods_description",
        ],
        "optional_fields": [
            "hs_codes",
            "issuing_authority",
            "manufacturer",
        ],
        "keywords": [
            "certificate of origin",
            "country of origin",
            "origin certificate",
        ],
    },
    DocumentType.INSURANCE_CERTIFICATE: {
        "label": "Insurance Certificate",
        "required_fields": [
            "policy_number",
            "insured_party",
            "coverage_amount",
            "currency",
            "risks_covered",
        ],
        "optional_fields": [
            "insurer",
            "voyage_details",
            "claims_agent",
            "effective_date",
        ],
        "keywords": [
            "insurance certificate",
            "insurance policy",
            "marine insurance",
            "cargo insurance",
        ],
    },
}


def get_field_spec(doc_type: DocumentType) -> dict[str, Any]:
    """Return the field specification for a given document type."""
    return DOCUMENT_FIELD_SPECS.get(doc_type, {"required_fields": [], "optional_fields": [], "keywords": []})


def detect_document_type(text: str) -> DocumentType:
    """Heuristically detect document type from raw text content.

    Scores each document type by counting keyword matches in the
    normalised text and returns the highest-scoring type.
    """
    text_lower = text.lower()
    best_type = DocumentType.UNKNOWN
    best_score = 0

    for doc_type, spec in DOCUMENT_FIELD_SPECS.items():
        score = sum(1 for kw in spec["keywords"] if kw in text_lower)
        if score > best_score:
            best_score = score
            best_type = doc_type

    return best_type
