"use client";
import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Clock, Cpu, GitCompare, Info, Trophy } from "lucide-react";
import { WorkspaceOrPublic } from "@/components/WorkspaceOrPublic";
import { ModelMetricsComparisonChart, ModelTrainTimeChart } from "@/components/Charts";
import { Badge, ErrorState, SectionTitle, Skeleton } from "@/components/ui";
import { EASE_OUT, FadeIn } from "@/components/Motion";
import { useCachedQuery } from "@/lib/cache";

type Result = {
  model: string;
  dataset: string;
  accuracy: number;
  precision_macro: number;
  recall_macro: number;
  f1_macro: number;
  train_time_s: number;
  inference_time_s: number;
  n_train: number;
  n_test: number;
  confusion_matrix: number[][];
  labels_order: string[];
  classification_report?: Record<string, { precision: number; recall: number; "f1-score": number; support: number }>;
};

type EvalData = {
  results: Result[];
  cross_domain: { experiment: string; model: string; accuracy: number; f1_macro: number }[];
  dataset_info: Record<string, { n: number; dist: Record<string, number>; source: string; license: string }>;
};

type ModelInfo = { best_model?: string; labels?: string[]; trained_on?: string; tfidf?: any };

const LABEL_COLORS: Record<string, string> = { negative: "#EF4444", neutral: "#94A3B8", positive: "#10B981" };

export default function ModelsPage() {
  const [dataset, setDataset] = useState<"twitter_financial_news" | "financial_phrasebank">("twitter_financial_news");
  const [selectedModel, setSelectedModel] = useState<string | null>(null);
  const [chartView, setChartView] = useState<"metrics" | "speed">("metrics");

  const {
    data,
    loading: resLoading,
    error: resError,
    reload: reloadRes,
  } = useCachedQuery<EvalData>("/api/models/results", { userScoped: false, staleMs: 5 * 60 * 1000 });

  const {
    data: info,
    loading: infoLoading,
  } = useCachedQuery<ModelInfo>("/api/models/info", { userScoped: false, staleMs: 5 * 60 * 1000 });

  const loading = resLoading || infoLoading;
  const rows = data?.results.filter((r) => r.dataset === dataset) ?? [];
  const best = rows.length ? rows.reduce((a, b) => (b.f1_macro > a.f1_macro ? b : a)) : null;
  const activeModel = rows.find((r) => r.model === (selectedModel ?? best?.model)) ?? null;

  const chartData = rows.map((r) => ({
    name: r.model
      .replace("Multinomial Naive Bayes", "Naive Bayes")
      .replace("Logistic Regression", "LogReg")
      .replace("Random Forest", "RandForest"),
    Accuracy: +(r.accuracy * 100).toFixed(2),
    "Macro F1": +(r.f1_macro * 100).toFixed(2),
    Precision: +(r.precision_macro * 100).toFixed(2),
    Recall: +(r.recall_macro * 100).toFixed(2),
  }));

  const timeData = rows.map((r) => ({
    name: r.model.replace("Multinomial Naive Bayes", "Naive Bayes"),
    seconds: r.train_time_s,
  }));

  return (
    <WorkspaceOrPublic
      title="Models & Benchmarks"
      subtitle="Active multimodal inference models, held-out evaluation metrics, and documented limits"
    >
      {loading ? (
        <div className="space-y-6">
          <Skeleton className="h-10 w-80" />
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      ) : resError ? (
        <ErrorState message={resError} onRetry={reloadRes} />
      ) : !data ? null : (
        <FadeIn className="space-y-8">
          {/* Active Multimodal Models Overview */}
          <section className="grid gap-4 border-b border-white/[0.08] pb-7 sm:grid-cols-2 lg:grid-cols-4">
            <div className="panel p-4">
              <p className="text-[10px] font-medium uppercase tracking-[0.06em] text-zinc-400">Text Sentiment (Phase 3A)</p>
              <p className="mt-1 text-sm font-semibold text-white">LinearSVC (Balanced, C=1.0)</p>
              <p className="mt-1 font-mono text-xs text-emerald-300">78.62% Acc · 77.15% Macro-F1</p>
              <p className="mt-2 text-[11px] leading-relaxed text-zinc-400">
                Trained on 34,554 clean records across 5 financial corpora. Outputs uncalibrated decision margins (`confidence: null`).
              </p>
            </div>
            <div className="panel p-4">
              <p className="text-[10px] font-medium uppercase tracking-[0.06em] text-zinc-400">Investor Emotion (Phase 3B)</p>
              <p className="mt-1 text-sm font-semibold text-white">Logistic Regression (12-Class)</p>
              <p className="mt-1 font-mono text-xs text-cyan-light">39.10% Acc · 38.26% Macro-F1</p>
              <p className="mt-2 text-[11px] leading-relaxed text-zinc-400">
                StockEmotions (10,000 posts) preserving Unicode emojis separately (+16.83 pts over no-emoji ablation).
              </p>
            </div>
            <div className="panel p-4">
              <p className="text-[10px] font-medium uppercase tracking-[0.06em] text-zinc-400">Voice Emotion (Phase 3C)</p>
              <p className="mt-1 text-sm font-semibold text-white">SVM-RBF (242 DSP Features)</p>
              <p className="mt-1 font-mono text-xs text-sky-300">57.72% Acc · 57.68% Macro-F1</p>
              <p className="mt-2 text-[11px] leading-relaxed text-zinc-400">
                Speaker-disjoint RAVDESS + CREMA-D (8,497 clips). General human voice emotion only — never market polarity.
              </p>
            </div>
            <div className="panel p-4">
              <p className="text-[10px] font-medium uppercase tracking-[0.06em] text-zinc-400">Visual &amp; Video OCR (Phase 3D)</p>
              <p className="mt-1 text-sm font-semibold text-white">RapidOCR (ONNX) + Phase 3A/3B</p>
              <p className="mt-1 font-mono text-xs text-amber-300">Exploratory · No Visual Model</p>
              <p className="mt-2 text-[11px] leading-relaxed text-zinc-400">
                Classifies extracted image/keyframe text only; textless memes and video containers without text return honest no-text states.
              </p>
            </div>
          </section>

          {/* Dataset Switcher */}
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/[0.08] pb-4">
            <div className="inline-flex rounded border border-white/[0.1] bg-navy-900 p-0.5">
              {(["twitter_financial_news", "financial_phrasebank"] as const).map((d) => {
                const active = dataset === d;
                return (
                  <button
                    key={d}
                    type="button"
                    onClick={() => {
                      setDataset(d);
                      setSelectedModel(null);
                    }}
                    className={`rounded-sm px-3.5 py-1.5 text-xs font-medium transition-colors ${
                      active ? "bg-zinc-100 text-zinc-950" : "text-zinc-400 hover:text-zinc-200"
                    }`}
                  >
                    {d === "twitter_financial_news"
                      ? `Twitter Financial News (${data.dataset_info[d]?.n.toLocaleString()})`
                      : `Financial PhraseBank (${data.dataset_info[d]?.n.toLocaleString()})`}
                  </button>
                );
              })}
            </div>
            {info?.best_model && (
              <span className="flex items-center gap-1.5 text-xs text-zinc-400">
                <Cpu size={14} className="text-zinc-300" /> Active text model:{" "}
                <strong className="text-white">{info.best_model}</strong>
              </span>
            )}
          </div>

          <AnimatePresence mode="wait">
            <motion.div
              key={dataset}
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.16, ease: EASE_OUT }}
              className="space-y-8"
            >
              {best && (
                <div className="grid items-center gap-6 border-b border-white/[0.08] pb-6 lg:grid-cols-[1.2fr_1fr]">
                  <div className="flex items-center gap-3.5">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-bull/30 bg-bull/10 text-bull">
                      <Trophy size={18} />
                    </div>
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                        Top Macro-F1 Classifier · {best.n_train.toLocaleString()} train / {best.n_test.toLocaleString()} test
                      </p>
                      <p className="text-xl font-semibold text-white">{best.model}</p>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                    {[
                      ["Accuracy", best.accuracy],
                      ["Macro F1", best.f1_macro],
                      ["Precision", best.precision_macro],
                      ["Recall", best.recall_macro],
                    ].map(([label, val]: any) => (
                      <div key={label} className="border-l border-white/[0.1] pl-3">
                        <p className="text-[10px] uppercase tracking-wider text-slate-500">{label}</p>
                        <p className="tabular mt-0.5 font-mono text-lg font-semibold text-white">
                          {(val * 100).toFixed(2)}%
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Structured Evaluation Table */}
              <div>
                <SectionTitle
                  title="Classifier comparison"
                  subtitle="Select any row to inspect its confusion matrix and per-class report below"
                />
                <div className="overflow-x-auto border-y border-white/[0.08]">
                  <table className="w-full min-w-[820px]">
                    <thead>
                      <tr className="border-b border-white/[0.08] text-[11px] uppercase tracking-wider text-slate-400">
                        <th className="th">Classifier</th>
                        <th className="th">Accuracy</th>
                        <th className="th">Macro Precision</th>
                        <th className="th">Macro Recall</th>
                        <th className="th">Macro F1</th>
                        <th className="th">Train Time</th>
                        <th className="th">Test Inference</th>
                        <th className="th text-right">Matrix</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.06]">
                      {rows.map((r) => {
                        const selected = activeModel?.model === r.model;
                        return (
                          <tr
                            key={r.model}
                            onClick={() => setSelectedModel(r.model)}
                            className={`cursor-pointer transition-colors hover:bg-white/[0.03] ${
                              selected ? "bg-white/[0.06]" : ""
                            }`}
                          >
                            <td className="td font-medium text-white">
                              <span className="flex items-center gap-2">
                                {r.model}
                                {r.model === best?.model && <Badge tone="green">Best F1</Badge>}
                              </span>
                            </td>
                            <td className="tabular td font-mono text-xs">{(r.accuracy * 100).toFixed(2)}%</td>
                            <td className="tabular td font-mono text-xs">{(r.precision_macro * 100).toFixed(2)}%</td>
                            <td className="tabular td font-mono text-xs">{(r.recall_macro * 100).toFixed(2)}%</td>
                            <td className="tabular td font-mono text-xs font-semibold text-white">
                              {(r.f1_macro * 100).toFixed(2)}%
                            </td>
                            <td className="tabular td font-mono text-xs text-slate-400">
                              {r.train_time_s < 0.01 ? "<0.01s" : `${r.train_time_s.toFixed(2)}s`}
                            </td>
                            <td className="tabular td font-mono text-xs text-slate-400">
                              {(r.inference_time_s * 1000).toFixed(2)}ms
                            </td>
                            <td className="td text-right">
                              <span className="text-xs font-medium text-zinc-200">
                                {selected ? "Active" : "Inspect"}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Single Focused Chart Panel with View Toggle */}
              <div>
                <SectionTitle
                  title={chartView === "metrics" ? "Performance comparison (%)" : "CPU training duration (seconds)"}
                  subtitle={
                    chartView === "metrics"
                      ? "Accuracy, Macro F1, Precision, and Recall across classifiers"
                      : "Fit time per classifier on identical TF-IDF matrices"
                  }
                  action={
                    <div className="inline-flex rounded border border-white/[0.1] bg-navy-900 p-0.5 text-[11px]">
                      <button
                        type="button"
                        onClick={() => setChartView("metrics")}
                        className={`rounded-sm px-2.5 py-1 font-medium transition-colors ${
                          chartView === "metrics" ? "bg-zinc-100 text-zinc-950" : "text-zinc-400 hover:text-zinc-200"
                        }`}
                      >
                        Metrics
                      </button>
                      <button
                        type="button"
                        onClick={() => setChartView("speed")}
                        className={`rounded-sm px-2.5 py-1 font-medium transition-colors ${
                          chartView === "speed" ? "bg-zinc-100 text-zinc-950" : "text-zinc-400 hover:text-zinc-200"
                        }`}
                      >
                        Training Speed
                      </button>
                    </div>
                  }
                />
                <div className="rounded-xl border border-white/[0.08] bg-surface p-4">
                  {chartView === "metrics" ? (
                    <ModelMetricsComparisonChart data={chartData} height={265} />
                  ) : (
                    <>
                      <ModelTrainTimeChart data={timeData} height={240} />
                      <p className="mt-2 flex items-center gap-1.5 text-[11px] text-slate-400">
                        <Clock size={12} /> Linear SVM trains in under 0.15s while delivering the highest Macro-F1.
                      </p>
                    </>
                  )}
                </div>
              </div>

              {/* Confusion Matrix & Classification Report */}
              {activeModel && (
                <div className="grid gap-8 border-t border-white/[0.08] pt-8 lg:grid-cols-2">
                  <div>
                    <SectionTitle
                      title={`Confusion matrix — ${activeModel.model}`}
                      subtitle="Rows = true class · Columns = predicted class"
                    />
                    <div className="overflow-x-auto">
                      <table className="border-separate border-spacing-1.5">
                        <thead>
                          <tr>
                            <th className="px-2 py-1 text-[10px] uppercase text-slate-500">True ↓ / Pred →</th>
                            {activeModel.labels_order.map((l) => (
                              <th key={l} className="px-3 py-1 text-[11px] font-semibold uppercase" style={{ color: LABEL_COLORS[l] }}>
                                {l}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {activeModel.confusion_matrix.map((row, i) => {
                            const rowSum = row.reduce((a, b) => a + b, 0) || 1;
                            return (
                              <tr key={i}>
                                <td className="px-2 py-1 text-[11px] font-semibold uppercase" style={{ color: LABEL_COLORS[activeModel.labels_order[i]] }}>
                                  {activeModel.labels_order[i]}
                                </td>
                                {row.map((v, j) => {
                                  const intensity = v / rowSum;
                                  return (
                                    <td
                                      key={j}
                                      className="tabular rounded-md px-4 py-2.5 text-center font-mono text-xs text-white"
                                      style={{
                                        backgroundColor:
                                          i === j
                                            ? `rgba(16,185,129,${0.14 + intensity * 0.48})`
                                            : `rgba(239,68,68,${0.06 + intensity * 0.42})`,
                                        minWidth: 76,
                                      }}
                                    >
                                      {v.toLocaleString()}
                                    </td>
                                  );
                                })}
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                    <p className="mt-3 flex items-start gap-1.5 text-[11px] text-slate-400">
                      <Info size={13} className="mt-0.5 shrink-0" /> Macro-F1 treats Bearish, Neutral, and Bullish equally despite the 64.9% Neutral skew.
                    </p>
                  </div>

                  <div>
                    <SectionTitle
                      title={`Classification report — ${activeModel.model}`}
                      subtitle="Per-class precision, recall, F1-score, and support"
                    />
                    {activeModel.classification_report ? (
                      <div className="overflow-x-auto border-y border-white/[0.08]">
                        <table className="w-full text-left text-xs">
                          <thead>
                            <tr className="border-b border-white/[0.08] text-[11px] uppercase text-slate-400">
                              <th className="py-2.5">Class</th>
                              <th className="py-2.5 text-right">Precision</th>
                              <th className="py-2.5 text-right">Recall</th>
                              <th className="py-2.5 text-right">F1-Score</th>
                              <th className="py-2.5 text-right">Support</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-white/[0.06]">
                            {["negative", "neutral", "positive", "macro avg", "weighted avg"].map((cls) => {
                              const row = activeModel.classification_report?.[cls];
                              if (!row) return null;
                              return (
                                <tr key={cls}>
                                  <td className="py-2.5 font-medium capitalize text-slate-200">{cls}</td>
                                  <td className="tabular py-2.5 text-right font-mono text-slate-300">{(row.precision * 100).toFixed(2)}%</td>
                                  <td className="tabular py-2.5 text-right font-mono text-slate-300">{(row.recall * 100).toFixed(2)}%</td>
                                  <td className="tabular py-2.5 text-right font-mono font-semibold text-white">{(row["f1-score"] * 100).toFixed(2)}%</td>
                                  <td className="tabular py-2.5 text-right font-mono text-slate-400">{row.support}</td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="text-xs text-slate-400">Classification report unavailable.</p>
                    )}
                  </div>
                </div>
              )}

              {/* Cross-domain transfer */}
              <div className="border-t border-white/[0.08] pt-8">
                <SectionTitle
                  title="Cross-domain generalization"
                  subtitle="Train on tweets, evaluate on formal news sentences (and reverse) using Logistic Regression"
                />
                <div className="grid gap-6 sm:grid-cols-2">
                  {data.cross_domain.map((c) => (
                    <div key={c.experiment} className="border-l border-white/[0.15] pl-4">
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-200">
                        {c.experiment === "train_twitter_test_phrasebank" ? "Twitter → Financial PhraseBank" : "Financial PhraseBank → Twitter"}
                      </p>
                      <div className="mt-2 flex gap-8">
                        <div>
                          <p className="text-[10px] uppercase text-slate-500">Accuracy</p>
                          <p className="tabular font-mono text-lg font-semibold text-white">{(c.accuracy * 100).toFixed(2)}%</p>
                        </div>
                        <div>
                          <p className="text-[10px] uppercase text-slate-500">Macro F1</p>
                          <p className="tabular font-mono text-lg font-semibold text-zinc-100">{(c.f1_macro * 100).toFixed(2)}%</p>
                        </div>
                      </div>
                      <p className="mt-1.5 text-xs text-slate-400">
                        Quantifies lexical domain shift between social tweets and formal financial news.
                      </p>
                    </div>
                  ))}
                </div>
                <p className="mt-4 flex items-start gap-1.5 text-[11px] text-slate-500">
                  <GitCompare size={13} className="mt-0.5 shrink-0" />
                  Metrics are served directly from evaluation_results.json (stratified 80:20 split, seed 42, TF-IDF 1–2 grams).
                </p>
              </div>
            </motion.div>
          </AnimatePresence>
        </FadeIn>
      )}
    </WorkspaceOrPublic>
  );
}
