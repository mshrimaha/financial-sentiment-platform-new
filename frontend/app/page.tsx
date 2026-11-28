"use client";
import { useState } from "react";
import Link from "next/link";
import { motion, AnimatePresence } from "framer-motion";
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  FileText,
  History,
  Image as ImageIcon,
  Layers,
  LineChart,
  Mic,
  RefreshCw,
} from "lucide-react";
import { PublicNav } from "@/components/PublicNav";
import { PublicFooter } from "@/components/PublicFooter";
import { BenchmarkBarChart } from "@/components/Charts";
import { AnimatedCounter, EASE_OUT, FadeIn, ScrollReveal } from "@/components/Motion";
import { Skeleton } from "@/components/ui";
import { useCachedQuery } from "@/lib/cache";

type EvalResult = {
  model: string;
  dataset: string;
  accuracy: number;
  f1_macro: number;
  precision_macro: number;
  recall_macro: number;
  train_time_s: number;
};

type HealthData = {
  status: string;
  models_loaded: boolean;
  ocr_available: boolean;
  whisper_available: boolean;
  ffmpeg_available: boolean;
};

const PIPELINE_STEPS = [
  {
    step: "01",
    title: "Ingestion",
    summary: "Text posts, cashtags, reaction counts, images, audio clips, and short videos enter with optional ticker and platform metadata.",
    detail: "Uploads are validated by extension and size (up to 50 MB) and stored with database references rather than binary blobs.",
  },
  {
    step: "02",
    title: "Modality extraction",
    summary: "Each input modality runs through a dedicated extractor rather than collapsing signals into a single heuristic.",
    detail: "Text preserves $TICKER tokens; images run RapidOCR (ONNX); audio uses Whisper or manual transcript; video samples OpenCV keyframes and extracts audio via ffmpeg.",
  },
  {
    step: "03",
    title: "Classification",
    summary: "Extracted text is vectorized using TF-IDF (unigrams + bigrams) and scored by classifiers trained on 11,931 annotated tweets.",
    detail: "Reactions and emojis are measured separately on engagement and emotion axes — never counted as bullish or bearish votes.",
  },
  {
    step: "04",
    title: "Late fusion & reporting",
    summary: "Available predictions combine via confidence-weighted voting, feeding dashboards, ticker views, and PDF/CSV exports.",
    detail: "Unavailable or textless modalities (such as stickers) are excluded instead of silently imputed as neutral.",
  },
];

const MODULES = [
  { title: "Multimodal Analyzer", href: "/analyze", icon: FileText, desc: "Score text, OCR images, audio transcripts, and video clips with confidence-weighted fusion." },
  { title: "Image & OCR Pipeline", href: "/analyze?tab=image", icon: ImageIcon, desc: "RapidOCR (ONNX) extracts embedded chart and screenshot text with token-level confidence." },
  { title: "Audio & Video Clips", href: "/analyze?tab=audio", icon: Mic, desc: "OpenCV keyframe sampling, ffmpeg audio extraction, and Whisper or manual transcription." },
  { title: "Model Benchmarks", href: "/models", icon: BarChart3, desc: "Compare Naive Bayes, Logistic Regression, Linear SVM, and Random Forest with confusion matrices." },
  { title: "Dataset Registry", href: "/datasets", icon: Database, desc: "Inspect Twitter Financial News, Financial PhraseBank, or upload custom CSV/JSON corpora." },
  { title: "Ticker Sentiment", href: "/stocks", icon: LineChart, desc: "Aggregate $TICKER sentiment across your saved analyses and historical corpus mentions." },
  { title: "Analysis Archive", href: "/history", icon: History, desc: "Filter saved records by keyword, sentiment, modality, ticker, and date range." },
  { title: "PDF & CSV Exports", href: "/reports", icon: FileSpreadsheet, desc: "Generate formatted ReportLab PDFs and UTF-8 CSV exports from persisted database records." },
];

const DATASETS_SUMMARY = [
  {
    name: "Twitter Financial News Sentiment",
    role: "Training & In-Domain Eval",
    tone: "text-bull border-bull/25 bg-bull/10",
    records: "11,931 tweets",
    license: "MIT",
    split: "9,544 train / 2,387 test",
    notes: "Primary social corpus. Bearish (1,789), Bullish (2,398), Neutral (7,744).",
  },
  {
    name: "Financial PhraseBank v1.0 (AllAgree)",
    role: "Cross-Domain Eval",
    tone: "text-cyan-light border-cyan/25 bg-cyan/10",
    records: "2,264 sentences",
    license: "CC BY-NC-SA 3.0",
    split: "1,811 train / 453 test",
    notes: "Formal financial news sentences (Malo et al., 2014). Quantifies social-vs-news domain shift.",
  },
  {
    name: "CMU-MOSEI & RAVDESS",
    role: "Referenced Only",
    tone: "text-slate-300 border-white/15 bg-white/[0.04]",
    records: "External references",
    license: "Upstream repos",
    split: "Not bundled",
    notes: "General emotion datasets referenced for multimodal architecture; never substituted as market sentiment.",
  },
];

export default function HomePage() {
  const [previewDs, setPreviewDs] = useState<"twitter_financial_news" | "financial_phrasebank">("twitter_financial_news");
  const [activeStep, setActiveStep] = useState(0);

  const {
    data: evalRes,
    loading: evalLoading,
    error: evalError,
    reload: reloadEval,
  } = useCachedQuery<{ results: EvalResult[] }>("/api/models/results", {
    userScoped: false,
    staleMs: 5 * 60 * 1000,
  });

  const { data: health } = useCachedQuery<HealthData>("/api/health", {
    userScoped: false,
    staleMs: 60 * 1000,
  });

  const results = evalRes?.results || [];
  const dsRows = results.filter((r) => r.dataset === previewDs);
  const bestRow = dsRows.length ? dsRows.reduce((a, b) => (b.f1_macro > a.f1_macro ? b : a)) : null;

  const chartRows = dsRows.map((r) => ({
    name: r.model
      .replace("Multinomial Naive Bayes", "Naive Bayes")
      .replace("Logistic Regression", "LogReg")
      .replace("Random Forest", "RandForest"),
    f1: +(r.f1_macro * 100).toFixed(2),
    acc: +(r.accuracy * 100).toFixed(2),
  }));

  return (
    <div className="flex min-h-screen flex-col bg-canvas">
      <PublicNav />

      <main className="flex-1">
        {/* HERO */}
        <section className="border-b border-white/[0.07]">
          <div className="mx-auto max-w-6xl px-4 pb-16 pt-12 sm:px-6 lg:pb-20 lg:pt-16">
            <div className="grid items-start gap-12 lg:grid-cols-[1.1fr_1fr]">
              <FadeIn>
                <div className="inline-flex items-center gap-2 rounded-md border border-white/[0.1] bg-surface px-2.5 py-1 text-[11px] font-medium text-slate-300">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      health?.models_loaded ? "bg-bull" : evalError ? "bg-bear" : "bg-slate-400"
                    }`}
                  />
                  <span>
                    {health?.models_loaded
                      ? "ML pipeline active · RapidOCR ready"
                      : evalError
                      ? "Backend offline — start FastAPI on port 8000"
                      : "Connecting to evaluation engine…"}
                  </span>
                </div>

                <h1 className="mt-5 text-3xl font-semibold leading-[1.12] tracking-tight text-white sm:text-4xl lg:text-[2.75rem]">
                  Financial social media analytics,{" "}
                  <span className="text-slate-400">beyond plain text.</span>
                </h1>

                <p className="mt-4 max-w-xl text-[15px] leading-relaxed text-slate-400">
                  FinSentinel analyzes expressed financial opinion across text, reactions, emojis, chart images,
                  audio, and video — processing each modality independently and combining them via confidence-aware
                  late fusion.
                </p>

                <div className="mt-7 flex flex-wrap items-center gap-3">
                  <Link href="/dashboard" className="btn-primary px-5 py-2.5 text-sm">
                    Open Workspace <ArrowRight size={15} />
                  </Link>
                  <Link href="/methodology" className="btn-ghost px-5 py-2.5 text-sm">
                    Methodology
                  </Link>
                  <Link
                    href="/register"
                    className="inline-flex items-center gap-1 px-2.5 py-2 text-sm font-medium text-slate-300 transition-colors hover:text-white"
                  >
                    Create account <ArrowUpRight size={14} />
                  </Link>
                </div>

                {/* Inline summary numbers */}
                <dl className="mt-10 grid grid-cols-2 gap-6 border-t border-white/[0.08] pt-6 sm:grid-cols-4">
                  <div>
                    <dt className="text-[11px] uppercase tracking-wider text-slate-500">Training Corpus</dt>
                    <dd className="mt-1 font-mono text-xl font-semibold text-white">
                      <AnimatedCounter value={11931} />
                    </dd>
                  </div>
                  <div className="border-l border-white/[0.07] pl-4">
                    <dt className="text-[11px] uppercase tracking-wider text-slate-500">PhraseBank</dt>
                    <dd className="mt-1 font-mono text-xl font-semibold text-white">
                      <AnimatedCounter value={2264} />
                    </dd>
                  </div>
                  <div className="sm:border-l sm:border-white/[0.07] sm:pl-4">
                    <dt className="text-[11px] uppercase tracking-wider text-slate-500">Top Accuracy</dt>
                    <dd className="mt-1 font-mono text-xl font-semibold text-bull">
                      <AnimatedCounter value={82.95} decimals={2} suffix="%" />
                    </dd>
                  </div>
                  <div className="border-l border-white/[0.07] pl-4">
                    <dt className="text-[11px] uppercase tracking-wider text-slate-500">Classifiers</dt>
                    <dd className="mt-1 font-mono text-xl font-semibold text-white">
                      <AnimatedCounter value={4} suffix=" ML" />
                    </dd>
                  </div>
                </dl>
              </FadeIn>

              {/* Right Live Benchmark Panel */}
              <FadeIn delay={0.08}>
                <div className="rounded-xl border border-white/[0.09] bg-surface p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.07] pb-3.5">
                    <div>
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                        Measured Benchmark (80:20 Split)
                      </p>
                      <p className="mt-0.5 text-sm font-semibold text-white">
                        {previewDs === "twitter_financial_news"
                          ? "Twitter Financial News"
                          : "Financial PhraseBank"}
                      </p>
                    </div>

                    <div className="relative flex rounded-lg border border-white/[0.1] bg-canvas p-0.5 text-[11px]">
                      {(
                        [
                          { id: "twitter_financial_news", label: "Twitter" },
                          { id: "financial_phrasebank", label: "PhraseBank" },
                        ] as const
                      ).map((tab) => {
                        const active = previewDs === tab.id;
                        return (
                          <button
                            key={tab.id}
                            type="button"
                            onClick={() => setPreviewDs(tab.id)}
                            className={`relative z-10 rounded-md px-3 py-1 font-medium transition-colors ${
                              active ? "bg-accent text-white" : "text-slate-400 hover:text-slate-200"
                            }`}
                          >
                            {tab.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div className="mt-4">
                    {evalLoading ? (
                      <div className="space-y-3 py-4">
                        <Skeleton className="h-4 w-44" />
                        <Skeleton className="h-44 w-full" />
                        <Skeleton className="h-24 w-full" />
                      </div>
                    ) : evalError ? (
                      <div className="py-10 text-center">
                        <p className="text-xs text-red-300">{evalError}</p>
                        <button type="button" onClick={reloadEval} className="btn-ghost mt-3 !py-1.5 text-xs">
                          <RefreshCw size={12} /> Retry
                        </button>
                      </div>
                    ) : (
                      <AnimatePresence mode="wait">
                        <motion.div
                          key={previewDs}
                          initial={{ opacity: 0, y: 4 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: -4 }}
                          transition={{ duration: 0.16, ease: EASE_OUT }}
                        >
                          {bestRow && (
                            <div className="mb-3 flex items-baseline justify-between text-xs">
                              <span className="text-slate-400">
                                Top Macro-F1: <strong className="text-white">{bestRow.model}</strong>
                              </span>
                              <span className="tabular font-mono font-semibold text-bull">
                                {(bestRow.f1_macro * 100).toFixed(2)}% F1 · {(bestRow.accuracy * 100).toFixed(2)}% Acc
                              </span>
                            </div>
                          )}

                          <BenchmarkBarChart data={chartRows} height={176} />

                          <div className="mt-3 border-t border-white/[0.07] pt-3">
                            <table className="w-full text-left text-xs">
                              <thead>
                                <tr className="text-[10px] uppercase tracking-wider text-slate-500">
                                  <th className="pb-1.5 font-medium">Model</th>
                                  <th className="pb-1.5 text-right font-medium">Accuracy</th>
                                  <th className="pb-1.5 text-right font-medium">Macro F1</th>
                                  <th className="pb-1.5 text-right font-medium">Fit Time</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-white/[0.05]">
                                {dsRows.map((r) => (
                                  <tr key={r.model} className="hover:bg-white/[0.02]">
                                    <td className="py-1.5 font-medium text-slate-200">{r.model}</td>
                                    <td className="tabular py-1.5 text-right font-mono text-slate-300">
                                      {(r.accuracy * 100).toFixed(2)}%
                                    </td>
                                    <td className="tabular py-1.5 text-right font-mono font-semibold text-white">
                                      {(r.f1_macro * 100).toFixed(2)}%
                                    </td>
                                    <td className="tabular py-1.5 text-right font-mono text-slate-400">
                                      {r.train_time_s.toFixed(2)}s
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </motion.div>
                      </AnimatePresence>
                    )}
                  </div>

                  <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.07] pt-3 text-[11px] text-slate-400">
                    <span>
                      OCR {health?.ocr_available ? "active" : "—"} · ffmpeg{" "}
                      {health?.ffmpeg_available ? "active" : "—"} · Whisper{" "}
                      {health?.whisper_available ? "active" : "manual fallback"}
                    </span>
                    <Link href="/models" className="font-medium text-accent-light hover:underline">
                      Confusion matrices →
                    </Link>
                  </div>
                </div>
              </FadeIn>
            </div>
          </div>
        </section>

        {/* THREE-AXIS SEPARATION */}
        <section className="border-b border-white/[0.07] bg-navy-900/50">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <ScrollReveal>
              <div className="grid gap-8 md:grid-cols-3">
                <div className="border-l-2 border-bull/70 pl-4">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-bull">Axis 01 · Market Stance</p>
                  <h2 className="mt-1 text-base font-semibold text-white">Financial Opinion</h2>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                    Bullish, bearish, or neutral stance derived strictly from verbal text, OCR screenshots, or spoken transcripts.
                  </p>
                </div>
                <div className="border-l-2 border-accent/70 pl-4">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-accent-light">Axis 02 · Affect</p>
                  <h2 className="mt-1 text-base font-semibold text-white">Emotional Signals</h2>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                    Emoji hints and reaction emotion groups are logged independently — never conflated with directional sentiment.
                  </p>
                </div>
                <div className="border-l-2 border-slate-400/50 pl-4">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-300">Axis 03 · Reach</p>
                  <h2 className="mt-1 text-base font-semibold text-white">Engagement Volume</h2>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                    Log-scaled reaction activity (0–100) tracks attention separately and is prevented from voting in fusion.
                  </p>
                </div>
              </div>
            </ScrollReveal>
          </div>
        </section>

        {/* WORKSPACE MODULES */}
        <section id="product" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <ScrollReveal>
            <div className="grid gap-10 lg:grid-cols-[280px_1fr]">
              <div className="lg:sticky lg:top-20 lg:self-start">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Workspace Modules</p>
                <h2 className="mt-1.5 text-2xl font-semibold tracking-tight text-white">
                  Focused analytical tools, one cohesive flow.
                </h2>
                <p className="mt-3 text-xs leading-relaxed text-slate-400">
                  Every module connects directly to the FastAPI inference and persistence layer with honest capability reporting.
                </p>
                <div className="mt-5 flex flex-wrap gap-2">
                  <Link href="/analyze" className="btn-primary !py-2 text-xs">
                    Launch Analyzer <ArrowRight size={13} />
                  </Link>
                  <Link href="/features" className="btn-ghost !py-2 text-xs">
                    All capabilities
                  </Link>
                </div>
              </div>

              <div className="grid gap-x-8 divide-y divide-white/[0.07] border-t border-white/[0.07] sm:grid-cols-2 sm:divide-y-0">
                {MODULES.map(({ title, href, icon: Icon, desc }) => (
                  <Link
                    key={title}
                    href={href}
                    className="group flex flex-col justify-between border-b border-white/[0.07] py-4.5 py-5 transition-colors hover:border-accent/40"
                  >
                    <div className="flex items-center gap-2.5">
                      <Icon size={15} className="shrink-0 text-slate-400 transition-colors group-hover:text-accent-light" />
                      <span className="text-sm font-semibold text-white transition-colors group-hover:text-accent-light">
                        {title}
                      </span>
                    </div>
                    <p className="mt-1.5 pl-6 text-xs leading-relaxed text-slate-400">{desc}</p>
                  </Link>
                ))}
              </div>
            </div>
          </ScrollReveal>
        </section>

        {/* PIPELINE */}
        <section className="section-rule bg-navy-900/40">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
            <ScrollReveal>
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Architecture</p>
                  <h2 className="mt-1 text-2xl font-semibold tracking-tight text-white">
                    Four-stage multimodal pipeline
                  </h2>
                </div>
                <Link href="/methodology" className="text-xs font-medium text-accent-light hover:underline">
                  Full methodology →
                </Link>
              </div>

              <div className="mt-7 grid gap-2 border-b border-white/[0.08] pb-3 sm:grid-cols-4">
                {PIPELINE_STEPS.map((s, idx) => {
                  const active = activeStep === idx;
                  return (
                    <button
                      key={s.step}
                      type="button"
                      onClick={() => setActiveStep(idx)}
                      className={`relative rounded-lg px-3.5 py-2.5 text-left transition-colors ${
                        active ? "bg-white/[0.06] text-white" : "text-slate-400 hover:bg-white/[0.025] hover:text-slate-200"
                      }`}
                    >
                      <span className={`font-mono text-[11px] font-semibold ${active ? "text-accent-light" : "text-slate-500"}`}>
                        {s.step}
                      </span>
                      <p className="mt-0.5 text-xs font-semibold">{s.title}</p>
                      {active && (
                        <motion.span
                          layoutId="pipeline-tab-bar"
                          className="absolute inset-x-3 -bottom-[13px] h-[2px] bg-accent"
                          transition={{ type: "spring", stiffness: 360, damping: 32 }}
                        />
                      )}
                    </button>
                  );
                })}
              </div>

              <AnimatePresence mode="wait">
                <motion.div
                  key={activeStep}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.18, ease: EASE_OUT }}
                  className="mt-7 grid gap-8 lg:grid-cols-[1.2fr_1fr]"
                >
                  <div>
                    <span className="font-mono text-[11px] text-slate-400">
                      STAGE {PIPELINE_STEPS[activeStep].step} OF 04
                    </span>
                    <h3 className="mt-1.5 text-lg font-semibold text-white">{PIPELINE_STEPS[activeStep].title}</h3>
                    <p className="mt-2.5 text-sm leading-relaxed text-slate-300">
                      {PIPELINE_STEPS[activeStep].summary}
                    </p>
                  </div>
                  <div className="border-l border-white/[0.1] pl-5">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                      Implementation Detail
                    </p>
                    <p className="mt-2 text-xs leading-relaxed text-slate-400">
                      {PIPELINE_STEPS[activeStep].detail}
                    </p>
                    <div className="mt-4">
                      <Link href="/analyze" className="text-xs font-medium text-accent-light hover:underline">
                        Test in Analyzer →
                      </Link>
                    </div>
                  </div>
                </motion.div>
              </AnimatePresence>
            </ScrollReveal>
          </div>
        </section>

        {/* CORPORA */}
        <section className="section-rule mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <ScrollReveal>
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Corpus Provenance</p>
                <h2 className="mt-1 text-2xl font-semibold tracking-tight text-white">
                  Integrated vs. referenced datasets
                </h2>
              </div>
              <Link href="/datasets" className="btn-ghost !py-1.5 text-xs">
                Open Dataset Registry <ArrowRight size={13} />
              </Link>
            </div>

            <div className="mt-6 overflow-x-auto border-y border-white/[0.08]">
              <table className="w-full min-w-[740px] text-left">
                <thead>
                  <tr className="border-b border-white/[0.08] text-[11px] uppercase tracking-wider text-slate-500">
                    <th className="py-3 pr-4 font-semibold">Dataset</th>
                    <th className="py-3 pr-4 font-semibold">Role</th>
                    <th className="py-3 pr-4 font-semibold">Size / Split</th>
                    <th className="py-3 pr-4 font-semibold">Licence</th>
                    <th className="py-3 font-semibold">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.06] text-xs">
                  {DATASETS_SUMMARY.map((d) => (
                    <tr key={d.name} className="hover:bg-white/[0.02]">
                      <td className="py-3.5 pr-4 font-semibold text-white">{d.name}</td>
                      <td className="py-3.5 pr-4">
                        <span className={`badge border ${d.tone}`}>
                          <CheckCircle2 size={11} /> {d.role}
                        </span>
                      </td>
                      <td className="tabular py-3.5 pr-4 font-mono text-slate-300">
                        <div>{d.records}</div>
                        <div className="text-[11px] text-slate-500">{d.split}</div>
                      </td>
                      <td className="py-3.5 pr-4 text-slate-400">{d.license}</td>
                      <td className="py-3.5 text-slate-400">{d.notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </ScrollReveal>
        </section>

        {/* CTA */}
        <section className="section-rule bg-navy-900/50">
          <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 px-4 py-12 sm:px-6 md:flex-row md:items-center">
            <div>
              <h2 className="text-lg font-semibold tracking-tight text-white sm:text-xl">
                Start analyzing financial sentiment across text and media.
              </h2>
              <p className="mt-1 text-xs text-slate-400">
                Save analyses to your workspace, track ticker mentions, and export PDF or CSV research reports.
              </p>
            </div>
            <div className="flex flex-wrap gap-2.5">
              <Link href="/register" className="btn-primary text-xs">
                Get Started <ArrowRight size={14} />
              </Link>
              <Link href="/models" className="btn-ghost text-xs">
                View Model Benchmarks
              </Link>
            </div>
          </div>
        </section>
      </main>

      <PublicFooter />
    </div>
  );
}
