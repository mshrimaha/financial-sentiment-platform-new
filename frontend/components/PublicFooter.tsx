import Link from "next/link";
import { BrandMark } from "./BrandMark";

export function PublicFooter() {
  return (
    <footer className="border-t border-white/[0.07] bg-canvas">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
        <div className="grid gap-8 md:grid-cols-4">
          <div className="md:col-span-2">
            <BrandMark />
            <p className="mt-3 max-w-md text-xs leading-relaxed text-slate-400">
              Multimodal financial sentiment research workspace combining TF-IDF classifiers trained on public
              financial corpora with RapidOCR, speech transcription, and confidence-aware late fusion.
            </p>
            <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
              Sentiment outputs describe expressed opinion only — not stock-price predictions or financial advice.
            </p>
          </div>

          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-300">Workspace</p>
            <ul className="mt-3 space-y-2 text-xs text-slate-400">
              <li><Link href="/dashboard" className="hover:text-white">Overview</Link></li>
              <li><Link href="/analyze" className="hover:text-white">Analyzer</Link></li>
              <li><Link href="/history" className="hover:text-white">History</Link></li>
              <li><Link href="/stocks" className="hover:text-white">Tickers</Link></li>
              <li><Link href="/reports" className="hover:text-white">Reports</Link></li>
            </ul>
          </div>

          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-300">Research</p>
            <ul className="mt-3 space-y-2 text-xs text-slate-400">
              <li><Link href="/models" className="hover:text-white">Model Benchmarks</Link></li>
              <li><Link href="/datasets" className="hover:text-white">Datasets</Link></li>
              <li><Link href="/methodology" className="hover:text-white">Methodology</Link></li>
              <li><Link href="/research" className="hover:text-white">Literature</Link></li>
              <li><Link href="/about" className="hover:text-white">System Status</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-8 flex flex-col items-start justify-between gap-2 border-t border-white/[0.06] pt-5 text-[11px] text-slate-500 sm:flex-row sm:items-center">
          <p>FinSentinel · Academic Multimodal Financial Sentiment Platform</p>
          <p>Twitter Financial News (MIT) · Financial PhraseBank v1.0 (CC BY-NC-SA 3.0)</p>
        </div>
      </div>
    </footer>
  );
}
