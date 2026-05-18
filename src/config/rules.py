"""Compliance rule definitions for trade finance document validation.

Rules are structured as declarative dictionaries so they can be loaded from
external YAML/JSON configuration in future versions without code changes.
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class Severity(str, Enum):
    """Discrepancy severity levels."""

    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    WARNING = "warning"


class RuleCategory(str, Enum):
    """Logical grouping of compliance rules."""

    DOCUMENT_PRESENTATION = "document_presentation"
    AMOUNT_CONSISTENCY = "amount_consistency"
    DATE_COMPLIANCE = "date_compliance"
    PARTY_VERIFICATION = "party_verification"
    GOODS_DESCRIPTION = "goods_description"
    TRANSPORT_DOCUMENT = "transport_document"
    INSURANCE = "insurance"


# ---------------------------------------------------------------------------
# UCP 600 Rule Definitions
# ---------------------------------------------------------------------------

UCP600_RULES: list[dict[str, Any]] = [
    # --- Article 14: Standard for Examination of Documents ---
    {
        "rule_id": "UCP600_ART14A_PRESENTATION_PERIOD",
        "article": "14(a)",
        "description": (
            "Documents must be presented within the period stipulated in the "
            "credit, or within 21 calendar days after the date of shipment if "
            "no period is specified."
        ),
        "category": RuleCategory.DATE_COMPLIANCE,
        "severity": Severity.CRITICAL,
        "field": "presentation_date",
        "max_days_after_shipment": 21,
    },
    {
        "rule_id": "UCP600_ART14D_DATA_CONSISTENCY",
        "article": "14(d)",
        "description": (
            "Data in a document need not be identical to, but must not conflict "
            "with, data in that document, any other stipulated document, or the credit."
        ),
        "category": RuleCategory.DOCUMENT_PRESENTATION,
        "severity": Severity.CRITICAL,
        "field": "__cross_document__",
    },
    {
        "rule_id": "UCP600_ART14E_NON_STIPULATED_DOCS",
        "article": "14(e)",
        "description": (
            "Documents not stipulated in the credit will not be examined and "
            "shall be returned to the presenter."
        ),
        "category": RuleCategory.DOCUMENT_PRESENTATION,
        "severity": Severity.WARNING,
        "field": "document_type",
    },
    # --- Article 18: Commercial Invoice ---
    {
        "rule_id": "UCP600_ART18A_INVOICE_ISSUER",
        "article": "18(a)(i)",
        "description": "A commercial invoice must appear to have been issued by the beneficiary.",
        "category": RuleCategory.PARTY_VERIFICATION,
        "severity": Severity.CRITICAL,
        "field": "invoice_issuer",
    },
    {
        "rule_id": "UCP600_ART18A_APPLICANT",
        "article": "18(a)(ii)",
        "description": "A commercial invoice must be made out in the name of the applicant.",
        "category": RuleCategory.PARTY_VERIFICATION,
        "severity": Severity.CRITICAL,
        "field": "invoice_applicant",
    },
    {
        "rule_id": "UCP600_ART18B_CURRENCY",
        "article": "18(b)",
        "description": "The currency of the invoice must match the currency stated in the credit.",
        "category": RuleCategory.AMOUNT_CONSISTENCY,
        "severity": Severity.CRITICAL,
        "field": "currency",
    },
    {
        "rule_id": "UCP600_ART18C_AMOUNT",
        "article": "18(c)",
        "description": (
            "The invoice amount must not exceed the amount allowed by the credit."
        ),
        "category": RuleCategory.AMOUNT_CONSISTENCY,
        "severity": Severity.CRITICAL,
        "field": "amount",
    },
    {
        "rule_id": "UCP600_ART18C_GOODS_DESC",
        "article": "18(c)",
        "description": (
            "The description of goods in the invoice must correspond with "
            "the description in the credit."
        ),
        "category": RuleCategory.GOODS_DESCRIPTION,
        "severity": Severity.MAJOR,
        "field": "goods_description",
    },
    # --- Article 19: Transport Document Covering Multiple Modes ---
    {
        "rule_id": "UCP600_ART19_CARRIER",
        "article": "19(a)(i)",
        "description": (
            "A transport document must indicate the name of the carrier and "
            "be signed by the carrier or a named agent."
        ),
        "category": RuleCategory.TRANSPORT_DOCUMENT,
        "severity": Severity.CRITICAL,
        "field": "carrier_name",
    },
    # --- Article 20: Bill of Lading ---
    {
        "rule_id": "UCP600_ART20A_BL_SIGNING",
        "article": "20(a)(i)",
        "description": (
            "A bill of lading must indicate the name of the carrier and be "
            "signed by the carrier, master, or a named agent."
        ),
        "category": RuleCategory.TRANSPORT_DOCUMENT,
        "severity": Severity.CRITICAL,
        "field": "bl_signature",
    },
    {
        "rule_id": "UCP600_ART20A_PORT_LOADING",
        "article": "20(a)(ii)",
        "description": (
            "The bill of lading must indicate that the goods have been shipped "
            "on board at the port of loading stated in the credit."
        ),
        "category": RuleCategory.TRANSPORT_DOCUMENT,
        "severity": Severity.CRITICAL,
        "field": "port_of_loading",
    },
    {
        "rule_id": "UCP600_ART20A_PORT_DISCHARGE",
        "article": "20(a)(iii)",
        "description": "Port of discharge must match the credit terms.",
        "category": RuleCategory.TRANSPORT_DOCUMENT,
        "severity": Severity.CRITICAL,
        "field": "port_of_discharge",
    },
    # --- Article 26: On Deck, Shipper's Load and Count ---
    {
        "rule_id": "UCP600_ART26A_CLEAN_BL",
        "article": "26(a)",
        "description": (
            "A transport document must not bear a clause or notation that "
            "expressly declares a defective condition of the goods or packaging."
        ),
        "category": RuleCategory.TRANSPORT_DOCUMENT,
        "severity": Severity.MAJOR,
        "field": "clean_on_board",
    },
    # --- Article 28: Insurance ---
    {
        "rule_id": "UCP600_ART28E_COVERAGE_AMOUNT",
        "article": "28(f)(ii)",
        "description": (
            "Insurance coverage must be at least 110%% of the CIF or CIP value "
            "of the goods."
        ),
        "category": RuleCategory.INSURANCE,
        "severity": Severity.CRITICAL,
        "field": "insurance_coverage",
        "min_coverage_pct": 110.0,
    },
    {
        "rule_id": "UCP600_ART28_CURRENCY",
        "article": "28(f)(iii)",
        "description": "Insurance must be in the same currency as the credit.",
        "category": RuleCategory.INSURANCE,
        "severity": Severity.MAJOR,
        "field": "insurance_currency",
    },
    # --- Date Rules ---
    {
        "rule_id": "UCP600_EXPIRY_DATE",
        "article": "6(d)(i)",
        "description": "Documents must be presented on or before the LC expiry date.",
        "category": RuleCategory.DATE_COMPLIANCE,
        "severity": Severity.CRITICAL,
        "field": "expiry_date",
    },
    {
        "rule_id": "UCP600_LATEST_SHIPMENT",
        "article": "6(d)(ii)",
        "description": (
            "Shipment must occur on or before the latest shipment date if specified."
        ),
        "category": RuleCategory.DATE_COMPLIANCE,
        "severity": Severity.CRITICAL,
        "field": "latest_shipment_date",
    },
    # --- Tolerance Rules ---
    {
        "rule_id": "UCP600_ART30A_QUANTITY_TOLERANCE",
        "article": "30(a)",
        "description": (
            "A tolerance of +/- 5%% in quantity is allowed when the credit "
            "does not state that a specific quantity must not be exceeded."
        ),
        "category": RuleCategory.AMOUNT_CONSISTENCY,
        "severity": Severity.MAJOR,
        "field": "quantity",
        "tolerance_pct": 5.0,
    },
    {
        "rule_id": "UCP600_ART30B_AMOUNT_TOLERANCE",
        "article": "30(b)",
        "description": (
            "A tolerance of +/- 10%% in the amount is allowed when the credit "
            "does not state an exact amount and partial shipments are permitted."
        ),
        "category": RuleCategory.AMOUNT_CONSISTENCY,
        "severity": Severity.MAJOR,
        "field": "amount",
        "tolerance_pct": 10.0,
    },
]

# Index rules by ID for fast look-up
UCP600_RULE_INDEX: dict[str, dict[str, Any]] = {
    rule["rule_id"]: rule for rule in UCP600_RULES
}
