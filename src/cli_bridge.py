"""JSON CLI bridge invoked by the local workbench server to execute Python engine modules."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from benchmarks.evaluate_pipeline import run_benchmark
from data.synthetic_invoices import generate_synthetic_invoices
from src.grounded_rag_verifier import CitationVerifier, LayoutAwareChunker, SimpleRetriever
from src.schema_extractor import validate_invoice_payload


def cmd_list_samples() -> dict[str, Any]:
    samples = generate_synthetic_invoices()
    chunker = LayoutAwareChunker(max_chars=380, overlap_lines=1)
    retriever = SimpleRetriever()
    verifier = CitationVerifier()

    items: list[dict[str, Any]] = []
    for s in samples:
        validation = validate_invoice_payload(s.extracted_payload)
        chunks = chunker.chunk(s.raw_markdown, doc_id=s.sample_id)
        retrieved = retriever.retrieve(s.rag_pair.query, chunks, top_k=5)
        grounded_rep = verifier.verify(s.rag_pair.grounded_answer, retrieved)
        hallucinated_rep = verifier.verify(s.rag_pair.hallucinated_answer, retrieved)
        items.append(
            {
                "sample_id": s.sample_id,
                "category": s.category,
                "description": s.description,
                "raw_markdown": s.raw_markdown,
                "extracted_payload": s.extracted_payload,
                "expected_auto_approved": s.expected_auto_approved,
                "expected_requires_review": s.expected_requires_review,
                "expected_error_category": s.expected_error_category,
                "validation": validation.model_dump(mode="json"),
                "chunks": [c.model_dump(mode="json") for c in chunks],
                "rag_pair": {
                    "query": s.rag_pair.query,
                    "grounded_answer": s.rag_pair.grounded_answer,
                    "hallucinated_answer": s.rag_pair.hallucinated_answer,
                    "hallucination_type": s.rag_pair.hallucination_type,
                    "grounded_report": grounded_rep.model_dump(mode="json"),
                    "hallucinated_report": hallucinated_rep.model_dump(mode="json"),
                },
            }
        )
    return {"samples": items}


def cmd_validate(body: dict[str, Any]) -> dict[str, Any]:
    payload = body.get("payload")
    threshold = float(body.get("confidence_threshold", 0.85))
    result = validate_invoice_payload(payload, confidence_threshold=threshold)
    return result.model_dump(mode="json")


def cmd_verify_rag(body: dict[str, Any]) -> dict[str, Any]:
    markdown = str(body.get("markdown", ""))
    query = str(body.get("query", ""))
    answer = str(body.get("answer", ""))
    doc_id = str(body.get("doc_id", "doc"))
    max_chars = max(120, min(2000, int(body.get("max_chars", 380))))
    top_k = max(1, min(20, int(body.get("top_k", 5))))

    chunker = LayoutAwareChunker(max_chars=max_chars, overlap_lines=1)
    chunks = chunker.chunk(markdown, doc_id=doc_id)
    retriever = SimpleRetriever()
    retrieved = retriever.retrieve(query, chunks, top_k=top_k) if query.strip() else chunks[:top_k]
    verifier = CitationVerifier()
    report = verifier.verify(answer, retrieved)
    return {
        "chunks": [c.model_dump(mode="json") for c in chunks],
        "retrieved_chunk_ids": [c.chunk_id for c in retrieved],
        "report": report.model_dump(mode="json"),
    }


def cmd_run_tests() -> dict[str, Any]:
    start = time.perf_counter()
    pytest_bin = str(_ROOT / ".venv" / "bin" / "pytest")
    cmd = [pytest_bin, "-v"] if Path(pytest_bin).exists() else [sys.executable, "-m", "pytest", "-v"]
    proc = subprocess.run(cmd, cwd=str(_ROOT), capture_output=True, text=True)
    elapsed = round((time.perf_counter() - start) * 1000.0, 2)
    return {
        "exit_code": proc.returncode,
        "passed": proc.returncode == 0,
        "duration_ms": elapsed,
        "output": (proc.stdout + "\n" + proc.stderr).strip(),
    }


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: cli_bridge.py <list-samples|validate|verify-rag|benchmark|run-tests>")
    subcmd = sys.argv[1]
    if subcmd == "list-samples":
        out = cmd_list_samples()
    elif subcmd == "benchmark":
        out = run_benchmark()
    elif subcmd == "run-tests":
        out = cmd_run_tests()
    elif subcmd in {"validate", "verify-rag"}:
        raw = sys.stdin.read()
        body = json.loads(raw) if raw.strip() else {}
        out = cmd_validate(body) if subcmd == "validate" else cmd_verify_rag(body)
    else:
        raise SystemExit(f"Unknown command: {subcmd}")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
