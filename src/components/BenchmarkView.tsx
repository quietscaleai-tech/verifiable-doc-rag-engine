import { AlertTriangle, CheckCircle2, Play } from 'lucide-react';
import type { BenchmarkReport, PytestRunResult } from '../types';
import { formatCategoryLabel, formatPercent } from '../utils/formatting';

interface BenchmarkViewProps {
  benchmark: BenchmarkReport | null;
  pytestResult: PytestRunResult | null;
  isRunningBenchmark: boolean;
  isRunningTests: boolean;
  onRunBenchmark: () => void;
  onRunTests: () => void;
}

export function BenchmarkView({
  benchmark,
  pytestResult,
  isRunningBenchmark,
  isRunningTests,
  onRunBenchmark,
  onRunTests,
}: BenchmarkViewProps) {
  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-lg p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1 max-w-2xl">
          <h2 className="text-lg font-semibold text-slate-900">
            Offline Evaluation &amp; Test Suite
          </h2>
          <p className="text-sm text-slate-600">
            Executes Pydantic v2 arithmetic reconciliation and deterministic RAG citation
            checks across all 15 synthetic invoices with zero external API keys.
          </p>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <button
            type="button"
            onClick={onRunTests}
            disabled={isRunningTests}
            className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium text-slate-800 bg-slate-100 hover:bg-slate-200 disabled:opacity-60 rounded-md whitespace-nowrap shrink-0 transition-colors"
          >
            <Play aria-hidden="true" className="w-3.5 h-3.5" />
            <span>{isRunningTests ? 'Running Pytest...' : 'Run Pytest Suite'}</span>
          </button>

          <button
            type="button"
            onClick={onRunBenchmark}
            disabled={isRunningBenchmark}
            className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 disabled:opacity-60 rounded-md whitespace-nowrap shrink-0 transition-colors"
          >
            <Play aria-hidden="true" className="w-3.5 h-3.5" />
            <span>
              {isRunningBenchmark ? 'Running Benchmark...' : 'Run Pipeline Benchmark'}
            </span>
          </button>
        </div>
      </div>

      {benchmark && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white border border-slate-200 rounded-lg p-4">
              <div className="text-xs text-slate-500">Extraction Precision / Recall</div>
              <div
                data-testid="benchmark-extraction-metrics"
                className="text-2xl font-bold font-mono tabular-nums text-slate-900 mt-1"
              >
                {formatPercent(benchmark.extraction_validation.precision)} /{' '}
                {formatPercent(benchmark.extraction_validation.recall)}
              </div>
              <div className="text-xs text-slate-500 mt-1 font-mono tabular-nums">
                F1 {benchmark.extraction_validation.f1.toFixed(4)} ·{' '}
                {benchmark.extraction_validation.mean_latency_ms.toFixed(2)} ms/doc
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-lg p-4">
              <div className="text-xs text-slate-500">Hallucination Catch Rate</div>
              <div
                data-testid="benchmark-rag-catch"
                className="text-2xl font-bold font-mono tabular-nums text-emerald-700 mt-1"
              >
                {formatPercent(
                  benchmark.rag_citation_verification.hallucination_catch_rate ??
                    benchmark.rag_citation_verification.recall,
                )}
              </div>
              <div className="text-xs text-slate-500 mt-1 font-mono tabular-nums">
                Precision {benchmark.rag_citation_verification.precision.toFixed(4)} ·
                Grounded{' '}
                {(
                  benchmark.rag_citation_verification.mean_faithfulness_grounded ?? 0
                ).toFixed(3)}
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-lg p-4">
              <div className="text-xs text-slate-500">Table Headers Preserved</div>
              <div className="text-2xl font-bold font-mono tabular-nums text-slate-900 mt-1">
                {benchmark.chunking.table_headers_preserved}/
                {benchmark.chunking.table_chunks}
              </div>
              <div className="text-xs text-slate-500 mt-1 font-mono tabular-nums">
                {formatPercent(benchmark.chunking.table_header_preservation_rate)} across{' '}
                {benchmark.chunking.total_chunks} chunks
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-lg p-4">
              <div className="text-xs text-slate-500">End-to-End Mean Latency</div>
              <div className="text-2xl font-bold font-mono tabular-nums text-slate-900 mt-1">
                {benchmark.latency_summary.mean_latency_per_doc_ms.toFixed(2)} ms
              </div>
              <div className="text-xs text-slate-500 mt-1 font-mono tabular-nums">
                P95 {benchmark.latency_summary.p95_latency_per_doc_ms.toFixed(2)} ms/doc
              </div>
            </div>
          </div>

          <section
            aria-label="Per-document benchmark breakdown"
            className="bg-white border border-slate-200 rounded-lg overflow-hidden"
          >
            <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">
                Per-Document Pipeline Results ({benchmark.total_documents} Invoices)
              </h3>
              <span className="text-xs text-slate-500 font-mono tabular-nums">
                {benchmark.total_rag_evaluations} RAG verifications
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-600">
                    <th className="py-2.5 px-4">Invoice ID</th>
                    <th className="py-2.5 px-4">Category</th>
                    <th className="py-2.5 px-4">Extraction Gate</th>
                    <th className="py-2.5 px-4 text-right">Chunks</th>
                    <th className="py-2.5 px-4 text-right">Grounded Score</th>
                    <th className="py-2.5 px-4 text-right">Hallucinated Score</th>
                    <th className="py-2.5 px-4">Hallucination Caught</th>
                    <th className="py-2.5 px-4 text-right">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 text-xs">
                  {benchmark.per_document.map((row) => (
                    <tr key={row.sample_id} className="hover:bg-slate-50">
                      <td className="py-2.5 px-4 font-mono font-medium text-slate-900 whitespace-nowrap">
                        {row.sample_id}
                      </td>
                      <td className="py-2.5 px-4 text-slate-600 whitespace-nowrap">
                        {formatCategoryLabel(row.category)}
                      </td>
                      <td className="py-2.5 px-4 whitespace-nowrap">
                        <span
                          className={`inline-flex items-center gap-1 font-medium ${
                            row.extraction_status === 'VERIFIED'
                              ? 'text-emerald-700'
                              : 'text-amber-700'
                          }`}
                        >
                          {row.extraction_status === 'VERIFIED' ? (
                            <CheckCircle2 aria-hidden="true" className="w-3.5 h-3.5" />
                          ) : (
                            <AlertTriangle aria-hidden="true" className="w-3.5 h-3.5" />
                          )}
                          <span>{row.extraction_status}</span>
                        </span>
                      </td>
                      <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-700">
                        {row.chunks_created}
                      </td>
                      <td className="py-2.5 px-4 text-right font-mono tabular-nums text-emerald-700 font-medium">
                        {row.grounded_faithfulness.toFixed(2)}
                      </td>
                      <td className="py-2.5 px-4 text-right font-mono tabular-nums text-red-700 font-medium">
                        {row.hallucinated_faithfulness.toFixed(2)}
                      </td>
                      <td className="py-2.5 px-4 whitespace-nowrap">
                        <span
                          className={
                            row.hallucinated_caught
                              ? 'text-emerald-700 font-medium'
                              : 'text-red-700 font-medium'
                          }
                        >
                          {row.hallucinated_caught ? 'Caught' : 'Missed'}
                        </span>
                      </td>
                      <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-600 whitespace-nowrap">
                        {row.total_latency_ms.toFixed(2)} ms
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {pytestResult && (
        <section
          aria-label="Pytest suite output"
          className="bg-white border border-slate-200 rounded-lg overflow-hidden"
        >
          <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
            <div className="flex items-center gap-2">
              {pytestResult.passed ? (
                <CheckCircle2 aria-hidden="true" className="w-4 h-4 text-emerald-700" />
              ) : (
                <AlertTriangle aria-hidden="true" className="w-4 h-4 text-red-700" />
              )}
              <h3 className="text-sm font-semibold text-slate-900">
                Pytest Suite Output ({pytestResult.passed ? 'Passed' : 'Failed'})
              </h3>
            </div>
            <span className="text-xs text-slate-500 font-mono tabular-nums">
              {pytestResult.duration_ms.toFixed(0)} ms
            </span>
          </div>
          <pre
            data-testid="pytest-output"
            className="p-4 text-xs font-mono text-slate-800 bg-slate-50 overflow-x-auto leading-relaxed"
          >
            {pytestResult.output}
          </pre>
        </section>
      )}
    </div>
  );
}
