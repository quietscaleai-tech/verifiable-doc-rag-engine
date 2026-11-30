import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import type { DocumentChunk, SyntheticSample, VerificationReport } from '../types';
import { formatCategoryLabel } from '../utils/formatting';

interface RagVerifierViewProps {
  samples: SyntheticSample[];
  selectedId: string;
  onSelectSample: (sampleId: string) => void;
}

export function RagVerifierView({
  samples,
  selectedId,
  onSelectSample,
}: RagVerifierViewProps) {
  const activeSample =
    samples.find((s) => s.sample_id === selectedId) ?? samples[0] ?? null;

  const [markdownSource, setMarkdownSource] = useState('');
  const [queryText, setQueryText] = useState('');
  const [answerText, setAnswerText] = useState('');
  const [maxChars, setMaxChars] = useState(380);
  const [answerMode, setAnswerMode] = useState<'grounded' | 'hallucinated' | 'custom'>(
    'hallucinated',
  );
  const [chunks, setChunks] = useState<DocumentChunk[]>([]);
  const [retrievedIds, setRetrievedIds] = useState<string[]>([]);
  const [report, setReport] = useState<VerificationReport | null>(null);
  const [isVerifying, setIsVerifying] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!activeSample) return;
    setMarkdownSource(activeSample.raw_markdown);
    setQueryText(activeSample.rag_pair.query);
    const initialAnswer =
      answerMode === 'grounded'
        ? activeSample.rag_pair.grounded_answer
        : activeSample.rag_pair.hallucinated_answer;
    setAnswerText(initialAnswer);
    setChunks(activeSample.chunks);
    setRetrievedIds(activeSample.chunks.map((c) => c.chunk_id));
    setReport(
      answerMode === 'grounded'
        ? activeSample.rag_pair.grounded_report
        : activeSample.rag_pair.hallucinated_report,
    );
    setErrorMsg(null);
  }, [activeSample?.sample_id]);

  function handlePresetSwitch(mode: 'grounded' | 'hallucinated') {
    if (!activeSample) return;
    setAnswerMode(mode);
    const nextAnswer =
      mode === 'grounded'
        ? activeSample.rag_pair.grounded_answer
        : activeSample.rag_pair.hallucinated_answer;
    setAnswerText(nextAnswer);
    void runVerification(markdownSource, queryText, nextAnswer, maxChars);
  }

  async function runVerification(
    md: string,
    q: string,
    ans: string,
    chunkLimit: number,
  ) {
    if (!activeSample) return;
    setIsVerifying(true);
    setErrorMsg(null);
    try {
      const response = await fetch('/api/verify-rag', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          markdown: md,
          query: q,
          answer: ans,
          doc_id: activeSample.sample_id,
          max_chars: chunkLimit,
          top_k: 5,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        setErrorMsg(data.error ?? 'Verification failed.');
      } else {
        setChunks(data.chunks as DocumentChunk[]);
        setRetrievedIds(data.retrieved_chunk_ids as string[]);
        setReport(data.report as VerificationReport);
      }
    } catch (err) {
      setErrorMsg((err as Error).message);
    } finally {
      setIsVerifying(false);
    }
  }

  if (!activeSample) {
    return null;
  }

  const activeReport = report ?? activeSample.rag_pair.hallucinated_report;
  const tableChunkCount = chunks.filter((c) => c.contains_table).length;
  const preservedCount = chunks.filter(
    (c) => c.contains_table && c.table_headers_preserved,
  ).length;

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-lg p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-2">
            <label
              htmlFor="rag-invoice-select"
              className="text-xs font-medium text-slate-600 whitespace-nowrap"
            >
              Source Invoice
            </label>
            <select
              id="rag-invoice-select"
              value={activeSample.sample_id}
              onChange={(e) => onSelectSample(e.target.value)}
              className="px-3 py-1.5 text-sm bg-slate-50 border border-slate-200 rounded-md text-slate-900 font-mono"
            >
              {samples.map((s) => (
                <option key={s.sample_id} value={s.sample_id}>
                  {s.sample_id} — {formatCategoryLabel(s.category)}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-2">
            <label
              htmlFor="chunk-max-chars"
              className="text-xs font-medium text-slate-600 whitespace-nowrap"
            >
              Chunk Max Chars
            </label>
            <input
              id="chunk-max-chars"
              type="number"
              min={160}
              max={1200}
              step={40}
              value={maxChars}
              onChange={(e) => setMaxChars(Number(e.target.value) || 380)}
              className="w-20 px-2.5 py-1.5 text-sm font-mono tabular-nums bg-slate-50 border border-slate-200 rounded-md text-slate-900"
            />
          </div>
        </div>

        <div
          role="group"
          aria-label="Answer candidate preset"
          className="flex items-center gap-1 p-1 bg-slate-100 rounded-md"
        >
          <button
            type="button"
            onClick={() => handlePresetSwitch('grounded')}
            className={`px-3 py-1.5 text-xs font-medium rounded whitespace-nowrap shrink-0 transition-colors ${
              answerMode === 'grounded'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Grounded Reference
          </button>
          <button
            type="button"
            onClick={() => handlePresetSwitch('hallucinated')}
            className={`px-3 py-1.5 text-xs font-medium rounded whitespace-nowrap shrink-0 transition-colors ${
              answerMode === 'hallucinated'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Adversarial Hallucination
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <section
          aria-label="Layout-aware document chunks"
          className="lg:col-span-6 bg-white border border-slate-200 rounded-lg divide-y divide-slate-200"
        >
          <div className="p-4 flex items-center justify-between gap-4">
            <h2 className="text-base font-semibold text-slate-900">
              Layout-Aware Markdown Chunks
            </h2>
            <span className="text-xs text-slate-500 font-mono tabular-nums whitespace-nowrap">
              {chunks.length} chunks · {preservedCount}/{tableChunkCount} table headers
              preserved
            </span>
          </div>

          <div className="p-4 space-y-2 border-b border-slate-200">
            <label
              htmlFor="markdown-source-editor"
              className="block text-xs font-medium text-slate-600"
            >
              Raw OCR Markdown Document
            </label>
            <textarea
              id="markdown-source-editor"
              value={markdownSource}
              onChange={(e) => setMarkdownSource(e.target.value)}
              rows={8}
              spellCheck={false}
              className="w-full p-3 text-xs font-mono leading-relaxed bg-slate-50 border border-slate-200 rounded-md text-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900"
            />
          </div>

          <div className="divide-y divide-slate-200 max-h-[420px] overflow-y-auto">
            {chunks.map((chunk) => {
              const isRetrieved = retrievedIds.includes(chunk.chunk_id);
              return (
                <div key={chunk.chunk_id} className="p-4 space-y-2">
                  <div className="flex items-center justify-between gap-3 text-xs text-slate-500">
                    <span className="font-mono font-medium text-slate-800">
                      {chunk.chunk_id}
                    </span>
                    <span className="whitespace-nowrap">
                      {chunk.section_heading
                        ? chunk.section_heading.replace(/^#+\s*/, '')
                        : 'Document Root'}
                      {chunk.contains_table && chunk.table_headers_preserved
                        ? ' · Table Header Preserved'
                        : ''}
                      {isRetrieved ? ' · Retrieved' : ''}
                    </span>
                  </div>
                  <pre className="text-xs font-mono text-slate-700 whitespace-pre-wrap bg-slate-50 p-3 rounded border border-slate-100">
                    {chunk.text}
                  </pre>
                </div>
              );
            })}
          </div>
        </section>

        <section
          aria-label="Citation verification report"
          className="lg:col-span-6 bg-white border border-slate-200 rounded-lg divide-y divide-slate-200"
        >
          <div className="p-5 space-y-4">
            <div className="flex items-center justify-between gap-4">
              <h2 className="text-base font-semibold text-slate-900">
                Citation Verification Output
              </h2>
              <span className="text-xs text-slate-500 font-mono tabular-nums">
                {activeReport.latency_ms.toFixed(2)} ms
              </span>
            </div>

            <div className="grid grid-cols-3 gap-4 py-3 border-y border-slate-100">
              <div>
                <div className="text-xs text-slate-500">Faithfulness Score</div>
                <div
                  data-testid="faithfulness-score"
                  className={`text-2xl font-bold font-mono tabular-nums mt-0.5 ${
                    activeReport.faithfulness_score >= 0.8
                      ? 'text-emerald-700'
                      : 'text-red-700'
                  }`}
                >
                  {activeReport.faithfulness_score.toFixed(4)}
                </div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Supported Claims</div>
                <div className="text-2xl font-bold font-mono tabular-nums text-slate-900 mt-0.5">
                  {activeReport.supported_claims}/{activeReport.total_claims}
                </div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Hallucination Gate</div>
                <div
                  data-testid="hallucination-verdict"
                  className={`flex items-center gap-1.5 text-sm font-semibold mt-1.5 ${
                    activeReport.hallucination_detected
                      ? 'text-red-700'
                      : 'text-emerald-700'
                  }`}
                >
                  {activeReport.hallucination_detected ? (
                    <>
                      <AlertTriangle aria-hidden="true" className="w-4 h-4 shrink-0" />
                      <span>Flagged</span>
                    </>
                  ) : (
                    <>
                      <CheckCircle2 aria-hidden="true" className="w-4 h-4 shrink-0" />
                      <span>Grounded</span>
                    </>
                  )}
                </div>
              </div>
            </div>

            <div className="space-y-3">
              <div>
                <label
                  htmlFor="rag-query-input"
                  className="block text-xs font-medium text-slate-600 mb-1"
                >
                  Retrieval Query
                </label>
                <input
                  id="rag-query-input"
                  type="text"
                  value={queryText}
                  onChange={(e) => setQueryText(e.target.value)}
                  className="w-full px-3 py-1.5 text-sm bg-slate-50 border border-slate-200 rounded-md text-slate-900"
                />
              </div>

              <div>
                <label
                  htmlFor="rag-answer-input"
                  className="block text-xs font-medium text-slate-600 mb-1"
                >
                  Generated Answer Candidate (Edit to test numeric or claim hallucinations)
                </label>
                <textarea
                  id="rag-answer-input"
                  value={answerText}
                  onChange={(e) => {
                    setAnswerText(e.target.value);
                    setAnswerMode('custom');
                  }}
                  rows={4}
                  className="w-full p-3 text-sm bg-slate-50 border border-slate-200 rounded-md text-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900"
                />
              </div>

              {errorMsg && (
                <p role="alert" className="text-xs text-red-700 font-medium">
                  {errorMsg}
                </p>
              )}

              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() =>
                    void runVerification(markdownSource, queryText, answerText, maxChars)
                  }
                  disabled={isVerifying}
                  className="px-4 py-2 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 disabled:opacity-60 rounded-md whitespace-nowrap shrink-0 transition-colors"
                >
                  {isVerifying ? 'Verifying...' : 'Verify Citations'}
                </button>
              </div>
            </div>
          </div>

          <div className="p-5 space-y-2">
            <h3 className="text-sm font-semibold text-slate-900">
              Claim-by-Claim Grounding Breakdown
            </h3>
            <div className="divide-y divide-slate-200">
              {activeReport.claim_results.map((claim, idx) => (
                <div key={idx} className="py-3.5 first:pt-2 last:pb-0 space-y-2">
                  <div className="flex items-start justify-between gap-3">
                    <p className="text-sm text-slate-900 leading-snug">{claim.claim_text}</p>
                    <span
                      className={`inline-flex items-center gap-1 text-xs font-medium whitespace-nowrap shrink-0 ${
                        claim.supported ? 'text-emerald-700' : 'text-red-700'
                      }`}
                    >
                      {claim.supported ? (
                        <CheckCircle2 aria-hidden="true" className="w-3.5 h-3.5" />
                      ) : (
                        <AlertTriangle aria-hidden="true" className="w-3.5 h-3.5" />
                      )}
                      <span className="font-mono tabular-nums">
                        {claim.supported ? 'Supported' : 'Unsupported'} (
                        {claim.support_score.toFixed(2)})
                      </span>
                    </span>
                  </div>

                  <div className="text-xs text-slate-500">
                    Matched Chunk:{' '}
                    <span className="font-mono text-slate-700">
                      {claim.matched_chunk_id ?? 'None'}
                    </span>
                    {claim.matched_spans.length > 0 && (
                      <>
                        {' '}
                        · Exact Spans:{' '}
                        <span className="font-mono text-slate-700">
                          {claim.matched_spans.slice(0, 4).join(', ')}
                        </span>
                      </>
                    )}
                  </div>

                  {claim.flag_reason && (
                    <p className="text-xs font-mono text-red-700">
                      Flag: {claim.flag_reason}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
