export type Claim = {
  text: string;
  chunk_id: number;
  quote: string;
  pdf_page: number;
  printed_page: number | null;
  section_path: string | null;
};

export type AskResponse = {
  status: "answered" | "not_found" | "personal_advice" | "unverified";
  claims: Claim[];
  unverified_pages: number[];
};

export type Measure = {
  value: number | null;
  target: number;
  n: number;
};

export type MeasureSet = {
  retrieval_hit_at_8: Measure;
  citation_accuracy: Measure;
  answer_correctness: Measure;
  refusal_accuracy: Measure;
};

export type EvaluationSummary = {
  date: string;
  git_commit: string;
  chat_model: string;
  embedding_model: string;
  num_questions: number;
  measures: { overall: MeasureSet; tune: MeasureSet; report: MeasureSet };
  failures: string[];
  first_run_measures: { overall: MeasureSet; tune: MeasureSet; report: MeasureSet } | null;
};

export type MetaResponse = {
  title: string | null;
  version_date: string | null;
  licence: string | null;
  latest_evaluation: EvaluationSummary | null;
};

export type PageSummary = {
  pdf_page: number;
  printed_page: number | null;
  chunk_count: number;
  group: string;
};

export type GroupSummary = {
  group: string;
  label: string;
  chunk_count: number;
  page_count: number;
  first_page: number;
  last_page: number;
};

export type DocumentMapResponse = {
  total_pages: number;
  total_chunks: number;
  pages: PageSummary[];
  groups: GroupSummary[];
};

export const WHO_SOURCE_URL = "https://who.int/publications/i/item/guidelines-for-malaria";

// Empty in production (same-origin, static export). Only set during local
// `next dev` against a backend running on another port.
const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

export class LimitReachedError extends Error {}
export class AskError extends Error {}

export async function askQuestion(question: string): Promise<AskResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
  } catch {
    throw new AskError("Could not reach the server.");
  }

  if (response.status === 429) {
    throw new LimitReachedError("Question limit reached.");
  }
  if (!response.ok) {
    throw new AskError(`Request failed (${response.status}).`);
  }
  return (await response.json()) as AskResponse;
}

export async function fetchMeta(): Promise<MetaResponse | null> {
  try {
    const response = await fetch(`${API_BASE}/api/meta`);
    if (!response.ok) return null;
    return (await response.json()) as MetaResponse;
  } catch {
    return null;
  }
}

export async function fetchDocumentMap(): Promise<DocumentMapResponse | null> {
  try {
    const response = await fetch(`${API_BASE}/api/document-map`);
    if (!response.ok) return null;
    return (await response.json()) as DocumentMapResponse;
  } catch {
    return null;
  }
}
