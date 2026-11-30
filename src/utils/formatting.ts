import type { SyntheticSample } from '../types';

export type StatusFilter = 'all' | 'verified' | 'review';

export function formatCategoryLabel(category: string): string {
  const labels: Record<string, string> = {
    clean_multi_currency: 'Clean Multi-Currency',
    tax_rounding_edge: 'Tax Rounding Edge',
    ocr_typo_trap: 'OCR Typo Trap',
    missing_total_adversarial: 'Missing Total',
    low_confidence_review: 'Low Confidence',
  };
  return labels[category] ?? category.replace(/_/g, ' ');
}

export function formatPercent(value: number, decimals = 1): string {
  const factor = 10 ** decimals;
  const rounded = Math.round((value * 100 + Number.EPSILON) * factor) / factor;
  return `${rounded.toFixed(decimals)}%`;
}

export function formatSignedDelta(delta: number | null): string {
  if (delta === null || Number.isNaN(delta)) {
    return 'N/A';
  }
  const sign = delta > 0 ? '+' : '';
  return `${sign}${delta.toFixed(2)}`;
}

export function filterSamples(
  samples: SyntheticSample[],
  statusFilter: StatusFilter,
  query: string,
): SyntheticSample[] {
  const q = query.trim().toLowerCase();
  return samples.filter((sample) => {
    if (statusFilter === 'verified' && sample.validation.status !== 'VERIFIED') {
      return false;
    }
    if (statusFilter === 'review' && sample.validation.status !== 'NEEDS_REVIEW') {
      return false;
    }
    if (!q) {
      return true;
    }
    const vendor = String(sample.extracted_payload.vendor_name ?? '').toLowerCase();
    return (
      sample.sample_id.toLowerCase().includes(q) ||
      sample.description.toLowerCase().includes(q) ||
      formatCategoryLabel(sample.category).toLowerCase().includes(q) ||
      vendor.includes(q)
    );
  });
}

export function safeParseJsonObject(
  raw: string,
): { ok: true; value: Record<string, unknown> } | { ok: false; error: string } {
  try {
    const parsed: unknown = JSON.parse(raw);
    if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return { ok: false, error: 'Payload must be a JSON object.' };
    }
    return { ok: true, value: parsed as Record<string, unknown> };
  } catch (err) {
    return { ok: false, error: (err as Error).message };
  }
}
