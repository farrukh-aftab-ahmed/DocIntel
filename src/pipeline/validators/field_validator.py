"""Cross-field consistency validator.

Checks that fields extracted from a document are internally consistent --
for example, that line-item totals add up to the invoice total, that dates
are in logical order, and that party names are consistent across fields.
"""

from __future__ import annotations

import logging
from typing import Any

from dateutil import parser as dateparser

from src.models.schemas import (
    Discrepancy,
    DiscrepancySeverity,
    ExtractionResult,
    ExtractedField,
)
from src.pipeline.validators.base import BaseValidator

logger = logging.getLogger(__name__)


def _field_value(extraction: ExtractionResult, name: str) -> Any | None:
    field = extraction.fields.get(name)
    return field.value if field else None


class FieldValidator(BaseValidator):
    """Validate internal consistency of extracted fields."""

    @property
    def name(self) -> str:
        return "Cross-Field Consistency Validator"

    @property
    def ruleset_id(self) -> str:
        return "field_consistency"

    def validate(
        self,
        extraction: ExtractionResult,
        lc_terms: dict[str, Any] | None = None,
    ) -> list[Discrepancy]:
        discrepancies: list[Discrepancy] = []

        discrepancies.extend(self._check_date_ordering(extraction))
        discrepancies.extend(self._check_amount_consistency(extraction))
        discrepancies.extend(self._check_party_consistency(extraction))
        discrepancies.extend(self._check_required_fields(extraction))
        discrepancies.extend(self._check_confidence_thresholds(extraction))

        return discrepancies

    # ------------------------------------------------------------------
    # Date ordering
    # ------------------------------------------------------------------

    def _check_date_ordering(
        self, extraction: ExtractionResult
    ) -> list[Discrepancy]:
        """Ensure dates follow a logical chronological order."""
        date_fields = [
            ("issue_date", "shipment_date"),
            ("shipment_date", "expiry_date"),
            ("invoice_date", "expiry_date"),
        ]

        results: list[Discrepancy] = []
        for earlier_name, later_name in date_fields:
            earlier = _field_value(extraction, earlier_name)
            later = _field_value(extraction, later_name)
            if earlier is None or later is None:
                continue

            try:
                earlier_dt = dateparser.parse(str(earlier))
                later_dt = dateparser.parse(str(later))
            except (ValueError, TypeError):
                continue

            if earlier_dt and later_dt and earlier_dt > later_dt:
                results.append(
                    Discrepancy(
                        rule_id=f"FIELD_DATE_ORDER_{earlier_name}_{later_name}".upper(),
                        severity=DiscrepancySeverity.MAJOR,
                        field=earlier_name,
                        expected=f"{earlier_name} <= {later_name}",
                        found=f"{earlier} > {later}",
                        message=(
                            f"{earlier_name.replace('_', ' ').title()} ({earlier}) "
                            f"is after {later_name.replace('_', ' ').title()} ({later})."
                        ),
                    )
                )
        return results

    # ------------------------------------------------------------------
    # Amount consistency
    # ------------------------------------------------------------------

    def _check_amount_consistency(
        self, extraction: ExtractionResult
    ) -> list[Discrepancy]:
        """Verify that related numeric fields are consistent."""
        results: list[Discrepancy] = []

        total = _field_value(extraction, "total_amount") or _field_value(extraction, "amount")
        tax = _field_value(extraction, "tax_amount")

        if total is not None and tax is not None:
            try:
                total_val = float(total)
                tax_val = float(tax)
                if tax_val > total_val:
                    results.append(
                        Discrepancy(
                            rule_id="FIELD_TAX_EXCEEDS_TOTAL",
                            severity=DiscrepancySeverity.CRITICAL,
                            field="tax_amount",
                            expected=f"<= {total_val}",
                            found=tax_val,
                            message=f"Tax amount ({tax_val:,.2f}) exceeds total amount ({total_val:,.2f}).",
                        )
                    )
            except (ValueError, TypeError):
                pass

        # Insurance coverage vs. document amount
        coverage = _field_value(extraction, "coverage_amount")
        amount = _field_value(extraction, "amount")
        if coverage is not None and amount is not None:
            try:
                cov_val = float(coverage)
                amt_val = float(amount)
                if cov_val < amt_val:
                    results.append(
                        Discrepancy(
                            rule_id="FIELD_INSURANCE_BELOW_AMOUNT",
                            severity=DiscrepancySeverity.MAJOR,
                            field="coverage_amount",
                            expected=f">= {amt_val}",
                            found=cov_val,
                            message=(
                                f"Insurance coverage ({cov_val:,.2f}) is less "
                                f"than the document amount ({amt_val:,.2f})."
                            ),
                        )
                    )
            except (ValueError, TypeError):
                pass

        return results

    # ------------------------------------------------------------------
    # Party consistency
    # ------------------------------------------------------------------

    def _check_party_consistency(
        self, extraction: ExtractionResult
    ) -> list[Discrepancy]:
        """Check that party names appearing in multiple roles are consistent."""
        results: list[Discrepancy] = []

        # Beneficiary should match seller on invoice
        beneficiary = _field_value(extraction, "beneficiary")
        seller = _field_value(extraction, "seller")
        if beneficiary and seller:
            if str(beneficiary).strip().lower() != str(seller).strip().lower():
                results.append(
                    Discrepancy(
                        rule_id="FIELD_BENEFICIARY_SELLER_MISMATCH",
                        severity=DiscrepancySeverity.MAJOR,
                        field="beneficiary",
                        expected=beneficiary,
                        found=seller,
                        message=(
                            f"LC beneficiary ({beneficiary}) does not match "
                            f"invoice seller ({seller})."
                        ),
                    )
                )

        # Applicant should match buyer
        applicant = _field_value(extraction, "applicant")
        buyer = _field_value(extraction, "buyer")
        if applicant and buyer:
            if str(applicant).strip().lower() != str(buyer).strip().lower():
                results.append(
                    Discrepancy(
                        rule_id="FIELD_APPLICANT_BUYER_MISMATCH",
                        severity=DiscrepancySeverity.MAJOR,
                        field="applicant",
                        expected=applicant,
                        found=buyer,
                        message=(
                            f"LC applicant ({applicant}) does not match "
                            f"invoice buyer ({buyer})."
                        ),
                    )
                )

        return results

    # ------------------------------------------------------------------
    # Required field presence
    # ------------------------------------------------------------------

    def _check_required_fields(
        self, extraction: ExtractionResult
    ) -> list[Discrepancy]:
        """Warn if expected fields for the document type are missing."""
        from src.models.document_types import get_field_spec

        spec = get_field_spec(extraction.document_type)
        required = spec.get("required_fields", [])
        results: list[Discrepancy] = []

        for field_name in required:
            if field_name not in extraction.fields:
                results.append(
                    Discrepancy(
                        rule_id=f"FIELD_MISSING_{field_name}".upper(),
                        severity=DiscrepancySeverity.MINOR,
                        field=field_name,
                        expected="present",
                        found=None,
                        message=f"Required field '{field_name}' was not extracted from the document.",
                    )
                )

        return results

    # ------------------------------------------------------------------
    # Confidence thresholds
    # ------------------------------------------------------------------

    def _check_confidence_thresholds(
        self, extraction: ExtractionResult
    ) -> list[Discrepancy]:
        """Flag fields whose extraction confidence is below threshold."""
        from src.config.settings import settings

        threshold = settings.confidence_threshold
        results: list[Discrepancy] = []

        for name, field in extraction.fields.items():
            if field.confidence < threshold:
                results.append(
                    Discrepancy(
                        rule_id="FIELD_LOW_CONFIDENCE",
                        severity=DiscrepancySeverity.WARNING,
                        field=name,
                        expected=f">= {threshold}",
                        found=field.confidence,
                        message=(
                            f"Field '{name}' has low extraction confidence "
                            f"({field.confidence:.2f} < {threshold})."
                        ),
                    )
                )

        return results
