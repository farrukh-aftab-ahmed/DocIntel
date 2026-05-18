"""Abstract base class for document compliance validators."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.models.schemas import ComplianceResult, Discrepancy, ExtractionResult


class BaseValidator(ABC):
    """Interface that all validation engines must implement.

    Subclasses receive the extraction result and optional LC terms,
    then return a list of discrepancies (empty if compliant).

    Example usage::

        validator = UCP600Validator()
        result = validator.validate(extraction, lc_terms={"amount": 50000})
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable name of the validator."""
        ...

    @property
    @abstractmethod
    def ruleset_id(self) -> str:
        """Machine-readable identifier (e.g. ``ucp600``)."""
        ...

    @abstractmethod
    def validate(
        self,
        extraction: ExtractionResult,
        lc_terms: dict[str, Any] | None = None,
    ) -> list[Discrepancy]:
        """Run all rules and return a list of discrepancies.

        Parameters
        ----------
        extraction:
            The output of the entity extraction stage.
        lc_terms:
            Optional dictionary of LC terms to validate against.

        Returns
        -------
        list[Discrepancy]
            Empty list means fully compliant.
        """
        ...

    def build_result(
        self,
        document_id: str,
        discrepancies: list[Discrepancy],
    ) -> ComplianceResult:
        """Convenience helper to assemble a :class:`ComplianceResult`."""
        from src.models.schemas import ComplianceStatus

        warnings = sum(1 for d in discrepancies if d.severity == "warning")
        failures = len(discrepancies) - warnings

        if not discrepancies:
            status = ComplianceStatus.COMPLIANT
        elif failures > 0:
            status = ComplianceStatus.DISCREPANCIES_FOUND
        else:
            status = ComplianceStatus.REVIEW_REQUIRED

        return ComplianceResult(
            document_id=document_id,
            overall_status=status,
            discrepancies=discrepancies,
            passed_rules=0,  # set by caller with full rule count
            failed_rules=failures,
            warnings=warnings,
        )
