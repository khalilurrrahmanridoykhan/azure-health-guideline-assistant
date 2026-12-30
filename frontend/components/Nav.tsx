import Link from "next/link";

export default function Nav() {
  return (
    <header className="w-full bg-brand text-brand-ink">
      <nav className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link href="/" className="flex items-center gap-2.5">
          <span
            aria-hidden
            className="flex h-8 w-8 items-center justify-center rounded-full border border-white/25 bg-white/10 font-display text-sm italic"
          >
            M
          </span>
          <span className="font-display text-lg leading-none font-medium tracking-tight">
            Health Guideline Assistant
          </span>
        </Link>
        <div className="flex gap-1 text-sm">
          <Link
            href="/"
            className="rounded-full px-3 py-1.5 text-white/80 transition hover:bg-white/10 hover:text-white"
          >
            Atlas
          </Link>
          <Link
            href="/about/"
            className="rounded-full px-3 py-1.5 text-white/80 transition hover:bg-white/10 hover:text-white"
          >
            How it works
          </Link>
        </div>
      </nav>
    </header>
  );
}
