"use client";

import { useEffect, useState } from "react";
import { MetaResponse, WHO_SOURCE_URL, fetchMeta } from "@/lib/api";

export default function AboutPage() {
  const [meta, setMeta] = useState<MetaResponse | null>(null);

  useEffect(() => {
    fetchMeta().then(setMeta);
  }, []);

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-8 px-4 py-8">
      <h1 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-50">
        How it works
      </h1>

      <section className="flex flex-col gap-2">
        <h2 className="text-lg font-medium text-zinc-900 dark:text-zinc-50">
          Architecture
        </h2>
        <p className="text-zinc-700 dark:text-zinc-300">
          Your question is embedded and matched against passages of the WHO
          guideline using both vector similarity and full-text search. The
          top matches are given to a language model, which must answer using
          only those passages. Every claim the model makes is checked again
          in code against the exact passage it cites before it is shown to
          you — a claim is only kept if its quote actually appears in that
          passage.
        </p>
        <p className="text-zinc-700 dark:text-zinc-300">
          Backend: FastAPI + PostgreSQL with pgvector, running on Azure
          Container Apps. Model: Azure AI Foundry. The chat and embedding
          models are configurable and may change over time.
        </p>
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-lg font-medium text-zinc-900 dark:text-zinc-50">
          Evaluation
        </h2>
        {meta?.latest_evaluation ? (
          <p className="text-zinc-700 dark:text-zinc-300">
            {JSON.stringify(meta.latest_evaluation)}
          </p>
        ) : (
          <p
            data-testid="no-evaluation"
            className="text-zinc-700 dark:text-zinc-300"
          >
            No evaluation run has been recorded yet. Scores will be shown
            here, with their date, once one has.
          </p>
        )}
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-lg font-medium text-zinc-900 dark:text-zinc-50">
          Limitations
        </h2>
        <ul className="list-disc space-y-1 pl-5 text-zinc-700 dark:text-zinc-300">
          <li>This is a portfolio demo, not a clinical tool.</li>
          <li>
            It answers only from the WHO guidelines for malaria — it cannot
            answer questions about other conditions or give personal medical
            advice.
          </li>
          <li>No user accounts, chat history, or file uploads in this version.</li>
          <li>
            Retrieval and chunking are automated and may occasionally miss or
            misplace context, especially in tables.
          </li>
          <li>Responses depend on an AI model and may occasionally be imperfect.</li>
        </ul>
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-lg font-medium text-zinc-900 dark:text-zinc-50">
          Licence
        </h2>
        <p className="text-zinc-700 dark:text-zinc-300">
          {meta?.title ?? "WHO Guidelines for Malaria"}
          {meta?.version_date ? ` (${meta.version_date})` : ""} is licensed by
          the World Health Organization under{" "}
          {meta?.licence ?? "CC BY-NC-SA 3.0 IGO"}. See{" "}
          <a
            href={WHO_SOURCE_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="underline hover:text-zinc-900 dark:hover:text-zinc-100"
          >
            the WHO publication page
          </a>{" "}
          for the original. The code for this project has its own, separate
          licence.
        </p>
      </section>
    </main>
  );
}
