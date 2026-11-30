export interface ValidationResult {
  invoice_id: string | null;
  status: 'VERIFIED' | 'NEEDS_REVIEW';
  schema_valid: boolean;
  auto_approved: boolean;
  requires_human_review: boolean;
  review_reasons: string[];
  error_categories: string[];
  arithmetic_delta: number | null;
  expected_grand_total: number | null;
  extracted_grand_total: number | null;
  latency_ms: number;
}

export interface DocumentChunk {
  chunk_id: string;
  doc_id: string;
  chunk_index: number;
  text: string;
  section_heading: string | null;
  contains_table: boolean;
  table_headers_preserved: boolean;
  table_header: string | null;
  char_start: number;
  char_end: number;
}

export interface ClaimVerification {
  claim_text: string;
  supported: boolean;
  support_score: number;
  matched_chunk_id: string | null;
  cited_chunk_ids: string[];
  matched_spans: string[];
  ungrounded_numbers: string[];
  ungrounded_entities: string[];
  flag_reason: string | null;
}

export interface VerificationReport {
  faithfulness_score: number;
  hallucination_detected: boolean;
  total_claims: number;
  supported_claims: number;
  unsupported_claims: ClaimVerification[];
  claim_results: ClaimVerification[];
  latency_ms: number;
}

export interface SyntheticSample {
  sample_id: string;
  category: string;
  description: string;
  raw_markdown: string;
  extracted_payload: Record<string, unknown>;
  expected_auto_approved: boolean;
  expected_requires_review: boolean;
  expected_error_category: string | null;
  validation: ValidationResult;
  chunks: DocumentChunk[];
  rag_pair: {
    query: string;
    grounded_answer: string;
    hallucinated_answer: string;
    hallucination_type: string;
    grounded_report: VerificationReport;
    hallucinated_report: VerificationReport;
  };
}

export interface BenchmarkMetrics {
  tp: number;
  fp: number;
  tn: number;
  fn: number;
  precision: number;
  recall: number;
  f1: number;
  accuracy: number;
  mean_latency_ms: number;
  review_catch_rate?: number;
  hallucination_catch_rate?: number;
  false_alarm_rate?: number;
  mean_faithfulness_grounded?: number;
  mean_faithfulness_hallucinated?: number;
}

export interface BenchmarkReport {
  total_documents: number;
  total_rag_evaluations: number;
  extraction_validation: BenchmarkMetrics;
  rag_citation_verification: BenchmarkMetrics;
  chunking: {
    total_chunks: number;
    table_chunks: number;
    table_headers_preserved: number;
    table_header_preservation_rate: number;
  };
  latency_summary: {
    mean_latency_per_doc_ms: number;
    p95_latency_per_doc_ms: number;
  };
  per_document: Array<{
    sample_id: string;
    category: string;
    extraction_status: string;
    expected_requires_review: boolean;
    extraction_matched_expectation: boolean;
    extraction_error_categories: string[];
    extraction_latency_ms: number;
    chunks_created: number;
    table_chunks_created: number;
    grounded_faithfulness: number;
    grounded_hallucination_flag: boolean;
    hallucinated_faithfulness: number;
    hallucinated_caught: boolean;
    hallucination_type: string;
    hallucination_flags: string[];
    rag_latency_ms: number;
    total_latency_ms: number;
  }>;
}

export interface PytestRunResult {
  exit_code: number;
  passed: boolean;
  duration_ms: number;
  output: string;
}
