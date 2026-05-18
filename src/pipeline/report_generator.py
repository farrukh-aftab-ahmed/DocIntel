"""Compliance report generation in JSON and PDF formats.

Produces structured audit reports that compliance officers can review,
archive, and submit to regulators.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config.settings import settings
from src.models.schemas import ComplianceResult, ExtractionResult

logger = logging.getLogger(__name__)


class ReportGenerator:
    """Generate compliance reports from validation results."""

    def __init__(self, output_dir: Path | None = None) -> None:
        self._output_dir = output_dir or settings.reports_path
        self._output_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate_json_report(
        self,
        compliance: ComplianceResult,
        extraction: ExtractionResult | None = None,
    ) -> dict[str, Any]:
        """Build a JSON-serialisable compliance report."""
        report = {
            "report_id": f"rpt_{uuid.uuid4().hex[:8]}",
            "generated_at": datetime.utcnow().isoformat(),
            "document_id": compliance.document_id,
            "compliance_id": compliance.compliance_id,
            "overall_status": compliance.overall_status.value,
            "summary": {
                "total_rules_checked": compliance.passed_rules + compliance.failed_rules,
                "passed": compliance.passed_rules,
                "failed": compliance.failed_rules,
                "warnings": compliance.warnings,
            },
            "discrepancies": [
                {
                    "rule_id": d.rule_id,
                    "article": d.article,
                    "severity": d.severity.value,
                    "field": d.field,
                    "expected": d.expected,
                    "found": d.found,
                    "message": d.message,
                }
                for d in compliance.discrepancies
            ],
        }

        if extraction:
            report["extracted_fields"] = {
                name: {
                    "value": f.value,
                    "confidence": f.confidence,
                }
                for name, f in extraction.fields.items()
            }

        return report

    def save_json_report(
        self,
        compliance: ComplianceResult,
        extraction: ExtractionResult | None = None,
    ) -> Path:
        """Generate and persist a JSON report to disk."""
        report = self.generate_json_report(compliance, extraction)
        filename = f"{report['report_id']}.json"
        filepath = self._output_dir / filename
        filepath.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        logger.info("JSON report saved: %s", filepath)
        return filepath

    def generate_pdf_report(
        self,
        compliance: ComplianceResult,
        extraction: ExtractionResult | None = None,
    ) -> Path:
        """Generate a PDF audit summary using ReportLab."""
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )

        report_id = f"rpt_{uuid.uuid4().hex[:8]}"
        filename = f"{report_id}.pdf"
        filepath = self._output_dir / filename

        doc = SimpleDocTemplate(str(filepath), pagesize=A4)
        styles = getSampleStyleSheet()
        elements: list[Any] = []

        # Title
        title_style = ParagraphStyle(
            "ReportTitle", parent=styles["Title"], fontSize=18, spaceAfter=12
        )
        elements.append(Paragraph("DocIntel Compliance Report", title_style))
        elements.append(Spacer(1, 6 * mm))

        # Metadata table
        meta_data = [
            ["Report ID", report_id],
            ["Document ID", compliance.document_id],
            ["Compliance ID", compliance.compliance_id],
            ["Generated", datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")],
            ["Overall Status", compliance.overall_status.value.replace("_", " ").title()],
        ]
        meta_table = Table(meta_data, colWidths=[120, 350])
        meta_table.setStyle(
            TableStyle([
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        elements.append(meta_table)
        elements.append(Spacer(1, 8 * mm))

        # Summary
        elements.append(Paragraph("Summary", styles["Heading2"]))
        summary_data = [
            ["Rules Checked", str(compliance.passed_rules + compliance.failed_rules)],
            ["Passed", str(compliance.passed_rules)],
            ["Failed", str(compliance.failed_rules)],
            ["Warnings", str(compliance.warnings)],
        ]
        summary_table = Table(summary_data, colWidths=[120, 350])
        summary_table.setStyle(
            TableStyle([
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ])
        )
        elements.append(summary_table)
        elements.append(Spacer(1, 8 * mm))

        # Discrepancies
        if compliance.discrepancies:
            elements.append(Paragraph("Discrepancies", styles["Heading2"]))
            disc_header = ["Rule", "Severity", "Field", "Message"]
            disc_rows = [disc_header] + [
                [d.rule_id, d.severity.value.upper(), d.field, d.message]
                for d in compliance.discrepancies
            ]
            disc_table = Table(disc_rows, colWidths=[130, 60, 80, 200])
            disc_table.setStyle(
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                ])
            )
            elements.append(disc_table)
        else:
            elements.append(
                Paragraph(
                    "No discrepancies found. Document is compliant.",
                    styles["Normal"],
                )
            )

        doc.build(elements)
        logger.info("PDF report saved: %s", filepath)
        return filepath

    def generate(
        self,
        compliance: ComplianceResult,
        extraction: ExtractionResult | None = None,
        fmt: str = "json",
    ) -> Path:
        """Generate a report in the requested format."""
        if fmt == "pdf":
            return self.generate_pdf_report(compliance, extraction)
        return self.save_json_report(compliance, extraction)
