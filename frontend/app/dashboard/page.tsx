"use client";
import { useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  BarChart3,
  Gauge,
  Image as ImageIcon,
  MessageSquare,
  RefreshCw,
  ScanSearch,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  CorpusDistributionBarChart,
  ModalityBarChart,
  SentimentDonutChart,
  SentimentTrendLineChart,
} from "@/components/Charts";
import { Badge, EmptyState, ErrorState, SectionTitle, Skeleton, Stat } from "@/components/ui";
import { FadeIn } from "@/components/Motion";
import { RequireAuth } from "@/lib/auth";
import { fmtDate, sentimentColor } from "@/lib/api";
import { useCachedQuery } from "@/lib/cache";

type Stats = {
  total_analyses: number;
  average_confidence: number | null;
  sentiment_counts: Record<string, number>;
  modality_counts: Record<string, number>;
  media_counts: Record<string, number>;
  top_tickers: [string, number][];
  dataset_sentiment_distribution: Record<string, number>;
  note: string;
};

type Analysis = {
  id: string;
  modality: string;
  input_text: string | null;
  sentiment: string | null;
  confidence: number | null;
  engagement_score: number | null;
  created_at: string;
  status: string;
};

type EvalRow = {
  model: string;
  dataset: string;
  accuracy: number;
  f1_macro: number;
};

type ChartTab = "trend" | "sentiment" | "modality" | "corpus";

const CHART_TABS: { id: ChartTab; label: string }[] = [
  { id: "trend", label: "Activity Trend" },
  { id: "sentiment", label: "Sentiment Split" },
  { id: "modality", label: "Modalities" },
  { id: "corpus", label: "Corpus Baseline" },
];

export default function DashboardPage() {
  const [chartTab, setChartTab] = useState<ChartTab>("trend");

  const {
    data: stats,
    loading: statsLoading,
    validating: statsValidating,
    error: statsError,
    reload: reloadStats,
  } = useCachedQuery<Stats>("/api/dashboard/stats", { staleMs: 15_000 });

  const {
    data: analysesData,
    loading: analysesLoading,
    error: analysesError,
    reload: reloadAnalyses,
  } = useCachedQuery<Analysis[]>("/api/analyses?limit=100", { staleMs: 15_000 });

  const { data: evalData } = useCachedQuery<{ results: EvalRow[] }>("/api/models/results", {
    userScoped: false,
    staleMs: 5 * 60 * 1000,
  });

  const loading = statsLoading || analysesLoading;
  const error = statsError || analysesError;
  const analyses = analysesData || [];
  const evalRows = (evalData?.results || []).filter((r) => r.dataset === "twitter_financial_news");

  const refreshAll = () => {
    reloadStats();
    reloadAnalyses();
  };

  const sentimentData = stats
    ? ["positive", "neutral", "negative", "mixed"]
        .map((k) => ({ name: k, value: stats.sentiment_counts[k] || 0 }))
        .filter((d) => d.value > 0)
    : [];

  const modalityData = stats
    ? Object.entries(stats.modality_counts).map(([k, v]) => ({ name: k, count: v }))
    : [];

  const datasetData = stats
    ? ["positive", "neutral", "negative"].map((k) => ({
        name: k,
        value: stats.dataset_sentiment_distribution[k] || 0,
      }))
    : [];

  const trendMap = new Map<string, { date: string; positive: number; neutral: number; negative: number }>();
  analyses.forEach((a) => {
    const d = new Date(a.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric" });
    if (!trendMap.has(d)) trendMap.set(d, { date: d, positive: 0, neutral: 0, negative: 0 });
    if (a.sentiment === "positive" || a.sentiment === "negative" || a.sentiment === "neutral") {
      (trendMap.get(d) as any)[a.sentiment] += 1;
    }
  });
  const trendData = Array.from(trendMap.values()).reverse();

  const total = stats?.total_analyses ?? 0;
  const pos = stats?.sentiment_counts["positive"] ?? 0;
  const neg = stats?.sentiment_counts["negative"] ?? 0;
  const neu = stats?.sentiment_counts["neutral"] ?? 0;

  return (
    <RequireAuth>
      <AppShell
        title="Overview"
        subtitle="Account-scoped sentiment analytics and baseline model diagnostics"
        actions={
          <button
            type="button"
            onClick={refreshAll}
            disabled={loading || statsValidating}
            className="btn-ghost !px-3 !py-1.5 text-xs"
          >
            <RefreshCw size={13} className={loading || statsValidating ? "animate-spin" : ""} /> Refresh
          </button>
        }
      >
        {loading ? (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
              {[...Array(5)].map((_, i) => (
                <Skeleton key={i} className="h-20 w-full" />
              ))}
            </div>
            <div className="grid gap-6 lg:grid-cols-12">
              <Skeleton className="h-72 w-full lg:col-span-8" />
              <Skeleton className="h-72 w-full lg:col-span-4" />
            </div>
          </div>
        ) : error ? (
          <ErrorState message={error} onRetry={refreshAll} />
        ) : (
          <FadeIn className="space-y-8">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.08] pb-4">
              <div className="flex flex-wrap gap-2">
                <Link href="/analyze?tab=text" className="btn-ghost !py-1.5 text-xs">
                  <ScanSearch size={13} /> Analyze Text
                </Link>
                <Link href="/analyze?tab=image" className="btn-ghost !py-1.5 text-xs">
                  <ImageIcon size={13} /> Image OCR
                </Link>
                <Link href="/models" className="btn-ghost !py-1.5 text-xs">
                  <BarChart3 size={13} /> Model Benchmarks
                </Link>
              </div>
              <span className="text-[11px] text-zinc-500">Scoped to your signed-in workspace</span>
            </div>

            {/* KPI Summary Row */}
            <div className="grid grid-cols-2 gap-5 lg:grid-cols-5">
              <Stat
                label="Saved Analyses"
                value={total.toLocaleString()}
                hint="Across all modalities"
                icon={<Activity size={14} />}
              />
              <Stat
                label="Bullish / Positive"
                value={pos.toLocaleString()}
                hint={`${total ? ((pos / total) * 100).toFixed(1) : "0.0"}% share`}
                icon={<TrendingUp size={14} />}
                accent="text-bull"
              />
              <Stat
                label="Bearish / Negative"
                value={neg.toLocaleString()}
                hint={`${total ? ((neg / total) * 100).toFixed(1) : "0.0"}% share`}
                icon={<TrendingDown size={14} />}
                accent="text-bear"
              />
              <Stat
                label="Neutral"
                value={neu.toLocaleString()}
                hint={`${total ? ((neu / total) * 100).toFixed(1) : "0.0"}% share`}
                icon={<MessageSquare size={14} />}
                accent="text-zinc-400"
              />
              <Stat
                label="Mean Confidence"
                value={stats?.average_confidence != null ? `${(stats.average_confidence * 100).toFixed(1)}%` : "—"}
                hint={
                  stats?.average_confidence != null
                    ? "Calibrated model outputs"
                    : total > 0
                    ? "Uncalibrated margins"
                    : "No predictions yet"
                }
                icon={<Gauge size={14} />}
                accent="text-cyan-light"
              />
            </div>

            {/* Primary Analytics + Tracked Tickers */}
            <div className="grid gap-8 border-t border-white/[0.08] pt-7 lg:grid-cols-12">
              <div className="lg:col-span-8">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-[15px] font-semibold text-white">Sentiment analytics</h2>
                    <p className="mt-0.5 text-xs text-zinc-400">
                      {chartTab === "trend"
                        ? "Daily saved counts grouped by predicted sentiment polarity"
                        : chartTab === "sentiment"
                        ? "Sentiment class breakdown across saved workspace records"
                        : chartTab === "modality"
                        ? "Submitted records across text, image, audio, and video"
                        : "Reference training corpus label balance (Twitter Financial News)"}
                    </p>
                  </div>

                  <div className="flex flex-wrap rounded border border-white/[0.1] bg-navy-900 p-0.5 text-[11px]">
                    {CHART_TABS.map((t) => {
                      const active = chartTab === t.id;
                      return (
                        <button
                          key={t.id}
                          type="button"
                          onClick={() => setChartTab(t.id)}
                          className={`rounded-sm px-2.5 py-1 font-medium transition-colors ${
                            active ? "bg-zinc-100 text-zinc-950" : "text-zinc-400 hover:text-zinc-200"
                          }`}
                        >
                          {t.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="panel p-4">
                  {chartTab === "trend" &&
                    (trendData.length === 0 ? (
                      <EmptyState
                        title="No activity history yet"
                        description="Run an analysis on text, images, audio, or video to track sentiment over time."
                        action={
                          <Link href="/analyze" className="btn-primary text-xs">
                            <ScanSearch size={14} /> Open Analyzer
                          </Link>
                        }
                      />
                    ) : (
                      <SentimentTrendLineChart data={trendData} height={240} />
                    ))}

                  {chartTab === "sentiment" &&
                    (sentimentData.length === 0 ? (
                      <EmptyState
                        title="No sentiment records yet"
                        description="Analyze content to populate your sentiment class distribution."
                        action={
                          <Link href="/analyze" className="btn-primary text-xs">
                            <ScanSearch size={14} /> Open Analyzer
                          </Link>
                        }
                      />
                    ) : (
                      <SentimentDonutChart data={sentimentData} height={240} />
                    ))}

                  {chartTab === "modality" &&
                    (modalityData.length === 0 ? (
                      <EmptyState
                        title="No modalities recorded"
                        description="Submission counts by input modality appear here."
                      />
                    ) : (
                      <ModalityBarChart data={modalityData} height={240} />
                    ))}

                  {chartTab === "corpus" && <CorpusDistributionBarChart data={datasetData} height={240} />}
                </div>
              </div>

              <div className="lg:col-span-4">
                <SectionTitle
                  title="Top tracked tickers"
                  subtitle="Extracted $TICKER cashtags"
                  action={
                    <Link href="/stocks" className="text-xs font-medium text-zinc-300 hover:text-white hover:underline">
                      View index →
                    </Link>
                  }
                />
                {!stats?.top_tickers?.length ? (
                  <EmptyState
                    title="No tickers tracked yet"
                    description="Include $NVDA or enter a symbol in the analyzer to aggregate ticker coverage."
                  />
                ) : (
                  <ul className="divide-y divide-white/[0.06] border-y border-white/[0.08]">
                    {stats.top_tickers.slice(0, 7).map(([ticker, count], idx) => {
                      const max = stats.top_tickers[0][1] || 1;
                      return (
                        <li key={ticker}>
                          <Link
                            href={`/stocks?ticker=${encodeURIComponent(ticker)}`}
                            className="group flex items-center gap-3 py-2.5 transition-colors hover:bg-white/[0.02]"
                          >
                            <span className="tabular w-4 font-mono text-[11px] text-zinc-500">{idx + 1}</span>
                            <span className="w-16 font-mono text-xs font-semibold text-white">${ticker}</span>
                            <div className="h-1.5 flex-1 overflow-hidden rounded-sm bg-white/[0.07]">
                              <div className="h-full rounded-sm bg-zinc-200" style={{ width: `${(count / max) * 100}%` }} />
                            </div>
                            <span className="tabular w-7 text-right font-mono text-xs text-zinc-300">{count}</span>
                            <ArrowUpRight size={13} className="text-zinc-600 group-hover:text-zinc-200" />
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </div>

            {/* Baseline Models Summary */}
            {evalRows.length > 0 && (
              <div className="border-t border-white/[0.08] pt-7">
                <SectionTitle
                  title="Reference classifier baselines"
                  subtitle="Measured 80:20 held-out metrics (Twitter Financial News)"
                  action={
                    <Link href="/models" className="text-xs font-medium text-zinc-300 hover:text-white hover:underline">
                      Full benchmark table →
                    </Link>
                  }
                />
                <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
                  {evalRows.map((m) => (
                    <div key={m.model} className="border-l border-white/[0.12] pl-3.5">
                      <p className="text-xs font-semibold text-white">{m.model}</p>
                      <p className="mt-1 font-mono text-xs text-zinc-400">
                        Acc {(m.accuracy * 100).toFixed(2)}% ·{" "}
                        <span className="text-zinc-200">F1 {(m.f1_macro * 100).toFixed(2)}%</span>
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Recent Ledger */}
            <div className="border-t border-white/[0.08] pt-7">
              <SectionTitle
                title="Recent analyses"
                subtitle="Select a record to inspect model outputs, tokens, and provenance"
                action={
                  <Link href="/history" className="btn-ghost !py-1.5 text-xs">
                    All history
                  </Link>
                }
              />
              {analyses.length === 0 ? (
                <EmptyState
                  title="No analyses saved"
                  description="Run your first financial text or media analysis to populate your history ledger."
                  action={
                    <Link href="/analyze" className="btn-primary text-xs">
                      <ScanSearch size={14} /> Open Analyzer
                    </Link>
                  }
                />
              ) : (
                <div className="overflow-x-auto border-y border-white/[0.08]">
                  <table className="w-full min-w-[680px]">
                    <thead>
                      <tr className="border-b border-white/[0.08]">
                        <th className="th">Modality</th>
                        <th className="th">Input / File</th>
                        <th className="th">Sentiment</th>
                        <th className="th">Confidence</th>
                        <th className="th">Engagement</th>
                        <th className="th">Date</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.05]">
                      {analyses.slice(0, 8).map((a) => (
                        <tr key={a.id} className="transition-colors hover:bg-white/[0.025]">
                          <td className="td">
                            <Badge tone="slate">{a.modality}</Badge>
                          </td>
                          <td className="td max-w-[300px] truncate">
                            <Link href={`/history/${a.id}`} className="font-medium text-zinc-200 hover:text-white hover:underline">
                              {a.input_text || "(untitled)"}
                            </Link>
                          </td>
                          <td className="td">
                            {a.sentiment ? (
                              <span style={{ color: sentimentColor(a.sentiment) }} className="text-xs font-semibold capitalize">
                                {a.sentiment}
                              </span>
                            ) : (
                              <span className="text-xs text-zinc-500">unclassified</span>
                            )}
                          </td>
                          <td className="tabular td font-mono text-xs">
                            {a.confidence != null ? `${(a.confidence * 100).toFixed(1)}%` : "—"}
                          </td>
                          <td className="tabular td font-mono text-xs">
                            {a.engagement_score != null ? a.engagement_score.toFixed(0) : "—"}
                          </td>
                          <td className="td text-xs text-zinc-400">{fmtDate(a.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <p className="text-[11px] text-zinc-500">
              {stats?.note || "All figures reflect live workspace records."} Investor affect and vocal emotion remain independent from directional market sentiment.
            </p>
          </FadeIn>
        )}
      </AppShell>
    </RequireAuth>
  );
}
