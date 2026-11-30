import { useEffect, useState } from 'react';
import { BenchmarkView } from './components/BenchmarkView';
import { RagVerifierView } from './components/RagVerifierView';
import { SchemaAuditView } from './components/SchemaAuditView';
import type { BenchmarkReport, PytestRunResult, SyntheticSample } from './types';

type ActiveTab = 'audit' | 'rag' | 'benchmarks';

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>('audit');
  const [samples, setSamples] = useState<SyntheticSample[]>([]);
  const [selectedSampleId, setSelectedSampleId] = useState('INV-2026-001');
  const [benchmark, setBenchmark] = useState<BenchmarkReport | null>(null);
  const [pytestResult, setPytestResult] = useState<PytestRunResult | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isRunningBenchmark, setIsRunningBenchmark] = useState(false);
  const [isRunningTests, setIsRunningTests] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function loadInitialData() {
      try {
        const [samplesRes, benchRes] = await Promise.all([
          fetch('/api/samples'),
          fetch('/api/benchmark', { method: 'POST' }),
        ]);
        if (!samplesRes.ok) {
          throw new Error('Failed to load synthetic invoice samples.');
        }
        const samplesJson = await samplesRes.json();
        const benchJson = benchRes.ok ? await benchRes.json() : null;
        if (!cancelled) {
          const list = (samplesJson.samples ?? []) as SyntheticSample[];
          setSamples(list);
          if (list[0]) {
            setSelectedSampleId(list[0].sample_id);
          }
          if (benchJson) {
            setBenchmark(benchJson as BenchmarkReport);
          }
        }
      } catch (err) {
        if (!cancelled) {
          setLoadError((err as Error).message);
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }
    void loadInitialData();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleRunBenchmark() {
    setActiveTab('benchmarks');
    setIsRunningBenchmark(true);
    try {
      const res = await fetch('/api/benchmark', { method: 'POST' });
      const data = await res.json();
      if (res.ok) {
        setBenchmark(data as BenchmarkReport);
      }
    } finally {
      setIsRunningBenchmark(false);
    }
  }

  async function handleRunTests() {
    setIsRunningTests(true);
    try {
      const res = await fetch('/api/tests', { method: 'POST' });
      const data = await res.json();
      if (res.ok) {
        setPytestResult(data as PytestRunResult);
      }
    } finally {
      setIsRunningTests(false);
    }
  }

  function handleInspectInRag(sampleId: string) {
    setSelectedSampleId(sampleId);
    setActiveTab('rag');
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-[1320px] mx-auto px-6 py-4 flex items-center justify-between gap-8">
          <a
            href="/"
            className="font-display text-lg font-bold tracking-tight text-slate-900 whitespace-nowrap shrink-0"
          >
            verifiable-doc-rag-engine
          </a>

          <nav aria-label="Primary sections" className="flex items-center gap-6">
            {(
              [
                { id: 'audit', label: 'Schema Audit' },
                { id: 'rag', label: 'Citation Verifier' },
                { id: 'benchmarks', label: 'Benchmarks' },
              ] as const
            ).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`py-1 text-sm font-medium whitespace-nowrap shrink-0 border-b-2 transition-colors ${
                  activeTab === item.id
                    ? 'border-slate-900 text-slate-900'
                    : 'border-transparent text-slate-500 hover:text-slate-900'
                }`}
              >
                {item.label}
              </button>
            ))}
          </nav>

          <div className="shrink-0">
            <button
              type="button"
              onClick={handleRunBenchmark}
              disabled={isRunningBenchmark}
              className="px-4 py-2 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 disabled:opacity-60 rounded-md whitespace-nowrap shrink-0 transition-colors"
            >
              {isRunningBenchmark ? 'Running Benchmark...' : 'Run Benchmark'}
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-[1320px] mx-auto px-6 py-6 space-y-6">
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 border-b border-slate-200 pb-4">
          <div className="max-w-3xl">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              {activeTab === 'audit' && 'Invoice Schema Reconciliation & Review Queue'}
              {activeTab === 'rag' && 'Layout-Aware Chunking & Citation Verification'}
              {activeTab === 'benchmarks' && 'Pipeline Benchmarks & Pytest Verification'}
            </h1>
            <p className="text-sm text-slate-600 mt-1">
              Offline Pydantic v2 arithmetic reconciliation (±0.01) and deterministic
              span/numeric citation scoring · Zero external API keys
            </p>
          </div>

          {benchmark && (
            <div className="text-xs text-slate-500 font-mono tabular-nums whitespace-nowrap shrink-0">
              {benchmark.total_documents} synthetic invoices ·{' '}
              {(benchmark.extraction_validation.precision * 100).toFixed(0)}% extraction
              precision ·{' '}
              {(
                (benchmark.rag_citation_verification.hallucination_catch_rate ?? 1) * 100
              ).toFixed(0)}
              % hallucination catch rate
            </div>
          )}
        </div>

        {isLoading ? (
          <div className="bg-white border border-slate-200 rounded-lg p-12 text-center text-sm text-slate-500">
            Loading Python verification engine and 15 synthetic invoices...
          </div>
        ) : loadError ? (
          <div
            role="alert"
            className="bg-white border border-red-200 rounded-lg p-6 text-sm text-red-700"
          >
            Failed to initialize Python verification bridge: {loadError}
          </div>
        ) : (
          <>
            {activeTab === 'audit' && (
              <SchemaAuditView
                samples={samples}
                selectedId={selectedSampleId}
                onSelectSample={setSelectedSampleId}
                onInspectInRag={handleInspectInRag}
              />
            )}
            {activeTab === 'rag' && (
              <RagVerifierView
                samples={samples}
                selectedId={selectedSampleId}
                onSelectSample={setSelectedSampleId}
              />
            )}
            {activeTab === 'benchmarks' && (
              <BenchmarkView
                benchmark={benchmark}
                pytestResult={pytestResult}
                isRunningBenchmark={isRunningBenchmark}
                isRunningTests={isRunningTests}
                onRunBenchmark={handleRunBenchmark}
                onRunTests={handleRunTests}
              />
            )}
          </>
        )}
      </main>
    </div>
  );
}
