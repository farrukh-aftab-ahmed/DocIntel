"""UCP 600 compliance rules validator.

Implements the key documentary-credit examination rules from the ICC
Uniform Customs and Practice for Documentary Credits (UCP 600),
focusing on Articles 14-30.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from dateutil import parser as dateparser

from src.config.rules import UCP600_RULES, Severity
from src.models.schemas import (
    ComplianceResult,
    ComplianceStatus,
    Discrepancy,
    DiscrepancySeverity,
    ExtractionResult,
    ExtractedField,
)
from src.pipeline.validators.base import BaseValidator

logger = logging.getLogger(__name__)


def _get_field_value(extraction: ExtractionResult, name: str) -> Any | None:
    """Safely retrieve the value of an extracted field."""
    field = extraction.fields.get(name)
    return field.value if field else None


def _parse_date(value: Any) -> datetime | None:
    """Try to parse a date from various string formats."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return dateparser.parse(value)
        except (ValueError, TypeError):
            return None
    return None


class UCP600Validator(BaseValidator):
    """Validate extracted document data against UCP 600 rules."""

    @property
    def name(self) -> str:
        return "UCP 600 Compliance Validator"

    @property
    def ruleset_id(self) -> str:
        return "ucp600"

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    def validate(
        self,
        extraction: ExtractionResult,
        lc_terms: dict[str, Any] | None = None,
    ) -> list[Discrepancy]:
        lc = lc_terms or {}
        discrepancies: list[Discrepancy] = []

        discrepancies.extend(self._check_amount(extraction, lc))
        discrepancies.extend(self._check_currency(extraction, lc))
        discrepancies.extend(self._check_expiry_date(extraction, lc))
        discrepancies.extend(self._check_latest_shipment(extraction, lc))
        discrepancies.extend(self._check_presentation_period(extraction, lc))
        discrepancies.extend(self._check_beneficiary(extraction, lc))
        discrepancies.extend(self._check_ports(extraction, lc))
        discrepancies.extend(self._check_insurance_coverage(extraction, lc))
        discrepancies.extend(self._check_clean_on_board(extraction))

        return discrepancies

    def validate_full(
        self,
        extraction: ExtractionResult,
        lc_terms: dict[str, Any] | None = None,
    ) -> ComplianceResult:
        """Convenience method returning a complete :class:`ComplianceResult`."""
        discrepancies = self.validate(extraction, lc_terms)
        total_rules = len(UCP600_RULES)
        warnings = sum(1 for d in discrepancies if d.severity == DiscrepancySeverity.WARNING)
        failures = len(discrepancies) - warnings

        status = (
            ComplianceStatus.COMPLIANT
            if not discrepancies
            else ComplianceStatus.DISCREPANCIES_FOUND
        )

        return ComplianceResult(
            document_id=extraction.document_id,
            overall_status=status,
            discrepancies=discrepancies,
            passed_rules=total_rules - failures,
            failed_rules=failures,
            warnings=warnings,
        )

    # ------------------------------------------------------------------
    # Individual rule checks
    # ------------------------------------------------------------------

    def _check_amount(
        self, extraction: ExtractionResult, lc: dict[str, Any]
    ) -> list[Discrepancy]:
        lc_amount = lc.get("amount")
        if lc_amount is None:
            return []

        doc_amount = _get_field_value(extraction, "amount")
        if doc_amount is None:
            return [
                Discrepancy(
                    rule_id="UCP600_ART18C_AMOUNT",
                    article="18(c)",
                    severity=DiscrepancySeverity.CRITICAL,
                    field="amount",
                    expected=lc_amount,
                    found=None,
                    message="Document amount could not be extracted for comparison.",
                )
            ]

        try:
            doc_val = float(doc_amount)
            lc_val = float(lc_amount)
        except (ValueError, TypeError):
            return []

        if doc_val > lc_val:
            return [
                Discrepancy(
                    rule_id="UCP600_ART18C_AMOUNT",
                    article="18(c)",
                    severity=DiscrepancySeverity.CRITICAL,
                    field="amount",
                    expected=lc_val,
                    found=doc_val,
                    message=(
                        f"Document amount ({doc_val:,.2f}) exceeds LC amount "
                        f"({lc_val:,.2f}). UCP 600 Art. 18(c) prohibits this."
                    ),
                )
            ]

        # Check tolerance (Art. 30b) -- warn if difference > 10%
        tolerance_pct = 10.0
        if lc_val > 0 and abs(doc_val - lc_val) / lc_val * 100 > tolerance_pct:
            return [
                Discrepancy(
                    rule_id="UCP600_ART30B_AMOUNT_TOLERANCE",
                    article="30(b)",
                    severity=DiscrepancySeverity.MAJOR,
                    field="amount",
                    expected=lc_val,
                    found=doc_val,
                    message=(
                        f"Document amount ({doc_val:,.2f}) deviates more than "
                        f"{tolerance_pct}% from LC amount ({lc_val:,.2f})."
                    ),
                )
            ]

        return []

    def _check_currency(
        self, extraction: ExtractionResult, lc: dict[str, Any]
    ) -> list[Discrepancy]:
        lc_currency = lc.get("currency")
        if not lc_currency:
            return []

        doc_currency = _get_field_value(extraction, "currency")
        if doc_currency and str(doc_currency).upper() != str(lc_currency).upper():
            return [
                Discrepancy(
                    rule_id="UCP600_ART18B_CURRENCY",
                    article="18(b)",
                    severity=DiscrepancySeverity.CRITICAL,
                    field="currency",
                    expected=lc_currency,
                    found=doc_currency,
                    message=(
                        f"Document currency ({doc_currency}) does not match "
                        f"LC currency ({lc_currency})."
                    ),
                )
            ]
        return []

    def _check_expiry_date(
        self, extraction: ExtractionResult, lc: dict[str, Any]
    ) -> list[Discrepancy]:
        lc_expiry = lc.get("expiry_date")
        if not lc_expiry:
            return []

        expiry_dt = _parse_date(lc_expiry)
        if expiry_dt is None:
            return []

        # Use current date as presentation date if not available
        presentation_date = datetime.utcnow()
        if presentation_date > expiry_dt:
            return [
                Discrepancy(
                    rule_id="UCP600_EXPIRY_DATE",
                    article="6(d)(i)",
                    severity=DiscrepancySeverity.CRITICAL,
                    field="expiry_date",
                    expected=expiry_dt.isoformat(),
                    found=presentation_date.isoformat(),
                    message="Documents presented after LC expiry date.",
                )
            ]
        return []

    def _check_latest_shipment(
        self, extraction: ExtractionResult, lc: dict[str, Any]
    ) -> list[Discrepancy]:
        latest = lc.get("latest_shipment_date")
        if not latest:
            return []

        latest_dt = _parse_date(latest)
        if latest_dt is None:
            return []

        shipment_date = _get_field_value(extraction, "shipment_date")
        if shipment_date is None:
            dates = _get_field_value(extraction, "dates")
            if dates and isinstance(dates, list) and dates:
                shipment_date = dates[0]

        ship_dt = _parse_date(shipment_date)
        if ship_dt and ship_dt > latest_dt:
            return [
                Discrepancy(
                    rule_id="UCP600_LATEST_SHIPMENT",
                    article="6(d)(ii)",
                    severity=DiscrepancySeverity.CRITICAL,
                    field="latest_shipment_date",
                    expected=latest_dt.isoformat(),
                    found=ship_dt.isoformat(),
                    message="Shipment date exceeds the latest allowed shipment date.",
                )
            ]
        return []

    def _check_presentation_period(
        self, extraction: ExtractionResult, lc: dict[str, Any]
    ) -> list[Discrepancy]:
        max_days = lc.get("presentation_period_days", 21)
        shipment_date = _get_field_value(extraction, "shipment_date")
        ship_dt = _parse_date(shipment_date)

        if ship_dt is None:
            return []

        deadline = ship_dt + timedelta(days=max_days)
        if datetime.utcnow() > deadline:
            return [
                Discrepancy(
                    rule_id="UCP600_ART14A_PRESENTATION_PERIOD",
                    article="14(a)",
                    severity=DiscrepancySeverity.CRITICAL,
                    field="presentation_date",
                    expected=f"Within {max_days} days of shipment ({deadline.date()})",
                    found=datetime.utcnow().date().isoformat(),
                    message=(
                        f"Documents presented more than {max_days} days after "
                        f"shipment date ({ship_dt.date()})."
                    ),
                )
            ]
        return []

    def _check_beneficiary(
        self, extraction: ExtractionResult, lc: dict[str, Any]
    ) -> list[Discrepancy]:
        lc_beneficiary = lc.get("beneficiary")
        if not lc_beneficiary:
            return []

        doc_beneficiary = _get_field_value(extraction, "beneficiary") or _get_field_value(extraction, "seller")
        if doc_beneficiary and str(doc_beneficiary).lower() != str(lc_beneficiary).lower():
            return [
                Discrepancy(
                    rule_id="UCP600_ART18A_INVOICE_ISSUER",
                    article="18(a)(i)",
                    severity=DiscrepancySeverity.CRITICAL,
                    field="beneficiary",
                    expected=lc_beneficiary,
                    found=doc_beneficiary,
                    message=(
                        f"Document beneficiary/seller ({doc_beneficiary}) does "
                        f"not match LC beneficiary ({lc_beneficiary})."
                    ),
                )
            ]
        return []

    def _check_ports(
        self, extraction: ExtractionResult, lc: dict[str, Any]
    ) -> list[Discrepancy]:
        results: list[Discrepancy] = []

        for port_field, rule_id, article in [
            ("port_of_loading", "UCP600_ART20A_PORT_LOADING", "20(a)(ii)"),
            ("port_of_discharge", "UCP600_ART20A_PORT_DISCHARGE", "20(a)(iii)"),
        ]:
            lc_port = lc.get(port_field)
            if not lc_port:
                continue
            doc_port = _get_field_value(extraction, port_field)
            if doc_port and str(doc_port).lower() != str(lc_port).lower():
                results.append(
                    Discrepancy(
                        rule_id=rule_id,
                        article=article,
                        severity=DiscrepancySeverity.CRITICAL,
                        field=port_field,
                        expected=lc_port,
                        found=doc_port,
                        message=(
                            f"{port_field.replace('_', ' ').title()} mismatch: "
                            f"document shows '{doc_port}', LC requires '{lc_port}'."
                        ),
                    )
                )
        return results

    def _check_insurance_coverage(
        self, extraction: ExtractionResult, lc: dict[str, Any]
    ) -> list[Discrepancy]:
        lc_amount = lc.get("amount")
        if lc_amount is None:
            return []

        coverage = _get_field_value(extraction, "coverage_amount")
        if coverage is None:
            return []

        try:
            cov_val = float(coverage)
            lc_val = float(lc_amount)
        except (ValueError, TypeError):
            return []

        min_required = lc_val * 1.10  # 110% per Art. 28(f)(ii)
        if cov_val < min_required:
            return [
                Discrepancy(
                    rule_id="UCP600_ART28E_COVERAGE_AMOUNT",
                    article="28(f)(ii)",
                    severity=DiscrepancySeverity.CRITICAL,
                    field="insurance_coverage",
                    expected=min_required,
                    found=cov_val,
                    message=(
                        f"Insurance coverage ({cov_val:,.2f}) is below the "
                        f"minimum 110% of LC amount ({min_required:,.2f})."
                    ),
                )
            ]
        return []

    def _check_clean_on_board(
        self, extraction: ExtractionResult
    ) -> list[Discrepancy]:
        clean = _get_field_value(extraction, "clean_on_board")
        if clean is False:
            return [
                Discrepancy(
                    rule_id="UCP600_ART26A_CLEAN_BL",
                    article="26(a)",
                    severity=DiscrepancySeverity.MAJOR,
                    field="clean_on_board",
                    expected=True,
                    found=False,
                    message=(
                        "Transport document bears clauses indicating a "
                        "defective condition of goods or packaging."
                    ),
                )
            ]
        return []
