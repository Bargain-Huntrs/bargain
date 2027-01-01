import Link from "next/link";

/* feed chrome — the minimal frame the new framework uses instead of the
 * legacy corporate Header/Footer: wordmark left, two plain links right.
 * owner directive 2027-01-01: users shouldn't see the old-style frame on
 * deal-discovery pages. server-renderable, no client state. */
export default function FeedChrome() {
  return (
    <header className="sticky top-0 z-40 flex items-center justify-between border-b border-zinc-800/80 bg-black/90 px-3 py-2 backdrop-blur sm:px-5 sm:py-2.5">
      <Link href="/" className="flex items-center">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/logos/wordmark-dark%404x.png" alt="BargainHuntrs" width={287} height={71}
          className="h-6 w-auto sm:h-8 drop-shadow-[0_0_12px_rgba(16,185,129,0.45)]" />
      </Link>
      <nav className="flex items-center gap-3 text-[11px] font-bold uppercase tracking-wider sm:gap-4 sm:text-xs">
        <Link href="/deals" className="text-white/70 hover:text-white transition-colors">shop now</Link>
        <Link href="/sell" className="rounded-full bg-emerald-500 px-3 py-1.5 text-black shadow-[0_0_20px_rgba(16,185,129,0.5)] transition-colors hover:bg-emerald-400 sm:px-4 sm:py-2">sellers</Link>
        <Link href="/login" className="text-white/70 hover:text-white transition-colors">sign in</Link>
      </nav>
    </header>
  );
}
