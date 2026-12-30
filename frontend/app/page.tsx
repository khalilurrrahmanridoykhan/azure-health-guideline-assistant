"use client";

import { useRef, useState } from "react";
import ExampleQuestions from "@/components/ExampleQuestions";
import SourceCard from "@/components/SourceCard";
import { AskError, Claim, LimitReachedError, askQuestion } from "@/lib/api";

type AskState =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "waking_up" }
  | { kind: "answered"; claims: Claim[] }
  | { kind: "not_found" }
  | { kind: "limit_reached" }
  | { kind: "error"; message: string };

const WAKING_UP_AFTER_MS = 4000;

export default function AskPage() {
  const [question, setQuestion] = useState("");
  const [state, setState] = useState<AskState>({ kind: "idle" });
  const wakeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  async function submit(raw: string) {
    const trimmed = raw.trim();
    if (trimmed.length < 5 || trimmed.length > 500) {
      setState({ kind: "error", message: "Question must be 5 to 500 characters." });
      return;
    }
    setQuestion(trimmed);
    setState({ kind: "loading" });
    wakeTimer.current = setTimeout(() => {
      setState((current) => (current.kind === "loading" ? { kind: "waking_up" } : current));
    }, WAKING_UP_AFTER_MS);

    try {
      const result = await askQuestion(trimmed);
      setState(
        result.status === "answered"
          ? { kind: "answered", claims: result.claims }
          : { kind: "not_found" },
      );
    } catch (err) {
      if (err instanceof LimitReachedError) {
        setState({ kind: "limit_reached" });
      } else if (err instanceof AskError) {
        setState({ kind: "error", message: err.message });
      } else {
        setState({ kind: "error", message: "Something went wrong." });
      }
    } finally {
      if (wakeTimer.current) clearTimeout(wakeTimer.current);
    }
  }

  const isBusy = state.kind === "loading" || state.kind === "waking_up";

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-50">
          Ask about the WHO guidelines for malaria
        </h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          Every answer cites the page it came from. If the guideline doesn&apos;t
          say, we&apos;ll tell you that instead of guessing.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit(question);
        }}
        className="flex flex-col gap-3"
      >
        <label htmlFor="question" className="sr-only">
          Your question
        </label>
        <textarea
          id="question"
          name="question"
          rows={3}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={isBusy}
          placeholder="e.g. What is the dose of artemether-lumefantrine for a 10 kg child?"
          className="w-full rounded-lg border border-zinc-300 bg-white p-3 text-zinc-900 focus:border-zinc-500 focus:outline-none focus:ring-2 focus:ring-zinc-400 disabled:opacity-60 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-50"
        />
        <ExampleQuestions onSelect={submit} disabled={isBusy} />
        <button
          type="submit"
          disabled={isBusy || question.trim().length < 5}
          className="self-start rounded-lg bg-zinc-900 px-4 py-2 font-medium text-white hover:bg-zinc-700 disabled:opacity-50 dark:bg-zinc-50 dark:text-zinc-900 dark:hover:bg-zinc-200"
        >
          Ask
        </button>
      </form>

      <div aria-live="polite">
        {state.kind === "loading" && (
          <p data-testid="state-loading" className="text-zinc-600 dark:text-zinc-400">
            Thinking…
          </p>
        )}
        {state.kind === "waking_up" && (
          <p data-testid="state-waking-up" className="text-zinc-600 dark:text-zinc-400">
            Still working — the server may be waking up after being idle. This
            can take up to a minute.
          </p>
        )}
        {state.kind === "not_found" && (
          <p
            data-testid="state-not-found"
            className="rounded-lg border border-zinc-200 bg-zinc-50 p-4 text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300"
          >
            The guideline doesn&apos;t answer this question, so we&apos;re not
            guessing. Try rephrasing, or ask something else about malaria
            prevention or treatment.
          </p>
        )}
        {state.kind === "limit_reached" && (
          <p
            data-testid="state-limit-reached"
            className="rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200"
          >
            This demo has a question limit to control costs. Please try again
            later.
          </p>
        )}
        {state.kind === "error" && (
          <p
            data-testid="state-error"
            className="rounded-lg border border-red-300 bg-red-50 p-4 text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-200"
          >
            {state.message}
          </p>
        )}
        {state.kind === "answered" && (
          <ul data-testid="state-answered" className="flex flex-col gap-3">
            {state.claims.map((claim, i) => (
              <SourceCard key={`${claim.chunk_id}-${i}`} claim={claim} />
            ))}
          </ul>
        )}
      </div>
    </main>
  );
}
