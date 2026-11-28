import Link from "next/link";

export function BrandMark({ compact = false, href = "/" }: { compact?: boolean; href?: string }) {
  return (
    <Link href={href} className="inline-flex items-center gap-2.5 focus-visible:outline-none">
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-white/[0.14] bg-white/[0.04] text-accent-light">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M3 17L8.5 11.5L13 14.5L21 6.5" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M16 6.5H21V11.5" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M3 20.5H21" stroke="currentColor" strokeOpacity="0.35" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </span>
      {!compact && (
        <span className="flex items-baseline gap-2 leading-none">
          <span className="text-sm font-semibold tracking-tight text-white">FinSentinel</span>
          <span className="hidden text-[10px] font-medium uppercase tracking-[0.12em] text-slate-500 sm:inline">
            Research
          </span>
        </span>
      )}
    </Link>
  );
}
