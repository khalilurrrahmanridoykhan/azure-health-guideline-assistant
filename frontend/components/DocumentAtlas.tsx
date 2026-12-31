"use client";

import { useMemo, useRef, useState } from "react";
import { DocumentMapResponse, PageSummary } from "@/lib/api";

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

const SIZE = 560;
const CENTER = SIZE / 2;
const INNER_R = 96;
const MAX_BAR = 148;
const MIN_BAR = 6;
const MAX_CHUNKS = 5;

function polar(radius: number, angleDeg: number) {
  const rad = ((angleDeg - 90) * Math.PI) / 180;
  return { x: CENTER + radius * Math.cos(rad), y: CENTER + radius * Math.sin(rad) };
}

function barLength(chunkCount: number) {
  const t = Math.min(chunkCount, MAX_CHUNKS) / MAX_CHUNKS;
  return MIN_BAR + t * (MAX_BAR - MIN_BAR);
}

type Hover = { page: PageSummary; left: number; top: number };

export default function DocumentAtlas({
  data,
  highlightedPages,
  focusedPage = null,
  onMarkClick,
}: {
  data: DocumentMapResponse;
  highlightedPages: number[];
  focusedPage?: number | null;
  onMarkClick?: (pdfPage: number) => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<Hover | null>(null);
  const [selectedGroup, setSelectedGroup] = useState<string | null>(null);

  function positionFromEvent(e: { clientX: number; clientY: number }) {
    const rect = containerRef.current?.getBoundingClientRect();
    if (!rect) return { left: 0, top: 0 };
    return { left: e.clientX - rect.left, top: e.clientY - rect.top };
  }

  const highlightSet = useMemo(() => new Set(highlightedPages), [highlightedPages]);
  const total = data.total_pages || 1;
  const answerActive = highlightedPages.length > 0;

  const marks = useMemo(() => {
    const halfStep = 360 / total / 2;
    const base = data.pages.map((page) => {
      const angle = ((page.pdf_page - 1) / total) * 360;
      const highlighted = highlightSet.has(page.pdf_page);
      const isFocused = focusedPage === page.pdf_page;
      // Cited pages get a clearly longer bar too - "obvious in a 1080p
      // screen recording" means a glow alone isn't enough. Capped so even
      // a max-chunk-count page plus its label stays inside the viewBox.
      const len = barLength(page.chunk_count) + (highlighted ? 18 : 0);
      const outer = polar(INNER_R + len, angle);
      const inner = polar(INNER_R, angle);
      // The hit area is a wedge sized to this page's own angular slot, so
      // neighbouring pages never steal each other's hover/click target even
      // when hundreds of pages are packed around the ring.
      const wedge = [
        polar(INNER_R - 8, angle - halfStep),
        polar(INNER_R + MAX_BAR + 30, angle - halfStep),
        polar(INNER_R + MAX_BAR + 30, angle + halfStep),
        polar(INNER_R - 8, angle + halfStep),
      ]
        .map((p) => `${p.x},${p.y}`)
        .join(" ");
      // Once an answer has arrived, dimming is about that answer, not the
      // legend filter - every uncited page drops to near-invisible so the
      // cited ones read unmistakably, even in a quick screen recording.
      const dimmed = answerActive
        ? !highlighted
        : selectedGroup !== null && page.group !== selectedGroup;
      const labelPos = polar(INNER_R + len + 14, angle);
      return { page, angle, inner, outer, wedge, dimmed, highlighted, isFocused, labelPos };
    });
    // Draw highlighted marks last so their glow sits on top of everything else.
    return [...base.filter((m) => !m.highlighted), ...base.filter((m) => m.highlighted)];
  }, [data.pages, total, selectedGroup, highlightSet, answerActive, focusedPage]);

  return (
    <div className="relative" ref={containerRef}>
      <svg
        viewBox={`0 0 ${SIZE} ${SIZE}`}
        role="img"
        aria-label={`Radial map of ${total} pages of the guideline, coloured by topic and sized by how much indexed content each page has`}
        className="w-full"
      >
        <defs>
          <filter id="atlas-glow" x="-60%" y="-60%" width="220%" height="220%">
            <feDropShadow dx="0" dy="0" stdDeviation="3.2" floodColor="var(--accent)" floodOpacity="0.9" />
          </filter>
        </defs>

        <circle cx={CENTER} cy={CENTER} r={INNER_R - 6} fill="var(--surface)" stroke="var(--border)" />
        <circle
          cx={CENTER}
          cy={CENTER}
          r={INNER_R + MAX_BAR + 10}
          fill="none"
          stroke="var(--border-soft)"
          strokeDasharray="1 7"
        />

        {marks.map(({ page, inner, outer, wedge, dimmed, highlighted, isFocused, labelPos }) => {
          const color = highlighted ? "var(--accent)" : GROUP_COLOR[page.group] ?? GROUP_COLOR.unclassified;
          return (
            <g
              key={page.pdf_page}
              data-testid="atlas-page-mark"
              data-page={page.pdf_page}
              data-highlighted={highlighted || undefined}
              onMouseEnter={(e) => setHover({ page, ...positionFromEvent(e) })}
              onMouseMove={(e) => setHover({ page, ...positionFromEvent(e) })}
              onMouseLeave={() => setHover((h) => (h?.page.pdf_page === page.pdf_page ? null : h))}
              onClick={() => onMarkClick?.(page.pdf_page)}
              style={{ cursor: "pointer" }}
            >
              <polygon points={wedge} fill="transparent" />
              <line
                x1={inner.x}
                y1={inner.y}
                x2={outer.x}
                y2={outer.y}
                stroke={color}
                strokeWidth={highlighted ? 6 : 1.7}
                strokeLinecap="round"
                opacity={highlighted ? 1 : dimmed ? (answerActive ? 0.2 : 0.16) : 0.88}
                filter={highlighted ? "url(#atlas-glow)" : undefined}
                pointerEvents="none"
              />
              {isFocused && (
                <circle
                  cx={outer.x}
                  cy={outer.y}
                  r={9}
                  fill="none"
                  stroke="var(--accent)"
                  strokeWidth={2}
                  className="motion-safe:animate-ping"
                  pointerEvents="none"
                />
              )}
              {highlighted && (
                <text
                  x={labelPos.x}
                  y={labelPos.y}
                  textAnchor="middle"
                  dominantBaseline="middle"
                  className="font-display"
                  fill="var(--accent)"
                  fontSize="13"
                  fontWeight="600"
                  pointerEvents="none"
                >
                  {page.pdf_page}
                </text>
              )}
            </g>
          );
        })}

        <text
          x={CENTER}
          y={CENTER - 10}
          textAnchor="middle"
          className="font-display italic"
          fill="var(--ink)"
          fontSize="15"
        >
          {total.toLocaleString()} pages
        </text>
        <text x={CENTER} y={CENTER + 10} textAnchor="middle" fill="var(--ink-soft)" fontSize="11">
          {data.total_chunks.toLocaleString()} passages indexed
        </text>
      </svg>

      {hover && (
        <div
          className="pointer-events-none absolute z-10 w-56 -translate-x-1/2 -translate-y-[calc(100%+14px)] rounded-xl border border-border bg-surface p-3 text-xs shadow-pop"
          style={{ left: hover.left, top: hover.top }}
          data-testid="atlas-tooltip"
        >
          <PageTooltip page={hover.page} />
        </div>
      )}

      <Legend
        data={data}
        selectedGroup={selectedGroup}
        onSelect={(g) => setSelectedGroup((current) => (current === g ? null : g))}
      />
    </div>
  );
}

function PageTooltip({ page }: { page: PageSummary }) {
  return (
    <div>
      <p className="font-display text-sm font-medium text-ink">
        Page {page.pdf_page}
        {page.printed_page ? ` · printed p. ${page.printed_page}` : ""}
      </p>
      <p className="mt-0.5 text-ink-soft">
        {page.chunk_count} indexed passage{page.chunk_count === 1 ? "" : "s"}
      </p>
      <p className="mt-1 inline-flex items-center gap-1.5 text-ink-soft">
        <span
          aria-hidden
          className="inline-block h-2 w-2 rounded-full"
          style={{ background: GROUP_COLOR[page.group] ?? GROUP_COLOR.unclassified }}
        />
        {GROUP_LABEL[page.group] ?? page.group}
      </p>
    </div>
  );
}

const GROUP_LABEL: Record<string, string> = {
  front_matter: "Front matter",
  executive_summary: "Executive summary",
  prevention: "Prevention",
  case_management: "Case management",
  programme_methods: "Programme delivery & methods",
  glossary: "Glossary",
  recommendation_boxes: "Recommendation boxes",
  unclassified: "Reference tables & detailed guidance",
};

function Legend({
  data,
  selectedGroup,
  onSelect,
}: {
  data: DocumentMapResponse;
  selectedGroup: string | null;
  onSelect: (group: string) => void;
}) {
  return (
    <ul className="mt-5 flex flex-wrap justify-center gap-2" data-testid="atlas-legend">
      {data.groups.map((group) => {
        const active = selectedGroup === group.group;
        return (
          <li key={group.group}>
            <button
              type="button"
              onClick={() => onSelect(group.group)}
              aria-pressed={active}
              className="flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium transition"
              style={{
                borderColor: active ? "var(--ink)" : "var(--border)",
                background: active ? "var(--surface-muted)" : "var(--surface)",
                color: "var(--ink)",
              }}
            >
              <span
                aria-hidden
                className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ background: GROUP_COLOR[group.group] ?? GROUP_COLOR.unclassified }}
              />
              {group.label}
              <span className="text-ink-faint">{group.chunk_count}</span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
