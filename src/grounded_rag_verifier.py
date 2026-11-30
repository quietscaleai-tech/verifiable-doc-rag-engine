"""Layout-aware markdown chunker and deterministic grounded citation verifier."""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field
from typing import Optional

from pydantic import BaseModel, Field

TABLE_SEPARATOR_RE = re.compile(
    r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*(?::?-{2,}:?\s*\|?)?\s*$"
)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
CITATION_TAG_RE = re.compile(r"\[([A-Za-z0-9_#-]+)\]")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
ID_TOKEN_RE = re.compile(r"\b[A-Z]{2,6}-\d{2,6}(?:-[A-Z0-9]{1,8})*\b")
CURRENCY_AMOUNT_RE = re.compile(
    r"(?:(USD|EUR|GBP|CAD|AUD|JPY|CHF|SGD|INR|SEK|NOK|DKK|NZD|MXN)\s*([$€£¥]?)\s*|"
    r"([$€£¥])\s*)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?"
)
PLAIN_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9-])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(%?)(?![A-Za-z0-9-])"
)
WORD_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[._-][a-z0-9]+)*")

SYMBOL_TO_CURRENCY: dict[str, str] = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "¥": "JPY",
}

STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "were",
        "with",
        "total",
        "invoice",
        "amount",
    }
)


class DocumentChunk(BaseModel):
    """Chunk produced by `LayoutAwareChunker` with structural table metadata."""

    chunk_id: str
    doc_id: str
    chunk_index: int
    text: str
    section_heading: Optional[str] = None
    contains_table: bool = False
    table_headers_preserved: bool = False
    table_header: Optional[str] = None
    char_start: int = 0
    char_end: int = 0


class ClaimVerification(BaseModel):
    """Deterministic grounding check for a single claim in a generated answer."""

    claim_text: str
    supported: bool
    support_score: float = Field(ge=0.0, le=1.0)
    matched_chunk_id: Optional[str] = None
    cited_chunk_ids: list[str] = Field(default_factory=list)
    matched_spans: list[str] = Field(default_factory=list)
    ungrounded_numbers: list[str] = Field(default_factory=list)
    ungrounded_entities: list[str] = Field(default_factory=list)
    flag_reason: Optional[str] = None


class VerificationReport(BaseModel):
    """Aggregate citation verification report with faithfulness score."""

    faithfulness_score: float = Field(ge=0.0, le=1.0)
    hallucination_detected: bool
    total_claims: int
    supported_claims: int
    unsupported_claims: list[ClaimVerification] = Field(default_factory=list)
    claim_results: list[ClaimVerification] = Field(default_factory=list)
    latency_ms: float = 0.0


@dataclass
class _Block:
    kind: str  # "heading" | "table" | "paragraph"
    lines: list[str]
    heading: Optional[str] = None
    header_lines: list[str] = field(default_factory=list)


def _is_table_row(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("|") and stripped.endswith("|") and stripped.count("|") >= 2


class LayoutAwareChunker:
    """Markdown-aware chunker that preserves table headers across chunk boundaries."""

    def __init__(self, max_chars: int = 450, overlap_lines: int = 1) -> None:
        if max_chars < 120:
            raise ValueError("max_chars must be at least 120 to accommodate table headers")
        self.max_chars = max_chars
        self.overlap_lines = max(0, overlap_lines)

    def _parse_blocks(self, text: str) -> list[_Block]:
        lines = text.splitlines()
        blocks: list[_Block] = []
        current_heading: Optional[str] = None
        i = 0
        n = len(lines)

        while i < n:
            line = lines[i]
            stripped = line.strip()

            if not stripped:
                i += 1
                continue

            heading_match = HEADING_RE.match(stripped)
            if heading_match:
                current_heading = stripped
                blocks.append(_Block(kind="heading", lines=[stripped], heading=current_heading))
                i += 1
                continue

            # Detect markdown table: header row + separator row
            if (
                i + 1 < n
                and "|" in stripped
                and TABLE_SEPARATOR_RE.match(lines[i + 1].strip())
            ):
                header = lines[i].rstrip()
                separator = lines[i + 1].rstrip()
                rows: list[str] = []
                j = i + 2
                while j < n and "|" in lines[j] and lines[j].strip():
                    rows.append(lines[j].rstrip())
                    j += 1
                blocks.append(
                    _Block(
                        kind="table",
                        lines=rows,
                        heading=current_heading,
                        header_lines=[header, separator],
                    )
                )
                i = j
                continue

            # Otherwise accumulate paragraph / key-value lines until blank, heading, or table
            para_lines: list[str] = []
            while i < n:
                cur = lines[i]
                cur_stripped = cur.strip()
                if not cur_stripped:
                    break
                if HEADING_RE.match(cur_stripped):
                    break
                if (
                    i + 1 < n
                    and "|" in cur_stripped
                    and TABLE_SEPARATOR_RE.match(lines[i + 1].strip())
                ):
                    break
                para_lines.append(cur.rstrip())
                i += 1
            if para_lines:
                blocks.append(
                    _Block(kind="paragraph", lines=para_lines, heading=current_heading)
                )

        return blocks

    def chunk(self, text: str, doc_id: str = "doc") -> list[DocumentChunk]:
        """Split markdown text into layout-aware chunks preserving table headers."""
        if not text or not text.strip():
            return []

        blocks = self._parse_blocks(text)
        chunks: list[DocumentChunk] = []
        buffer_parts: list[str] = []
        buffer_heading: Optional[str] = None
        buffer_has_table = False
        buffer_table_preserved = False
        buffer_table_header: Optional[str] = None
        cursor = 0

        def flush_buffer() -> None:
            nonlocal buffer_parts, buffer_has_table, buffer_table_preserved, buffer_table_header, cursor
            if not buffer_parts:
                return
            chunk_text = "\n\n".join(buffer_parts).strip()
            if not chunk_text:
                buffer_parts = []
                return
            idx = len(chunks)
            start = text.find(chunk_text[:40], cursor)
            if start == -1:
                start = cursor
            end = start + len(chunk_text)
            cursor = max(cursor, start)
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{doc_id}#chunk_{idx}",
                    doc_id=doc_id,
                    chunk_index=idx,
                    text=chunk_text,
                    section_heading=buffer_heading,
                    contains_table=buffer_has_table,
                    table_headers_preserved=buffer_table_preserved,
                    table_header=buffer_table_header,
                    char_start=start,
                    char_end=end,
                )
            )
            buffer_parts = []
            buffer_has_table = False
            buffer_table_preserved = False
            buffer_table_header = None

        def current_len() -> int:
            if not buffer_parts:
                return 0
            return sum(len(p) for p in buffer_parts) + 2 * (len(buffer_parts) - 1)

        for block in blocks:
            if block.kind == "heading":
                heading_line = block.lines[0]
                if current_len() + len(heading_line) + 2 > self.max_chars and buffer_parts:
                    flush_buffer()
                if not buffer_parts:
                    buffer_heading = block.heading
                buffer_parts.append(heading_line)
                continue

            if block.kind == "paragraph":
                para_text = "\n".join(block.lines)
                if current_len() + len(para_text) + 2 <= self.max_chars:
                    if not buffer_parts:
                        buffer_heading = block.heading
                    buffer_parts.append(para_text)
                else:
                    if buffer_parts:
                        flush_buffer()
                    # Split oversized paragraph by lines (never mid-line)
                    acc: list[str] = []
                    for ln in block.lines:
                        candidate = "\n".join(acc + [ln])
                        if acc and len(candidate) > self.max_chars:
                            buffer_heading = block.heading
                            buffer_parts.append("\n".join(acc))
                            flush_buffer()
                            acc = acc[-self.overlap_lines :] if self.overlap_lines else []
                        acc.append(ln)
                    if acc:
                        buffer_heading = block.heading
                        buffer_parts.append("\n".join(acc))
                continue

            if block.kind == "table":
                header_prefix = "\n".join(block.header_lines)
                rows = block.lines
                if not rows:
                    table_text = header_prefix
                    if current_len() + len(table_text) + 2 > self.max_chars and buffer_parts:
                        flush_buffer()
                    if not buffer_parts:
                        buffer_heading = block.heading
                    buffer_parts.append(table_text)
                    buffer_has_table = True
                    buffer_table_preserved = True
                    buffer_table_header = header_prefix
                    continue

                # Check if entire table fits into current buffer
                full_table = header_prefix + "\n" + "\n".join(rows)
                if current_len() + len(full_table) + 2 <= self.max_chars:
                    if not buffer_parts:
                        buffer_heading = block.heading
                    buffer_parts.append(full_table)
                    buffer_has_table = True
                    buffer_table_preserved = True
                    buffer_table_header = header_prefix
                    continue

                # Flush existing buffer so table starts cleanly or splits with header preserved
                if buffer_parts:
                    flush_buffer()

                row_idx = 0
                while row_idx < len(rows):
                    chunk_rows: list[str] = []
                    table_prefix = header_prefix
                    while row_idx < len(rows):
                        next_row = rows[row_idx]
                        candidate_table = table_prefix + "\n" + "\n".join(chunk_rows + [next_row])
                        if chunk_rows and len(candidate_table) > self.max_chars:
                            break
                        chunk_rows.append(next_row)
                        row_idx += 1

                    buffer_heading = block.heading
                    buffer_parts.append(table_prefix + "\n" + "\n".join(chunk_rows))
                    buffer_has_table = True
                    buffer_table_preserved = True
                    buffer_table_header = header_prefix
                    flush_buffer()

        flush_buffer()
        return chunks


class SimpleRetriever:
    """Deterministic lexical + entity retriever over `DocumentChunk`s."""

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return [t for t in WORD_TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]

    def retrieve(
        self,
        query: str,
        chunks: list[DocumentChunk],
        top_k: int = 3,
    ) -> list[DocumentChunk]:
        if not chunks:
            return []
        q_tokens = set(self._tokenize(query))
        q_ids = set(ID_TOKEN_RE.findall(query.upper()))
        scored: list[tuple[float, int, DocumentChunk]] = []

        for chunk in chunks:
            c_tokens = self._tokenize(chunk.text)
            c_set = set(c_tokens)
            overlap = len(q_tokens & c_set)
            c_ids = set(ID_TOKEN_RE.findall(chunk.text.upper()))
            id_boost = 3.0 * len(q_ids & c_ids)
            denom = math.sqrt(max(1, len(q_tokens)) * max(1, len(c_set)))
            score = (overlap / denom) + id_boost
            scored.append((score, -chunk.chunk_index, chunk))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in scored[:top_k]]


@dataclass(frozen=True)
class _ExtractedNumber:
    raw: str
    value: float
    is_percent: bool = False
    currency: Optional[str] = None


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _extract_numbers(text: str) -> list[_ExtractedNumber]:
    results: list[_ExtractedNumber] = []
    # Strip date and ID tokens before scanning standalone numbers so invoice IDs/dates aren't treated as currency numbers
    cleaned = DATE_RE.sub(" ", text)
    cleaned = ID_TOKEN_RE.sub(" ", cleaned)

    occupied_spans: list[tuple[int, int]] = []
    for match in CURRENCY_AMOUNT_RE.finditer(cleaned):
        curr_code = match.group(1)
        sym = match.group(2) or match.group(3)
        whole = match.group(4).replace(",", "")
        frac = match.group(5)
        val = float(f"{whole}.{frac}" if frac is not None else whole)
        currency = curr_code or SYMBOL_TO_CURRENCY.get(sym or "")
        results.append(
            _ExtractedNumber(
                raw=match.group(0).strip(),
                value=val,
                is_percent=False,
                currency=currency,
            )
        )
        occupied_spans.append(match.span())

    def _in_occupied(start: int, end: int) -> bool:
        return any(s <= start and end <= e for s, e in occupied_spans)

    for match in PLAIN_NUMBER_RE.finditer(cleaned):
        if _in_occupied(*match.span()):
            continue
        whole = match.group(1).replace(",", "")
        frac = match.group(2)
        pct = match.group(3) == "%"
        val = float(f"{whole}.{frac}" if frac is not None else whole)
        results.append(
            _ExtractedNumber(
                raw=match.group(0).strip(),
                value=val,
                is_percent=pct,
                currency=None,
            )
        )

    return results


def _split_claims(answer: str) -> list[str]:
    """Split generated answer into atomic claims without breaking decimal numbers."""
    if not answer or not answer.strip():
        return []
    claims: list[str] = []
    for raw_line in answer.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line = re.sub(r"^[-*•]\s+|^\d+[.)]\s+", "", line)
        # Protect decimal points inside numbers (e.g., 1,250.50 -> 1,250<DOT>50)
        protected = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", line)
        # Protect common abbreviations
        for abbr in ("Inc.", "Ltd.", "Corp.", "Co.", "No.", "vs.", "e.g.", "i.e."):
            protected = protected.replace(abbr, abbr.replace(".", "<DOT>"))
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\[])", protected)
        for part in parts:
            restored = part.replace("<DOT>", ".").strip()
            if restored:
                claims.append(restored)
    return claims


def _find_exact_spans(claim: str, chunk_text: str, min_words: int = 2) -> list[str]:
    """Find longest contiguous multi-word or key-phrase spans present in chunk_text."""
    claim_clean = CITATION_TAG_RE.sub("", claim)
    claim_norm = re.sub(r"[^\w\s.%$-]", " ", claim_clean.lower())
    chunk_norm = re.sub(r"[^\w\s.%$-]", " ", chunk_text.lower())

    claim_words = [w for w in claim_norm.split() if w]
    chunk_joined = " " + " ".join(chunk_norm.split()) + " "
    spans: list[str] = []

    i = 0
    while i < len(claim_words):
        best_len = 0
        for length in range(min(8, len(claim_words) - i), min_words - 1, -1):
            gram = " ".join(claim_words[i : i + length])
            if f" {gram} " in chunk_joined:
                # Require at least one non-stopword in the matched span
                if any(w not in STOPWORDS for w in claim_words[i : i + length]):
                    best_len = length
                    spans.append(gram)
                    break
        i += max(1, best_len)

    return list(dict.fromkeys(spans))


class CitationVerifier:
    """Deterministic citation & grounding verifier using span and numeric checks."""

    def __init__(
        self,
        support_threshold: float = 0.55,
        faithfulness_threshold: float = 0.80,
        numeric_tolerance: float = 0.01,
    ) -> None:
        self.support_threshold = support_threshold
        self.faithfulness_threshold = faithfulness_threshold
        self.numeric_tolerance = numeric_tolerance

    def _number_supported_in_text(
        self,
        num: _ExtractedNumber,
        chunk_nums: list[_ExtractedNumber],
    ) -> tuple[bool, Optional[str]]:
        """Verify numeric value and optional currency alignment against chunk numbers."""
        matched_values = [
            c
            for c in chunk_nums
            if (
                abs(c.value - num.value) <= self.numeric_tolerance + 1e-9
                or (num.is_percent and abs(c.value - (num.value / 100.0)) <= 1e-4)
                or (c.is_percent and abs((c.value / 100.0) - num.value) <= 1e-4)
            )
        ]
        if not matched_values:
            return False, f"Ungrounded numeric value: {num.raw}"

        if num.currency is not None:
            # If chunk has explicit currencies on matching amounts, ensure at least one agrees
            explicit_currencies = {c.currency for c in matched_values if c.currency is not None}
            if explicit_currencies and num.currency not in explicit_currencies:
                return (
                    False,
                    f"Currency mismatch for {num.raw}: expected one of {sorted(explicit_currencies)}",
                )
        return True, None

    def _verify_claim_against_chunks(
        self,
        claim: str,
        chunks: list[DocumentChunk],
    ) -> ClaimVerification:
        cited_ids = CITATION_TAG_RE.findall(claim)
        claim_clean = CITATION_TAG_RE.sub("", claim).strip()

        # Restrict candidate verification pool to cited chunks if inline citations are present
        chunk_map = {c.chunk_id: c for c in chunks}
        if cited_ids:
            missing_citations = [cid for cid in cited_ids if cid not in chunk_map]
            if missing_citations:
                return ClaimVerification(
                    claim_text=claim,
                    supported=False,
                    support_score=0.0,
                    cited_chunk_ids=cited_ids,
                    flag_reason=f"Invalid citation reference(s): {missing_citations}",
                )
            candidate_chunks = [chunk_map[cid] for cid in cited_ids]
        else:
            candidate_chunks = chunks

        if not candidate_chunks:
            return ClaimVerification(
                claim_text=claim,
                supported=False,
                support_score=0.0,
                cited_chunk_ids=cited_ids,
                flag_reason="No source chunks provided",
            )

        claim_nums = _extract_numbers(claim_clean)
        claim_dates = DATE_RE.findall(claim_clean)
        claim_ids = ID_TOKEN_RE.findall(claim_clean.upper())

        combined_text = "\n".join(c.text for c in candidate_chunks)
        combined_nums = _extract_numbers(combined_text)
        combined_dates = set(DATE_RE.findall(combined_text))
        combined_ids = set(ID_TOKEN_RE.findall(combined_text.upper()))

        ungrounded_numbers: list[str] = []
        numeric_flags: list[str] = []
        for num in claim_nums:
            ok, reason = self._number_supported_in_text(num, combined_nums)
            if not ok:
                ungrounded_numbers.append(num.raw)
                if reason:
                    numeric_flags.append(reason)

        ungrounded_entities: list[str] = []
        for dt in claim_dates:
            if dt not in combined_dates:
                ungrounded_entities.append(dt)
        for ident in claim_ids:
            if ident not in combined_ids:
                ungrounded_entities.append(ident)

        # Evaluate lexical + exact span support across candidate chunks and attribute best chunk
        claim_tokens = [
            t for t in WORD_TOKEN_RE.findall(claim_clean.lower()) if t not in STOPWORDS
        ]
        claim_token_set = set(claim_tokens)
        combined_tokens = set(WORD_TOKEN_RE.findall(combined_text.lower()))

        best_chunk: Optional[DocumentChunk] = None
        best_chunk_score = -1.0
        for chunk in candidate_chunks:
            chunk_tokens = set(WORD_TOKEN_RE.findall(chunk.text.lower()))
            c_recall = (
                len(claim_token_set & chunk_tokens) / max(1, len(claim_token_set))
                if claim_token_set
                else 0.0
            )
            c_spans = _find_exact_spans(claim_clean, chunk.text)
            c_span_words = sum(len(s.split()) for s in c_spans)
            c_span_cov = min(1.0, c_span_words / max(1, len(claim_clean.split()) * 0.5))
            c_score = 0.65 * c_recall + 0.35 * c_span_cov
            if c_score > best_chunk_score:
                best_chunk_score = c_score
                best_chunk = chunk

        pool_lexical_recall = (
            len(claim_token_set & combined_tokens) / max(1, len(claim_token_set))
            if claim_token_set
            else 0.0
        )
        pool_spans: list[str] = []
        for chunk in candidate_chunks:
            pool_spans.extend(_find_exact_spans(claim_clean, chunk.text))
        pool_spans = list(dict.fromkeys(pool_spans))
        pool_span_words = sum(len(s.split()) for s in pool_spans)
        pool_span_coverage = min(
            1.0,
            pool_span_words / max(1, len(claim_clean.split()) * 0.45),
        )

        has_verifiable_facts = bool(claim_nums or claim_dates or claim_ids)
        if has_verifiable_facts:
            raw_score = (
                0.45 * pool_lexical_recall
                + 0.30 * pool_span_coverage
                + 0.25 * 1.0
            )
        else:
            raw_score = 0.60 * pool_lexical_recall + 0.40 * pool_span_coverage

        best_score = max(0.0, min(1.0, raw_score))
        best_spans = pool_spans

        # Check for currency mention contradictions even without explicit number (e.g., "paid in EUR" vs USD)
        claim_currencies = set(
            re.findall(
                r"\b(USD|EUR|GBP|CAD|AUD|JPY|CHF|SGD|INR|SEK|NOK|DKK|NZD|MXN)\b",
                claim_clean,
            )
        )
        source_currencies = set(
            re.findall(
                r"\b(USD|EUR|GBP|CAD|AUD|JPY|CHF|SGD|INR|SEK|NOK|DKK|NZD|MXN)\b",
                combined_text,
            )
        )
        ungrounded_currencies = sorted(claim_currencies - source_currencies)
        if ungrounded_currencies:
            ungrounded_entities.extend(ungrounded_currencies)

        flags: list[str] = []
        if ungrounded_numbers:
            flags.extend(numeric_flags or [f"Ungrounded numbers: {ungrounded_numbers}"])
        if ungrounded_entities:
            flags.append(f"Ungrounded dates/IDs/currencies: {ungrounded_entities}")

        has_hard_hallucination = bool(ungrounded_numbers or ungrounded_entities)
        if has_hard_hallucination:
            final_score = round(min(best_score * 0.35, 0.35), 4)
            supported = False
        else:
            final_score = round(best_score, 4)
            supported = final_score >= self.support_threshold
            if not supported:
                flags.append(
                    f"Insufficient lexical/span grounding ({final_score:.2f} < {self.support_threshold:.2f})"
                )

        return ClaimVerification(
            claim_text=claim,
            supported=supported,
            support_score=final_score,
            matched_chunk_id=best_chunk.chunk_id if best_chunk else None,
            cited_chunk_ids=cited_ids,
            matched_spans=best_spans,
            ungrounded_numbers=ungrounded_numbers,
            ungrounded_entities=ungrounded_entities,
            flag_reason="; ".join(flags) if flags else None,
        )

    def verify(
        self,
        answer: str,
        chunks: list[DocumentChunk] | list[str],
    ) -> VerificationReport:
        """Verify an answer against retrieved chunks and output faithfulness metrics."""
        start = time.perf_counter()
        normalized_chunks: list[DocumentChunk] = []
        for idx, item in enumerate(chunks):
            if isinstance(item, DocumentChunk):
                normalized_chunks.append(item)
            else:
                normalized_chunks.append(
                    DocumentChunk(
                        chunk_id=f"source#chunk_{idx}",
                        doc_id="source",
                        chunk_index=idx,
                        text=str(item),
                    )
                )

        claims = _split_claims(answer)
        if not claims:
            elapsed = (time.perf_counter() - start) * 1000.0
            return VerificationReport(
                faithfulness_score=0.0,
                hallucination_detected=True,
                total_claims=0,
                supported_claims=0,
                unsupported_claims=[],
                claim_results=[],
                latency_ms=round(elapsed, 4),
            )

        results = [
            self._verify_claim_against_chunks(claim, normalized_chunks)
            for claim in claims
        ]
        supported_count = sum(1 for r in results if r.supported)
        unsupported = [r for r in results if not r.supported]
        mean_score = sum(r.support_score for r in results) / len(results)
        support_ratio = supported_count / len(results)
        faithfulness = round(0.5 * mean_score + 0.5 * support_ratio, 4)
        hallucination_detected = bool(unsupported) or (
            faithfulness < self.faithfulness_threshold
        )

        elapsed = (time.perf_counter() - start) * 1000.0
        return VerificationReport(
            faithfulness_score=faithfulness,
            hallucination_detected=hallucination_detected,
            total_claims=len(results),
            supported_claims=supported_count,
            unsupported_claims=unsupported,
            claim_results=results,
            latency_ms=round(elapsed, 4),
        )
