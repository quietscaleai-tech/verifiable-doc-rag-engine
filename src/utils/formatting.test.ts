import assert from 'node:assert/strict';
import test from 'node:test';
import type { SyntheticSample } from '../types';
import {
  filterSamples,
  formatCategoryLabel,
  formatPercent,
  formatSignedDelta,
  safeParseJsonObject,
} from './formatting';

function makeStubSample(
  id: string,
  category: string,
  status: 'VERIFIED' | 'NEEDS_REVIEW',
  vendor: string,
): SyntheticSample {
  return {
    sample_id: id,
    category,
    description: `Sample ${id}`,
    raw_markdown: '',
    extracted_payload: { vendor_name: vendor },
    expected_auto_approved: status === 'VERIFIED',
    expected_requires_review: status === 'NEEDS_REVIEW',
    expected_error_category: null,
    validation: {
      invoice_id: id,
      status,
      schema_valid: status === 'VERIFIED',
      auto_approved: status === 'VERIFIED',
      requires_human_review: status === 'NEEDS_REVIEW',
      review_reasons: [],
      error_categories: [],
      arithmetic_delta: 0,
      expected_grand_total: 100,
      extracted_grand_total: 100,
      latency_ms: 0.1,
    },
    chunks: [],
    rag_pair: {
      query: '',
      grounded_answer: '',
      hallucinated_answer: '',
      hallucination_type: '',
      grounded_report: {
        faithfulness_score: 1,
        hallucination_detected: false,
        total_claims: 1,
        supported_claims: 1,
        unsupported_claims: [],
        claim_results: [],
        latency_ms: 0.1,
      },
      hallucinated_report: {
        faithfulness_score: 0.2,
        hallucination_detected: true,
        total_claims: 1,
        supported_claims: 0,
        unsupported_claims: [],
        claim_results: [],
        latency_ms: 0.1,
      },
    },
  };
}

test('formatCategoryLabel and numeric formatters behave deterministically', () => {
  assert.equal(formatCategoryLabel('ocr_typo_trap'), 'OCR Typo Trap');
  assert.equal(formatPercent(0.9605, 1), '96.1%');
  assert.equal(formatSignedDelta(0.05), '+0.05');
  assert.equal(formatSignedDelta(-0.02), '-0.02');
  assert.equal(formatSignedDelta(null), 'N/A');
});

test('filterSamples filters by status and search text', () => {
  const list = [
    makeStubSample('INV-1', 'clean_multi_currency', 'VERIFIED', 'Northwind Cloud'),
    makeStubSample('INV-2', 'ocr_typo_trap', 'NEEDS_REVIEW', 'Alpine Filters'),
  ];
  assert.equal(filterSamples(list, 'all', '').length, 2);
  assert.equal(filterSamples(list, 'verified', '').length, 1);
  assert.equal(filterSamples(list, 'review', '').length, 1);
  assert.equal(filterSamples(list, 'all', 'alpine')[0]?.sample_id, 'INV-2');
});

test('safeParseJsonObject rejects non-objects and malformed JSON', () => {
  assert.equal(safeParseJsonObject('{"a": 1}').ok, true);
  assert.equal(safeParseJsonObject('[1, 2]').ok, false);
  assert.equal(safeParseJsonObject('{bad').ok, false);
});
