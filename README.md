# verifiable-doc-rag-engine

Production-inspired invoice extraction reconciliation and deterministic grounded RAG verification engine. Runs completely offline with zero external API keys required for tests, validation, chunking, citation verification, and benchmarks.

## Architecture

```
                        +-------------------------------+
                        |   Raw OCR / Markdown Invoice  |
                        +---------------+---------------+
                                        |
                +-----------------------+-----------------------+
                |                                               |
                v                                               v
+-------------------------------+               +-------------------------------+
|  Extracted JSON Payload       |               |  LayoutAwareChunker           |
|  - InvoiceDocument (Pydantic) |               |  - Markdown block parser      |
|  - LineItem & TaxSummary      |               |  - Preserves table headers    |
|  - @model_validator gates     |               |    across every split chunk   |
+---------------+---------------+               +---------------+---------------+
                |                                               |
                v                                               v
+-------------------------------+               +-------------------------------+
|  validate_invoice_payload()   |               |  SimpleRetriever (Top-K)      |
|  - Arithmetic (±0.01)         |               |  + CitationVerifier           |
|  - Currency & date sanity     |               |  - Exact n-gram span matching |
|  - Confidence threshold gate  |               |  - Numeric & currency checks  |
+---------------+---------------+               +---------------+---------------+
                |                                               |
                v                                               v
+-------------------------------+               +-------------------------------+
|  VERIFIED or NEEDS_REVIEW     |               |  VerificationReport           |
|  with review_reasons[]        |               |  - faithfulness_score (0..1)  |
|  and arithmetic_delta         |               |  - unsupported_claims[]       |
+-------------------------------+               +-------------------------------+
```

## Core Validation & Verification Rules

### 1. Schema Extraction (`src/schema_extractor.py`)
- **Line-Item Reconciliation (`LineItem`)**: Enforces `|quantity * unit_price - line_total| <= 0.01`, finite non-boolean numerics, and optional ISO-4217 currency validation.
- **Tax & Discount Reconciliation (`TaxSummary`)**: Validates `tax_rate` in `[0.0, 1.0]`, non-negative amounts, and `|taxable_subtotal * tax_rate - tax_amount| <= 0.02` rounding tolerance.
- **Grand Total Reconciliation (`InvoiceDocument`)**: Enforces `|sum(line_items) + tax_amount - discount_amount - grand_total| <= 0.01` and verifies `taxable_subtotal` alignment.
- **Currency Consistency**: Requires document header `currency`, `tax_summary.currency`, and all `line_items[i].currency` values to match a supported uppercase ISO-4217 code.
- **Date Sanity Checks**: Validates `issue_date` within `[1990-01-01, 2035-12-31]`, rejects `due_date < issue_date`, and rejects payment terms exceeding `365` days.
- **Human Review Routing (`validate_invoice_payload`)**: Never silently passes malformed JSON, OCR numeric corruption (e.g., `"1O5.00"`), missing totals, math mismatches, or low-confidence extractions (`< 0.85`). All failures return `status="NEEDS_REVIEW"`, `requires_human_review=True`, categorized error tags, and exact `arithmetic_delta`.

### 2. Grounded RAG Verification (`src/grounded_rag_verifier.py`)
- **`LayoutAwareChunker`**: Splits markdown documents into bounded chunks without breaking lines or table rows. Whenever a markdown table spans multiple chunks, the header row and separator row (`| --- | ... |`) are automatically re-attached to every continuation chunk.
- **`CitationVerifier`**: Splits generated answers into atomic claims without breaking decimals, verifies every currency amount, percentage, date, and SKU/invoice ID against retrieved source chunks, validates inline `[chunk_id]` citations, scores exact multi-word span coverage, and outputs `faithfulness_score` alongside `unsupported_claims`.

## Quickstart (Offline, Zero API Keys)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run full pytest suite
pytest -v

# Run end-to-end offline pipeline benchmark
python benchmarks/evaluate_pipeline.py
# Or JSON output:
python benchmarks/evaluate_pipeline.py --json
```

## Benchmark Summary (15 Synthetic Invoices, 30 RAG Evaluations)

Evaluated across `data/synthetic_invoices.py` (clean multi-currency invoices in USD/EUR/GBP/JPY/CAD/CHF/SGD, OCR typo & transposition traps, tax rounding edge cases, missing-total adversarial samples, and low-confidence extractions):

| Pipeline Stage | Precision | Recall / Catch Rate | Mean Latency / Doc | Key Metric |
| --- | ---: | ---: | ---: | --- |
| Schema Extraction & Reconciliation | `1.0000` | `1.0000` | `0.125 ms` | F1 `1.0000` |
| Layout-Aware Table Chunking | — | `100.00%` | — | `18/18` table headers preserved |
| Grounded Citation Verification | `1.0000` | `1.0000` | `3.020 ms` | Grounded `0.9605` vs Hallucinated `0.3064` |
| End-to-End Pipeline | — | — | `3.145 ms` | P95 latency `7.619 ms` |

## Repository Layout

- `src/schema_extractor.py` — Strict Pydantic v2 models (`InvoiceDocument`, `LineItem`, `TaxSummary`) and `validate_invoice_payload`
- `src/grounded_rag_verifier.py` — `LayoutAwareChunker`, `SimpleRetriever`, and deterministic `CitationVerifier`
- `data/synthetic_invoices.py` — 15 synthetic invoice payloads with markdown sources and grounded/hallucinated RAG pairs
- `benchmarks/evaluate_pipeline.py` — End-to-end precision, recall, hallucination catch rate, and latency benchmark runner
- `tests/test_doc_rag.py` — Full `pytest` unit and integration suite
