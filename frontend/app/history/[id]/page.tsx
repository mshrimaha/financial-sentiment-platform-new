"use client";
import { useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Badge, Card, ErrorState, ProgressBar, SectionTitle, Skeleton } from "@/components/ui";
import { FadeIn } from "@/components/Motion";
import { useToast } from "@/components/Toast";
import { RequireAuth } from "@/lib/auth";
import { apiDelete, fmtFullDate, sentimentColor } from "@/lib/api";
import { invalidateCache, useCachedQuery } from "@/lib/cache";

export default function AnalysisDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { notify } = useToast();
  const [confirmDelete, setConfirmDelete] = useState(false);

  const { data, loading, error } = useCachedQuery<any>(
    id ? `/api/analyses/${encodeURIComponent(id)}` : null,
    { staleMs: 60_000 }
  );

  async function doDelete() {
    try {
      await apiDelete(`/api/analyses/${encodeURIComponent(id)}`);
      invalidateCache(["/api/dashboard/stats", "/api/analyses", "/api/stocks"]);
      notify("Analysis deleted.", "success");
      router.replace("/history");
    } catch (e: any) {
      notify(e?.message || "Failed to delete record.", "error");
    }
  }

  return (
    <RequireAuth>
      <AppShell
        title="Analysis Report"
        subtitle={data ? `Record ${data.id.slice(0, 8)}` : "Detailed multimodal analysis record"}
        actions={
          <Link href="/history" className="btn-ghost !px-3 !py-1.5 text-xs">
            <ArrowLeft size={13} /> Back to history
          </Link>
        }
      >
        {loading ? (
          <div className="space-y-4">
            <Skeleton className="h-36 w-full" />
            <div className="grid gap-5 lg:grid-cols-2">
              <Skeleton className="h-56 w-full" />
              <Skeleton className="h-56 w-full" />
            </div>
          </div>
        ) : error ? (
          <ErrorState message={error} />
        ) : data ? (
          <FadeIn className="space-y-5">
            <Card className="relative overflow-hidden">
              <div className="absolute inset-x-0 top-0 h-1" style={{ backgroundColor: sentimentColor(data.sentiment) }} />
              <div className="flex flex-wrap items-start justify-between gap-4 pt-1">
                <div>
                  <div className="flex items-center gap-2">
                    <Badge tone="slate">{data.modality}</Badge>
                    <Badge tone={data.status === "completed" ? "green" : "amber"}>{data.status}</Badge>
                    {data.platform && <Badge tone="slate">{data.platform}</Badge>}
                  </div>
                  <p className="mt-3 text-2xl font-semibold capitalize" style={{ color: sentimentColor(data.sentiment) }}>
                    {data.sentiment || "Unclassified"}
                  </p>
                  <p className="mt-1 font-mono text-xs text-slate-400">
                    Created {fmtFullDate(data.created_at)}
                    {data.model_used ? ` · Model: ${data.model_used}` : ""}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  {!confirmDelete ? (
                    <button type="button" onClick={() => setConfirmDelete(true)} className="btn-danger text-xs">
                      <Trash2 size={14} /> Delete
                    </button>
                  ) : (
                    <div className="flex items-center gap-2">
                      <button type="button" onClick={() => setConfirmDelete(false)} className="btn-ghost text-xs">
                        Cancel
                      </button>
                      <button type="button" onClick={doDelete} className="btn-danger text-xs">
                        Confirm delete
                      </button>
                    </div>
                  )}
                </div>
              </div>

              {data.confidence != null ? (
                <div className="mt-4 max-w-md space-y-1.5">
                  <div className="flex justify-between text-xs text-slate-300">
                    <span>Confidence score</span>
                    <span className="tabular font-mono">{(data.confidence * 100).toFixed(2)}%</span>
                  </div>
                  <ProgressBar value={data.confidence * 100} color={sentimentColor(data.sentiment)} />
                </div>
              ) : data.raw_metadata?.financial_sentiment?.decision_margins ? (
                <div className="mt-4 max-w-md space-y-2">
                  <p className="text-[11px] text-slate-400">
                    Uncalibrated LinearSVC margins (no probability fabricated)
                  </p>
                  <div className="grid grid-cols-3 gap-2">
                    {Object.entries(data.raw_metadata.financial_sentiment.decision_margins).map(([k, v]: any) => (
                      <div key={k} className="rounded border border-white/[0.08] bg-navy-900 px-2.5 py-1.5">
                        <p className="text-[10px] uppercase text-slate-500">{k} margin</p>
                        <p className="tabular font-mono text-xs font-semibold" style={{ color: sentimentColor(k) }}>
                          {Number(v) >= 0 ? `+${Number(v).toFixed(3)}` : Number(v).toFixed(3)}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}

              <p className="mt-4 text-xs leading-relaxed text-slate-300">{data.explanation}</p>
            </Card>

            <div className="grid gap-5 lg:grid-cols-2">
              <Card>
                <SectionTitle title="Input & Extracted Text" subtitle="Stored source content and extracted signals" />
                <div className="space-y-3">
                  <div>
                    <p className="label">Original input</p>
                    <p className="rounded-lg border border-white/[0.06] bg-navy-900 p-3 text-xs leading-relaxed text-slate-200">
                      {data.input_text || "—"}
                    </p>
                  </div>
                  {data.extracted_text && data.extracted_text !== data.input_text && (
                    <div>
                      <p className="label">Extracted OCR / Transcript</p>
                      <p className="rounded-lg border border-white/[0.06] bg-navy-900 p-3 text-xs leading-relaxed text-slate-200">
                        {data.extracted_text}
                      </p>
                    </div>
                  )}
                  {data.raw_metadata?.file_url && (
                    <div>
                      <p className="label">Uploaded media preview</p>
                      {data.modality === "image" && (
                        <img src={`/be${data.raw_metadata.file_url}`} alt="Uploaded media" className="max-h-56 w-full rounded bg-navy-900 object-contain" />
                      )}
                      {data.modality === "audio" && (
                        <audio controls src={`/be${data.raw_metadata.file_url}`} className="w-full" />
                      )}
                      {data.modality === "video" && (
                        <video controls src={`/be${data.raw_metadata.file_url}`} className="max-h-56 w-full rounded bg-navy-900" />
                      )}
                    </div>
                  )}
                </div>
              </Card>

              <Card>
                <SectionTitle title="Probabilities, Keywords & Tickers" subtitle="Model outputs and fusion state" />
                <div className="space-y-4">
                  <div>
                    <p className="label">Tickers</p>
                    {data.tickers?.length ? (
                      <div className="flex flex-wrap gap-1.5">
                        {data.tickers.map((t: string) => (
                          <Link key={t} href={`/stocks?ticker=${t}`}>
                            <Badge tone="slate">${t}</Badge>
                          </Link>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-slate-500">No tickers associated</p>
                    )}
                  </div>

                  {data.probabilities && Object.keys(data.probabilities).length > 0 && (
                    <div>
                      <p className="label">Class probabilities</p>
                      <div className="space-y-1.5">
                        {Object.entries(data.probabilities).map(([k, v]: any) => (
                          <div key={k} className="flex items-center gap-2">
                            <span className="w-16 text-xs capitalize text-slate-300">{k}</span>
                            <div className="flex-1">
                              <ProgressBar value={Number(v) * 100} color={sentimentColor(k)} />
                            </div>
                            <span className="tabular w-12 text-right font-mono text-xs text-slate-300">
                              {(Number(v) * 100).toFixed(1)}%
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {data.keywords?.length > 0 && (
                    <div>
                      <p className="label">Matched TF-IDF terms</p>
                      <div className="flex flex-wrap gap-1.5">
                        {data.keywords.map((kw: any) => (
                          <span key={kw.term} className="rounded border border-white/[0.1] bg-navy-900 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                            {kw.term} ({Number(kw.weight).toFixed(2)})
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {data.engagement_score != null && (
                    <div>
                      <p className="label">Engagement score (separate axis)</p>
                      <p className="font-mono text-sm text-cyan-light">{data.engagement_score} / 100</p>
                    </div>
                  )}
                </div>
              </Card>
            </div>

            {data.raw_metadata?.audio_emotion && (
              <Card>
                <SectionTitle
                  title="General Voice Emotion"
                  subtitle="Acted vocal emotion (RAVDESS + CREMA-D) — non-financial axis"
                />
                {data.raw_metadata.audio_emotion.prediction ? (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <p className="label">Predicted voice emotion</p>
                      <p className="text-lg font-semibold capitalize text-sky-300">
                        {data.raw_metadata.audio_emotion.prediction}
                      </p>
                      <p className="mt-1 font-mono text-[11px] text-slate-400">
                        Model: {data.raw_metadata.audio_emotion.model_name}
                      </p>
                    </div>
                    <div>
                      <p className="label">Calibrated voice emotion probability</p>
                      <p className="tabular font-mono text-sm text-white">
                        {data.raw_metadata.audio_emotion.confidence != null
                          ? `${(Number(data.raw_metadata.audio_emotion.confidence) * 100).toFixed(2)}%`
                          : "—"}
                      </p>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-amber-200/90">
                    Voice emotion unavailable ({data.raw_metadata.audio_emotion.status || data.raw_metadata.audio_emotion.error || "unavailable"}).
                  </p>
                )}
              </Card>
            )}

            {(data.raw_metadata?.investor_emotion || data.raw_metadata?.aggregated_frame_emotion || data.emotion) && (
              <Card>
                <SectionTitle
                  title="Investor Emotion"
                  subtitle="12-class StockEmotions affect axis — kept separate from market stance"
                />
                {(() => {
                  const ie = data.raw_metadata?.investor_emotion || data.raw_metadata?.aggregated_frame_emotion;
                  return ie?.prediction ? (
                    <div className="grid gap-4 sm:grid-cols-2">
                      <div>
                        <p className="label">Predicted investor emotion</p>
                        <p className="text-lg font-semibold capitalize text-cyan-300">{ie.prediction}</p>
                        <p className="mt-1 font-mono text-[11px] text-slate-400">Model: {ie.model_name}</p>
                      </div>
                      <div>
                        <p className="label">Calibrated probability &amp; emojis</p>
                        <p className="tabular font-mono text-sm text-white">
                          {ie.confidence != null ? `${(Number(ie.confidence) * 100).toFixed(2)}%` : "—"} · Emojis detected:{" "}
                          {ie.emoji_count ?? 0}
                        </p>
                      </div>
                    </div>
                  ) : (
                    <p className="text-sm font-semibold capitalize text-cyan-300">{data.emotion}</p>
                  );
                })()}
              </Card>
            )}

            {data.modality === "video" && data.raw_metadata?.ocr_analysis && (
              <Card>
                <SectionTitle
                  title="Visual / OCR Analysis"
                  subtitle="Representative video frame sampling, RapidOCR text extraction, and OCR sentiment"
                />
                {(() => {
                  const oa = data.raw_metadata.ocr_analysis;
                  const kws: { term: string; weight: number }[] = oa.keywords || [];
                  return (
                    <div className="space-y-4">
                      <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                        <div className="rounded-lg border border-white/[0.06] bg-navy-900 p-2.5">
                          <p className="text-[10px] text-slate-500">Video duration</p>
                          <p className="font-mono text-slate-200">
                            {data.raw_metadata?.frames?.duration_sec != null ? `${data.raw_metadata.frames.duration_sec}s` : "—"}
                          </p>
                        </div>
                        <div className="rounded-lg border border-white/[0.06] bg-navy-900 p-2.5">
                          <p className="text-[10px] text-slate-500">Frames extracted</p>
                          <p className="font-mono text-slate-200">{data.raw_metadata?.frames?.frames?.length ?? 0}</p>
                        </div>
                        <div className="rounded-lg border border-white/[0.06] bg-navy-900 p-2.5">
                          <p className="text-[10px] text-slate-500">OCR status</p>
                          <p className="font-mono text-slate-200">{oa.ocr_status || "—"}</p>
                        </div>
                        <div className="rounded-lg border border-white/[0.06] bg-navy-900 p-2.5">
                          <p className="text-[10px] text-slate-500">OCR engine</p>
                          <p className="font-mono text-slate-200">{oa.ocr_engine || "—"}</p>
                        </div>
                      </div>

                      <div>
                        <p className="label">Extracted OCR text</p>
                        {oa.extracted_text ? (
                          <p className="rounded-lg border border-white/[0.06] bg-navy-900 p-3 text-xs leading-relaxed text-slate-200">
                            {oa.extracted_text}
                          </p>
                        ) : (
                          <p className="rounded-lg border border-amber-400/25 bg-amber-400/5 p-3 text-xs text-amber-200/90">
                            No readable visual text detected. {oa.failure_reason || ""}
                          </p>
                        )}
                      </div>

                      <div className="grid gap-4 sm:grid-cols-2">
                        <div>
                          <p className="label">OCR-derived sentiment</p>
                          {oa.sentiment ? (
                            <p className="text-sm font-semibold capitalize" style={{ color: sentimentColor(oa.sentiment) }}>
                              {oa.sentiment_label || oa.sentiment}
                            </p>
                          ) : (
                            <p className="text-xs text-slate-400">Unavailable (not classified as Neutral)</p>
                          )}
                        </div>
                        <div>
                          <p className="label">OCR sentiment confidence</p>
                          {oa.confidence != null ? (
                            <div className="space-y-1">
                              <p className="tabular font-mono text-xs text-white">
                                {(Number(oa.confidence) * 100).toFixed(2)}%
                              </p>
                              <ProgressBar value={Number(oa.confidence) * 100} color={sentimentColor(oa.sentiment)} />
                            </div>
                          ) : (
                            <p className="font-mono text-xs text-slate-500">—</p>
                          )}
                        </div>
                      </div>

                      <div>
                        <p className="label">Financial keywords (OCR)</p>
                        {kws.length > 0 ? (
                          <div className="flex flex-wrap gap-1.5">
                            {kws.map((kw) => (
                              <span
                                key={kw.term}
                                className="rounded border border-white/[0.1] bg-navy-900 px-2 py-0.5 font-mono text-[11px] text-slate-300"
                              >
                                {kw.term} ({Number(kw.weight).toFixed(2)})
                              </span>
                            ))}
                          </div>
                        ) : (
                          <p className="text-xs text-slate-500">None matched</p>
                        )}
                      </div>

                      {Array.isArray(data.raw_metadata?.frame_analyses) && data.raw_metadata.frame_analyses.length > 0 && (
                        <div className="border-t border-white/[0.07] pt-3">
                          <p className="label">Sampled frame timestamps ({data.raw_metadata.frame_analyses.length})</p>
                          <div className="grid gap-2.5 sm:grid-cols-2">
                            {data.raw_metadata.frame_analyses.map((fa: any) => (
                              <div key={fa.frame_index} className="rounded-lg border border-white/[0.06] bg-navy-900 p-2.5 text-xs">
                                <div className="flex items-center justify-between gap-2">
                                  <span className="font-mono text-[11px] text-slate-300">
                                    Frame #{fa.frame_index} · t={Number(fa.timestamp_sec).toFixed(2)}s
                                  </span>
                                  <Badge tone="slate">{fa.ocr?.status || "—"}</Badge>
                                </div>
                                {fa.ocr?.extracted_text ? (
                                  <p className="mt-1.5 text-[11px] text-slate-300">{fa.ocr.extracted_text}</p>
                                ) : (
                                  <p className="mt-1.5 text-[11px] text-slate-500">No text detected</p>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })()}
              </Card>
            )}

            {(data.modality === "audio" || data.modality === "video") && data.raw_metadata?.audio_analysis && (
              <Card>
                <SectionTitle
                  title="Audio Analysis"
                  subtitle="Audio extraction, speech-to-text transcription, and audio-derived financial sentiment"
                />
                {(() => {
                  const aa = data.raw_metadata.audio_analysis;
                  const kws: { term: string; weight: number }[] = aa.keywords || [];
                  return (
                    <div className="space-y-4">
                      <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                        <div className="rounded-lg border border-white/[0.06] bg-navy-900 p-2.5">
                          <p className="text-[10px] text-slate-500">Audio extraction</p>
                          <p className="font-mono text-slate-200">{aa.audio_extraction_status || "—"}</p>
                        </div>
                        <div className="rounded-lg border border-white/[0.06] bg-navy-900 p-2.5">
                          <p className="text-[10px] text-slate-500">Audio duration</p>
                          <p className="font-mono text-slate-200">
                            {aa.audio_duration_sec != null ? `${aa.audio_duration_sec}s` : "—"}
                          </p>
                        </div>
                        <div className="rounded-lg border border-white/[0.06] bg-navy-900 p-2.5">
                          <p className="text-[10px] text-slate-500">Transcription status</p>
                          <p className="font-mono text-slate-200">{aa.transcription_status || "—"}</p>
                        </div>
                        <div className="rounded-lg border border-white/[0.06] bg-navy-900 p-2.5">
                          <p className="text-[10px] text-slate-500">STT engine</p>
                          <p className="font-mono text-slate-200">{aa.transcription_engine || "—"}</p>
                        </div>
                      </div>

                      <div>
                        <p className="label">Extracted transcript</p>
                        {aa.transcript ? (
                          <p className="rounded-lg border border-white/[0.06] bg-navy-900 p-3 text-xs leading-relaxed text-slate-200">
                            {aa.transcript}
                          </p>
                        ) : (
                          <p className="rounded-lg border border-amber-400/25 bg-amber-400/5 p-3 text-xs text-amber-200/90">
                            Audio transcript unavailable: {aa.failure_reason || "No readable speech was detected."}
                          </p>
                        )}
                      </div>

                      <div className="grid gap-4 sm:grid-cols-2">
                        <div>
                          <p className="label">Audio financial sentiment</p>
                          {aa.sentiment ? (
                            <p className="text-sm font-semibold capitalize" style={{ color: sentimentColor(aa.sentiment) }}>
                              {aa.sentiment_label || aa.sentiment}
                            </p>
                          ) : (
                            <p className="text-xs text-slate-400">Unavailable (not classified as Neutral)</p>
                          )}
                        </div>
                        <div>
                          <p className="label">Audio sentiment confidence</p>
                          {aa.confidence != null ? (
                            <div className="space-y-1">
                              <p className="tabular font-mono text-xs text-white">
                                {(Number(aa.confidence) * 100).toFixed(2)}%
                              </p>
                              <ProgressBar value={Number(aa.confidence) * 100} color={sentimentColor(aa.sentiment)} />
                            </div>
                          ) : (
                            <p className="font-mono text-xs text-slate-500">—</p>
                          )}
                        </div>
                      </div>

                      <div>
                        <p className="label">Relevant financial keywords (audio)</p>
                        {kws.length > 0 ? (
                          <div className="flex flex-wrap gap-1.5">
                            {kws.map((kw) => (
                              <span
                                key={kw.term}
                                className="rounded border border-white/[0.1] bg-navy-900 px-2 py-0.5 font-mono text-[11px] text-slate-300"
                              >
                                {kw.term} ({Number(kw.weight).toFixed(2)})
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
              </Card>
            )}
          </FadeIn>
        ) : null}
      </AppShell>
    </RequireAuth>
  );
}
