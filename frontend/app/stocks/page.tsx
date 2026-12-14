"use client";
import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Gauge, Hash, MessageSquare, Search, TrendingDown, TrendingUp } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SentimentTrendLineChart, StockComparisonBarChart } from "@/components/Charts";
import { Badge, Card, EmptyState, ErrorState, SectionTitle, Skeleton, Stat } from "@/components/ui";
import { FadeIn } from "@/components/Motion";
import { RequireAuth } from "@/lib/auth";
import { fmtDate } from "@/lib/api";
import { useCachedQuery } from "@/lib/cache";

type Ticker = { ticker: string; mentions: number };
type StockData = {
  ticker: string;
  user_posts: number;
  user_sentiment: Record<string, number>;
  user_modalities?: Record<string, number>;
  average_confidence?: number | null;
  builtin_dataset_posts: number;
  builtin_sentiment: Record<string, number>;
  builtin_samples?: { text: string; label_str: string }[];
  related: any[];
  disclaimer: string;
};

const QUICK_TICKERS = ["AAPL", "TSLA", "NVDA", "MSFT", "AMZN", "SPY"];

function StocksInner() {
  const params = useSearchParams();
  const initialTicker = (params.get("ticker") || "").trim().toUpperCase().replace(/^\$/, "");
  const [query, setQuery] = useState(initialTicker);
  const [selected, setSelected] = useState(initialTicker);

  const {
    data: tickersData,
    loading: listLoading,
    error: listError,
    reload: reloadList,
  } = useCachedQuery<Ticker[]>("/api/stocks", { userScoped: false, staleMs: 5 * 60 * 1000 });

  const {
    data,
    loading,
    error,
    reload: reloadStock,
  } = useCachedQuery<StockData>(selected ? `/api/stocks/${encodeURIComponent(selected)}` : null, {
    staleMs: 20_000,
  });

  const tickers = tickersData || [];
  const filtered = tickers.filter((t) => t.ticker.toLowerCase().includes(query.toLowerCase().replace(/^\$/, "")));

  const chartData = data
    ? ["positive", "neutral", "negative"].map((k) => ({
        name: k,
        user: data.user_sentiment[k] || 0,
        corpus: data.builtin_sentiment[k] || 0,
      }))
    : [];

  const modalityData = data?.user_modalities
    ? Object.entries(data.user_modalities).map(([name, count]) => ({ name, count }))
    : [];

  const trendMap = new Map<string, { date: string; positive: number; neutral: number; negative: number }>();
  (data?.related || []).forEach((r) => {
    const d = new Date(r.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric" });
    if (!trendMap.has(d)) trendMap.set(d, { date: d, positive: 0, neutral: 0, negative: 0 });
    if (r.sentiment === "positive" || r.sentiment === "negative" || r.sentiment === "neutral") {
      (trendMap.get(d) as any)[r.sentiment] += 1;
    }
  });
  const trendData = Array.from(trendMap.values()).reverse();

  return (
    <AppShell title="Ticker Sentiment" subtitle="Aggregated sentiment from your analyses and the Twitter financial corpus">
      {listLoading ? (
        <div className="grid gap-5 lg:grid-cols-[270px_1fr]">
          <Skeleton className="h-[460px] w-full" />
          <Skeleton className="h-[460px] w-full" />
        </div>
      ) : listError ? (
        <ErrorState message={listError} onRetry={reloadList} />
      ) : (
        <FadeIn className="grid gap-6 lg:grid-cols-[270px_1fr]">
          {/* Ticker Selector Rail */}
          <Card className="h-fit">
            <SectionTitle title="Ticker Index" subtitle={`${tickers.length} corpus cashtags`} />
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const clean = query.trim().toUpperCase().replace(/^\$/, "");
                if (clean) setSelected(clean);
              }}
              className="space-y-2"
            >
              <div className="relative">
                <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                <input
                  className="input pl-8 font-mono uppercase"
                  placeholder="AAPL, TSLA, NVDA…"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </div>
              <button type="submit" className="btn-primary w-full !py-1.5 text-xs">
                Lookup {query.trim() ? `$${query.trim().toUpperCase().replace(/^\$/, "")}` : "ticker"}
              </button>
            </form>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {QUICK_TICKERS.map((qt) => (
                <button
                  key={qt}
                  type="button"
                  onClick={() => {
                    setQuery(qt);
                    setSelected(qt);
                  }}
                  className={`rounded border px-2 py-0.5 font-mono text-[11px] transition-colors ${
                      selected === qt
                        ? "border-zinc-200 bg-white/[0.12] text-white"
                        : "border-white/[0.1] bg-navy-900 text-zinc-400 hover:text-white"
                  }`}
                >
                  ${qt}
                </button>
              ))}
            </div>

            <div className="mt-4 max-h-[360px] space-y-0.5 overflow-y-auto border-t border-white/[0.07] pt-3 pr-1">
              {filtered.length === 0 ? (
                <p className="py-5 text-center text-xs text-slate-500">No corpus cashtags match &ldquo;{query}&rdquo;.</p>
              ) : (
                filtered.map((t) => (
                  <button
                    key={t.ticker}
                    type="button"
                    onClick={() => {
                      setSelected(t.ticker);
                      setQuery(t.ticker);
                    }}
                    className={`flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left text-xs transition-colors ${
                      selected === t.ticker
                        ? "bg-white/[0.08] font-medium text-white"
                        : "text-slate-400 hover:bg-white/[0.03] hover:text-slate-200"
                    }`}
                  >
                    <span className="font-mono">${t.ticker}</span>
                    <span className="tabular font-mono text-[11px] text-slate-500">{t.mentions}</span>
                  </button>
                ))
              )}
            </div>
          </Card>

          {/* Ticker Detail */}
          <div className="space-y-5">
            {!selected && (
              <Card>
                <EmptyState
                  title="Select or search a ticker"
                  description="Choose a cashtag from the list or search symbols like AAPL, TSLA, NVDA, or MSFT to view sentiment metrics."
                  icon={<Hash className="h-6 w-6" />}
                />
              </Card>
            )}
            {loading && (
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                  {[...Array(5)].map((_, i) => (
                    <Skeleton key={i} className="h-20 w-full" />
                  ))}
                </div>
                <Skeleton className="h-64 w-full" />
              </div>
            )}
            {error && <ErrorState message={error} onRetry={reloadStock} />}

            {data && !loading && (
              <FadeIn className="space-y-6">
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
                  <Stat label="Your Analyses" value={data.user_posts} hint={`$${data.ticker}`} icon={<MessageSquare size={14} />} />
                  <Stat label="Bullish" value={data.user_sentiment["positive"] || 0} hint="Positive" icon={<TrendingUp size={14} />} accent="text-bull" />
                  <Stat label="Bearish" value={data.user_sentiment["negative"] || 0} hint="Negative" icon={<TrendingDown size={14} />} accent="text-bear" />
                  <Stat
                    label="Mean Conf."
                    value={data.average_confidence != null ? `${(data.average_confidence * 100).toFixed(1)}%` : "—"}
                    hint="Your analyses"
                    icon={<Gauge size={14} />}
                    accent="text-cyan-light"
                  />
                  <Stat label="Corpus Tweets" value={data.builtin_dataset_posts} hint="Reference" icon={<Hash size={14} />} />
                </div>

                {data.user_posts === 0 && data.builtin_dataset_posts === 0 ? (
                  <Card>
                    <EmptyState
                      title={`No sentiment data found for $${data.ticker}`}
                      description="Neither your saved analyses nor the training corpus contain mentions of this symbol yet."
                      action={
                        <Link href="/analyze" className="btn-primary text-xs">
                          Analyze a ${data.ticker} post
                        </Link>
                      }
                    />
                  </Card>
                ) : (
                  <>
                    <div className="grid gap-5 lg:grid-cols-2">
                      <Card>
                        <SectionTitle title={`$${data.ticker} sentiment distribution`} subtitle="Your analyses vs. labelled corpus" />
                        <StockComparisonBarChart data={chartData} height={225} />
                      </Card>

                      <Card>
                        <SectionTitle title="Modality & timeline" subtitle="Your ticker breakdown" />
                        {trendData.length >= 2 ? (
                          <SentimentTrendLineChart data={trendData} height={225} />
                        ) : modalityData.length > 0 ? (
                          <div className="space-y-3">
                            <p className="text-xs text-slate-400">
                              Modality mix across your {data.user_posts} analysis record(s) (timeline activates across 2+ days):
                            </p>
                            <div className="space-y-2">
                              {modalityData.map((m) => (
                                <div key={m.name} className="flex items-center justify-between rounded-lg border border-white/[0.08] bg-navy-900 px-3 py-2 text-xs">
                                  <span className="capitalize text-slate-300">{m.name}</span>
                                  <span className="tabular font-mono font-semibold text-white">{m.count}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        ) : (
                          <EmptyState
                            title="No personal analyses yet"
                            description="Corpus data is shown on the left; analyze a post with this ticker to track your own breakdown."
                          />
                        )}
                      </Card>
                    </div>

                    <Card>
                      <SectionTitle title="Your analyzed posts" subtitle={`Saved records tagged $${data.ticker}`} />
                      {data.related.length === 0 ? (
                        <EmptyState
                          title="No personal analyses for this ticker"
                          description="Run an analysis mentioning this cashtag to populate your feed."
                          action={
                            <Link href="/analyze" className="btn-primary text-xs">
                              Analyze ${data.ticker}
                            </Link>
                          }
                        />
                      ) : (
                        <ul className="divide-y divide-white/[0.06]">
                          {data.related.map((r) => (
                            <li key={r.id} className="flex items-center justify-between gap-3 py-2.5">
                              <div className="min-w-0 flex-1">
                                <Link href={`/history/${r.id}`} className="block truncate text-xs font-medium text-slate-200 hover:text-accent-light">
                                  {r.input_text || "(media upload)"}
                                </Link>
                                <p className="mt-0.5 text-[11px] text-slate-500">
                                  {fmtDate(r.created_at)} · {r.modality}
                                  {r.confidence != null ? ` · conf ${(Number(r.confidence) * 100).toFixed(1)}%` : ""}
                                </p>
                              </div>
                              <Badge tone={r.sentiment === "positive" ? "green" : r.sentiment === "negative" ? "red" : "slate"}>
                                {r.sentiment ?? "unclassified"}
                              </Badge>
                            </li>
                          ))}
                        </ul>
                      )}
                    </Card>

                    {data.builtin_samples && data.builtin_samples.length > 0 && (
                      <Card>
                        <SectionTitle title="Sample corpus mentions" subtitle="Labelled tweets from Twitter Financial News Sentiment" />
                        <ul className="divide-y divide-white/[0.06]">
                          {data.builtin_samples.map((s, idx) => (
                            <li key={idx} className="flex items-start justify-between gap-3 py-2.5 text-xs">
                              <span className="text-slate-300">{s.text}</span>
                              <Badge tone={s.label_str === "positive" ? "green" : s.label_str === "negative" ? "red" : "slate"}>
                                {s.label_str}
                              </Badge>
                            </li>
                          ))}
                        </ul>
                      </Card>
                    )}
                  </>
                )}

                <p className="text-[11px] text-slate-500">
                  FinSentinel does not connect to live market price feeds. Counts reflect expressed opinion in saved analyses and historical tweets.
                </p>
              </FadeIn>
            )}
          </div>
        </FadeIn>
      )}
    </AppShell>
  );
}

export default function StocksPage() {
  return (
    <RequireAuth>
      <Suspense fallback={<AppShell title="Ticker Sentiment"><Skeleton className="h-96 w-full" /></AppShell>}>
        <StocksInner />
      </Suspense>
    </RequireAuth>
  );
}
