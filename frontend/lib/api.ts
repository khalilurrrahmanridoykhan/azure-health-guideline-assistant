export type Claim = {
  text: string;
  chunk_id: number;
  quote: string;
  pdf_page: number;
  printed_page: number | null;
  section_path: string | null;
};

export type AskResponse = {
  status: "answered" | "not_found";
  claims: Claim[];
};

export type MetaResponse = {
  title: string | null;
  version_date: string | null;
  licence: string | null;
  latest_evaluation: unknown | null;
};

export const WHO_SOURCE_URL = "https://who.int/publications/i/item/guidelines-for-malaria";

export class LimitReachedError extends Error {}
export class AskError extends Error {}

export async function askQuestion(question: string): Promise<AskResponse> {
  let response: Response;
  try {
    response = await fetch("/api/ask", {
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
    const response = await fetch("/api/meta");
    if (!response.ok) return null;
    return (await response.json()) as MetaResponse;
  } catch {
    return null;
  }
}
