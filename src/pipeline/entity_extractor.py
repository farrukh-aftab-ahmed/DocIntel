"""Named Entity Recognition (NER) engine for trade finance documents.

Combines spaCy NER with domain-specific regex patterns to extract
structured fields such as monetary amounts, dates, SWIFT/BIC codes,
LC numbers, port names, and Incoterms.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any

import spacy
from spacy.language import Language

from src.config.settings import settings
from src.models.document_types import DocumentType, get_field_spec
from src.models.schemas import ExtractedField, ExtractionResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Regex pattern library for trade-finance fields
# ---------------------------------------------------------------------------

PATTERNS: dict[str, re.Pattern[str]] = {
    # Monetary amounts  e.g. USD 125,000.00  or  EUR125000
    "amount": re.compile(
        r"(?P<currency>[A-Z]{3})\s*(?P<amount>[\d]{1,3}(?:,?\d{3})*(?:\.\d{1,2})?)"
    ),
    # Standalone currency codes
    "currency": re.compile(r"\b(?:USD|EUR|GBP|JPY|CNY|CHF|AED|SAR|INR|SGD|HKD)\b"),
    # Dates  e.g. 15 Jan 2024 / 2024-01-15 / 01/15/2024
    "date": re.compile(
        r"\b(\d{1,2}[\s/-](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s/-]\d{4})\b"
        r"|\b(\d{4}-\d{2}-\d{2})\b"
        r"|\b(\d{2}/\d{2}/\d{4})\b",
        re.IGNORECASE,
    ),
    # SWIFT / BIC codes  e.g. CHASUS33XXX
    "swift_code": re.compile(r"\b[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b"),
    # LC / Documentary Credit numbers
    "lc_number": re.compile(
        r"(?:L/?C|LC|Credit)\s*(?:No\.?|Number|#)\s*[:\-]?\s*([A-Z0-9\-/]{5,20})",
        re.IGNORECASE,
    ),
    # Bill of Lading numbers
    "bl_number": re.compile(
        r"(?:B/?L|BL|Bill\s*of\s*Lading)\s*(?:No\.?|Number|#)\s*[:\-]?\s*([A-Z0-9\-/]{5,20})",
        re.IGNORECASE,
    ),
    # Invoice numbers
    "invoice_number": re.compile(
        r"(?:Invoice|Inv)\s*(?:No\.?|Number|#)\s*[:\-]?\s*([A-Z0-9\-/]{3,20})",
        re.IGNORECASE,
    ),
    # Incoterms 2020
    "incoterms": re.compile(
        r"\b(EXW|FCA|FAS|FOB|CFR|CIF|CPT|CIP|DAP|DPU|DDP)\b"
    ),
    # Port names  (simple heuristic: "Port of <Name>")
    "port": re.compile(
        r"(?:Port\s+of\s+)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)", re.IGNORECASE
    ),
    # Policy / Certificate numbers
    "policy_number": re.compile(
        r"(?:Policy|Certificate)\s*(?:No\.?|Number|#)\s*[:\-]?\s*([A-Z0-9\-/]{5,20})",
        re.IGNORECASE,
    ),
}

INCOTERMS_SET = {"EXW", "FCA", "FAS", "FOB", "CFR", "CIF", "CPT", "CIP", "DAP", "DPU", "DDP"}


class EntityExtractor:
    """Extract structured trade-finance entities from raw OCR text.

    Uses a two-pass approach:
    1. **spaCy NER** -- for organisations, persons, locations, dates, and money.
    2. **Regex patterns** -- for domain-specific identifiers (LC numbers, SWIFT
       codes, Incoterms, etc.) that general-purpose NER models miss.
    """

    def __init__(self) -> None:
        self._nlp: Language | None = None

    @property
    def nlp(self) -> Language:
        """Lazily load spaCy model on first use."""
        if self._nlp is None:
            logger.info("Loading spaCy model: %s", settings.spacy_model)
            self._nlp = spacy.load(settings.spacy_model)
        return self._nlp

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def extract(
        self,
        text: str,
        document_type: DocumentType,
        document_id: str = "",
    ) -> ExtractionResult:
        """Run full entity extraction on *text* and return structured fields."""
        start = time.perf_counter()

        fields: dict[str, ExtractedField] = {}

        # Pass 1 -- spaCy NER
        self._extract_spacy_entities(text, fields)

        # Pass 2 -- regex patterns
        self._extract_regex_entities(text, fields)

        # Pass 3 -- document-type-specific heuristics
        self._apply_document_heuristics(text, document_type, fields)

        elapsed = (time.perf_counter() - start) * 1000

        return ExtractionResult(
            document_id=document_id,
            document_type=document_type,
            fields=fields,
            raw_text=text,
            extraction_time_ms=round(elapsed, 2),
        )

    # ------------------------------------------------------------------
    # Pass 1: spaCy NER
    # ------------------------------------------------------------------

    def _extract_spacy_entities(
        self, text: str, fields: dict[str, ExtractedField]
    ) -> None:
        doc = self.nlp(text[:100_000])  # cap input for very large docs

        org_entities: list[str] = []
        person_entities: list[str] = []
        gpe_entities: list[str] = []

        for ent in doc.ents:
            if ent.label_ == "ORG":
                org_entities.append(ent.text)
            elif ent.label_ == "PERSON":
                person_entities.append(ent.text)
            elif ent.label_ in ("GPE", "LOC"):
                gpe_entities.append(ent.text)
            elif ent.label_ == "MONEY" and "amount" not in fields:
                fields["amount"] = ExtractedField(
                    field_name="amount",
                    value=ent.text,
                    confidence=0.80,
                    source_text=ent.text,
                )
            elif ent.label_ == "DATE" and "date" not in fields:
                fields["date"] = ExtractedField(
                    field_name="date",
                    value=ent.text,
                    confidence=0.80,
                    source_text=ent.text,
                )

        if org_entities:
            fields["organizations"] = ExtractedField(
                field_name="organizations",
                value=list(dict.fromkeys(org_entities)),  # dedupe, preserve order
                confidence=0.85,
            )
        if person_entities:
            fields["persons"] = ExtractedField(
                field_name="persons",
                value=list(dict.fromkeys(person_entities)),
                confidence=0.80,
            )
        if gpe_entities:
            fields["locations"] = ExtractedField(
                field_name="locations",
                value=list(dict.fromkeys(gpe_entities)),
                confidence=0.82,
            )

    # ------------------------------------------------------------------
    # Pass 2: Regex patterns
    # ------------------------------------------------------------------

    def _extract_regex_entities(
        self, text: str, fields: dict[str, ExtractedField]
    ) -> None:
        # Monetary amount
        for match in PATTERNS["amount"].finditer(text):
            currency = match.group("currency")
            raw_amount = match.group("amount").replace(",", "")
            try:
                amount_val = float(raw_amount)
            except ValueError:
                continue
            fields["amount"] = ExtractedField(
                field_name="amount",
                value=amount_val,
                confidence=0.95,
                source_text=match.group(0),
            )
            fields["currency"] = ExtractedField(
                field_name="currency",
                value=currency,
                confidence=0.97,
                source_text=currency,
            )
            break  # take first match as primary amount

        # LC Number
        m = PATTERNS["lc_number"].search(text)
        if m:
            fields["lc_number"] = ExtractedField(
                field_name="lc_number",
                value=m.group(1),
                confidence=0.92,
                source_text=m.group(0),
            )

        # BL Number
        m = PATTERNS["bl_number"].search(text)
        if m:
            fields["bl_number"] = ExtractedField(
                field_name="bl_number",
                value=m.group(1),
                confidence=0.90,
                source_text=m.group(0),
            )

        # Invoice Number
        m = PATTERNS["invoice_number"].search(text)
        if m:
            fields["invoice_number"] = ExtractedField(
                field_name="invoice_number",
                value=m.group(1),
                confidence=0.91,
                source_text=m.group(0),
            )

        # Dates
        dates_found: list[str] = []
        for match in PATTERNS["date"].finditer(text):
            date_str = next(g for g in match.groups() if g is not None)
            dates_found.append(date_str)
        if dates_found:
            fields["dates"] = ExtractedField(
                field_name="dates",
                value=dates_found,
                confidence=0.88,
            )

        # SWIFT codes
        swift_matches = PATTERNS["swift_code"].findall(text)
        if swift_matches:
            fields["swift_codes"] = ExtractedField(
                field_name="swift_codes",
                value=list(dict.fromkeys(swift_matches)),
                confidence=0.93,
            )

        # Incoterms
        incoterm_matches = PATTERNS["incoterms"].findall(text)
        if incoterm_matches:
            fields["incoterms"] = ExtractedField(
                field_name="incoterms",
                value=list(dict.fromkeys(incoterm_matches)),
                confidence=0.96,
            )

        # Ports
        port_matches = PATTERNS["port"].findall(text)
        if port_matches:
            fields["ports"] = ExtractedField(
                field_name="ports",
                value=list(dict.fromkeys(port_matches)),
                confidence=0.84,
            )

        # Policy numbers
        m = PATTERNS["policy_number"].search(text)
        if m:
            fields["policy_number"] = ExtractedField(
                field_name="policy_number",
                value=m.group(1),
                confidence=0.89,
                source_text=m.group(0),
            )

    # ------------------------------------------------------------------
    # Pass 3: Document-specific heuristics
    # ------------------------------------------------------------------

    def _apply_document_heuristics(
        self,
        text: str,
        document_type: DocumentType,
        fields: dict[str, ExtractedField],
    ) -> None:
        """Apply simple heuristic rules that depend on the document type."""
        spec = get_field_spec(document_type)
        text_lower = text.lower()

        # Assign organisation entities to role-specific fields
        orgs = [v for v in (fields.get("organizations") or ExtractedField(field_name="", value=[])).value if isinstance(v, str)]

        if document_type == DocumentType.COMMERCIAL_INVOICE:
            self._assign_party(orgs, "seller", 0, fields)
            self._assign_party(orgs, "buyer", 1, fields)
        elif document_type == DocumentType.BILL_OF_LADING:
            self._assign_party(orgs, "shipper", 0, fields)
            self._assign_party(orgs, "consignee", 1, fields)
            self._assign_party(orgs, "carrier", 2, fields)
            if "clean on board" in text_lower or "shipped on board" in text_lower:
                fields["clean_on_board"] = ExtractedField(
                    field_name="clean_on_board", value=True, confidence=0.87
                )
        elif document_type == DocumentType.LETTER_OF_CREDIT:
            self._assign_party(orgs, "issuing_bank", 0, fields)
            self._assign_party(orgs, "beneficiary", 1, fields)
            self._assign_party(orgs, "applicant", 2, fields)

        # Partial shipments flag
        if "partial shipment" in text_lower:
            allowed = "not allowed" not in text_lower and "prohibited" not in text_lower
            fields["partial_shipments"] = ExtractedField(
                field_name="partial_shipments", value=allowed, confidence=0.85
            )

    @staticmethod
    def _assign_party(
        orgs: list[str],
        field_name: str,
        index: int,
        fields: dict[str, ExtractedField],
    ) -> None:
        if field_name not in fields and len(orgs) > index:
            fields[field_name] = ExtractedField(
                field_name=field_name,
                value=orgs[index],
                confidence=0.75,
            )
