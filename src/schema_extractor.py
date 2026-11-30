"""Strict Pydantic v2 invoice extraction models and arithmetic reconciliation."""

from __future__ import annotations

import math
import time
from datetime import date
from typing import Any, Literal, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

SUPPORTED_CURRENCIES: frozenset[str] = frozenset(
    {
        "USD",
        "EUR",
        "GBP",
        "CAD",
        "AUD",
        "JPY",
        "CHF",
        "SGD",
        "INR",
        "SEK",
        "NOK",
        "DKK",
        "NZD",
        "MXN",
    }
)

ARITHMETIC_TOLERANCE: float = 0.01
TAX_ROUNDING_TOLERANCE: float = 0.02
MIN_INVOICE_DATE: date = date(1990, 1, 1)
MAX_INVOICE_DATE: date = date(2035, 12, 31)
MAX_PAYMENT_TERM_DAYS: int = 365


def _reject_bool_and_non_finite(value: Any) -> Any:
    """Reject booleans and non-finite floats before numeric coercion."""
    if isinstance(value, bool):
        raise ValueError("Boolean values are not valid numeric quantities")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Numeric values must be finite")
    return value


def _normalize_currency(value: Any) -> Any:
    """Ensure currency codes are 3-letter uppercase ISO-4217 identifiers."""
    if not isinstance(value, str):
        raise ValueError("Currency must be a 3-letter ISO-4217 string")
    code = value.strip().upper()
    if len(code) != 3 or not code.isalpha():
        raise ValueError(f"Invalid ISO-4217 currency format: {value!r}")
    if code not in SUPPORTED_CURRENCIES:
        raise ValueError(f"Unsupported currency code: {code!r}")
    return code


class LineItem(BaseModel):
    """Single extracted invoice line item with unit-price reconciliation."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    description: str = Field(min_length=1, max_length=500)
    quantity: float = Field(gt=0.0)
    unit_price: float = Field(ge=0.0)
    line_total: float = Field(ge=0.0)
    currency: Optional[str] = Field(default=None)
    sku: Optional[str] = Field(default=None, max_length=64)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("quantity", "unit_price", "line_total", "confidence", mode="before")
    @classmethod
    def _validate_numeric(cls, v: Any) -> Any:
        return _reject_bool_and_non_finite(v)

    @field_validator("currency", mode="before")
    @classmethod
    def _validate_currency(cls, v: Any) -> Any:
        if v is None:
            return None
        return _normalize_currency(v)

    @model_validator(mode="after")
    def _reconcile_line_math(self) -> "LineItem":
        expected = self.quantity * self.unit_price
        delta = abs(expected - self.line_total)
        if delta > ARITHMETIC_TOLERANCE + 1e-9:
            raise ValueError(
                f"LineItem arithmetic mismatch for {self.description!r}: "
                f"quantity ({self.quantity}) * unit_price ({self.unit_price:.4f}) = "
                f"{expected:.2f}, but line_total is {self.line_total:.2f} "
                f"(delta={delta:.4f} > ±{ARITHMETIC_TOLERANCE:.2f})"
            )
        return self


class TaxSummary(BaseModel):
    """Tax and discount breakdown with rate-to-amount consistency checks."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    taxable_subtotal: float = Field(ge=0.0)
    tax_rate: float = Field(ge=0.0, le=1.0)
    tax_amount: float = Field(ge=0.0)
    discount_amount: float = Field(default=0.0, ge=0.0)
    currency: str

    @field_validator(
        "taxable_subtotal", "tax_rate", "tax_amount", "discount_amount", mode="before"
    )
    @classmethod
    def _validate_numeric(cls, v: Any) -> Any:
        return _reject_bool_and_non_finite(v)

    @field_validator("currency", mode="before")
    @classmethod
    def _validate_currency(cls, v: Any) -> Any:
        return _normalize_currency(v)

    @model_validator(mode="after")
    def _reconcile_tax_math(self) -> "TaxSummary":
        expected_tax = self.taxable_subtotal * self.tax_rate
        delta = abs(expected_tax - self.tax_amount)
        if self.tax_rate == 0.0 and self.tax_amount > ARITHMETIC_TOLERANCE + 1e-9:
            raise ValueError(
                f"TaxSummary mismatch: tax_rate is 0.0 but tax_amount is {self.tax_amount:.2f}"
            )
        if self.taxable_subtotal > 0.0 and delta > TAX_ROUNDING_TOLERANCE + 1e-9:
            raise ValueError(
                f"TaxSummary rounding mismatch: taxable_subtotal ({self.taxable_subtotal:.2f}) "
                f"* tax_rate ({self.tax_rate:.4f}) = {expected_tax:.2f}, "
                f"got tax_amount {self.tax_amount:.2f} (delta={delta:.4f} > ±{TAX_ROUNDING_TOLERANCE:.2f})"
            )
        return self


class InvoiceDocument(BaseModel):
    """Strict invoice schema enforcing arithmetic, currency, date, and confidence gates."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    invoice_id: str = Field(min_length=1, max_length=128)
    vendor_name: str = Field(min_length=1, max_length=256)
    currency: str
    issue_date: date
    due_date: Optional[date] = Field(default=None)
    line_items: list[LineItem] = Field(min_length=1)
    tax_summary: TaxSummary
    grand_total: float = Field(ge=0.0)
    extraction_confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    confidence_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    requires_human_review: bool = Field(default=False)
    review_reasons: list[str] = Field(default_factory=list)

    @field_validator(
        "grand_total", "extraction_confidence", "confidence_threshold", mode="before"
    )
    @classmethod
    def _validate_numeric(cls, v: Any) -> Any:
        return _reject_bool_and_non_finite(v)

    @field_validator("currency", mode="before")
    @classmethod
    def _validate_currency(cls, v: Any) -> Any:
        return _normalize_currency(v)

    @model_validator(mode="after")
    def _enforce_document_invariants(self) -> "InvoiceDocument":
        # 1. Currency consistency across header, tax summary, and line items
        if self.tax_summary.currency != self.currency:
            raise ValueError(
                f"Currency mismatch: document currency is {self.currency}, "
                f"but tax_summary.currency is {self.tax_summary.currency}"
            )
        for idx, item in enumerate(self.line_items):
            if item.currency is not None and item.currency != self.currency:
                raise ValueError(
                    f"Currency mismatch at line_items[{idx}] ({item.description!r}): "
                    f"expected {self.currency}, got {item.currency}"
                )

        # 2. Date sanity checks
        if self.issue_date < MIN_INVOICE_DATE or self.issue_date > MAX_INVOICE_DATE:
            raise ValueError(
                f"Date sanity check failed: issue_date {self.issue_date.isoformat()} "
                f"outside [{MIN_INVOICE_DATE.isoformat()}, {MAX_INVOICE_DATE.isoformat()}]"
            )
        if self.due_date is not None:
            if self.due_date < self.issue_date:
                raise ValueError(
                    f"Date sanity check failed: due_date ({self.due_date.isoformat()}) "
                    f"precedes issue_date ({self.issue_date.isoformat()})"
                )
            term_days = (self.due_date - self.issue_date).days
            if term_days > MAX_PAYMENT_TERM_DAYS:
                raise ValueError(
                    f"Date sanity check failed: payment term of {term_days} days "
                    f"exceeds maximum {MAX_PAYMENT_TERM_DAYS} days"
                )

        # 3. Arithmetic reconciliation: sum(line_items) + tax - discount == grand_total (±0.01)
        items_sum = sum(item.line_total for item in self.line_items)
        taxable_match_pre_discount = (
            abs(items_sum - self.tax_summary.taxable_subtotal) <= ARITHMETIC_TOLERANCE + 1e-9
        )
        taxable_match_post_discount = (
            abs(
                max(0.0, items_sum - self.tax_summary.discount_amount)
                - self.tax_summary.taxable_subtotal
            )
            <= ARITHMETIC_TOLERANCE + 1e-9
        )
        if not (taxable_match_pre_discount or taxable_match_post_discount):
            raise ValueError(
                f"Taxable subtotal reconciliation failed: sum(line_items)={items_sum:.2f}, "
                f"discount={self.tax_summary.discount_amount:.2f}, "
                f"but tax_summary.taxable_subtotal={self.tax_summary.taxable_subtotal:.2f}"
            )

        expected_grand_total = (
            items_sum + self.tax_summary.tax_amount - self.tax_summary.discount_amount
        )
        delta = abs(expected_grand_total - self.grand_total)
        if delta > ARITHMETIC_TOLERANCE + 1e-9:
            raise ValueError(
                f"Arithmetic reconciliation failed: sum(line_items) ({items_sum:.2f}) "
                f"+ tax ({self.tax_summary.tax_amount:.2f}) "
                f"- discount ({self.tax_summary.discount_amount:.2f}) "
                f"= {expected_grand_total:.2f}, got grand_total {self.grand_total:.2f} "
                f"(delta={delta:.4f} > ±{ARITHMETIC_TOLERANCE:.2f})"
            )

        # 4. Confidence gate: flag low-confidence extractions for human review
        reasons = list(self.review_reasons)
        if self.extraction_confidence < self.confidence_threshold:
            reasons.append(
                f"Low document extraction confidence: {self.extraction_confidence:.2f} "
                f"< {self.confidence_threshold:.2f}"
            )
        for idx, item in enumerate(self.line_items):
            if item.confidence < self.confidence_threshold:
                reasons.append(
                    f"Low line-item confidence at index {idx} ({item.description!r}): "
                    f"{item.confidence:.2f} < {self.confidence_threshold:.2f}"
                )

        if reasons:
            self.requires_human_review = True
            # Preserve insertion order while deduplicating
            self.review_reasons = list(dict.fromkeys(reasons))

        return self


class ValidationResult(BaseModel):
    """Structured outcome returned by `validate_invoice_payload`."""

    invoice_id: Optional[str] = None
    status: Literal["VERIFIED", "NEEDS_REVIEW"]
    schema_valid: bool
    auto_approved: bool
    requires_human_review: bool
    review_reasons: list[str] = Field(default_factory=list)
    error_categories: list[str] = Field(default_factory=list)
    arithmetic_delta: Optional[float] = None
    expected_grand_total: Optional[float] = None
    extracted_grand_total: Optional[float] = None
    latency_ms: float = 0.0
    document: Optional[InvoiceDocument] = None


def _categorize_error(msg: str, error_type: str) -> str:
    lower = msg.lower()
    if "arithmetic" in lower or "subtotal" in lower or "taxsummary" in lower:
        return "ARITHMETIC_MISMATCH"
    if "currency" in lower:
        return "CURRENCY_MISMATCH"
    if "date" in lower:
        return "DATE_SANITY_ERROR"
    if error_type == "missing":
        return "MISSING_REQUIRED_FIELD"
    if "float" in error_type or "int" in error_type or "numeric" in lower or "bool" in lower:
        return "NUMERIC_OCR_CORRUPTION"
    return "SCHEMA_VALIDATION_ERROR"


def _compute_raw_arithmetic(payload: dict[str, Any]) -> tuple[Optional[float], Optional[float], Optional[float]]:
    """Best-effort computation of expected total and delta even if schema validation fails."""
    try:
        items = payload.get("line_items")
        tax_summary = payload.get("tax_summary")
        grand_total = payload.get("grand_total")
        if not isinstance(items, list) or not isinstance(tax_summary, dict):
            return None, None, None
        items_sum = 0.0
        for item in items:
            if not isinstance(item, dict):
                return None, None, None
            lt = item.get("line_total")
            if isinstance(lt, bool) or lt is None:
                return None, None, None
            items_sum += float(lt)
        tax_val = tax_summary.get("tax_amount", 0.0)
        disc_val = tax_summary.get("discount_amount", 0.0)
        if isinstance(tax_val, bool) or isinstance(disc_val, bool):
            return None, None, None
        expected = items_sum + float(tax_val) - float(disc_val)
        if grand_total is None or isinstance(grand_total, bool):
            return round(expected, 4), None, None
        extracted = float(grand_total)
        delta = round(extracted - expected, 4)
        return round(expected, 4), round(extracted, 4), delta
    except (TypeError, ValueError):
        return None, None, None


def validate_invoice_payload(
    payload: dict[str, Any],
    confidence_threshold: float = 0.85,
) -> ValidationResult:
    """Validate an extracted invoice JSON payload and route failures to human review.

    Never raises or silently passes malformed or mismatched JSON: all schema,
    OCR numeric corruption, currency, date, arithmetic, and low-confidence issues
    produce `status="NEEDS_REVIEW"` with explicit `review_reasons`.
    """
    start = time.perf_counter()
    raw_id = payload.get("invoice_id") if isinstance(payload, dict) else None
    expected_total, extracted_total, raw_delta = (
        _compute_raw_arithmetic(payload) if isinstance(payload, dict) else (None, None, None)
    )

    if not isinstance(payload, dict):
        elapsed = (time.perf_counter() - start) * 1000.0
        return ValidationResult(
            invoice_id=None,
            status="NEEDS_REVIEW",
            schema_valid=False,
            auto_approved=False,
            requires_human_review=True,
            review_reasons=[f"Payload must be a JSON object, got {type(payload).__name__}"],
            error_categories=["SCHEMA_VALIDATION_ERROR"],
            latency_ms=round(elapsed, 4),
        )

    candidate = dict(payload)
    candidate.setdefault("confidence_threshold", confidence_threshold)

    try:
        doc = InvoiceDocument.model_validate(candidate)
    except ValidationError as exc:
        reasons: list[str] = []
        categories: list[str] = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", ()))
            msg = err.get("msg", "Validation error")
            err_type = err.get("type", "")
            prefix = f"[{loc}] " if loc else ""
            reasons.append(f"{prefix}{msg}")
            categories.append(_categorize_error(msg, err_type))

        elapsed = (time.perf_counter() - start) * 1000.0
        return ValidationResult(
            invoice_id=str(raw_id) if raw_id is not None else None,
            status="NEEDS_REVIEW",
            schema_valid=False,
            auto_approved=False,
            requires_human_review=True,
            review_reasons=list(dict.fromkeys(reasons)),
            error_categories=list(dict.fromkeys(categories)),
            arithmetic_delta=raw_delta,
            expected_grand_total=expected_total,
            extracted_grand_total=extracted_total,
            latency_ms=round(elapsed, 4),
            document=None,
        )

    elapsed = (time.perf_counter() - start) * 1000.0
    if doc.requires_human_review:
        return ValidationResult(
            invoice_id=doc.invoice_id,
            status="NEEDS_REVIEW",
            schema_valid=True,
            auto_approved=False,
            requires_human_review=True,
            review_reasons=doc.review_reasons,
            error_categories=["LOW_CONFIDENCE"],
            arithmetic_delta=raw_delta if raw_delta is not None else 0.0,
            expected_grand_total=expected_total,
            extracted_grand_total=doc.grand_total,
            latency_ms=round(elapsed, 4),
            document=doc,
        )

    return ValidationResult(
        invoice_id=doc.invoice_id,
        status="VERIFIED",
        schema_valid=True,
        auto_approved=True,
        requires_human_review=False,
        review_reasons=[],
        error_categories=[],
        arithmetic_delta=0.0 if raw_delta is None else raw_delta,
        expected_grand_total=expected_total,
        extracted_grand_total=doc.grand_total,
        latency_ms=round(elapsed, 4),
        document=doc,
    )
