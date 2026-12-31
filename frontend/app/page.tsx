"use client";

import { useEffect, useState } from "react";
import ChatPanel from "@/components/ChatPanel";
import DocumentAtlas from "@/components/DocumentAtlas";
import { DocumentMapResponse, fetchDocumentMap } from "@/lib/api";

export default function AtlasPage() {
  const [map, setMap] = useState<DocumentMapResponse | null>(null);
  const [mapFailed, setMapFailed] = useState(false);
  const [highlightedPages, setHighlightedPages] = useState<number[]>([]);
  const [focusedPage, setFocusedPage] = useState<number | null>(null);

  useEffect(() => {
    fetchDocumentMap().then((result) => {
      if (result) setMap(result);
      else setMapFailed(true);
    });
  }, []);

  function focusPage(pdfPage: number) {
    setFocusedPage(pdfPage);
    document.getElementById("atlas-panel")?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 px-4 py-6 sm:px-6 sm:py-8">
      <div className="flex flex-col gap-1.5">
        <h1 className="font-display text-2xl font-medium text-ink italic sm:text-3xl">
          The WHO malaria guideline, mapped.
        </h1>
        <p className="max-w-2xl text-sm text-ink-soft">
          Every ring segment is one real page of the guideline. Ask a question
          in the chat — the pages your answer is cited from light up below.
        </p>
      </div>

      <div className="grid flex-1 grid-cols-1 gap-6 lg:grid-cols-[1fr_380px]">
        <section
          id="atlas-panel"
          className="order-2 flex flex-col items-center justify-center rounded-2xl border border-border bg-surface p-6 shadow-card sm:p-10 lg:order-1"
          data-testid="atlas-panel"
        >
          {map ? (
            <div className="w-full max-w-lg">
              <DocumentAtlas
                data={map}
                highlightedPages={highlightedPages}
                focusedPage={focusedPage}
                onMarkClick={focusPage}
              />
            </div>
          ) : mapFailed ? (
            <p className="text-sm text-ink-soft" data-testid="atlas-unavailable">
              The document map couldn&apos;t be loaded right now. You can still
              ask questions in the chat.
            </p>
          ) : (
            <p className="text-sm text-ink-soft" data-testid="atlas-loading">
              Loading the guideline map…
            </p>
          )}
        </section>

        <section className="order-1 min-h-[520px] lg:order-2 lg:min-h-0">
          <ChatPanel
            onAnswer={(pages) => {
              setHighlightedPages(pages);
              setFocusedPage(null);
            }}
            onFocusPage={focusPage}
          />
        </section>
      </div>
    </main>
  );
}
