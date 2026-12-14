import Link from "next/link";

export function BrandMark({ compact = false, href = "/" }: { compact?: boolean; href?: string }) {
  return (
    <Link href={href} className="inline-flex items-center gap-2.5 focus-visible:outline-none">
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded border border-white/[0.14] bg-white/[0.04] text-zinc-100">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M4 17.5L9 12L13.5 15L20 7.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M15.5 7.5H20V12" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M4 20.5H20" stroke="currentColor" strokeOpacity="0.3" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </span>
      {!compact && (
        <span className="text-[14px] font-semibold tracking-tight text-white">FinSentinel</span>
      )}
    </Link>
  );
}
