import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, RotateCcw, Search } from 'lucide-react';
import type { SyntheticSample, ValidationResult } from '../types';
import {
  filterSamples,
  formatCategoryLabel,
  formatSignedDelta,
  safeParseJsonObject,
  type StatusFilter,
} from '../utils/formatting';

interface SchemaAuditViewProps {
  samples: SyntheticSample[];
  selectedId: string;
  onSelectSample: (sampleId: string) => void;
  onInspectInRag: (sampleId: string) => void;
}

export function SchemaAuditView({
  samples,
  selectedId,
  onSelectSample,
  onInspectInRag,
}: SchemaAuditViewProps) {
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [jsonInput, setJsonInput] = useState('');
  const [threshold, setThreshold] = useState(0.85);
  const [liveResult, setLiveResult] = useState<ValidationResult | null>(null);
  const [parseError, setParseError] = useState<string | null>(null);
  const [isValidating, setIsValidating] = useState(false);

  const selectedSample =
    samples.find((s) => s.sample_id === selectedId) ?? samples[0] ?? null;

  useEffect(() => {
    if (!selectedSample) return;
    setJsonInput(JSON.stringify(selectedSample.extracted_payload, null, 2));
    setLiveResult(selectedSample.validation);
    setParseError(null);
  }, [selectedSample?.sample_id]);

  const filtered = filterSamples(samples, statusFilter, searchQuery);
  const verifiedCount = samples.filter((s) => s.validation.status === 'VERIFIED').length;
  const reviewCount = samples.length - verifiedCount;

  async function handleRunValidator() {
    const parsed = safeParseJsonObject(jsonInput);
    if (!parsed.ok) {
      setParseError(parsed.error);
      return;
    }
    setParseError(null);
    setIsValidating(true);
    try {
      const response = await fetch('/api/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          payload: parsed.value,
          confidence_threshold: threshold,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        setParseError(data.error ?? 'Validation request failed.');
      } else {
        setLiveResult(data as ValidationResult);
      }
    } catch (err) {
      setParseError((err as Error).message);
    } finally {
      setIsValidating(false);
    }
  }

  function handleResetSample() {
    if (!selectedSample) return;
    setJsonInput(JSON.stringify(selectedSample.extracted_payload, null, 2));
    setLiveResult(selectedSample.validation);
    setParseError(null);
  }

  if (!selectedSample) {
    return (
      <div className="bg-white border border-slate-200 rounded-lg p-8 text-center">
        <p className="text-sm text-slate-600">No synthetic invoice payloads loaded.</p>
      </div>
    );
  }

  const activeResult = liveResult ?? selectedSample.validation;
  const isVerified = activeResult.status === 'VERIFIED';

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      <section
        aria-label="Synthetic invoice dataset"
        className="lg:col-span-5 bg-white border border-slate-200 rounded-lg overflow-hidden"
      >
        <div className="p-4 border-b border-slate-200 space-y-3">
          <div className="flex items-center justify-between gap-4">
            <h2 className="text-base font-semibold text-slate-900">
              Synthetic Invoice Payloads
            </h2>
            <span className="text-xs text-slate-500 font-mono tabular-nums whitespace-nowrap">
              {verifiedCount} verified · {reviewCount} review
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative flex-1 min-w-[180px]">
              <label htmlFor="invoice-search" className="sr-only">
                Search invoices
              </label>
              <Search
                aria-hidden="true"
                className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2"
              />
              <input
                id="invoice-search"
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter by ID, vendor, or trap..."
                className="w-full pl-9 pr-3 py-1.5 text-sm bg-slate-50 border border-slate-200 rounded-md text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-900"
              />
            </div>

            <div
              role="group"
              aria-label="Filter by validation status"
              className="flex items-center gap-1 p-1 bg-slate-100 rounded-md shrink-0"
            >
              {(
                [
                  { id: 'all', label: 'All' },
                  { id: 'verified', label: 'Verified' },
                  { id: 'review', label: 'Needs Review' },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setStatusFilter(tab.id)}
                  className={`px-2.5 py-1 text-xs font-medium rounded whitespace-nowrap shrink-0 transition-colors ${
                    statusFilter === tab.id
                      ? 'bg-white text-slate-900 shadow-xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="divide-y divide-slate-200 max-h-[640px] overflow-y-auto">
          {filtered.length === 0 ? (
            <div className="p-6 text-center text-sm text-slate-500">
              No invoices match your filter.
            </div>
          ) : (
            filtered.map((sample) => {
              const selected = sample.sample_id === selectedSample.sample_id;
              const ok = sample.validation.status === 'VERIFIED';
              const vendor = String(sample.extracted_payload.vendor_name ?? '');
              const currency = String(sample.extracted_payload.currency ?? '');

              return (
                <button
                  key={sample.sample_id}
                  type="button"
                  onClick={() => onSelectSample(sample.sample_id)}
                  className={`w-full text-left px-4 py-3 transition-colors flex items-start justify-between gap-3 ${
                    selected ? 'bg-slate-100' : 'bg-white hover:bg-slate-50'
                  }`}
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 text-sm font-medium text-slate-900">
                      <span className="font-mono tabular-nums">{sample.sample_id}</span>
                      <span aria-hidden="true" className="text-slate-300">
                        ·
                      </span>
                      <span className="truncate">{vendor}</span>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5 truncate">
                      {formatCategoryLabel(sample.category)} · {currency} ·{' '}
                      {sample.chunks.length} chunks
                    </p>
                  </div>

                  <div
                    className={`flex items-center gap-1.5 text-xs font-medium whitespace-nowrap shrink-0 pt-0.5 ${
                      ok ? 'text-emerald-700' : 'text-amber-700'
                    }`}
                  >
                    {ok ? (
                      <CheckCircle2 aria-hidden="true" className="w-3.5 h-3.5" />
                    ) : (
                      <AlertTriangle aria-hidden="true" className="w-3.5 h-3.5" />
                    )}
                    <span>{ok ? 'Verified' : 'Needs Review'}</span>
                  </div>
                </button>
              );
            })
          )}
        </div>
      </section>

      <section
        aria-label="Invoice validation inspector"
        className="lg:col-span-7 bg-white border border-slate-200 rounded-lg divide-y divide-slate-200"
      >
        <div className="p-5 flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1 max-w-xl">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span className="font-mono">{selectedSample.sample_id}</span>
              <span aria-hidden="true">·</span>
              <span>{formatCategoryLabel(selectedSample.category)}</span>
            </div>
            <h2 className="text-lg font-semibold text-slate-900">
              {String(selectedSample.extracted_payload.vendor_name ?? selectedSample.sample_id)}
            </h2>
            <p className="text-sm text-slate-600">{selectedSample.description}</p>
          </div>

          <button
            type="button"
            onClick={() => onInspectInRag(selectedSample.sample_id)}
            className="px-3.5 py-2 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-md whitespace-nowrap shrink-0 transition-colors"
          >
            Inspect in Citation Verifier
          </button>
        </div>

        <div className="p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div
              data-testid="validation-status-banner"
              className={`flex items-center gap-2 text-sm font-semibold ${
                isVerified ? 'text-emerald-700' : 'text-amber-700'
              }`}
            >
              {isVerified ? (
                <CheckCircle2 aria-hidden="true" className="w-4 h-4" />
              ) : (
                <AlertTriangle aria-hidden="true" className="w-4 h-4" />
              )}
              <span>
                {isVerified
                  ? 'VERIFIED — Auto-Approved'
                  : 'NEEDS_REVIEW — Flagged for Human Review'}
              </span>
            </div>

            <div className="text-xs text-slate-500 font-mono tabular-nums">
              {activeResult.latency_ms.toFixed(2)} ms · schema_valid=
              {String(activeResult.schema_valid)}
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4 py-3 border-y border-slate-100">
            <div>
              <div className="text-xs text-slate-500">Expected Grand Total</div>
              <div className="text-base font-semibold font-mono tabular-nums text-slate-900 mt-0.5">
                {activeResult.expected_grand_total !== null
                  ? activeResult.expected_grand_total.toFixed(2)
                  : 'N/A'}
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Extracted Grand Total</div>
              <div className="text-base font-semibold font-mono tabular-nums text-slate-900 mt-0.5">
                {activeResult.extracted_grand_total !== null
                  ? activeResult.extracted_grand_total.toFixed(2)
                  : 'Missing'}
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Arithmetic Delta (±0.01)</div>
              <div
                className={`text-base font-semibold font-mono tabular-nums mt-0.5 ${
                  activeResult.arithmetic_delta !== null &&
                  Math.abs(activeResult.arithmetic_delta) > 0.01
                    ? 'text-red-700'
                    : 'text-slate-900'
                }`}
              >
                {formatSignedDelta(activeResult.arithmetic_delta)}
              </div>
            </div>
          </div>

          {activeResult.review_reasons.length > 0 && (
            <div className="space-y-1.5">
              <div className="text-xs font-medium text-slate-700">
                Validation Flags ({activeResult.error_categories.join(' · ')})
              </div>
              <ul className="space-y-1 text-xs text-red-700 font-mono bg-red-50/70 p-3 rounded-md border border-red-200">
                {activeResult.review_reasons.map((reason, idx) => (
                  <li key={idx}>• {reason}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <div className="p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label
              htmlFor="payload-json-editor"
              className="text-sm font-semibold text-slate-900"
            >
              Extracted JSON Payload (Editable Live Validator)
            </label>

            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 text-xs text-slate-600">
                <label htmlFor="confidence-threshold" className="whitespace-nowrap">
                  Confidence Gate
                </label>
                <input
                  id="confidence-threshold"
                  type="number"
                  min={0.5}
                  max={0.99}
                  step={0.05}
                  value={threshold}
                  onChange={(e) => setThreshold(Number(e.target.value) || 0.85)}
                  className="w-16 px-2 py-1 text-xs font-mono tabular-nums border border-slate-200 rounded bg-slate-50 text-slate-900"
                />
              </div>

              <button
                type="button"
                onClick={handleResetSample}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-md whitespace-nowrap shrink-0 transition-colors"
              >
                <RotateCcw aria-hidden="true" className="w-3.5 h-3.5" />
                <span>Reset</span>
              </button>

              <button
                type="button"
                onClick={handleRunValidator}
                disabled={isValidating}
                className="px-4 py-1.5 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 disabled:opacity-60 rounded-md whitespace-nowrap shrink-0 transition-colors"
              >
                {isValidating ? 'Validating...' : 'Run Pydantic Validator'}
              </button>
            </div>
          </div>

          {parseError && (
            <p role="alert" className="text-xs text-red-700 font-medium">
              JSON Error: {parseError}
            </p>
          )}

          <textarea
            id="payload-json-editor"
            value={jsonInput}
            onChange={(e) => setJsonInput(e.target.value)}
            rows={14}
            spellCheck={false}
            className="w-full p-3 text-xs font-mono leading-relaxed bg-slate-50 border border-slate-200 rounded-md text-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900"
          />
        </div>
      </section>
    </div>
  );
}
