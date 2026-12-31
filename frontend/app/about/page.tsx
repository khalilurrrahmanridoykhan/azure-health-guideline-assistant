"use client";

import { useEffect, useState } from "react";
import {
  DocumentMapResponse,
  EvaluationSummary,
  Measure,
  MetaResponse,
  WHO_SOURCE_URL,
  fetchDocumentMap,
  fetchMeta,
} from "@/lib/api";

const MEASURE_LABELS: Record<keyof EvaluationSummary["measures"]["report"], string> = {
  retrieval_hit_at_8: "Retrieval hit@8",
  citation_accuracy: "Citation accuracy",
  answer_correctness: "Answer correctness",
  refusal_accuracy: "Refusal accuracy",
};

function formatPercent(value: number | null): string {
  return value === null ? "—" : `${Math.round(value * 1000) / 10}%`;
}

function EvaluationSummaryView({ evaluation }: { evaluation: EvaluationSummary }) {
  const date = new Date(evaluation.date);
  const formattedDate = Number.isNaN(date.getTime())
    ? evaluation.date
    : date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  const report = evaluation.measures.report;
  const firstRunReport = evaluation.first_run_measures?.report ?? null;

  return (
    <div data-testid="evaluation-summary" className="flex flex-col gap-3">
      <p>
        Measured on the 25 held-out &ldquo;report&rdquo; questions (separate
        from the 25 used to tune the ground truth), run on {formattedDate}{" "}
        against commit{" "}
        <code className="rounded bg-surface-muted px-1 py-0.5 text-xs">
          {evaluation.git_commit.slice(0, 8)}
        </code>
        .
      </p>
      {firstRunReport && (
        <p className="text-xs text-ink-faint" data-testid="evaluation-correction-note">
          The first run scored retrieval and citations lower before an audit
          found the guideline repeats many recommendations across pages and
          broadened the expected pages to include those real, correctly-cited
          alternates — both runs are shown below.
        </p>
      )}
      <ul className="flex flex-col gap-2">
        {(Object.keys(MEASURE_LABELS) as Array<keyof typeof MEASURE_LABELS>).map((key) => {
          const measure: Measure = report[key];
          const firstRunMeasure: Measure | null = firstRunReport ? firstRunReport[key] : null;
          const met = measure.value !== null && measure.value >= measure.target;
          return (
            <li key={key} className="flex items-center justify-between gap-3 text-sm">
              <span className="text-ink">{MEASURE_LABELS[key]}</span>
              <span className="flex items-center gap-2 text-ink-faint">
                {firstRunMeasure && firstRunMeasure.value !== measure.value && (
                  <span className="text-ink-faint line-through decoration-ink-faint/60">
                    {formatPercent(firstRunMeasure.value)}
                  </span>
                )}
                <span className="font-medium text-ink">{formatPercent(measure.value)}</span>
                <span>
                  (target {formatPercent(measure.target)}, n={measure.n}
                  {measure.value !== null ? `, ${met ? "meets" : "below"} target` : ""})
                </span>
              </span>
            </li>
          );
        })}
      </ul>
      <p className="text-xs text-ink-faint">
        {evaluation.failures.length} of {evaluation.num_questions} questions were flagged for
        owner review in this run. Targets are goals, not claims.
      </p>
    </div>
  );
}

const GROUP_COLOR: Record<string, string> = {
  front_matter: "var(--cat-front-matter)",
  executive_summary: "var(--cat-executive-summary)",
  prevention: "var(--cat-prevention)",
  case_management: "var(--cat-case-management)",
  programme_methods: "var(--cat-programme-methods)",
  glossary: "var(--cat-glossary)",
  recommendation_boxes: "var(--cat-recommendation-boxes)",
  unclassified: "var(--cat-unclassified)",
};

export default function AboutPage() {
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [map, setMap] = useState<DocumentMapResponse | null>(null);

  useEffect(() => {
    fetchMeta().then(setMeta);
    fetchDocumentMap().then(setMap);
  }, []);

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-8 px-4 py-8 sm:px-6">
      <h1 className="font-display text-2xl font-medium text-ink italic sm:text-3xl">
        How it works
      </h1>

      <Section title="Architecture">
        <p>
          Your question is embedded and matched against passages of the WHO
          guideline using both vector similarity and full-text search. The
          top matches are given to a language model, which must answer using
          only those passages. Every claim the model makes is checked again
          in code against the exact passage it cites before it is shown to
          you — a claim is only kept if its quote actually appears in that
          passage.
        </p>
        <p>
          Backend: FastAPI + PostgreSQL with pgvector, running on Azure
          Container Apps. Model: Azure AI Foundry. The chat and embedding
          models are configurable and may change over time.
        </p>
      </Section>

      <Section title="What's indexed">
        <p>
          The atlas on the home page colours each page by the clearest
          numbered heading our ingestion found on it. About half the
          guideline — mostly dense tables and annexes — has no such heading
          and is shown in neutral grey; it is still fully searchable.
        </p>
        {map ? (
          <ul className="mt-1 flex flex-col gap-2.5 sm:gap-1.5">
            {map.groups.map((group) => (
              <li
                key={group.group}
                className="flex flex-col gap-1 text-sm sm:flex-row sm:items-center sm:gap-2.5"
              >
                <span className="flex items-center gap-2 sm:w-44 sm:shrink-0">
                  <span
                    aria-hidden
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{ background: GROUP_COLOR[group.group] ?? GROUP_COLOR.unclassified }}
                  />
                  <span className="text-ink">{group.label}</span>
                </span>
                <span className="flex items-center gap-2">
                  <span className="h-1.5 w-full min-w-24 overflow-hidden rounded-full bg-surface-muted sm:flex-1">
                    <span
                      className="block h-full rounded-full"
                      style={{
                        width: `${Math.max(4, (group.chunk_count / map.total_chunks) * 100)}%`,
                        background: GROUP_COLOR[group.group] ?? GROUP_COLOR.unclassified,
                      }}
                    />
                  </span>
                  <span className="w-16 shrink-0 text-right text-xs whitespace-nowrap text-ink-faint">
                    {group.chunk_count} passages
                  </span>
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-ink-faint">Loading…</p>
        )}
      </Section>

      <Section title="Evaluation">
        {meta?.latest_evaluation ? (
          <EvaluationSummaryView evaluation={meta.latest_evaluation} />
        ) : (
          <p data-testid="no-evaluation">
            No evaluation run has been recorded yet. Scores will be shown
            here, with their date, once one has.
          </p>
        )}
      </Section>

      <Section title="Limitations">
        <ul className="list-disc space-y-1 pl-5">
          <li>This is a portfolio demo, not a clinical tool.</li>
          <li>
            It answers only from the WHO guidelines for malaria — it cannot
            answer questions about other conditions or give personal medical
            advice.
          </li>
          <li>No user accounts, chat history, or file uploads in this version.</li>
          <li>
            Retrieval, chunking, and the heading detection behind the atlas
            are automated and may occasionally miss or misplace context,
            especially in tables.
          </li>
          <li>Responses depend on an AI model and may occasionally be imperfect.</li>
        </ul>
      </Section>

      <Section title="Licence">
        <p>
          {meta?.title ?? "WHO Guidelines for Malaria"}
          {meta?.version_date ? ` (${meta.version_date})` : ""} is licensed by
          the World Health Organization under{" "}
          {meta?.licence ?? "CC BY-NC-SA 3.0 IGO"}. See{" "}
          <a
            href={WHO_SOURCE_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="underline decoration-accent decoration-2 underline-offset-2 hover:text-ink"
          >
            the WHO publication page
          </a>{" "}
          for the original. The code for this project has its own, separate
          licence.
        </p>
      </Section>
    </main>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2.5 rounded-2xl border border-border bg-surface p-5 shadow-card sm:p-6">
      <h2 className="font-display text-lg font-medium text-ink italic">{title}</h2>
      <div className="flex flex-col gap-2.5 text-[15px] leading-relaxed text-ink-soft [&_li]:text-ink-soft [&_p]:text-ink-soft">
        {children}
      </div>
    </section>
  );
}
