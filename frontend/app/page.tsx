"use client";
import { useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  Database,
  FileSpreadsheet,
  FileText,
  History,
  Image as ImageIcon,
  LineChart,
  Mic,
  RefreshCw,
} from "lucide-react";
import { PublicNav } from "@/components/PublicNav";
import { PublicFooter } from "@/components/PublicFooter";
import { BenchmarkBarChart } from "@/components/Charts";
import { FadeIn } from "@/components/Motion";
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
  audio_emotion_available?: boolean;
  phase3b_loaded?: boolean;
  whisper_available: boolean;
  ffmpeg_available: boolean;
};

const PIPELINE_STAGES = [
  {
    step: "01",
    title: "Input validation & routing",
    summary:
      "Text posts, cashtags, emoji sequences, chart screenshots, audio recordings, and video clips are validated by format, size (up to 50 MB), dimensions, and track integrity before touching any model.",
    detail:
      "Media uploads store path references in SQLite rather than raw binary blobs; restricted datasets and oversized payloads are rejected upfront.",
  },
  {
    step: "02",
    title: "Modality-specific preprocessing",
    summary:
      "Each input branches into its audited preprocessing path instead of collapsing signals into one shared cleaner.",
    detail:
      "Financial text normalizes URLs/cashtags while keeping literal text intact; emoji analysis preserves raw Unicode characters; images run CPU RapidOCR; audio resamples to 16 kHz mono; videos sample bounded keyframes and extract audio via FFmpeg.",
  },
  {
    step: "03",
    title: "Independent analytical models",
    summary:
      "Predictions are computed on separate domain axes without conflating vocal emotion or engagement volume with market stance.",
    detail:
      "Financial sentiment uses Phase 3A LinearSVC (trained across 5 financial corpora); investor emotion uses Phase 3B 12-class StockEmotions Logistic Regression; speech audio uses Phase 3C 6-class acoustic SVM-RBF.",
  },
  {
    step: "04",
    title: "Structured provenance & reporting",
    summary:
      "Outputs explicitly distinguish direct text predictions, OCR-derived image/video text predictions, general voice emotion, and uncalibrated SVM decision margins.",
    detail:
      "Every completed analysis persists to user history and powers ticker views, dashboard aggregations, UTF-8 CSV logs, and ReportLab PDF exports.",
  },
];

const WORKBENCH_LINKS = [
  { title: "Multimodal Analyzer", href: "/analyze", icon: FileText, desc: "Analyze financial posts, Unicode emojis, image OCR text, audio clips, and bounded video frames." },
  { title: "Image OCR Extraction", href: "/analyze?tab=image", icon: ImageIcon, desc: "Extract chart and screenshot text via RapidOCR and classify downstream with explicit OCR provenance." },
  { title: "Voice & Video Pipeline", href: "/analyze?tab=audio", icon: Mic, desc: "Score 16 kHz acoustic voice emotion alongside optional transcript sentiment and keyframe timestamps." },
  { title: "Model Benchmarks", href: "/models", icon: BarChart3, desc: "Review multi-corpus evaluation metrics, classifier comparisons, confusion matrices, and scope limits." },
  { title: "Dataset Explorer", href: "/datasets", icon: Database, desc: "Browse 19 catalogued corpora with license-aware local downloads, official citations, and custom CSV inspection." },
  { title: "Ticker Sentiment", href: "/stocks", icon: LineChart, desc: "Compare saved $TICKER analyses against baseline corpus mentions." },
  { title: "Analysis History", href: "/history", icon: History, desc: "Search, filter, inspect full persisted prediction records, and audit metadata." },
  { title: "Reports & Exports", href: "/reports", icon: FileSpreadsheet, desc: "Export UTF-8 CSV analysis logs and generate formatted ReportLab PDF summaries." },
];

const CORPUS_OVERVIEW = [
  {
    name: "5 Financial Text Corpora (Phase 3A)",
    role: "Trained Model (3-Class Sentiment)",
    records: "34,554 clean rows",
    scope: "Twitter Financial News, PhraseBank AllAgree, FiQA 2018, StockEmotions, SEntFiN 1.0",
    note: "78.62% test accuracy / 77.15% Macro-F1 via balanced LinearSVC.",
  },
  {
    name: "StockEmotions (Phase 3B)",
    role: "Trained Model (12-Class Emotion)",
    records: "10,000 labeled posts",
    scope: "StockTwits posts preserving Unicode emojis",
    note: "Separate text + emoji channel Logistic Regression (38.26% Macro-F1 vs 21.43% without emojis).",
  },
  {
    name: "RAVDESS & CREMA-D (Phase 3C)",
    role: "Trained Model (6-Class Audio)",
    records: "8,497 combined clips",
    scope: "115 speaker-disjoint studio speech actors (16 kHz mono)",
    note: "57.72% test accuracy. Explicitly tagged general voice emotion — never market sentiment.",
  },
  {
    name: "Coin-Meme, ReactionGIF & RAVDESS Actor 01",
    role: "Exploratory / Verification Only",
    records: "3,584 JPGs / 1 GIF / 120 MP4s",
    scope: "OCR readiness & FFmpeg container verification",
    note: "No visual or video sentiment classifiers trained; excluded from supervised training.",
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
        {/* Hero */}
        <section className="border-b border-white/[0.08]">
          <div className="mx-auto max-w-6xl px-4 pb-16 pt-12 sm:px-6 lg:pb-20 lg:pt-16">
            <div className="grid items-start gap-12 lg:grid-cols-[1.15fr_1fr]">
              <FadeIn>
                <div className="inline-flex items-center gap-2 rounded border border-white/[0.1] bg-surface px-2.5 py-1 text-[11px] font-medium text-zinc-300">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      health?.models_loaded ? "bg-bull" : evalError ? "bg-bear" : "bg-zinc-500"
                    }`}
                  />
                  <span>
                    {health?.models_loaded
                      ? "Inference backend online · Phase 3A–3C models loaded"
                      : evalError
                      ? "Backend offline — start FastAPI on port 8000"
                      : "Checking backend service status…"}
                  </span>
                </div>

                <h1 className="mt-5 text-3xl font-semibold leading-[1.14] tracking-tight text-white sm:text-4xl lg:text-[2.65rem]">
                  Structured financial sentiment analysis across text, emojis, audio, and extracted media.
                </h1>

                <p className="mt-4 max-w-xl text-[15px] leading-relaxed text-zinc-400">
                  FinSentinel evaluates financial text polarity, investor emotion, general vocal emotion, and OCR-extracted
                  screenshot text on strictly separated analytical axes — reporting measured capabilities and explicit
                  boundaries rather than synthetic scores.
                </p>

                <div className="mt-7 flex flex-wrap items-center gap-3">
                  <Link href="/analyze" className="btn-primary px-5 py-2.5 text-sm">
                    Open Analyzer <ArrowRight size={15} />
                  </Link>
                  <Link href="/datasets" className="btn-ghost px-4 py-2.5 text-sm">
                    Dataset Explorer
                  </Link>
                  <Link
                    href="/dashboard"
                    className="inline-flex items-center gap-1 px-2 py-2 text-sm font-medium text-zinc-300 transition-colors hover:text-white"
                  >
                    Workspace <ArrowUpRight size={14} />
                  </Link>
                </div>

                <dl className="mt-10 grid grid-cols-2 gap-6 border-t border-white/[0.08] pt-6 sm:grid-cols-4">
                  <div>
                    <dt className="text-[11px] uppercase tracking-[0.06em] text-zinc-500">Clean Text Split</dt>
                    <dd className="tabular mt-1 font-mono text-xl font-semibold text-white">34,554</dd>
                  </div>
                  <div className="border-l border-white/[0.08] pl-4">
                    <dt className="text-[11px] uppercase tracking-[0.06em] text-zinc-500">Phase 3A Acc</dt>
                    <dd className="tabular mt-1 font-mono text-xl font-semibold text-bull">78.62%</dd>
                  </div>
                  <div className="sm:border-l sm:border-white/[0.08] sm:pl-4">
                    <dt className="text-[11px] uppercase tracking-[0.06em] text-zinc-500">Catalogued Data</dt>
                    <dd className="tabular mt-1 font-mono text-xl font-semibold text-white">19</dd>
                  </div>
                  <div className="border-l border-white/[0.08] pl-4">
                    <dt className="text-[11px] uppercase tracking-[0.06em] text-zinc-500">Modalities</dt>
                    <dd className="tabular mt-1 font-mono text-xl font-semibold text-white">5</dd>
                  </div>
                </dl>
              </FadeIn>

              {/* Baseline Classifier Card */}
              <FadeIn delay={0.05}>
                <div className="panel p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.08] pb-3.5">
                    <div>
                      <p className="text-[10px] font-medium uppercase tracking-[0.06em] text-zinc-400">
                        Reference Classifier Benchmark
                      </p>
                      <p className="mt-0.5 text-sm font-semibold text-white">
                        {previewDs === "twitter_financial_news"
                          ? "Twitter Financial News (11,931)"
                          : "Financial PhraseBank (2,264)"}
                      </p>
                    </div>

                    <div className="flex rounded border border-white/[0.1] bg-canvas p-0.5 text-[11px]">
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
                            className={`rounded-sm px-3 py-1 font-medium transition-colors ${
                              active ? "bg-zinc-100 text-zinc-950" : "text-zinc-400 hover:text-zinc-200"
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
                      <div>
                        {bestRow && (
                          <div className="mb-3 flex items-baseline justify-between text-xs">
                            <span className="text-zinc-400">
                              Highest Macro-F1: <strong className="text-white">{bestRow.model}</strong>
                            </span>
                            <span className="tabular font-mono font-semibold text-bull">
                              {(bestRow.f1_macro * 100).toFixed(2)}% F1 · {(bestRow.accuracy * 100).toFixed(2)}% Acc
                            </span>
                          </div>
                        )}

                        <BenchmarkBarChart data={chartRows} height={172} />

                        <div className="mt-3 border-t border-white/[0.08] pt-3">
                          <table className="w-full text-left text-xs">
                            <thead>
                              <tr className="text-[10px] uppercase tracking-[0.06em] text-zinc-500">
                                <th className="pb-1.5 font-medium">Model</th>
                                <th className="pb-1.5 text-right font-medium">Accuracy</th>
                                <th className="pb-1.5 text-right font-medium">Macro F1</th>
                                <th className="pb-1.5 text-right font-medium">Fit Time</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-white/[0.05]">
                              {dsRows.map((r) => (
                                <tr key={r.model} className="hover:bg-white/[0.02]">
                                  <td className="py-1.5 font-medium text-zinc-200">{r.model}</td>
                                  <td className="tabular py-1.5 text-right font-mono text-zinc-300">
                                    {(r.accuracy * 100).toFixed(2)}%
                                  </td>
                                  <td className="tabular py-1.5 text-right font-mono font-semibold text-white">
                                    {(r.f1_macro * 100).toFixed(2)}%
                                  </td>
                                  <td className="tabular py-1.5 text-right font-mono text-zinc-400">
                                    {r.train_time_s.toFixed(2)}s
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.08] pt-3 text-[11px] text-zinc-400">
                    <span>
                      OCR {health?.ocr_available ? "ready" : "off"} · FFmpeg{" "}
                      {health?.ffmpeg_available ? "ready" : "off"} · Audio{" "}
                      {health?.audio_emotion_available ? "ready" : "off"}
                    </span>
                    <Link href="/models" className="font-medium text-zinc-200 hover:text-white hover:underline">
                      Full benchmarks →
                    </Link>
                  </div>
                </div>
              </FadeIn>
            </div>
          </div>
        </section>

        {/* Independent Analytical Axes */}
        <section className="border-b border-white/[0.08] bg-navy-900/50">
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
            <div className="grid gap-8 md:grid-cols-3">
              <div className="border-l-2 border-bull/70 pl-4">
                <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-emerald-300">
                  Axis 01 · Market Polarity
                </p>
                <h2 className="mt-1 text-base font-semibold text-white">Financial Sentiment</h2>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">
                  Negative, neutral, or positive opinion trained across 34,554 financial tweets, headlines, PhraseBank
                  sentences, and FiQA items. Image OCR text routes here with explicit OCR provenance.
                </p>
              </div>
              <div className="border-l-2 border-cyan/70 pl-4">
                <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-cyan-light">
                  Axis 02 · Retail Affect
                </p>
                <h2 className="mt-1 text-base font-semibold text-white">Investor Emotion</h2>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">
                  Twelve StockEmotions affect classes preserving literal Unicode emojis alongside text tokens — stored
                  independently from directional bullish/bearish labels.
                </p>
              </div>
              <div className="border-l-2 border-white/25 pl-4">
                <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-zinc-300">
                  Axis 03 · Acoustic Expression
                </p>
                <h2 className="mt-1 text-base font-semibold text-white">General Voice Emotion</h2>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">
                  Six-class acted human speech emotion trained on RAVDESS and CREMA-D audio. Strictly flagged as general
                  vocal emotion — never mapped into market sentiment.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Workbench Modules */}
        <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <div className="grid gap-10 lg:grid-cols-[270px_1fr]">
            <div className="lg:sticky lg:top-20 lg:self-start">
              <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-zinc-400">Workbench</p>
              <h2 className="mt-1.5 text-2xl font-semibold tracking-tight text-white">
                Analytical modules built for auditability.
              </h2>
              <p className="mt-3 text-xs leading-relaxed text-zinc-400">
                Every workflow maps directly to FastAPI endpoints, persisted SQLite records, and documented datasets
                with clear failure reporting when media lacks text or audio.
              </p>
              <div className="mt-5 flex flex-wrap gap-2">
                <Link href="/analyze" className="btn-primary !py-2 text-xs">
                  Launch Analyzer <ArrowRight size={13} />
                </Link>
                <Link href="/features" className="btn-ghost !py-2 text-xs">
                  System capabilities
                </Link>
              </div>
            </div>

            <div className="grid gap-x-8 divide-y divide-white/[0.07] border-t border-white/[0.08] sm:grid-cols-2 sm:divide-y-0">
              {WORKBENCH_LINKS.map(({ title, href, icon: Icon, desc }) => (
                <Link
                  key={title}
                  href={href}
                  className="group flex flex-col justify-between border-b border-white/[0.07] py-5 transition-colors hover:border-white/[0.22]"
                >
                  <div className="flex items-center gap-2.5">
                    <Icon size={15} className="shrink-0 text-zinc-500 transition-colors group-hover:text-zinc-200" />
                    <span className="text-sm font-semibold text-white">{title}</span>
                  </div>
                  <p className="mt-1.5 pl-6 text-xs leading-relaxed text-zinc-400">{desc}</p>
                </Link>
              ))}
            </div>
          </div>
        </section>

        {/* Pipeline Walkthrough */}
        <section className="section-rule bg-navy-900/40">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-zinc-400">Processing Flow</p>
                <h2 className="mt-1 text-2xl font-semibold tracking-tight text-white">
                  Four-stage inference pipeline
                </h2>
              </div>
              <Link href="/methodology" className="text-xs font-medium text-zinc-300 hover:text-white hover:underline">
                Full methodology →
              </Link>
            </div>

            <div className="mt-7 grid gap-2 border-b border-white/[0.08] pb-3 sm:grid-cols-4">
              {PIPELINE_STAGES.map((s, idx) => {
                const active = activeStep === idx;
                return (
                  <button
                    key={s.step}
                    type="button"
                    onClick={() => setActiveStep(idx)}
                    className={`rounded px-3.5 py-2.5 text-left transition-colors ${
                      active
                        ? "border-b-2 border-zinc-100 bg-white/[0.06] text-white"
                        : "text-zinc-400 hover:bg-white/[0.025] hover:text-zinc-200"
                    }`}
                  >
                    <span className="font-mono text-[11px] text-zinc-500">{s.step}</span>
                    <p className="mt-0.5 text-xs font-semibold">{s.title}</p>
                  </button>
                );
              })}
            </div>

            <div className="mt-7 grid gap-8 lg:grid-cols-[1.2fr_1fr]">
              <div>
                <span className="font-mono text-[11px] text-zinc-500">
                  STAGE {PIPELINE_STAGES[activeStep].step} OF 04
                </span>
                <h3 className="mt-1.5 text-lg font-semibold text-white">{PIPELINE_STAGES[activeStep].title}</h3>
                <p className="mt-2.5 text-sm leading-relaxed text-zinc-300">
                  {PIPELINE_STAGES[activeStep].summary}
                </p>
              </div>
              <div className="border-l border-white/[0.1] pl-5">
                <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-zinc-400">
                  Implementation Detail
                </p>
                <p className="mt-2 text-xs leading-relaxed text-zinc-400">{PIPELINE_STAGES[activeStep].detail}</p>
                <div className="mt-4">
                  <Link href="/analyze" className="text-xs font-medium text-zinc-200 hover:text-white hover:underline">
                    Test in Analyzer →
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Dataset Provenance */}
        <section className="section-rule mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-zinc-400">Corpus Provenance</p>
              <h2 className="mt-1 text-2xl font-semibold tracking-tight text-white">
                Training vs. exploratory datasets
              </h2>
            </div>
            <Link href="/datasets" className="btn-ghost !py-1.5 text-xs">
              Browse all 19 datasets <ArrowRight size={13} />
            </Link>
          </div>

          <div className="mt-6 overflow-x-auto border-y border-white/[0.08]">
            <table className="w-full min-w-[740px] text-left">
              <thead>
                <tr className="border-b border-white/[0.08] text-[11px] uppercase tracking-[0.06em] text-zinc-500">
                  <th className="py-3 pr-4 font-medium">Dataset Group</th>
                  <th className="py-3 pr-4 font-medium">Role</th>
                  <th className="py-3 pr-4 font-medium">Scale</th>
                  <th className="py-3 pr-4 font-medium">Coverage</th>
                  <th className="py-3 font-medium">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06] text-xs">
                {CORPUS_OVERVIEW.map((d) => (
                  <tr key={d.name} className="hover:bg-white/[0.02]">
                    <td className="py-3.5 pr-4 font-semibold text-white">{d.name}</td>
                    <td className="py-3.5 pr-4 text-zinc-300">{d.role}</td>
                    <td className="tabular py-3.5 pr-4 font-mono text-zinc-300">{d.records}</td>
                    <td className="py-3.5 pr-4 text-zinc-400">{d.scope}</td>
                    <td className="py-3.5 text-zinc-400">{d.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </main>

      <PublicFooter />
    </div>
  );
}
