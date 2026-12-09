"use client";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { motion, AnimatePresence } from "framer-motion";
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  ChevronDown,
  Image as ImageIcon,
  Info,
  Layers,
  Mic,
  ScanSearch,
  Trash2,
  Type,
  Upload,
  Video,
  X,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Badge, Card, ErrorState, ProgressBar, SectionTitle } from "@/components/ui";
import { EASE_OUT, FadeIn } from "@/components/Motion";
import { useToast } from "@/components/Toast";
import { RequireAuth } from "@/lib/auth";
import { apiPost, apiUploadWithProgress, fmtFullDate, sentimentColor } from "@/lib/api";
import { invalidateCache, useCachedQuery } from "@/lib/cache";

type Tab = "text" | "image" | "audio" | "video";

const TABS: { id: Tab; label: string; icon: any }[] = [
  { id: "text", label: "Text & Reactions", icon: Type },
  { id: "image", label: "Image / OCR", icon: ImageIcon },
  { id: "audio", label: "Audio / Voice", icon: Mic },
  { id: "video", label: "Video / Reel", icon: Video },
];

const REACTIONS = ["like", "love", "angry", "sad", "laugh", "surprise", "fire", "thumbs_up", "thumbs_down"];
const MAX_UPLOAD_BYTES = 50 * 1024 * 1024;
const ALLOWED_EXT: Record<Exclude<Tab, "text">, string[]> = {
  image: [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"],
  audio: [".wav", ".mp3", ".m4a", ".ogg", ".flac"],
  video: [".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".wmv", ".flv"],
};

const SAMPLES = [
  { label: "Bullish earnings", text: "Apple reported stronger-than-expected earnings and increased its revenue guidance.", ticker: "AAPL" },
  { label: "Cashtag rally", text: "$NVDA breaks out after data-center revenue beat and raised Q4 outlook 🚀", ticker: "NVDA" },
  { label: "Bearish miss", text: "$TSLA deliveries missed consensus estimates and management trimmed margin guidance.", ticker: "TSLA" },
];

function AnalyzeInner() {
  const params = useSearchParams();
  const { notify } = useToast();
  const initialTab = (params.get("tab") as Tab) || "text";
  const [tab, setTab] = useState<Tab>(["text", "image", "audio", "video"].includes(initialTab) ? initialTab : "text");

  const [text, setText] = useState("");
  const [ticker, setTicker] = useState("");
  const [platform, setPlatform] = useState("");
  const [modelName, setModelName] = useState("");
  const [reactions, setReactions] = useState<Record<string, number>>({});
  const [showAdvanced, setShowAdvanced] = useState(false);

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [manualTranscript, setManualTranscript] = useState("");

  const [busy, setBusy] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [stage, setStage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const { data: modelInfo } = useCachedQuery<{ available_models?: string[]; best_model?: string }>("/api/models/info", {
    userScoped: false,
    staleMs: 5 * 60 * 1000,
  });

  const { data: health } = useCachedQuery<{
    ocr_available?: boolean;
    whisper_available?: boolean;
    stt_engine?: string | null;
    ffmpeg_available?: boolean;
    ffmpeg_source?: string | null;
  }>("/api/health", { userScoped: false, staleMs: 60 * 1000 });

  const availableModels = modelInfo?.available_models || [];
  useEffect(() => {
    if (!modelName && modelInfo?.best_model) {
      setModelName(modelInfo.best_model);
    }
  }, [modelInfo, modelName]);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const accept =
    tab === "image"
      ? ".jpg,.jpeg,.png,.gif,.bmp,.webp"
      : tab === "audio"
      ? ".wav,.mp3,.m4a,.ogg,.flac"
      : tab === "video"
      ? ".mp4,.mov,.avi,.mkv,.webm,.m4v,.wmv,.flv"
      : "";

  function clearFile() {
    setFile(null);
    if (inputRef.current) inputRef.current.value = "";
  }

  function resetAll() {
    setResult(null);
    setError(null);
    setUploadPct(0);
    clearFile();
    setManualTranscript("");
  }

  function onSelectFile(selected: File | null) {
    setError(null);
    if (!selected || tab === "text") return;
    const ext = "." + (selected.name.split(".").pop() || "").toLowerCase();
    if (!ALLOWED_EXT[tab].includes(ext)) {
      setError(`Unsupported ${tab} file extension '${ext}'. Allowed: ${ALLOWED_EXT[tab].join(", ")}`);
      clearFile();
      return;
    }
    if (selected.size > MAX_UPLOAD_BYTES) {
      setError(`File size (${(selected.size / (1024 * 1024)).toFixed(1)} MB) exceeds the 50 MB limit.`);
      clearFile();
      return;
    }
    if (selected.size === 0) {
      setError("The selected file is empty (0 bytes).");
      clearFile();
      return;
    }
    setFile(selected);
  }

  async function run() {
    setError(null);
    setResult(null);
    setBusy(true);
    setUploadPct(0);
    try {
      if (tab === "text") {
        if (text.trim().length < 3) {
          throw new Error("Please enter at least 3 characters of financial text.");
        }
        setStage("Preprocessing text, extracting tickers, scoring with TF-IDF classifier…");
        const cleanedReactions = Object.fromEntries(Object.entries(reactions).filter(([, v]) => v > 0));
        const r = await apiPost("/api/analyze/text", {
          text,
          ticker: ticker.trim() || null,
          platform: platform || null,
          reactions: cleanedReactions,
          model_name: modelName || null,
        });
        setResult({ kind: "text", data: r });
        invalidateCache(["/api/dashboard/stats", "/api/analyses", "/api/stocks"]);
        notify("Text analysis saved to history.", "success");
      } else {
        if (!file) throw new Error(`Please select a ${tab} file to analyze.`);
        const form = new FormData();
        form.append("file", file);
        if (ticker.trim()) form.append("ticker", ticker.trim());
        if (platform) form.append("platform", platform);
        if (tab === "image") {
          setStage("Uploading image, running RapidOCR text extraction, classifying…");
        } else {
          if (manualTranscript.trim()) form.append("manual_transcript", manualTranscript.trim());
          setStage(tab === "audio" ? "Uploading audio and classifying transcript…" : "Uploading video, sampling frames, extracting audio & OCR…");
        }
        const r = await apiUploadWithProgress(`/api/analyze/${tab}`, form, (pct) => setUploadPct(pct));
        setResult({ kind: tab, data: r });
        invalidateCache(["/api/dashboard/stats", "/api/analyses", "/api/stocks"]);
        notify(`${tab[0].toUpperCase() + tab.slice(1)} analysis completed.`, "success");
      }
    } catch (e: any) {
      setError(e?.message || "Analysis failed. No fabricated result was produced.");
    } finally {
      setBusy(false);
      setStage("");
    }
  }

  const fusion = result?.data?.fusion ?? null;
  const overallSentiment = fusion?.overall_sentiment ?? result?.data?.sentiment?.sentiment ?? null;
  const perModality: { modality: string; sentiment: string; confidence: number | null }[] =
    result?.data?.modality_results ?? [];
  const activeReactionCount = Object.values(reactions).reduce((acc, v) => acc + (v || 0), 0);

  return (
    <AppShell
      title="Multimodal Analyzer"
      subtitle="Analyze text, chart images, audio, and video clips with confidence-aware fusion"
    >
      <FadeIn className="grid gap-8 lg:grid-cols-[1.02fr_1fr]">
        {/* Input Composer */}
        <div className="space-y-4">
          <div role="tablist" aria-label="Content modality" className="grid grid-cols-2 gap-1 rounded-xl border border-white/[0.1] bg-navy-900 p-1 sm:grid-cols-4">
            {TABS.map(({ id, label, icon: Icon }) => {
              const active = tab === id;
              return (
                <button
                  key={id}
                  role="tab"
                  aria-selected={active}
                  type="button"
                  onClick={() => {
                    setTab(id);
                    resetAll();
                  }}
                  className={`relative z-10 flex items-center justify-center gap-1.5 rounded-lg px-2 py-2 text-xs font-medium transition-colors ${
                    active ? "bg-accent text-white" : "text-slate-400 hover:text-white"
                  }`}
                >
                  <Icon size={14} />
                  <span className="truncate">{label.split(" / ")[0]}</span>
                </button>
              );
            })}
          </div>

          <Card>
            <SectionTitle
              title={TABS.find((t) => t.id === tab)?.label || "Input"}
              subtitle={tab === "text" ? "Enter financial post, headline, or social commentary" : `Upload ${tab} file (max 50 MB)`}
              action={
                tab === "text" && (
                  <div className="flex flex-wrap gap-1.5">
                    {SAMPLES.map((s) => (
                      <button
                        key={s.label}
                        type="button"
                        onClick={() => {
                          setText(s.text);
                          setTicker(s.ticker);
                          setError(null);
                        }}
                        className="rounded-md border border-white/[0.1] bg-navy-900 px-2.5 py-1 text-[11px] text-slate-300 transition-colors hover:border-accent/50 hover:text-white"
                      >
                        {s.label}
                      </button>
                    ))}
                  </div>
                )
              }
            />

            {tab === "text" ? (
              <div className="space-y-4">
                <div>
                  <label className="label" htmlFor="post-input">
                    Financial text
                  </label>
                  <textarea
                    id="post-input"
                    rows={5}
                    className="input resize-y"
                    placeholder="Apple reported stronger-than-expected earnings and increased its revenue guidance."
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                  />
                  <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500">
                    <span className="tabular font-mono">{text.length} chars</span>
                    <span>Cashtags like $AAPL are extracted automatically</span>
                  </div>
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <div
                  onClick={() => inputRef.current?.click()}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") inputRef.current?.click();
                  }}
                  role="button"
                  tabIndex={0}
                  className="flex cursor-pointer flex-col items-center gap-2 rounded-xl border border-dashed border-white/[0.15] bg-navy-900/60 px-4 py-8 text-center transition-colors hover:border-accent/50 hover:bg-white/[0.02]"
                >
                  <Upload size={19} className="text-accent-light" />
                  <p className="text-sm font-medium text-slate-200">
                    {file ? file.name : `Select a ${tab} file`}
                  </p>
                  <p className="text-[11px] text-slate-500">
                    Allowed: {ALLOWED_EXT[tab].join(", ")} · Max 50 MB
                  </p>
                </div>
                <input
                  ref={inputRef}
                  type="file"
                  accept={accept}
                  className="hidden"
                  onChange={(e) => onSelectFile(e.target.files?.[0] || null)}
                />

                {file && (
                  <div className="rounded-lg border border-white/[0.1] bg-navy-900 p-3">
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="truncate font-medium text-slate-200">
                        {file.name}{" "}
                        <span className="font-mono text-[11px] text-slate-500">
                          ({(file.size / 1024).toFixed(1)} KB)
                        </span>
                      </span>
                      <button
                        type="button"
                        onClick={clearFile}
                        className="inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] text-slate-400 hover:bg-bear/10 hover:text-red-300"
                      >
                        <Trash2 size={12} /> Remove
                      </button>
                    </div>
                    {previewUrl && tab === "image" && (
                      <img src={previewUrl} alt="Selected upload preview" className="mt-2.5 max-h-48 w-full rounded bg-canvas object-contain" />
                    )}
                    {previewUrl && tab === "audio" && <audio controls src={previewUrl} className="mt-2.5 w-full" />}
                    {previewUrl && tab === "video" && (
                      <video controls src={previewUrl} className="mt-2.5 max-h-48 w-full rounded bg-canvas" />
                    )}
                  </div>
                )}

                    {(tab === "audio" || tab === "video") && (
                  <div>
                    <label className="label" htmlFor="manual-transcript">
                      Manual transcript{" "}
                      <span className="normal-case text-slate-500">
                        ({health?.whisper_available
                          ? `optional override — ${health.stt_engine || "Whisper"} active`
                          : "recommended — Whisper not installed"})
                      </span>
                    </label>
                    <textarea
                      id="manual-transcript"
                      rows={3}
                      className="input resize-y"
                      placeholder="Enter spoken financial commentary from the clip…"
                      value={manualTranscript}
                      onChange={(e) => setManualTranscript(e.target.value)}
                    />
                  </div>
                )}
              </div>
            )}

            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="ticker-meta">
                  Ticker symbol <span className="normal-case text-slate-500">(optional)</span>
                </label>
                <input
                  id="ticker-meta"
                  className="input font-mono uppercase"
                  placeholder="AAPL"
                  value={ticker}
                  onChange={(e) => setTicker(e.target.value)}
                />
              </div>
              <div>
                <label className="label" htmlFor="platform-meta">
                  Source / Platform <span className="normal-case text-slate-500">(optional)</span>
                </label>
                <select id="platform-meta" className="input" value={platform} onChange={(e) => setPlatform(e.target.value)}>
                  <option value="">Not specified</option>
                  {["X / Twitter", "Reddit", "StockTwits", "YouTube", "Earnings Call", "News / Press", "WhatsApp", "Other"].map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {tab === "text" && (
              <div className="mt-4 border-t border-white/[0.07] pt-3">
                <button
                  type="button"
                  onClick={() => setShowAdvanced((v) => !v)}
                  className="flex w-full items-center justify-between text-xs font-medium text-slate-300 hover:text-white"
                >
                  <span>
                    Optional: Classifier &amp; reaction counts
                    {activeReactionCount > 0 ? ` (${activeReactionCount} reactions)` : ""}
                  </span>
                  <ChevronDown size={15} className={`transition-transform duration-150 ${showAdvanced ? "rotate-180" : ""}`} />
                </button>

                {showAdvanced && (
                  <div className="mt-3 space-y-4">
                    {availableModels.length > 0 && (
                      <div>
                        <label className="label" htmlFor="model-select">
                          Classifier
                        </label>
                        <select
                          id="model-select"
                          className="input"
                          value={modelName}
                          onChange={(e) => setModelName(e.target.value)}
                        >
                          {availableModels.map((m) => (
                            <option key={m} value={m}>
                              {m}
                            </option>
                          ))}
                        </select>
                      </div>
                    )}

                    <div>
                      <p className="label">
                        Reaction counters{" "}
                        <span className="normal-case text-slate-500">(engagement &amp; emotion axis only)</span>
                      </p>
                      <div className="grid grid-cols-3 gap-2">
                        {REACTIONS.map((r) => (
                          <div key={r} className="flex items-center justify-between gap-1.5 rounded-lg border border-white/[0.08] bg-navy-900 px-2.5 py-1.5">
                            <label htmlFor={`rx-${r}`} className="truncate text-[11px] capitalize text-slate-400">
                              {r.replace("_", " ")}
                            </label>
                            <input
                              id={`rx-${r}`}
                              type="number"
                              min={0}
                              value={reactions[r] ?? ""}
                              onChange={(e) =>
                                setReactions({ ...reactions, [r]: Math.max(0, parseInt(e.target.value || "0", 10) || 0) })
                              }
                              className="tabular w-12 rounded border border-white/[0.1] bg-canvas px-1.5 py-0.5 text-right font-mono text-[11px] text-slate-200 outline-none focus:border-accent"
                              placeholder="0"
                            />
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}

            <div className="mt-5 flex items-center gap-2">
              <button type="button" onClick={run} disabled={busy} className="btn-primary flex-1 py-2.5">
                {busy ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/35 border-t-white" />
                    <span>{tab !== "text" && uploadPct > 0 && uploadPct < 100 ? `Uploading (${uploadPct}%)…` : "Analyzing…"}</span>
                  </>
                ) : (
                  <>
                    <ScanSearch size={15} /> Analyze content
                  </>
                )}
              </button>
              {(result || file || text || manualTranscript) && (
                <button
                  type="button"
                  onClick={() => {
                    resetAll();
                    setText("");
                    setTicker("");
                    setPlatform("");
                    setReactions({});
                  }}
                  className="btn-ghost"
                  aria-label="Clear form"
                >
                  <X size={15} /> Clear
                </button>
              )}
            </div>

            {busy && tab !== "text" && uploadPct > 0 && (
              <div className="mt-3">
                <ProgressBar value={uploadPct} color="#3B82F6" />
              </div>
            )}
            {busy && stage && <p className="mt-2 text-center text-[11px] text-slate-400">{stage}</p>}
          </Card>

          <p className="text-[11px] text-slate-500">
            Processors: OCR {health?.ocr_available ? "active" : "unavailable"} · ffmpeg{" "}
            {health?.ffmpeg_available ? `active (${health.ffmpeg_source || "ready"})` : "unavailable"} · STT{" "}
            {health?.whisper_available ? (health.stt_engine || "active") : "manual transcript fallback"}
          </p>
        </div>

        {/* Report Output Panel */}
        <div className="space-y-5">
          {error && <ErrorState message={error} onRetry={run} />}

          {!result && !error && (
            <div className="flex min-h-[420px] flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-white/[0.1] bg-white/[0.01] p-8 text-center">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-white/[0.1] bg-surface text-slate-400">
                <Layers size={18} />
              </div>
              <p className="text-sm font-semibold text-white">Analysis output appears here</p>
              <p className="max-w-sm text-xs leading-relaxed text-slate-400">
                Submit text or media to view predicted sentiment, confidence, class probabilities, matched TF-IDF terms,
                and fusion breakdown.
              </p>
            </div>
          )}

          <AnimatePresence>
            {result && (
              <motion.div
                key={result.data.id || "result"}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.22, ease: EASE_OUT }}
                className="space-y-5"
              >
                {/* Summary Header */}
                <Card>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                        Combined Financial Sentiment
                      </p>
                      <p className="mt-1 text-3xl font-semibold capitalize" style={{ color: sentimentColor(overallSentiment) }}>
                        {overallSentiment ?? "Unclassified"}
                      </p>
                      <p className="mt-1 font-mono text-[11px] text-slate-500">
                        {fmtFullDate(result.data.created_at)} · ID {result.data.id?.slice(0, 8)}
                      </p>
                    </div>
                    <div className="flex flex-col items-end gap-1.5">
                      <Badge tone={result.data.status === "completed" ? "green" : "amber"}>
                        {result.data.status === "completed" ? <CheckCircle2 size={11} /> : <AlertTriangle size={11} />}
                        {result.data.status}
                      </Badge>
                      {result.data.id && (
                        <Link href={`/history/${result.data.id}`} className="inline-flex items-center gap-1 text-[11px] text-accent-light hover:underline">
                          Open full record <ArrowUpRight size={12} />
                        </Link>
                      )}
                    </div>
                  </div>

                  {fusion && (
                    <div className="mt-4 space-y-2.5 border-t border-white/[0.07] pt-4">
                      <div className="flex items-center justify-between text-xs text-slate-300">
                        <span>Overall confidence</span>
                        <span className="tabular font-mono font-semibold text-white">
                          {fusion.overall_confidence != null ? `${(fusion.overall_confidence * 100).toFixed(1)}%` : "—"}
                        </span>
                      </div>
                      <ProgressBar value={(fusion.overall_confidence ?? 0) * 100} color={sentimentColor(overallSentiment)} />
                      {fusion.contributors?.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]">
                          <span className="text-slate-400">Contributing modalities:</span>
                          {fusion.contributors.map((c: string) => (
                            <Badge key={c} tone="blue">
                              {c.replace(/_/g, " ")}
                            </Badge>
                          ))}
                        </div>
                      )}
                      {fusion.weighted_scores && Object.keys(fusion.weighted_scores).length > 0 && (
                        <div className="grid grid-cols-3 gap-3 pt-1.5">
                          {Object.entries(fusion.weighted_scores).map(([k, v]: any) => (
                            <div key={k} className="border-l border-white/[0.1] pl-2.5">
                              <p className="text-[10px] uppercase text-slate-500">{k}</p>
                              <p className="tabular font-mono text-xs font-semibold" style={{ color: sentimentColor(k) }}>
                                {(v * 100).toFixed(1)}%
                              </p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {fusion?.disagreement && fusion?.disagreement_note && (
                    <div className="mt-3 rounded-lg border border-amber-400/30 bg-amber-400/10 px-3 py-2 text-xs text-amber-200">
                      <strong className="font-semibold">Modality disagreement:</strong> {fusion.disagreement_note}
                    </div>
                  )}

                  {Array.isArray(result.data.warnings) && result.data.warnings.length > 0 && (
                    <div className="mt-3 space-y-1 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2 text-[11px] text-amber-200/90">
                      <p className="font-semibold text-amber-300">Processing warnings</p>
                      <ul className="list-inside list-disc space-y-0.5">
                        {result.data.warnings.map((w: string, idx: number) => (
                          <li key={idx}>{w}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <p className="mt-3 text-xs leading-relaxed text-slate-400">{result.data.explanation || fusion?.explanation}</p>
                </Card>

                {/* Modality Contributions */}
                <div>
                  <SectionTitle
                    title="Modality Contributions"
                    subtitle={perModality.length ? `${perModality.length} active prediction(s)` : "No modality produced a sentiment score"}
                  />
                  {perModality.length === 0 ? (
                    <div className="rounded-lg border border-amber-400/25 bg-amber-400/5 px-3.5 py-2.5 text-xs text-amber-200/90">
                      {result.data.audio_analysis?.failure_reason
                        ? `Audio unavailable: ${result.data.audio_analysis.failure_reason} `
                        : "No readable text or transcript was detected, so no financial sentiment is claimed. "}
                      Unavailable modalities are excluded rather than scored neutral.
                    </div>
                  ) : (
                    <div className="space-y-2.5">
                      {perModality.map((m, i) => (
                        <div key={i} className="rounded-lg border border-white/[0.08] bg-surface p-3">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-medium capitalize text-slate-200">{m.modality.replace(/_/g, " ")}</span>
                            <span className="font-semibold capitalize" style={{ color: sentimentColor(m.sentiment) }}>
                              {m.sentiment}
                            </span>
                          </div>
                          <div className="mt-2 flex items-center gap-2.5">
                            <ProgressBar value={(m.confidence ?? 0) * 100} color={sentimentColor(m.sentiment)} />
                            <span className="tabular w-12 text-right font-mono text-[11px] text-slate-300">
                              {m.confidence != null ? `${(m.confidence * 100).toFixed(1)}%` : "—"}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Extracted Content & Model Signals */}
                <Card>
                  <SectionTitle title="Extracted Content & Signals" subtitle="Actual inputs, tokens, and model metadata" />
                  <div className="space-y-4">
                    {result.kind === "text" && (
                      <>
                        <div>
                          <p className="label">Input text</p>
                          <p className="rounded-lg bg-navy-900 p-3 text-xs leading-relaxed text-slate-200">
                            {result.data.input_text}
                          </p>
                        </div>
                        <div>
                          <p className="label">Preprocessed tokens</p>
                          <p className="rounded-lg bg-navy-900 p-2.5 font-mono text-[11px] text-slate-400">
                            {result.data.cleaned_text}
                          </p>
                        </div>
                      </>
                    )}

                    {result.kind === "image" && (
                      <div className="space-y-3">
                        {result.data.file_url && (
                          <img src={`/be${result.data.file_url}`} alt="Uploaded media" className="max-h-52 w-full rounded bg-navy-900 object-contain" />
                        )}
                        <div>
                          <p className="label">OCR output ({result.data.ocr?.engine || result.data.ocr?.status})</p>
                          {result.data.ocr?.extracted_text ? (
                            <p className="rounded-lg bg-navy-900 p-3 text-xs text-slate-200">
                              {result.data.ocr.extracted_text}
                            </p>
                          ) : (
                            <p className="rounded-lg border border-amber-400/25 bg-amber-400/5 p-3 text-xs text-amber-200/90">
                              No readable text detected. {result.data.ocr?.reason || result.data.ocr?.note || ""}
                            </p>
                          )}
                        </div>
                      </div>
                    )}

                    {(result.kind === "audio" || result.kind === "video") && (
                      <div className="space-y-4">
                        {/* Video Information Section */}
                        {result.kind === "video" && result.data.frames && (
                          <div className="space-y-2 rounded-xl border border-white/[0.08] bg-navy-900/50 p-3.5">
                            <p className="text-xs font-semibold uppercase tracking-wider text-slate-200">Video Information</p>
                            <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
                              <div className="rounded bg-navy-900 p-2">
                                <p className="text-[10px] text-slate-500">Video duration</p>
                                <p className="font-mono text-slate-200">
                                  {result.data.frames.duration_sec != null ? `${result.data.frames.duration_sec}s` : "—"}
                                </p>
                              </div>
                              <div className="rounded bg-navy-900 p-2">
                                <p className="text-[10px] text-slate-500">Frames extracted</p>
                                <p className="font-mono text-slate-200">{result.data.frames.frames?.length ?? 0}</p>
                              </div>
                              <div className="rounded bg-navy-900 p-2">
                                <p className="text-[10px] text-slate-500">Audio extraction</p>
                                <p className="font-mono text-slate-200">
                                  {result.data.audio_analysis?.audio_extraction_status || result.data.audio_extraction?.status || "—"}
                                </p>
                              </div>
                              <div className="rounded bg-navy-900 p-2">
                                <p className="text-[10px] text-slate-500">Transcription status</p>
                                <p className="font-mono text-slate-200">
                                  {result.data.audio_analysis?.transcription_status || result.data.transcription?.status || "—"}
                                </p>
                              </div>
                            </div>
                          </div>
                        )}

                        {/* Visual / OCR Analysis Section */}
                        {result.kind === "video" && (() => {
                          const oa = result.data.ocr_analysis || {};
                          const ocrText = oa.extracted_text ?? result.data.frame_ocr?.extracted_text ?? "";
                          const ocrSent = oa.sentiment ?? result.data.ocr_sentiment?.sentiment ?? null;
                          const ocrConf = oa.confidence ?? result.data.ocr_sentiment?.confidence ?? null;
                          const ocrKws: { term: string; weight: number }[] = oa.keywords ?? result.data.ocr_sentiment?.keywords ?? [];
                          const ocrFail = oa.failure_reason || result.data.frame_ocr?.reason || result.data.frame_ocr?.note;
                          return (
                            <div className="space-y-3 rounded-xl border border-white/[0.08] bg-navy-900/50 p-3.5">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <p className="text-xs font-semibold uppercase tracking-wider text-slate-200">Visual / OCR Analysis</p>
                                <div className="flex items-center gap-1.5">
                                  {oa.ocr_engine && <Badge tone="blue">{oa.ocr_engine}</Badge>}
                                  <Badge tone={ocrSent ? "green" : "slate"}>{oa.ocr_status || result.data.frame_ocr?.status || "—"}</Badge>
                                </div>
                              </div>

                              <div>
                                <p className="label">Extracted OCR text</p>
                                {ocrText ? (
                                  <p className="rounded-lg bg-navy-900 p-3 text-xs leading-relaxed text-slate-200">{ocrText}</p>
                                ) : (
                                  <p className="rounded-lg border border-amber-400/25 bg-amber-400/5 p-3 text-xs text-amber-200/90">
                                    No readable visual text detected. {ocrFail || ""}
                                  </p>
                                )}
                              </div>

                              <div className="grid gap-3 border-t border-white/[0.07] pt-3 sm:grid-cols-2">
                                <div>
                                  <p className="label">OCR-derived sentiment</p>
                                  {ocrSent ? (
                                    <p className="text-sm font-semibold capitalize" style={{ color: sentimentColor(ocrSent) }}>
                                      {oa.sentiment_label || ocrSent}
                                    </p>
                                  ) : (
                                    <p className="text-xs text-slate-400">Unavailable (not classified as Neutral)</p>
                                  )}
                                </div>
                                <div>
                                  <p className="label">OCR sentiment confidence</p>
                                  {ocrConf != null ? (
                                    <div className="space-y-1">
                                      <p className="tabular font-mono text-xs font-semibold text-white">
                                        {(ocrConf * 100).toFixed(1)}%
                                      </p>
                                      <ProgressBar value={ocrConf * 100} color={sentimentColor(ocrSent)} />
                                    </div>
                                  ) : (
                                    <p className="font-mono text-xs text-slate-500">—</p>
                                  )}
                                </div>
                              </div>

                              <div>
                                <p className="label">Financial keywords (OCR)</p>
                                {ocrKws.length > 0 ? (
                                  <div className="flex flex-wrap gap-1.5">
                                    {ocrKws.map((kw) => (
                                      <span
                                        key={kw.term}
                                        className="rounded border border-white/[0.1] bg-navy-900 px-2 py-0.5 font-mono text-[11px] text-slate-300"
                                      >
                                        {kw.term} <span className="text-slate-500">{Number(kw.weight).toFixed(2)}</span>
                                      </span>
                                    ))}
                                  </div>
                                ) : (
                                  <p className="text-xs text-slate-500">None matched</p>
                                )}
                              </div>
                            </div>
                          );
                        })()}

                        {/* Audio Analysis Section */}
                        {(() => {
                          const aa = result.data.audio_analysis || {};
                          const extStatus = aa.audio_extraction_status || result.data.audio_extraction?.status || (result.kind === "audio" ? "completed" : "unknown");
                          const trStatus = aa.transcription_status || result.data.transcription?.status || "not_attempted";
                          const dur = aa.audio_duration_sec ?? result.data.audio_extraction?.duration_sec ?? result.data.frames?.duration_sec;
                          const trText = aa.transcript ?? result.data.transcript;
                          const audioSent = aa.sentiment ?? (result.kind === "audio" ? result.data.sentiment?.sentiment : null);
                          const audioConf = aa.confidence ?? (result.kind === "audio" ? result.data.sentiment?.confidence : null);
                          const audioKws: { term: string; weight: number }[] = aa.keywords ?? (result.kind === "audio" ? result.data.keywords : []) ?? [];
                          const failReason = aa.failure_reason || result.data.transcription?.reason || result.data.audio_extraction?.reason;
                          return (
                            <div className="space-y-3 rounded-xl border border-white/[0.08] bg-navy-900/50 p-3.5">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <p className="text-xs font-semibold uppercase tracking-wider text-slate-200">Audio Analysis</p>
                                <Badge tone={aa.transcription_engine ? "blue" : "slate"}>
                                  {aa.transcription_engine || "STT unavailable"}
                                </Badge>
                              </div>

                              <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
                                <div className="rounded bg-navy-900 p-2">
                                  <p className="text-[10px] text-slate-500">Audio extraction</p>
                                  <p className="font-mono text-slate-200">{extStatus}</p>
                                </div>
                                <div className="rounded bg-navy-900 p-2">
                                  <p className="text-[10px] text-slate-500">Audio duration</p>
                                  <p className="font-mono text-slate-200">{dur != null ? `${dur}s` : "—"}</p>
                                </div>
                                <div className="rounded bg-navy-900 p-2">
                                  <p className="text-[10px] text-slate-500">Transcription status</p>
                                  <p className="font-mono text-slate-200">{trStatus}</p>
                                </div>
                                <div className="rounded bg-navy-900 p-2">
                                  <p className="text-[10px] text-slate-500">STT engine</p>
                                  <p className="font-mono text-slate-200">{aa.transcription_engine || "—"}</p>
                                </div>
                              </div>

                              <div>
                                <p className="label">Extracted transcript</p>
                                {trText ? (
                                  <p className="rounded-lg bg-navy-900 p-3 text-xs leading-relaxed text-slate-200">
                                    {trText}
                                  </p>
                                ) : (
                                  <p className="rounded-lg border border-amber-400/25 bg-amber-400/5 p-3 text-xs text-amber-200/90">
                                    Audio transcript unavailable: {failReason || "No readable speech was detected."}
                                  </p>
                                )}
                              </div>

                              <div className="grid gap-3 border-t border-white/[0.07] pt-3 sm:grid-cols-2">
                                <div>
                                  <p className="label">Audio-derived sentiment</p>
                                  {audioSent ? (
                                    <p className="text-sm font-semibold capitalize" style={{ color: sentimentColor(audioSent) }}>
                                      {aa.sentiment_label || audioSent}
                                    </p>
                                  ) : (
                                    <p className="text-xs text-slate-400">
                                      Unavailable (not classified as Neutral)
                                    </p>
                                  )}
                                </div>
                                <div>
                                  <p className="label">Audio sentiment confidence</p>
                                  {audioConf != null ? (
                                    <div className="space-y-1">
                                      <p className="tabular font-mono text-xs font-semibold text-white">
                                        {(audioConf * 100).toFixed(1)}%
                                      </p>
                                      <ProgressBar value={audioConf * 100} color={sentimentColor(audioSent)} />
                                    </div>
                                  ) : (
                                    <p className="font-mono text-xs text-slate-500">—</p>
                                  )}
                                </div>
                              </div>

                              <div>
                                <p className="label">Financial keywords (audio)</p>
                                {audioKws.length > 0 ? (
                                  <div className="flex flex-wrap gap-1.5">
                                    {audioKws.map((kw) => (
                                      <span
                                        key={kw.term}
                                        className="rounded border border-white/[0.1] bg-navy-900 px-2 py-0.5 font-mono text-[11px] text-slate-300"
                                      >
                                        {kw.term} <span className="text-slate-500">{Number(kw.weight).toFixed(2)}</span>
                                      </span>
                                    ))}
                                  </div>
                                ) : (
                                  <p className="text-xs text-slate-500">None matched</p>
                                )}
                              </div>
                            </div>
                          );
                        })()}

                        <p className="flex items-start gap-1.5 text-[11px] text-slate-400">
                          <Info size={13} className="mt-0.5 shrink-0" /> Vocal emotion is not inferred here; spoken opinion is derived strictly from transcript text.
                        </p>
                      </div>
                    )}

                    {/* Metadata grid */}
                    <div className="grid grid-cols-2 gap-3 border-t border-white/[0.07] pt-3">
                      <div>
                        <p className="label">Detected tickers</p>
                        {result.data.tickers?.length ? (
                          <div className="flex flex-wrap gap-1.5">
                            {result.data.tickers.map((t: string) => (
                              <Link key={t} href={`/stocks?ticker=${t}`}>
                                <Badge tone="blue">${t}</Badge>
                              </Link>
                            ))}
                          </div>
                        ) : (
                          <p className="text-xs text-slate-500">None detected</p>
                        )}
                      </div>
                      <div>
                        <p className="label">Model &amp; Source</p>
                        <p className="text-xs text-slate-200">
                          {result.data.model_used || result.data.sentiment?.model_used || "—"}
                          {result.data.platform ? ` · ${result.data.platform}` : ""}
                        </p>
                      </div>
                    </div>

                    {result.data.keywords?.length > 0 && (
                      <div>
                        <p className="label">Matched TF-IDF terms</p>
                        <div className="flex flex-wrap gap-1.5">
                          {result.data.keywords.map((kw: { term: string; weight: number }) => (
                            <span key={kw.term} className="rounded border border-white/[0.1] bg-navy-900 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                              {kw.term} <span className="text-slate-500">{kw.weight.toFixed(2)}</span>
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {(result.data.probabilities || result.data.sentiment?.probabilities) &&
                      Object.keys(result.data.probabilities || result.data.sentiment?.probabilities || {}).length > 0 && (
                        <div>
                          <p className="label">Class probability distribution</p>
                          <div className="space-y-1.5">
                            {Object.entries(result.data.probabilities || result.data.sentiment?.probabilities).map(([k, v]: any) => (
                              <div key={k} className="flex items-center gap-2.5">
                                <span className="w-16 text-xs capitalize text-slate-300">{k}</span>
                                <div className="flex-1">
                                  <ProgressBar value={v * 100} color={sentimentColor(k)} />
                                </div>
                                <span className="tabular w-12 text-right font-mono text-xs text-slate-300">{(v * 100).toFixed(1)}%</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                  </div>
                </Card>

                {/* Engagement & Emoji (only shown when reactions/emojis exist or text mode) */}
                {result.data.engagement && (result.data.engagement.engagement_score != null || result.data.emoji_analysis?.emojis_found?.length > 0) && (
                  <Card>
                    <SectionTitle title="Engagement & Emotion Signals" subtitle="Reported separately — never counted as financial sentiment" />
                    {result.data.engagement.engagement_score != null && (
                      <div className="space-y-3">
                        <div className="flex items-center justify-between text-xs">
                          <span className="text-slate-300">Log-scaled engagement score</span>
                          <span className="tabular font-mono text-white">
                            {result.data.engagement.engagement_score} / 100 ({result.data.engagement.level})
                          </span>
                        </div>
                        <ProgressBar value={result.data.engagement.engagement_score} color="#38BDF8" />
                        {result.data.engagement.emotion_distribution && (
                          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                            {Object.entries(result.data.engagement.emotion_distribution).map(([k, v]: any) => (
                              <div key={k} className="rounded bg-navy-900 px-2.5 py-1.5">
                                <p className="text-[10px] capitalize text-slate-500">{k.replace(/_/g, " ")}</p>
                                <p className="tabular font-mono text-xs text-slate-200">{v}</p>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                    {result.data.emoji_analysis?.emojis_found?.length > 0 && (
                      <div className={result.data.engagement.engagement_score != null ? "mt-3 border-t border-white/[0.07] pt-3" : ""}>
                        <p className="label">Emoji emotion hints</p>
                        <div className="flex flex-wrap gap-1.5">
                          {result.data.emoji_analysis.emojis_found.map((e: any, idx: number) => (
                            <Badge key={idx} tone="cyan">
                              {e.emoji} {e.hint}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    )}
                  </Card>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </FadeIn>
    </AppShell>
  );
}

export default function AnalyzePage() {
  return (
    <RequireAuth>
      <Suspense fallback={<AppShell title="Multimodal Analyzer"><div className="py-12 text-center text-xs text-slate-400">Loading analyzer…</div></AppShell>}>
        <AnalyzeInner />
      </Suspense>
    </RequireAuth>
  );
}
