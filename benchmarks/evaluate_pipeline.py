"""End-to-end offline benchmark for extraction reconciliation and grounded RAG verification."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

# Ensure repo root is importable when invoked directly as `python benchmarks/evaluate_pipeline.py`
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from data.synthetic_invoices import generate_synthetic_invoices
from src.grounded_rag_verifier import CitationVerifier, LayoutAwareChunker, SimpleRetriever
from src.schema_extractor import validate_invoice_payload


def _safe_div(num: float, den: float) -> float:
    return round(num / den, 4) if den > 0 else 0.0


def _compute_binary_metrics(tp: int, fp: int, tn: int, fn: int) -> dict[str, Any]:
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1 = _safe_div(2 * precision * recall, precision + recall)
    accuracy = _safe_div(tp + tn, tp + fp + tn + fn)
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": accuracy,
    }


def run_benchmark(
    max_chars: int = 380,
    top_k: int = 5,
    confidence_threshold: float = 0.85,
) -> dict[str, Any]:
    """Execute end-to-end extraction validation and RAG citation verification offline."""
    samples = generate_synthetic_invoices()
    chunker = LayoutAwareChunker(max_chars=max_chars, overlap_lines=1)
    retriever = SimpleRetriever()
    verifier = CitationVerifier()

    ext_tp = ext_fp = ext_tn = ext_fn = 0
    rag_tp = rag_fp = rag_tn = rag_fn = 0

    extraction_latencies: list[float] = []
    rag_latencies: list[float] = []
    grounded_scores: list[float] = []
    hallucinated_scores: list[float] = []

    total_chunks = 0
    table_chunks = 0
    table_headers_preserved = 0
    per_document: list[dict[str, Any]] = []

    for sample in samples:
        # 1. Schema extraction & arithmetic reconciliation
        ext_res = validate_invoice_payload(
            sample.extracted_payload,
            confidence_threshold=confidence_threshold,
        )
        extraction_latencies.append(ext_res.latency_ms)

        predicted_review = ext_res.requires_human_review
        actual_review = sample.expected_requires_review
        if predicted_review and actual_review:
            ext_tp += 1
        elif predicted_review and not actual_review:
            ext_fp += 1
        elif not predicted_review and not actual_review:
            ext_tn += 1
        else:
            ext_fn += 1

        # 2. Layout-aware chunking + retrieval + citation verification
        rag_start = time.perf_counter()
        chunks = chunker.chunk(sample.raw_markdown, doc_id=sample.sample_id)
        total_chunks += len(chunks)
        doc_table_chunks = [c for c in chunks if c.contains_table]
        table_chunks += len(doc_table_chunks)
        table_headers_preserved += sum(
            1 for c in doc_table_chunks if c.table_headers_preserved
        )

        retrieved = retriever.retrieve(sample.rag_pair.query, chunks, top_k=top_k)
        grounded_report = verifier.verify(sample.rag_pair.grounded_answer, retrieved)
        hallucinated_report = verifier.verify(sample.rag_pair.hallucinated_answer, retrieved)
        rag_elapsed_ms = round((time.perf_counter() - rag_start) * 1000.0, 4)
        rag_latencies.append(rag_elapsed_ms)

        grounded_scores.append(grounded_report.faithfulness_score)
        hallucinated_scores.append(hallucinated_report.faithfulness_score)

        # Positive class = hallucination detected
        if grounded_report.hallucination_detected:
            rag_fp += 1
        else:
            rag_tn += 1

        if hallucinated_report.hallucination_detected:
            rag_tp += 1
        else:
            rag_fn += 1

        per_document.append(
            {
                "sample_id": sample.sample_id,
                "category": sample.category,
                "extraction_status": ext_res.status,
                "expected_requires_review": actual_review,
                "extraction_matched_expectation": predicted_review == actual_review,
                "extraction_error_categories": ext_res.error_categories,
                "extraction_latency_ms": ext_res.latency_ms,
                "chunks_created": len(chunks),
                "table_chunks_created": len(doc_table_chunks),
                "grounded_faithfulness": grounded_report.faithfulness_score,
                "grounded_hallucination_flag": grounded_report.hallucination_detected,
                "hallucinated_faithfulness": hallucinated_report.faithfulness_score,
                "hallucinated_caught": hallucinated_report.hallucination_detected,
                "hallucination_type": sample.rag_pair.hallucination_type,
                "hallucination_flags": [
                    c.flag_reason for c in hallucinated_report.unsupported_claims if c.flag_reason
                ],
                "rag_latency_ms": rag_elapsed_ms,
                "total_latency_ms": round(ext_res.latency_ms + rag_elapsed_ms, 4),
            }
        )

    ext_metrics = _compute_binary_metrics(ext_tp, ext_fp, ext_tn, ext_fn)
    rag_metrics = _compute_binary_metrics(rag_tp, rag_fp, rag_tn, rag_fn)

    total_latencies = [d["total_latency_ms"] for d in per_document]
    sorted_total = sorted(total_latencies)
    p95_idx = min(len(sorted_total) - 1, max(0, int(len(sorted_total) * 0.95)))

    return {
        "total_documents": len(samples),
        "total_rag_evaluations": len(samples) * 2,
        "extraction_validation": {
            **ext_metrics,
            "review_catch_rate": ext_metrics["recall"],
            "mean_latency_ms": round(sum(extraction_latencies) / len(samples), 4),
        },
        "rag_citation_verification": {
            **rag_metrics,
            "hallucination_catch_rate": rag_metrics["recall"],
            "false_alarm_rate": _safe_div(rag_fp, rag_fp + rag_tn),
            "mean_faithfulness_grounded": round(
                sum(grounded_scores) / len(grounded_scores), 4
            ),
            "mean_faithfulness_hallucinated": round(
                sum(hallucinated_scores) / len(hallucinated_scores), 4
            ),
            "mean_latency_ms": round(sum(rag_latencies) / len(samples), 4),
        },
        "chunking": {
            "total_chunks": total_chunks,
            "table_chunks": table_chunks,
            "table_headers_preserved": table_headers_preserved,
            "table_header_preservation_rate": _safe_div(
                table_headers_preserved, table_chunks
            ),
        },
        "latency_summary": {
            "mean_latency_per_doc_ms": round(
                sum(total_latencies) / len(total_latencies), 4
            ),
            "p95_latency_per_doc_ms": round(sorted_total[p95_idx], 4),
        },
        "per_document": per_document,
    }


def format_report(results: dict[str, Any]) -> str:
    """Format benchmark dictionary into a readable CLI summary table."""
    ext = results["extraction_validation"]
    rag = results["rag_citation_verification"]
    chk = results["chunking"]
    lat = results["latency_summary"]

    lines = [
        "=== Verifiable Doc RAG Engine — Offline Pipeline Benchmark ===",
        f"Documents Evaluated       : {results['total_documents']}",
        f"RAG Answer Pairs Checked  : {results['total_rag_evaluations']}",
        "",
        "[1] Schema Extraction & Arithmetic Reconciliation",
        f"  Precision               : {ext['precision']:.4f}",
        f"  Recall (Catch Rate)     : {ext['recall']:.4f}",
        f"  F1 Score                : {ext['f1']:.4f}",
        f"  Accuracy                : {ext['accuracy']:.4f}",
        f"  Mean Extraction Latency : {ext['mean_latency_ms']:.3f} ms/doc",
        "",
        "[2] Layout-Aware Chunking & Grounded Citation Verification",
        f"  Table Header Preserved  : {chk['table_headers_preserved']}/{chk['table_chunks']} ({chk['table_header_preservation_rate']:.2%})",
        f"  Precision               : {rag['precision']:.4f}",
        f"  Recall                  : {rag['recall']:.4f}",
        f"  Hallucination Catch Rate: {rag['hallucination_catch_rate']:.4f}",
        f"  Grounded Faithfulness   : {rag['mean_faithfulness_grounded']:.4f}",
        f"  Hallucinated Faithfulness: {rag['mean_faithfulness_hallucinated']:.4f}",
        f"  Mean RAG Verify Latency : {rag['mean_latency_ms']:.3f} ms/doc",
        "",
        "[3] End-to-End Pipeline Latency",
        f"  Mean Latency / Document : {lat['mean_latency_per_doc_ms']:.3f} ms",
        f"  P95 Latency / Document  : {lat['p95_latency_per_doc_ms']:.3f} ms",
        "",
        "[4] Per-Document Breakdown",
    ]
    for doc in results["per_document"]:
        lines.append(
            f"  {doc['sample_id']} | {doc['category']:<25} | "
            f"Ext={doc['extraction_status']:<12} | "
            f"Grounded={doc['grounded_faithfulness']:.2f} | "
            f"Halluc={doc['hallucinated_faithfulness']:.2f} (caught={doc['hallucinated_caught']}) | "
            f"{doc['total_latency_ms']:.2f} ms"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run verifiable-doc-rag-engine offline extraction and RAG benchmark."
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON benchmark results.",
    )
    args = parser.parse_args()
    results = run_benchmark()
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print(format_report(results))


if __name__ == "__main__":
    main()
