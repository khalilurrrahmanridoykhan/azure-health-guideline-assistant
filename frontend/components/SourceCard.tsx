import { Claim, WHO_SOURCE_URL } from "@/lib/api";

export default function SourceCard({ claim }: { claim: Claim }) {
  return (
    <li className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
      <p className="text-zinc-900 dark:text-zinc-50">{claim.text}</p>
      <blockquote className="mt-2 border-l-2 border-zinc-300 pl-3 text-sm italic text-zinc-600 dark:border-zinc-700 dark:text-zinc-400">
        &ldquo;{claim.quote}&rdquo;
      </blockquote>
      <p className="mt-2 text-xs text-zinc-500 dark:text-zinc-500">
        Page {claim.pdf_page}
        {claim.printed_page ? ` (printed page ${claim.printed_page})` : ""}
        {claim.section_path ? ` · ${claim.section_path}` : ""}
        {" · "}
        <a
          href={WHO_SOURCE_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="underline hover:text-zinc-700 dark:hover:text-zinc-300"
        >
          View on who.int
        </a>
      </p>
    </li>
  );
}
