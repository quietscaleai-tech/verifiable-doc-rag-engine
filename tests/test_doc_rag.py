"""Comprehensive pytest suite for schema extraction, chunking, citation verification, and benchmarks."""

from __future__ import annotations

import copy
import pytest
from pydantic import ValidationError

from benchmarks.evaluate_pipeline import run_benchmark
from data.synthetic_invoices import generate_synthetic_invoices
from src.grounded_rag_verifier import (
    CitationVerifier,
    LayoutAwareChunker,
    SimpleRetriever,
)
from src.schema_extractor import (
    InvoiceDocument,
    LineItem,
    TaxSummary,
    validate_invoice_payload,
)


def _base_valid_payload() -> dict:
    return {
        "invoice_id": "INV-TEST-100",
        "vendor_name": "Acme Precision Supply",
        "currency": "USD",
        "issue_date": "2026-03-10",
        "due_date": "2026-04-09",
        "line_items": [
            {
                "sku": "AC-01",
                "description": "Torque Sensor",
                "quantity": 2,
                "unit_price": 150.00,
                "line_total": 300.00,
                "currency": "USD",
                "confidence": 0.96,
            },
            {
                "sku": "AC-02",
                "description": "Calibration Harness",
                "quantity": 1,
                "unit_price": 50.00,
                "line_total": 50.00,
                "currency": "USD",
                "confidence": 0.94,
            },
        ],
        "tax_summary": {
            "taxable_subtotal": 350.00,
            "tax_rate": 0.08,
            "tax_amount": 28.00,
            "discount_amount": 20.00,
            "currency": "USD",
        },
        "grand_total": 358.00,
        "extraction_confidence": 0.95,
    }


class TestSchemaExtractor:
    def test_valid_multi_currency_invoice(self) -> None:
        payload = _base_valid_payload()
        doc = InvoiceDocument.model_validate(payload)
        assert doc.grand_total == 358.00
        assert doc.requires_human_review is False
        assert doc.review_reasons == []

        res = validate_invoice_payload(payload)
        assert res.status == "VERIFIED"
        assert res.auto_approved is True
        assert res.requires_human_review is False
        assert res.arithmetic_delta == 0.0

    def test_arithmetic_tolerance_boundary(self) -> None:
        # Exact +0.01 boundary should pass
        within = _base_valid_payload()
        within["grand_total"] = 358.01
        res_ok = validate_invoice_payload(within)
        assert res_ok.status == "VERIFIED"
        assert res_ok.auto_approved is True

        # +0.02 exceeds ±0.01 tolerance and must raise/flag
        outside = _base_valid_payload()
        outside["grand_total"] = 358.02
        with pytest.raises(ValidationError, match="Arithmetic reconciliation failed"):
            InvoiceDocument.model_validate(outside)

        res_flag = validate_invoice_payload(outside)
        assert res_flag.status == "NEEDS_REVIEW"
        assert res_flag.requires_human_review is True
        assert "ARITHMETIC_MISMATCH" in res_flag.error_categories
        assert res_flag.arithmetic_delta == pytest.approx(0.02, abs=1e-4)

    def test_line_item_reconciliation_rejects_mismatch(self) -> None:
        payload = _base_valid_payload()
        payload["line_items"][0]["line_total"] = 310.00
        with pytest.raises(ValidationError, match="LineItem arithmetic mismatch"):
            InvoiceDocument.model_validate(payload)

    def test_currency_consistency_enforced(self) -> None:
        # Header USD vs tax_summary EUR
        bad_tax_curr = _base_valid_payload()
        bad_tax_curr["tax_summary"]["currency"] = "EUR"
        with pytest.raises(ValidationError, match="Currency mismatch"):
            InvoiceDocument.model_validate(bad_tax_curr)

        # Header USD vs line_item GBP
        bad_line_curr = _base_valid_payload()
        bad_line_curr["line_items"][1]["currency"] = "GBP"
        res = validate_invoice_payload(bad_line_curr)
        assert res.status == "NEEDS_REVIEW"
        assert "CURRENCY_MISMATCH" in res.error_categories

    def test_date_sanity_checks(self) -> None:
        # Due date before issue date
        inverted = _base_valid_payload()
        inverted["issue_date"] = "2026-05-10"
        inverted["due_date"] = "2026-04-01"
        res_inv = validate_invoice_payload(inverted)
        assert res_inv.status == "NEEDS_REVIEW"
        assert "DATE_SANITY_ERROR" in res_inv.error_categories

        # Payment terms > 365 days
        long_term = _base_valid_payload()
        long_term["issue_date"] = "2026-01-01"
        long_term["due_date"] = "2027-06-01"
        with pytest.raises(ValidationError, match="exceeds maximum 365 days"):
            InvoiceDocument.model_validate(long_term)

    def test_low_confidence_flagged_for_human_review(self) -> None:
        low_conf = _base_valid_payload()
        low_conf["extraction_confidence"] = 0.72
        doc = InvoiceDocument.model_validate(low_conf)
        assert doc.requires_human_review is True
        assert any("Low document extraction confidence" in r for r in doc.review_reasons)

        res = validate_invoice_payload(low_conf, confidence_threshold=0.85)
        assert res.schema_valid is True
        assert res.status == "NEEDS_REVIEW"
        assert res.auto_approved is False
        assert "LOW_CONFIDENCE" in res.error_categories

    def test_ocr_corruption_and_missing_total_never_silently_pass(self) -> None:
        ocr_trap = _base_valid_payload()
        ocr_trap["line_items"][0]["line_total"] = "3OO.00"
        res_ocr = validate_invoice_payload(ocr_trap)
        assert res_ocr.status == "NEEDS_REVIEW"
        assert res_ocr.schema_valid is False
        assert "NUMERIC_OCR_CORRUPTION" in res_ocr.error_categories

        missing_total = _base_valid_payload()
        del missing_total["grand_total"]
        res_missing = validate_invoice_payload(missing_total)
        assert res_missing.status == "NEEDS_REVIEW"
        assert "MISSING_REQUIRED_FIELD" in res_missing.error_categories


class TestGroundedRagVerifier:
    def test_layout_aware_chunker_preserves_markdown_table_headers(self) -> None:
        md = (
            "# Invoice INV-SPLIT\n\n"
            "## Line Items\n"
            "| SKU | Description | Qty | Price |\n"
            "| --- | --- | --- | --- |\n"
            + "\n".join(
                f"| SKU-{i:02d} | Precision Industrial Component {i} | {i} | {10.0 * i:.2f} |"
                for i in range(1, 13)
            )
        )
        chunker = LayoutAwareChunker(max_chars=260)
        chunks = chunker.chunk(md, doc_id="INV-SPLIT")
        table_chunks = [c for c in chunks if c.contains_table]
        assert len(table_chunks) >= 3
        for tc in table_chunks:
            assert tc.table_headers_preserved is True
            assert "| SKU | Description | Qty | Price |" in tc.text
            assert "| --- | --- | --- | --- |" in tc.text

    def test_citation_verifier_passes_grounded_and_flags_hallucinated(self) -> None:
        source_md = """# Invoice INV-900
Vendor: Apex Robotics Corp
Currency: USD
Issue Date: 2026-03-01

## Line Items
| SKU | Description | Qty | Line Total |
| --- | --- | --- | --- |
| AX-10 | Servo Actuator | 4 | 800.00 |
| AX-20 | Motor Driver | 2 | 200.00 |

- Sales Tax (8.00%): USD 80.00
- Grand Total: USD 1,080.00
"""
        chunks = LayoutAwareChunker(max_chars=300).chunk(source_md, doc_id="INV-900")
        verifier = CitationVerifier()

        grounded = (
            "Apex Robotics Corp billed USD 800.00 for 4 Servo Actuator units (AX-10). "
            "With USD 80.00 sales tax at 8.00%, the grand total is USD 1,080.00."
        )
        ok_report = verifier.verify(grounded, chunks)
        assert ok_report.hallucination_detected is False
        assert ok_report.faithfulness_score >= 0.80
        assert ok_report.unsupported_claims == []

        hallucinated = (
            "Apex Robotics Corp billed USD 950.00 for 4 Servo Actuator units (AX-10). "
            "With USD 80.00 sales tax at 8.00%, the grand total is USD 1,230.00."
        )
        bad_report = verifier.verify(hallucinated, chunks)
        assert bad_report.hallucination_detected is True
        assert bad_report.faithfulness_score < 0.50
        assert len(bad_report.unsupported_claims) == 2

    def test_inline_citation_mismatch_caught(self) -> None:
        chunks = LayoutAwareChunker(max_chars=200).chunk(
            "# Header\nVendor: Northwind\n\n## Totals\nGrand Total: USD 500.00",
            doc_id="DOC1",
        )
        verifier = CitationVerifier()
        # Cite wrong chunk that doesn't contain USD 500.00
        report = verifier.verify(
            "The grand total is USD 500.00 [DOC1#chunk_0].",
            chunks,
        )
        # chunk_0 may only have header or if split, test explicit wrong ID
        bad_ref_report = verifier.verify(
            "The grand total is USD 500.00 [DOC1#chunk_99].",
            chunks,
        )
        assert bad_ref_report.hallucination_detected is True
        assert "Invalid citation reference" in (bad_ref_report.unsupported_claims[0].flag_reason or "")


class TestSyntheticDatasetAndBenchmarks:
    def test_synthetic_dataset_has_15_invoices_and_expected_categories(self) -> None:
        samples = generate_synthetic_invoices()
        assert len(samples) == 15
        categories = {s.category for s in samples}
        assert {
            "clean_multi_currency",
            "tax_rounding_edge",
            "ocr_typo_trap",
            "missing_total_adversarial",
            "low_confidence_review",
        }.issubset(categories)

    def test_end_to_end_benchmark_metrics(self) -> None:
        results = run_benchmark()
        assert results["total_documents"] == 15
        assert results["total_rag_evaluations"] == 30
        assert results["extraction_validation"]["precision"] == 1.0
        assert results["extraction_validation"]["recall"] == 1.0
        assert results["rag_citation_verification"]["hallucination_catch_rate"] == 1.0
        assert results["rag_citation_verification"]["precision"] == 1.0
        assert results["chunking"]["table_header_preservation_rate"] == 1.0
        assert results["rag_citation_verification"]["mean_faithfulness_grounded"] > 0.85
        assert results["rag_citation_verification"]["mean_faithfulness_hallucinated"] < 0.50
