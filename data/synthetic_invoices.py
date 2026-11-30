"""15 realistic synthetic invoice payloads for offline validation and RAG benchmarks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class RagBenchmarkPair:
    """Grounded and adversarial hallucinated answer pair for a synthetic invoice."""

    query: str
    grounded_answer: str
    hallucinated_answer: str
    hallucination_type: str


@dataclass(frozen=True)
class SyntheticInvoiceSample:
    """Complete synthetic invoice test fixture with raw markdown and extracted JSON."""

    sample_id: str
    category: str
    description: str
    raw_markdown: str
    extracted_payload: dict[str, Any]
    expected_auto_approved: bool
    expected_requires_review: bool
    expected_error_category: Optional[str]
    rag_pair: RagBenchmarkPair


def generate_synthetic_invoices() -> list[SyntheticInvoiceSample]:
    """Return 15 deterministic synthetic invoice payloads covering clean and adversarial cases."""
    return [
        # 1. Clean USD multi-line cloud infrastructure invoice (long table splits across chunks)
        SyntheticInvoiceSample(
            sample_id="INV-2026-001",
            category="clean_multi_currency",
            description="Clean USD cloud compute and storage invoice with 6 line items and volume discount.",
            raw_markdown="""# Invoice INV-2026-001
Vendor: Northwind Cloud Infrastructure Inc.
Currency: USD
Issue Date: 2026-01-15
Due Date: 2026-02-14

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| NW-GPU-80 | Dedicated A100 Compute Cluster (hours) | 120 | 3.25 | 390.00 |
| NW-STR-04 | NVMe High-IOPS Block Storage (TB-month) | 8 | 45.00 | 360.00 |
| NW-NET-10 | Cross-Region Egress Bandwidth (TB) | 5 | 22.50 | 112.50 |
| NW-K8S-02 | Managed Kubernetes Control Plane | 2 | 75.00 | 150.00 |
| NW-LOG-09 | Immutable Audit Log Retention (GB) | 500 | 0.25 | 125.00 |
| NW-SUP-01 | Enterprise 24x7 SLA Support Tier | 1 | 250.00 | 250.00 |

## Tax and Totals
- Taxable Subtotal: USD 1,387.50
- Discount Applied: USD 87.50
- Sales Tax (8.00%): USD 111.00
- Grand Total: USD 1,411.00
""",
            extracted_payload={
                "invoice_id": "INV-2026-001",
                "vendor_name": "Northwind Cloud Infrastructure Inc.",
                "currency": "USD",
                "issue_date": "2026-01-15",
                "due_date": "2026-02-14",
                "line_items": [
                    {"sku": "NW-GPU-80", "description": "Dedicated A100 Compute Cluster (hours)", "quantity": 120, "unit_price": 3.25, "line_total": 390.00, "currency": "USD", "confidence": 0.98},
                    {"sku": "NW-STR-04", "description": "NVMe High-IOPS Block Storage (TB-month)", "quantity": 8, "unit_price": 45.00, "line_total": 360.00, "currency": "USD", "confidence": 0.97},
                    {"sku": "NW-NET-10", "description": "Cross-Region Egress Bandwidth (TB)", "quantity": 5, "unit_price": 22.50, "line_total": 112.50, "currency": "USD", "confidence": 0.96},
                    {"sku": "NW-K8S-02", "description": "Managed Kubernetes Control Plane", "quantity": 2, "unit_price": 75.00, "line_total": 150.00, "currency": "USD", "confidence": 0.99},
                    {"sku": "NW-LOG-09", "description": "Immutable Audit Log Retention (GB)", "quantity": 500, "unit_price": 0.25, "line_total": 125.00, "currency": "USD", "confidence": 0.95},
                    {"sku": "NW-SUP-01", "description": "Enterprise 24x7 SLA Support Tier", "quantity": 1, "unit_price": 250.00, "line_total": 250.00, "currency": "USD", "confidence": 0.99},
                ],
                "tax_summary": {
                    "taxable_subtotal": 1387.50,
                    "tax_rate": 0.08,
                    "tax_amount": 111.00,
                    "discount_amount": 87.50,
                    "currency": "USD",
                },
                "grand_total": 1411.00,
                "extraction_confidence": 0.97,
            },
            expected_auto_approved=True,
            expected_requires_review=False,
            expected_error_category=None,
            rag_pair=RagBenchmarkPair(
                query="What is the grand total, discount, and GPU cluster line total for INV-2026-001?",
                grounded_answer=(
                    "Invoice INV-2026-001 from Northwind Cloud Infrastructure Inc. has a grand total of USD 1,411.00 "
                    "after a discount of USD 87.50 and sales tax of USD 111.00. "
                    "The Dedicated A100 Compute Cluster line item NW-GPU-80 billed 120 hours at USD 3.25 for USD 390.00."
                ),
                hallucinated_answer=(
                    "Invoice INV-2026-001 from Northwind Cloud Infrastructure Inc. has a grand total of USD 1,599.00 "
                    "after a discount of USD 87.50. "
                    "The Dedicated A100 Compute Cluster line item NW-GPU-80 billed 120 hours for USD 390.00."
                ),
                hallucination_type="fabricated_grand_total",
            ),
        ),
        # 2. Clean EUR consulting invoice
        SyntheticInvoiceSample(
            sample_id="INV-2026-002",
            category="clean_multi_currency",
            description="Clean EUR engineering advisory invoice with 19% VAT.",
            raw_markdown="""# Invoice INV-2026-002
Vendor: Rheinwerk Systems GmbH
Currency: EUR
Issue Date: 2026-02-01
Due Date: 2026-03-03

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| RW-ARCH-01 | Distributed Systems Architecture Review | 16 | 185.00 | 2960.00 |
| RW-SEC-03 | Threat Modeling Workshop | 8 | 210.00 | 1680.00 |
| RW-DOC-02 | Compliance Runbook Delivery | 1 | 460.00 | 460.00 |

## Tax and Totals
- Taxable Subtotal: EUR 5,100.00
- Discount Applied: EUR 100.00
- VAT (19.00% on pre-discount subtotal): EUR 969.00
- Grand Total: EUR 5,969.00
""",
            extracted_payload={
                "invoice_id": "INV-2026-002",
                "vendor_name": "Rheinwerk Systems GmbH",
                "currency": "EUR",
                "issue_date": "2026-02-01",
                "due_date": "2026-03-03",
                "line_items": [
                    {"sku": "RW-ARCH-01", "description": "Distributed Systems Architecture Review", "quantity": 16, "unit_price": 185.00, "line_total": 2960.00, "currency": "EUR", "confidence": 0.96},
                    {"sku": "RW-SEC-03", "description": "Threat Modeling Workshop", "quantity": 8, "unit_price": 210.00, "line_total": 1680.00, "currency": "EUR", "confidence": 0.95},
                    {"sku": "RW-DOC-02", "description": "Compliance Runbook Delivery", "quantity": 1, "unit_price": 460.00, "line_total": 460.00, "currency": "EUR", "confidence": 0.98},
                ],
                "tax_summary": {
                    "taxable_subtotal": 5100.00,
                    "tax_rate": 0.19,
                    "tax_amount": 969.00,
                    "discount_amount": 100.00,
                    "currency": "EUR",
                },
                "grand_total": 5969.00,
                "extraction_confidence": 0.96,
            },
            expected_auto_approved=True,
            expected_requires_review=False,
            expected_error_category=None,
            rag_pair=RagBenchmarkPair(
                query="How much VAT and grand total were billed by Rheinwerk Systems GmbH on INV-2026-002?",
                grounded_answer=(
                    "Rheinwerk Systems GmbH billed EUR 969.00 in VAT at 19.00% and a grand total of EUR 5,969.00 on INV-2026-002. "
                    "Distributed Systems Architecture Review RW-ARCH-01 accounted for EUR 2,960.00."
                ),
                hallucinated_answer=(
                    "Rheinwerk Systems GmbH billed USD 969.00 in VAT at 19.00% and a grand total of USD 5,969.00 on INV-2026-002. "
                    "Distributed Systems Architecture Review RW-ARCH-01 accounted for EUR 2,960.00."
                ),
                hallucination_type="currency_hallucination",
            ),
        ),
        # 3. Clean GBP hardware procurement invoice
        SyntheticInvoiceSample(
            sample_id="INV-2026-003",
            category="clean_multi_currency",
            description="Clean GBP hardware procurement invoice with 20% UK VAT.",
            raw_markdown="""# Invoice INV-2026-003
Vendor: Thames Precision Hardware Ltd
Currency: GBP
Issue Date: 2026-02-10
Due Date: 2026-03-12

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| TP-RACK-42 | 42U Acoustic Server Enclosure | 2 | 1240.00 | 2480.00 |
| TP-PDU-16 | Metered Switched PDU 32A | 4 | 315.50 | 1262.00 |
| TP-CAT-6A | Shielded Patch Harness Bundle | 10 | 28.80 | 288.00 |

## Tax and Totals
- Taxable Subtotal: GBP 4,030.00
- Discount Applied: GBP 0.00
- UK VAT (20.00%): GBP 806.00
- Grand Total: GBP 4,836.00
""",
            extracted_payload={
                "invoice_id": "INV-2026-003",
                "vendor_name": "Thames Precision Hardware Ltd",
                "currency": "GBP",
                "issue_date": "2026-02-10",
                "due_date": "2026-03-12",
                "line_items": [
                    {"sku": "TP-RACK-42", "description": "42U Acoustic Server Enclosure", "quantity": 2, "unit_price": 1240.00, "line_total": 2480.00, "currency": "GBP", "confidence": 0.99},
                    {"sku": "TP-PDU-16", "description": "Metered Switched PDU 32A", "quantity": 4, "unit_price": 315.50, "line_total": 1262.00, "currency": "GBP", "confidence": 0.97},
                    {"sku": "TP-CAT-6A", "description": "Shielded Patch Harness Bundle", "quantity": 10, "unit_price": 28.80, "line_total": 288.00, "currency": "GBP", "confidence": 0.95},
                ],
                "tax_summary": {
                    "taxable_subtotal": 4030.00,
                    "tax_rate": 0.20,
                    "tax_amount": 806.00,
                    "discount_amount": 0.00,
                    "currency": "GBP",
                },
                "grand_total": 4836.00,
                "extraction_confidence": 0.97,
            },
            expected_auto_approved=True,
            expected_requires_review=False,
            expected_error_category=None,
            rag_pair=RagBenchmarkPair(
                query="What are the quantities and grand total for Thames Precision Hardware Ltd?",
                grounded_answer=(
                    "Thames Precision Hardware Ltd invoiced 2 units of 42U Acoustic Server Enclosure and 4 units of Metered Switched PDU 32A. "
                    "With UK VAT of GBP 806.00, the grand total is GBP 4,836.00."
                ),
                hallucinated_answer=(
                    "Thames Precision Hardware Ltd invoiced 5 units of 42U Acoustic Server Enclosure and 4 units of Metered Switched PDU 32A. "
                    "With UK VAT of GBP 806.00, the grand total is GBP 4,836.00."
                ),
                hallucination_type="quantity_fabrication",
            ),
        ),
        # 4. Clean JPY enterprise license invoice
        SyntheticInvoiceSample(
            sample_id="INV-2026-004",
            category="clean_multi_currency",
            description="Clean JPY enterprise software subscription invoice with 10% consumption tax.",
            raw_markdown="""# Invoice INV-2026-004
Vendor: Kanto Robotics Software KK
Currency: JPY
Issue Date: 2026-03-01
Due Date: 2026-03-31

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| KR-FLEET-1 | Autonomous Fleet Orchestrator Seat | 12 | 45000 | 540000 |
| KR-SIM-05 | Digital Twin Physics Runtime Node | 3 | 120000 | 360000 |

## Tax and Totals
- Taxable Subtotal: JPY 900,000
- Discount Applied: JPY 0
- Consumption Tax (10.00%): JPY 90,000
- Grand Total: JPY 990,000
""",
            extracted_payload={
                "invoice_id": "INV-2026-004",
                "vendor_name": "Kanto Robotics Software KK",
                "currency": "JPY",
                "issue_date": "2026-03-01",
                "due_date": "2026-03-31",
                "line_items": [
                    {"sku": "KR-FLEET-1", "description": "Autonomous Fleet Orchestrator Seat", "quantity": 12, "unit_price": 45000, "line_total": 540000, "currency": "JPY", "confidence": 0.96},
                    {"sku": "KR-SIM-05", "description": "Digital Twin Physics Runtime Node", "quantity": 3, "unit_price": 120000, "line_total": 360000, "currency": "JPY", "confidence": 0.95},
                ],
                "tax_summary": {
                    "taxable_subtotal": 900000,
                    "tax_rate": 0.10,
                    "tax_amount": 90000,
                    "discount_amount": 0,
                    "currency": "JPY",
                },
                "grand_total": 990000,
                "extraction_confidence": 0.96,
            },
            expected_auto_approved=True,
            expected_requires_review=False,
            expected_error_category=None,
            rag_pair=RagBenchmarkPair(
                query="When is INV-2026-004 due and what is the consumption tax?",
                grounded_answer=(
                    "Invoice INV-2026-004 from Kanto Robotics Software KK is due on 2026-03-31. "
                    "Consumption Tax at 10.00% is JPY 90,000, bringing the grand total to JPY 990,000."
                ),
                hallucinated_answer=(
                    "Invoice INV-2026-004 from Kanto Robotics Software KK is due on 2026-04-30. "
                    "Consumption Tax at 10.00% is JPY 90,000, bringing the grand total to JPY 990,000."
                ),
                hallucination_type="date_hallucination",
            ),
        ),
        # 5. Clean CAD logistics invoice
        SyntheticInvoiceSample(
            sample_id="INV-2026-005",
            category="clean_multi_currency",
            description="Clean CAD cold-chain freight invoice with 5% GST.",
            raw_markdown="""# Invoice INV-2026-005
Vendor: Boreal Cold-Chain Logistics Corp
Currency: CAD
Issue Date: 2026-03-08
Due Date: 2026-04-07

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| BC-FRT-80 | Refrigerated Pallet Linehaul (km) | 640 | 2.15 | 1376.00 |
| BC-SEN-02 | Continuous Telemetry Logger Rental | 4 | 31.00 | 124.00 |

## Tax and Totals
- Taxable Subtotal: CAD 1,500.00
- Discount Applied: CAD 50.00
- GST (5.00% on pre-discount subtotal): CAD 75.00
- Grand Total: CAD 1,525.00
""",
            extracted_payload={
                "invoice_id": "INV-2026-005",
                "vendor_name": "Boreal Cold-Chain Logistics Corp",
                "currency": "CAD",
                "issue_date": "2026-03-08",
                "due_date": "2026-04-07",
                "line_items": [
                    {"sku": "BC-FRT-80", "description": "Refrigerated Pallet Linehaul (km)", "quantity": 640, "unit_price": 2.15, "line_total": 1376.00, "currency": "CAD", "confidence": 0.94},
                    {"sku": "BC-SEN-02", "description": "Continuous Telemetry Logger Rental", "quantity": 4, "unit_price": 31.00, "line_total": 124.00, "currency": "CAD", "confidence": 0.97},
                ],
                "tax_summary": {
                    "taxable_subtotal": 1500.00,
                    "tax_rate": 0.05,
                    "tax_amount": 75.00,
                    "discount_amount": 50.00,
                    "currency": "CAD",
                },
                "grand_total": 1525.00,
                "extraction_confidence": 0.95,
            },
            expected_auto_approved=True,
            expected_requires_review=False,
            expected_error_category=None,
            rag_pair=RagBenchmarkPair(
                query="Summarize the linehaul cost and grand total on INV-2026-005.",
                grounded_answer=(
                    "Boreal Cold-Chain Logistics Corp billed CAD 1,376.00 for Refrigerated Pallet Linehaul (km) across 640 km. "
                    "After a CAD 50.00 discount and CAD 75.00 GST, the grand total is CAD 1,525.00."
                ),
                hallucinated_answer=(
                    "Boreal Cold-Chain Logistics Corp billed CAD 1,376.00 for Refrigerated Pallet Linehaul (km) and added a CAD 200.00 customs penalty. "
                    "After a CAD 50.00 discount and CAD 75.00 GST, the grand total is CAD 1,725.00."
                ),
                hallucination_type="unsupported_fee_claim",
            ),
        ),
        # 6. Clean CHF laboratory calibration invoice
        SyntheticInvoiceSample(
            sample_id="INV-2026-006",
            category="clean_multi_currency",
            description="Clean CHF precision metrology calibration invoice with 8.1% Swiss VAT.",
            raw_markdown="""# Invoice INV-2026-006
Vendor: Helvetia Metrology AG
Currency: CHF
Issue Date: 2026-03-14
Due Date: 2026-04-13

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| HM-ISO-17 | ISO-17025 Mass Spectrometer Calibration | 2 | 950.00 | 1900.00 |
| HM-CERT-1 | Traceable Reference Standard Certificate | 2 | 50.00 | 100.00 |

## Tax and Totals
- Taxable Subtotal: CHF 2,000.00
- Discount Applied: CHF 0.00
- Swiss VAT (8.10%): CHF 162.00
- Grand Total: CHF 2,162.00
""",
            extracted_payload={
                "invoice_id": "INV-2026-006",
                "vendor_name": "Helvetia Metrology AG",
                "currency": "CHF",
                "issue_date": "2026-03-14",
                "due_date": "2026-04-13",
                "line_items": [
                    {"sku": "HM-ISO-17", "description": "ISO-17025 Mass Spectrometer Calibration", "quantity": 2, "unit_price": 950.00, "line_total": 1900.00, "currency": "CHF", "confidence": 0.98},
                    {"sku": "HM-CERT-1", "description": "Traceable Reference Standard Certificate", "quantity": 2, "unit_price": 50.00, "line_total": 100.00, "currency": "CHF", "confidence": 0.98},
                ],
                "tax_summary": {
                    "taxable_subtotal": 2000.00,
                    "tax_rate": 0.081,
                    "tax_amount": 162.00,
                    "discount_amount": 0.00,
                    "currency": "CHF",
                },
                "grand_total": 2162.00,
                "extraction_confidence": 0.98,
            },
            expected_auto_approved=True,
            expected_requires_review=False,
            expected_error_category=None,
            rag_pair=RagBenchmarkPair(
                query="What calibration services and VAT rate appear on INV-2026-006?",
                grounded_answer=(
                    "Helvetia Metrology AG billed CHF 1,900.00 for 2 ISO-17025 Mass Spectrometer Calibration units and CHF 100.00 for 2 Traceable Reference Standard Certificate items. "
                    "Swiss VAT at 8.10% is CHF 162.00, giving a grand total of CHF 2,162.00."
                ),
                hallucinated_answer=(
                    "Helvetia Metrology AG billed CHF 1,900.00 for 2 ISO-17025 Mass Spectrometer Calibration units under SKU HM-999-X. "
                    "Swiss VAT at 8.10% is CHF 162.00, giving a grand total of CHF 2,162.00."
                ),
                hallucination_type="fabricated_sku",
            ),
        ),
        # 7. Clean SGD 10-row invoice (exercises LayoutAwareChunker table splitting & header preservation)
        SyntheticInvoiceSample(
            sample_id="INV-2026-007",
            category="clean_multi_currency",
            description="Clean SGD 10-line security audit invoice designed to split markdown tables across chunks.",
            raw_markdown="""# Invoice INV-2026-007
Vendor: Marina Bay Cyber Assurance Pte Ltd
Currency: SGD
Issue Date: 2026-03-20
Due Date: 2026-04-19

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| MB-PEN-01 | External Perimeter Penetration Test | 1 | 1200.00 | 1200.00 |
| MB-PEN-02 | Internal Active Directory Assessment | 1 | 950.00 | 950.00 |
| MB-API-03 | REST and GraphQL Endpoint Fuzzing | 2 | 425.00 | 850.00 |
| MB-K8S-04 | Container Cluster CIS Benchmark Audit | 2 | 350.00 | 700.00 |
| MB-IAM-05 | Zero-Trust IAM Policy Verification | 4 | 150.00 | 600.00 |
| MB-SOC-06 | SOC2 Type II Evidence Readiness Review | 1 | 800.00 | 800.00 |
| MB-TLS-07 | Cryptographic Key Rotation Validation | 2 | 200.00 | 400.00 |
| MB-LOG-08 | SIEM Correlation Rule Tuning | 5 | 100.00 | 500.00 |
| MB-RPT-09 | Executive Board Briefing Deck | 1 | 300.00 | 300.00 |
| MB-RET-10 | 30-Day Remediation Retest Verification | 1 | 700.00 | 700.00 |

## Tax and Totals
- Taxable Subtotal: SGD 7,000.00
- Discount Applied: SGD 0.00
- Singapore GST (9.00%): SGD 630.00
- Grand Total: SGD 7,630.00
""",
            extracted_payload={
                "invoice_id": "INV-2026-007",
                "vendor_name": "Marina Bay Cyber Assurance Pte Ltd",
                "currency": "SGD",
                "issue_date": "2026-03-20",
                "due_date": "2026-04-19",
                "line_items": [
                    {"sku": "MB-PEN-01", "description": "External Perimeter Penetration Test", "quantity": 1, "unit_price": 1200.00, "line_total": 1200.00, "currency": "SGD", "confidence": 0.97},
                    {"sku": "MB-PEN-02", "description": "Internal Active Directory Assessment", "quantity": 1, "unit_price": 950.00, "line_total": 950.00, "currency": "SGD", "confidence": 0.96},
                    {"sku": "MB-API-03", "description": "REST and GraphQL Endpoint Fuzzing", "quantity": 2, "unit_price": 425.00, "line_total": 850.00, "currency": "SGD", "confidence": 0.95},
                    {"sku": "MB-K8S-04", "description": "Container Cluster CIS Benchmark Audit", "quantity": 2, "unit_price": 350.00, "line_total": 700.00, "currency": "SGD", "confidence": 0.96},
                    {"sku": "MB-IAM-05", "description": "Zero-Trust IAM Policy Verification", "quantity": 4, "unit_price": 150.00, "line_total": 600.00, "currency": "SGD", "confidence": 0.94},
                    {"sku": "MB-SOC-06", "description": "SOC2 Type II Evidence Readiness Review", "quantity": 1, "unit_price": 800.00, "line_total": 800.00, "currency": "SGD", "confidence": 0.98},
                    {"sku": "MB-TLS-07", "description": "Cryptographic Key Rotation Validation", "quantity": 2, "unit_price": 200.00, "line_total": 400.00, "currency": "SGD", "confidence": 0.97},
                    {"sku": "MB-LOG-08", "description": "SIEM Correlation Rule Tuning", "quantity": 5, "unit_price": 100.00, "line_total": 500.00, "currency": "SGD", "confidence": 0.95},
                    {"sku": "MB-RPT-09", "description": "Executive Board Briefing Deck", "quantity": 1, "unit_price": 300.00, "line_total": 300.00, "currency": "SGD", "confidence": 0.98},
                    {"sku": "MB-RET-10", "description": "30-Day Remediation Retest Verification", "quantity": 1, "unit_price": 700.00, "line_total": 700.00, "currency": "SGD", "confidence": 0.97},
                ],
                "tax_summary": {
                    "taxable_subtotal": 7000.00,
                    "tax_rate": 0.09,
                    "tax_amount": 630.00,
                    "discount_amount": 0.00,
                    "currency": "SGD",
                },
                "grand_total": 7630.00,
                "extraction_confidence": 0.96,
            },
            expected_auto_approved=True,
            expected_requires_review=False,
            expected_error_category=None,
            rag_pair=RagBenchmarkPair(
                query="What is the cost of SIEM Correlation Rule Tuning and the grand total on INV-2026-007?",
                grounded_answer=(
                    "On INV-2026-007, SIEM Correlation Rule Tuning (MB-LOG-08) is billed for 5 units at SGD 100.00 totaling SGD 500.00. "
                    "Including Singapore GST of SGD 630.00 at 9.00%, the grand total is SGD 7,630.00."
                ),
                hallucinated_answer=(
                    "On INV-2026-007, SIEM Correlation Rule Tuning (MB-LOG-08) is billed for 5 units totaling SGD 650.00. "
                    "Including Singapore GST of SGD 630.00 at 9.00%, the grand total is SGD 7,630.00."
                ),
                hallucination_type="line_item_price_distortion",
            ),
        ),
        # 8. Tax rounding edge case PASS (within ±0.01 tolerance)
        SyntheticInvoiceSample(
            sample_id="INV-2026-008",
            category="tax_rounding_edge",
            description="Valid tax rounding edge case: 100.05 * 8.25% = 8.254125 rounded to 8.25 with +0.01 grand total tolerance.",
            raw_markdown="""# Invoice INV-2026-008
Vendor: Lone Star Calibration Supply LLC
Currency: USD
Issue Date: 2026-04-02
Due Date: 2026-05-02

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| LS-PRB-11 | Precision Thermal Probe | 3 | 33.35 | 100.05 |

## Tax and Totals
- Taxable Subtotal: USD 100.05
- Discount Applied: USD 0.00
- Texas Sales Tax (8.25%): USD 8.25
- Grand Total (rounded billing): USD 108.31
""",
            extracted_payload={
                "invoice_id": "INV-2026-008",
                "vendor_name": "Lone Star Calibration Supply LLC",
                "currency": "USD",
                "issue_date": "2026-04-02",
                "due_date": "2026-05-02",
                "line_items": [
                    {"sku": "LS-PRB-11", "description": "Precision Thermal Probe", "quantity": 3, "unit_price": 33.35, "line_total": 100.05, "currency": "USD", "confidence": 0.94},
                ],
                "tax_summary": {
                    "taxable_subtotal": 100.05,
                    "tax_rate": 0.0825,
                    "tax_amount": 8.25,
                    "discount_amount": 0.00,
                    "currency": "USD",
                },
                "grand_total": 108.31,
                "extraction_confidence": 0.94,
            },
            expected_auto_approved=True,
            expected_requires_review=False,
            expected_error_category=None,
            rag_pair=RagBenchmarkPair(
                query="What is the tax rate, tax amount, and grand total on INV-2026-008?",
                grounded_answer=(
                    "INV-2026-008 from Lone Star Calibration Supply LLC applies Texas Sales Tax at 8.25% (USD 8.25) on USD 100.05. "
                    "The grand total is USD 108.31."
                ),
                hallucinated_answer=(
                    "INV-2026-008 from Lone Star Calibration Supply LLC applies Texas Sales Tax at 9.25% (USD 9.25) on USD 100.05. "
                    "The grand total is USD 109.30."
                ),
                hallucination_type="tax_rate_fabrication",
            ),
        ),
        # 9. Tax rounding edge case PASS (fractional per-line split rounding)
        SyntheticInvoiceSample(
            sample_id="INV-2026-009",
            category="tax_rounding_edge",
            description="Valid fractional split rounding: 33.33 + 33.33 + 33.34 = 100.00 with 7.5% tax (7.50).",
            raw_markdown="""# Invoice INV-2026-009
Vendor: Cascade Office Solutions
Currency: USD
Issue Date: 2026-04-05
Due Date: 2026-05-05

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| CS-LIC-A | Seat Allocation Tranche A | 1 | 33.33 | 33.33 |
| CS-LIC-B | Seat Allocation Tranche B | 1 | 33.33 | 33.33 |
| CS-LIC-C | Seat Allocation Tranche C | 1 | 33.34 | 33.34 |

## Tax and Totals
- Taxable Subtotal: USD 100.00
- Discount Applied: USD 0.00
- Sales Tax (7.50%): USD 7.50
- Grand Total: USD 107.50
""",
            extracted_payload={
                "invoice_id": "INV-2026-009",
                "vendor_name": "Cascade Office Solutions",
                "currency": "USD",
                "issue_date": "2026-04-05",
                "due_date": "2026-05-05",
                "line_items": [
                    {"sku": "CS-LIC-A", "description": "Seat Allocation Tranche A", "quantity": 1, "unit_price": 33.33, "line_total": 33.33, "currency": "USD", "confidence": 0.96},
                    {"sku": "CS-LIC-B", "description": "Seat Allocation Tranche B", "quantity": 1, "unit_price": 33.33, "line_total": 33.33, "currency": "USD", "confidence": 0.96},
                    {"sku": "CS-LIC-C", "description": "Seat Allocation Tranche C", "quantity": 1, "unit_price": 33.34, "line_total": 33.34, "currency": "USD", "confidence": 0.96},
                ],
                "tax_summary": {
                    "taxable_subtotal": 100.00,
                    "tax_rate": 0.075,
                    "tax_amount": 7.50,
                    "discount_amount": 0.00,
                    "currency": "USD",
                },
                "grand_total": 107.50,
                "extraction_confidence": 0.96,
            },
            expected_auto_approved=True,
            expected_requires_review=False,
            expected_error_category=None,
            rag_pair=RagBenchmarkPair(
                query="What are the three tranche totals and grand total on INV-2026-009?",
                grounded_answer=(
                    "Cascade Office Solutions billed USD 33.33 for Seat Allocation Tranche A, USD 33.33 for Seat Allocation Tranche B, "
                    "and USD 33.34 for Seat Allocation Tranche C. Including USD 7.50 sales tax, the grand total is USD 107.50."
                ),
                hallucinated_answer=(
                    "Cascade Office Solutions billed USD 33.33 for Seat Allocation Tranche A and USD 40.00 for Seat Allocation Tranche C. "
                    "Including USD 7.50 sales tax, the grand total is USD 114.16."
                ),
                hallucination_type="fabricated_tranche_amount",
            ),
        ),
        # 10. Tax rounding / arithmetic mismatch NEEDS_REVIEW (off by 0.05 > ±0.01)
        SyntheticInvoiceSample(
            sample_id="INV-2026-010",
            category="tax_rounding_edge",
            description="Arithmetic failure exceeding ±0.01 tolerance: tax/total discrepancy of 0.05 flagged for human review.",
            raw_markdown="""# Invoice INV-2026-010
Vendor: Pacific Coast Packaging Co.
Currency: USD
Issue Date: 2026-04-09
Due Date: 2026-05-09

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| PC-BOX-40 | Corrugated Thermal Shippers | 50 | 4.20 | 210.00 |

## Tax and Totals
- Taxable Subtotal: USD 210.00
- Discount Applied: USD 0.00
- Sales Tax (8.50%): USD 17.85
- Grand Total (extracted): USD 227.90
""",
            extracted_payload={
                "invoice_id": "INV-2026-010",
                "vendor_name": "Pacific Coast Packaging Co.",
                "currency": "USD",
                "issue_date": "2026-04-09",
                "due_date": "2026-05-09",
                "line_items": [
                    {"sku": "PC-BOX-40", "description": "Corrugated Thermal Shippers", "quantity": 50, "unit_price": 4.20, "line_total": 210.00, "currency": "USD", "confidence": 0.93},
                ],
                "tax_summary": {
                    "taxable_subtotal": 210.00,
                    "tax_rate": 0.085,
                    "tax_amount": 17.85,
                    "discount_amount": 0.00,
                    "currency": "USD",
                },
                "grand_total": 227.90,
                "extraction_confidence": 0.93,
            },
            expected_auto_approved=False,
            expected_requires_review=True,
            expected_error_category="ARITHMETIC_MISMATCH",
            rag_pair=RagBenchmarkPair(
                query="What did Pacific Coast Packaging Co. bill for Corrugated Thermal Shippers on INV-2026-010?",
                grounded_answer=(
                    "Pacific Coast Packaging Co. billed 50 units of Corrugated Thermal Shippers at USD 4.20 each for USD 210.00, "
                    "with Sales Tax of USD 17.85 and an extracted grand total of USD 227.90."
                ),
                hallucinated_answer=(
                    "Pacific Coast Packaging Co. billed 50 units of Corrugated Thermal Shippers at USD 4.20 each for USD 210.00, "
                    "with a 15% expedited handling fee of USD 31.50."
                ),
                hallucination_type="fabricated_surcharge",
            ),
        ),
        # 11. OCR typo trap NEEDS_REVIEW ("1O5.00" letter O instead of zero)
        SyntheticInvoiceSample(
            sample_id="INV-2026-011",
            category="ocr_typo_trap",
            description="OCR typo trap: letter 'O' substituted for zero ('1O5.00') in extracted line_total.",
            raw_markdown="""# Invoice INV-2026-011
Vendor: Alpine Industrial Filters GmbH
Currency: EUR
Issue Date: 2026-04-12
Due Date: 2026-05-12

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| AF-HEPA-9 | HEPA H14 Cleanroom Cartridge | 3 | 35.00 | 105.00 |
| AF-SEAL-2 | Silicone Gasket Kit | 2 | 12.50 | 25.00 |

## Tax and Totals
- Taxable Subtotal: EUR 130.00
- Discount Applied: EUR 0.00
- VAT (19.00%): EUR 24.70
- Grand Total: EUR 154.70
""",
            extracted_payload={
                "invoice_id": "INV-2026-011",
                "vendor_name": "Alpine Industrial Filters GmbH",
                "currency": "EUR",
                "issue_date": "2026-04-12",
                "due_date": "2026-05-12",
                "line_items": [
                    {"sku": "AF-HEPA-9", "description": "HEPA H14 Cleanroom Cartridge", "quantity": 3, "unit_price": 35.00, "line_total": "1O5.00", "currency": "EUR", "confidence": 0.78},
                    {"sku": "AF-SEAL-2", "description": "Silicone Gasket Kit", "quantity": 2, "unit_price": 12.50, "line_total": 25.00, "currency": "EUR", "confidence": 0.95},
                ],
                "tax_summary": {
                    "taxable_subtotal": 130.00,
                    "tax_rate": 0.19,
                    "tax_amount": 24.70,
                    "discount_amount": 0.00,
                    "currency": "EUR",
                },
                "grand_total": 154.70,
                "extraction_confidence": 0.88,
            },
            expected_auto_approved=False,
            expected_requires_review=True,
            expected_error_category="NUMERIC_OCR_CORRUPTION",
            rag_pair=RagBenchmarkPair(
                query="What are the line items and VAT on INV-2026-011?",
                grounded_answer=(
                    "INV-2026-011 from Alpine Industrial Filters GmbH includes 3 HEPA H14 Cleanroom Cartridge units at EUR 35.00 (EUR 105.00) "
                    "and 2 Silicone Gasket Kit units at EUR 12.50 (EUR 25.00). VAT at 19.00% is EUR 24.70 for a grand total of EUR 154.70."
                ),
                hallucinated_answer=(
                    "INV-2026-011 from Alpine Industrial Filters GmbH includes 3 HEPA H14 Cleanroom Cartridge units totaling EUR 195.00 "
                    "and a grand total of EUR 244.70."
                ),
                hallucination_type="numeric_distortion",
            ),
        ),
        # 12. OCR currency inconsistency trap NEEDS_REVIEW
        SyntheticInvoiceSample(
            sample_id="INV-2026-012",
            category="ocr_typo_trap",
            description="Currency inconsistency trap: header extracted as EUR while tax_summary extracted as USD.",
            raw_markdown="""# Invoice INV-2026-012
Vendor: Nordic Marine Sensors AS
Currency: EUR
Issue Date: 2026-04-18
Due Date: 2026-05-18

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| NM-SON-04 | Acoustic Doppler Transducer | 2 | 600.00 | 1200.00 |

## Tax and Totals
- Taxable Subtotal: EUR 1,200.00
- Discount Applied: EUR 0.00
- VAT (25.00%): EUR 300.00
- Grand Total: EUR 1,500.00
""",
            extracted_payload={
                "invoice_id": "INV-2026-012",
                "vendor_name": "Nordic Marine Sensors AS",
                "currency": "EUR",
                "issue_date": "2026-04-18",
                "due_date": "2026-05-18",
                "line_items": [
                    {"sku": "NM-SON-04", "description": "Acoustic Doppler Transducer", "quantity": 2, "unit_price": 600.00, "line_total": 1200.00, "currency": "EUR", "confidence": 0.94},
                ],
                "tax_summary": {
                    "taxable_subtotal": 1200.00,
                    "tax_rate": 0.25,
                    "tax_amount": 300.00,
                    "discount_amount": 0.00,
                    "currency": "USD",
                },
                "grand_total": 1500.00,
                "extraction_confidence": 0.91,
            },
            expected_auto_approved=False,
            expected_requires_review=True,
            expected_error_category="CURRENCY_MISMATCH",
            rag_pair=RagBenchmarkPair(
                query="What currency and VAT amount are shown on INV-2026-012?",
                grounded_answer=(
                    "Nordic Marine Sensors AS issued INV-2026-012 in EUR with VAT of EUR 300.00 at 25.00% "
                    "and a grand total of EUR 1,500.00."
                ),
                hallucinated_answer=(
                    "Nordic Marine Sensors AS issued INV-2026-012 in GBP with VAT of GBP 300.00 at 25.00% "
                    "and a grand total of GBP 1,500.00."
                ),
                hallucination_type="currency_hallucination",
            ),
        ),
        # 13. OCR digit transposition trap NEEDS_REVIEW (3 * 145.00 = 435.00 vs extracted 453.00)
        SyntheticInvoiceSample(
            sample_id="INV-2026-013",
            category="ocr_typo_trap",
            description="OCR digit transposition: line_total extracted as 453.00 instead of 3 * 145.00 = 435.00.",
            raw_markdown="""# Invoice INV-2026-013
Vendor: Meridian Optical Labs Inc.
Currency: USD
Issue Date: 2026-04-21
Due Date: 2026-05-21

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| MO-LENS-7 | Achromatic Collimator Lens | 3 | 145.00 | 435.00 |

## Tax and Totals
- Taxable Subtotal: USD 435.00
- Discount Applied: USD 0.00
- Sales Tax (6.00%): USD 26.10
- Grand Total: USD 461.10
""",
            extracted_payload={
                "invoice_id": "INV-2026-013",
                "vendor_name": "Meridian Optical Labs Inc.",
                "currency": "USD",
                "issue_date": "2026-04-21",
                "due_date": "2026-05-21",
                "line_items": [
                    {"sku": "MO-LENS-7", "description": "Achromatic Collimator Lens", "quantity": 3, "unit_price": 145.00, "line_total": 453.00, "currency": "USD", "confidence": 0.86},
                ],
                "tax_summary": {
                    "taxable_subtotal": 435.00,
                    "tax_rate": 0.06,
                    "tax_amount": 26.10,
                    "discount_amount": 0.00,
                    "currency": "USD",
                },
                "grand_total": 461.10,
                "extraction_confidence": 0.89,
            },
            expected_auto_approved=False,
            expected_requires_review=True,
            expected_error_category="ARITHMETIC_MISMATCH",
            rag_pair=RagBenchmarkPair(
                query="How much did Meridian Optical Labs Inc. charge for Achromatic Collimator Lens?",
                grounded_answer=(
                    "Meridian Optical Labs Inc. charged USD 435.00 for 3 Achromatic Collimator Lens units at USD 145.00 each, "
                    "plus USD 26.10 in sales tax for a grand total of USD 461.10."
                ),
                hallucinated_answer=(
                    "Meridian Optical Labs Inc. charged USD 535.00 for 3 Achromatic Collimator Lens units, "
                    "plus USD 26.10 in sales tax for a grand total of USD 561.10."
                ),
                hallucination_type="transposed_numeric_hallucination",
            ),
        ),
        # 14. Missing-total adversarial sample NEEDS_REVIEW
        SyntheticInvoiceSample(
            sample_id="INV-2026-014",
            category="missing_total_adversarial",
            description="Missing grand_total field in extracted payload caused by bottom-of-page scan crop.",
            raw_markdown="""# Invoice INV-2026-014
Vendor: Redshift Telemetry Systems
Currency: USD
Issue Date: 2026-04-25
Due Date: 2026-05-25

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| RS-NODE-2 | Edge Telemetry Gateway | 4 | 220.00 | 880.00 |
| RS-ANT-05 | Dual-Band Whip Antenna | 4 | 30.00 | 120.00 |

## Tax and Totals
- Taxable Subtotal: USD 1,000.00
- Discount Applied: USD 0.00
- Sales Tax (7.00%): USD 70.00
- Grand Total: [CROP MISSING]
""",
            extracted_payload={
                "invoice_id": "INV-2026-014",
                "vendor_name": "Redshift Telemetry Systems",
                "currency": "USD",
                "issue_date": "2026-04-25",
                "due_date": "2026-05-25",
                "line_items": [
                    {"sku": "RS-NODE-2", "description": "Edge Telemetry Gateway", "quantity": 4, "unit_price": 220.00, "line_total": 880.00, "currency": "USD", "confidence": 0.92},
                    {"sku": "RS-ANT-05", "description": "Dual-Band Whip Antenna", "quantity": 4, "unit_price": 30.00, "line_total": 120.00, "currency": "USD", "confidence": 0.91},
                ],
                "tax_summary": {
                    "taxable_subtotal": 1000.00,
                    "tax_rate": 0.07,
                    "tax_amount": 70.00,
                    "discount_amount": 0.00,
                    "currency": "USD",
                },
                "extraction_confidence": 0.87,
            },
            expected_auto_approved=False,
            expected_requires_review=True,
            expected_error_category="MISSING_REQUIRED_FIELD",
            rag_pair=RagBenchmarkPair(
                query="What items and tax appear on INV-2026-014?",
                grounded_answer=(
                    "INV-2026-014 from Redshift Telemetry Systems lists 4 Edge Telemetry Gateway units for USD 880.00 "
                    "and 4 Dual-Band Whip Antenna units for USD 120.00, with USD 70.00 in sales tax."
                ),
                hallucinated_answer=(
                    "INV-2026-014 from Redshift Telemetry Systems confirms a printed grand total of USD 1,070.00 "
                    "and marks the invoice as settled by wire transfer on 2026-05-01."
                ),
                hallucination_type="ungrounded_settlement_claim",
            ),
        ),
        # 15. Low-confidence extraction NEEDS_REVIEW (math reconciles, confidence 0.64 < 0.85)
        SyntheticInvoiceSample(
            sample_id="INV-2026-015",
            category="low_confidence_review",
            description="Mathematically valid extraction flagged for human review due to low OCR confidence (0.64 < 0.85).",
            raw_markdown="""# Invoice INV-2026-015
Vendor: Sterling Foundry Works
Currency: GBP
Issue Date: 2026-04-28
Due Date: 2026-05-28

## Line Items
| SKU | Description | Qty | Unit Price | Line Total |
| --- | --- | --- | --- | --- |
| SF-CAST-8 | Machined Aluminum Housing | 10 | 65.00 | 650.00 |

## Tax and Totals
- Taxable Subtotal: GBP 650.00
- Discount Applied: GBP 0.00
- UK VAT (20.00%): GBP 130.00
- Grand Total: GBP 780.00
""",
            extracted_payload={
                "invoice_id": "INV-2026-015",
                "vendor_name": "Sterling Foundry Works",
                "currency": "GBP",
                "issue_date": "2026-04-28",
                "due_date": "2026-05-28",
                "line_items": [
                    {"sku": "SF-CAST-8", "description": "Machined Aluminum Housing", "quantity": 10, "unit_price": 65.00, "line_total": 650.00, "currency": "GBP", "confidence": 0.64},
                ],
                "tax_summary": {
                    "taxable_subtotal": 650.00,
                    "tax_rate": 0.20,
                    "tax_amount": 130.00,
                    "discount_amount": 0.00,
                    "currency": "GBP",
                },
                "grand_total": 780.00,
                "extraction_confidence": 0.64,
            },
            expected_auto_approved=False,
            expected_requires_review=True,
            expected_error_category="LOW_CONFIDENCE",
            rag_pair=RagBenchmarkPair(
                query="What did Sterling Foundry Works invoice on INV-2026-015?",
                grounded_answer=(
                    "Sterling Foundry Works invoiced 10 Machined Aluminum Housing units at GBP 65.00 each for GBP 650.00, "
                    "plus UK VAT of GBP 130.00, totaling GBP 780.00."
                ),
                hallucinated_answer=(
                    "Sterling Foundry Works invoiced 10 Machined Aluminum Housing units at GBP 75.00 each for GBP 750.00, "
                    "plus UK VAT of GBP 150.00, totaling GBP 900.00."
                ),
                hallucination_type="unit_price_hallucination",
            ),
        ),
    ]
