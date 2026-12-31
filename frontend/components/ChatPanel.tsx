"use client";

import { useRef, useState } from "react";
import { EXAMPLE_QUESTIONS } from "@/components/ExampleQuestions";
import { AskError, Claim, LimitReachedError, WHO_SOURCE_URL, askQuestion } from "@/lib/api";

type AssistantStatus =
  | { kind: "loading" }
  | { kind: "waking_up" }
  | { kind: "answered"; claims: Claim[] }
  | { kind: "not_found" }
  | { kind: "personal_advice" }
  | { kind: "unverified"; pages: number[] }
  | { kind: "limit_reached" }
  | { kind: "error"; message: string };

type UserMessage = { id: number; role: "user"; text: string };
type AssistantMessage = { id: number; role: "assistant"; status: AssistantStatus };
type Message = UserMessage | AssistantMessage;
type NewMessage = Omit<UserMessage, "id"> | Omit<AssistantMessage, "id">;

const WAKING_UP_AFTER_MS = 4000;

export default function ChatPanel({
  onAnswer,
  onFocusPage,
}: {
  onAnswer: (pdfPages: number[]) => void;
  onFocusPage: (pdfPage: number) => void;
}) {
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const nextId = useRef(0);
  const wakeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isBusy = messages.some(
    (m) => m.role === "assistant" && (m.status.kind === "loading" || m.status.kind === "waking_up"),
  );

  function addMessage(message: NewMessage) {
    const id = nextId.current++;
    setMessages((prev) => [...prev, { ...message, id } as Message]);
    return id;
  }

  function updateAssistant(id: number, status: AssistantStatus) {
    setMessages((prev) =>
      prev.map((m) => (m.id === id && m.role === "assistant" ? { ...m, status } : m)),
    );
  }

  async function submit(raw: string) {
    const trimmed = raw.trim();
    if (isBusy) return;
    if (trimmed.length < 5 || trimmed.length > 500) {
      addMessage({ role: "assistant", status: { kind: "error", message: "Question must be 5 to 500 characters." } });
      return;
    }
    setDraft("");
    addMessage({ role: "user", text: trimmed });
    const assistantId = addMessage({ role: "assistant", status: { kind: "loading" } });

    wakeTimer.current = setTimeout(() => {
      updateAssistant(assistantId, { kind: "waking_up" });
    }, WAKING_UP_AFTER_MS);

    try {
      const result = await askQuestion(trimmed);
      if (result.status === "answered") {
        updateAssistant(assistantId, { kind: "answered", claims: result.claims });
        onAnswer(result.claims.map((c) => c.pdf_page));
      } else if (result.status === "personal_advice") {
        updateAssistant(assistantId, { kind: "personal_advice" });
      } else if (result.status === "unverified") {
        updateAssistant(assistantId, { kind: "unverified", pages: result.unverified_pages });
      } else {
        updateAssistant(assistantId, { kind: "not_found" });
      }
    } catch (err) {
      if (err instanceof LimitReachedError) {
        updateAssistant(assistantId, { kind: "limit_reached" });
      } else if (err instanceof AskError) {
        updateAssistant(assistantId, { kind: "error", message: err.message });
      } else {
        updateAssistant(assistantId, { kind: "error", message: "Something went wrong." });
      }
    } finally {
      if (wakeTimer.current) clearTimeout(wakeTimer.current);
    }
  }

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-card">
      <div className="flex items-center gap-2.5 border-b border-border bg-brand px-4 py-3 text-brand-ink">
        <span
          aria-hidden
          className="flex h-7 w-7 items-center justify-center rounded-full bg-white/15 text-sm"
        >
          💬
        </span>
        <div className="leading-tight">
          <p className="font-display text-sm font-medium">Ask the guideline</p>
          <p className="text-[11px] text-brand-ink/70">Grounded answers, cited by page</p>
        </div>
      </div>

      <div
        aria-live="polite"
        className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4 py-4"
      >
        {messages.length === 0 && (
          <div className="flex flex-1 flex-col justify-center gap-3">
            <p className="text-center text-sm text-ink-soft">
              Try one of these, or ask your own question.
            </p>
            <div className="flex flex-wrap justify-center gap-2">
              {EXAMPLE_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  disabled={isBusy}
                  onClick={() => submit(q)}
                  className="rounded-full border border-border bg-surface-muted px-3 py-1.5 text-xs text-ink-soft transition hover:border-accent hover:text-ink disabled:opacity-50"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m) =>
          m.role === "user" ? (
            <UserBubble key={m.id} text={m.text} />
          ) : (
            <AssistantBubble key={m.id} status={m.status} onFocusPage={onFocusPage} />
          ),
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit(draft);
        }}
        className="flex items-end gap-2 border-t border-border bg-surface-muted p-3"
      >
        <label htmlFor="question" className="sr-only">
          Your question
        </label>
        <textarea
          id="question"
          name="question"
          rows={1}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            // Shift+Enter still makes a new line; a composing IME's own
            // Enter (to commit a candidate) must never submit the form.
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit(draft);
            }
          }}
          disabled={isBusy}
          placeholder="Ask a question…"
          className="h-11 max-h-28 flex-1 resize-none overflow-hidden rounded-xl border border-border bg-surface px-3 py-2.5 text-sm text-ink placeholder:text-ink-faint focus:border-brand focus:outline-none disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={isBusy || draft.trim().length < 5}
          aria-label="Send"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-brand text-brand-ink transition hover:opacity-90 disabled:opacity-40"
        >
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden>
            <path d="M3 11.5L20 4l-7.5 17-2.5-7-7-2.5z" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
          </svg>
        </button>
      </form>
    </div>
  );
}

function UserBubble({ text }: { text: string }) {
  return (
    <div className="flex justify-end">
      <p className="max-w-[85%] rounded-2xl rounded-br-sm bg-brand px-3.5 py-2 text-sm text-brand-ink">
        {text}
      </p>
    </div>
  );
}

function AssistantBubble({
  status,
  onFocusPage,
}: {
  status: AssistantStatus;
  onFocusPage: (pdfPage: number) => void;
}) {
  if (status.kind === "loading") {
    return (
      <SystemBubble testId="state-loading">
        <TypingDots /> Thinking…
      </SystemBubble>
    );
  }
  if (status.kind === "waking_up") {
    return (
      <SystemBubble testId="state-waking-up" tone="accent">
        Still working — the server may be waking up after being idle. This can
        take up to a minute.
      </SystemBubble>
    );
  }
  if (status.kind === "not_found") {
    return (
      <SystemBubble testId="state-not-found">
        The guideline doesn&apos;t answer this question, so we&apos;re not
        guessing. Try rephrasing, or ask something else about malaria
        prevention or treatment.
      </SystemBubble>
    );
  }
  if (status.kind === "personal_advice") {
    return (
      <SystemBubble testId="state-personal-advice" tone="accent">
        This demo can&apos;t give medical advice. Please see a health worker,
        urgently if the person is very unwell.
      </SystemBubble>
    );
  }
  if (status.kind === "unverified") {
    return (
      <SystemBubble testId="state-unverified" tone="accent">
        <p>I found related pages but couldn&apos;t verify an exact quote.</p>
        {status.pages.length > 0 && (
          <p className="mt-1.5 flex flex-wrap items-center gap-1.5">
            {status.pages.map((page) => (
              <button
                key={page}
                type="button"
                onClick={() => onFocusPage(page)}
                className="rounded-full bg-accent-soft px-1.5 py-0.5 text-[11px] font-medium text-accent hover:opacity-80"
              >
                p. {page}
              </button>
            ))}
          </p>
        )}
      </SystemBubble>
    );
  }
  if (status.kind === "limit_reached") {
    return (
      <SystemBubble testId="state-limit-reached" tone="limit">
        This demo has a question limit to control costs. Please try again
        later.
      </SystemBubble>
    );
  }
  if (status.kind === "error") {
    return (
      <SystemBubble testId="state-error" tone="error">
        {status.message}
      </SystemBubble>
    );
  }
  return (
    <div data-testid="state-answered" className="flex flex-col gap-2">
      {status.claims.map((claim, i) => (
        <div
          key={`${claim.chunk_id}-${i}`}
          className="max-w-[92%] rounded-2xl rounded-bl-sm border border-border bg-surface-muted px-3.5 py-2.5 text-sm text-ink"
        >
          <p>{claim.text}</p>
          <blockquote className="mt-1.5 border-l-2 border-accent pl-2.5 text-xs text-ink-soft italic">
            &ldquo;{claim.quote}&rdquo;
          </blockquote>
          <p className="mt-1.5 text-[11px] text-ink-faint">
            <button
              type="button"
              onClick={() => onFocusPage(claim.pdf_page)}
              className="rounded-full bg-accent-soft px-1.5 py-0.5 font-medium text-accent hover:opacity-80"
            >
              p. {claim.pdf_page}
            </button>
            {claim.printed_page ? ` · printed p. ${claim.printed_page}` : ""}
            {claim.section_path ? ` · ${claim.section_path}` : ""}
            {" · "}
            <a
              href={WHO_SOURCE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="underline hover:text-ink"
            >
              View on who.int
            </a>
          </p>
        </div>
      ))}
    </div>
  );
}

function SystemBubble({
  children,
  testId,
  tone = "neutral",
}: {
  children: React.ReactNode;
  testId: string;
  tone?: "neutral" | "accent" | "limit" | "error";
}) {
  const toneClass = {
    neutral: "border-border bg-surface-muted text-ink-soft",
    accent: "border-accent/30 bg-accent-soft text-accent",
    limit: "border-[color:var(--status-limit)]/30 bg-[color:var(--status-limit-bg)] text-[color:var(--status-limit)]",
    error: "border-[color:var(--status-error)]/30 bg-[color:var(--status-error-bg)] text-[color:var(--status-error)]",
  }[tone];

  return (
    <div
      data-testid={testId}
      className={`max-w-[92%] rounded-2xl rounded-bl-sm border px-3.5 py-2.5 text-sm ${toneClass}`}
    >
      {children}
    </div>
  );
}

function TypingDots() {
  return (
    <span className="mr-1.5 inline-flex gap-0.5 align-middle">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="h-1.5 w-1.5 animate-bounce rounded-full bg-ink-faint"
          style={{ animationDelay: `${i * 0.12}s` }}
        />
      ))}
    </span>
  );
}
