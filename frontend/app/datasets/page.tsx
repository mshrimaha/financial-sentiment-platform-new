"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Download,
  ExternalLink,
  FileSpreadsheet,
  Film,
  Image as ImageIcon,
  Layers,
  Mic,
  Search,
  Sparkles,
  Upload,
} from "lucide-react";
import { WorkspaceOrPublic } from "@/components/WorkspaceOrPublic";
import { DatasetCard, type RegistryDataset } from "@/components/DatasetCard";
import { DatasetDetailModal } from "@/components/DatasetDetailModal";
import { Badge, EmptyState, ErrorState, ProgressBar, SectionTitle, Skeleton, Stat } from "@/components/ui";
import { FadeIn } from "@/components/Motion";
import { useToast } from "@/components/Toast";
import { useAuth } from "@/lib/auth";
import { apiDownload, apiUploadWithProgress, fmtDate, sentimentColor } from "@/lib/api";
import { invalidateCache, useCachedQuery } from "@/lib/cache";

type RegistryResponse = {
  schema_version: string;
  generated_at: string;
  categories: string[];
  summary: {
    total_catalogued: number;
    available_locally: number;
    financial_text_datasets: number;
    image_sticker_gif_datasets: number;
    audio_datasets: number;
    video_related_resources: number;
    used_for_model_training: number;
    local_downloadable: number;
  };
  datasets: RegistryDataset[];
};

type Builtin = {
  id: string;
  name: string;
  source: string;
  license: string;
  role?: string;
  n: number;
  class_distribution: Record<string, number>;
  columns: string[];
  label_mapping: Record<string, string>;
  description: string;
};

type Preview = {
  dataset: string;
  total: number;
  filtered_total?: number;
  class_distribution: Record<string, number>;
  missing: Record<string, number>;
  duplicates: number;
  preview: any[];
};

type UserDataset = {
  id: string;
  name: string;
  source: string;
  license: string;
  record_count: number;
  class_distribution: string;
  columns: string;
  missing_report: string;
  duplicate_count: number;
  created_at: string;
};

const MAX_DS_BYTES = 50 * 1024 * 1024;

export default function DatasetsPage() {
  const { user } = useAuth();
  const { notify } = useToast();

  const [activeCategory, setActiveCategory] = useState("All");
  const [catalogSearch, setCatalogSearch] = useState("");
  const [selectedDataset, setSelectedDataset] = useState<RegistryDataset | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  const [selected, setSelected] = useState("twitter_financial_news");
  const [rowSearch, setRowSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [rowLabel, setRowLabel] = useState("all");

  const [uploadResult, setUploadResult] = useState<any>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(rowSearch.trim()), 250);
    return () => clearTimeout(t);
  }, [rowSearch]);

  const {
    data: registryData,
    loading: regLoading,
    error: regError,
    reload: reloadRegistry,
  } = useCachedQuery<RegistryResponse>("/api/datasets/registry", { userScoped: false, staleMs: 5 * 60 * 1000 });

  const {
    data: builtinData,
    loading: builtinLoading,
    error: builtinError,
    reload: reloadBuiltin,
  } = useCachedQuery<Builtin[]>("/api/datasets/builtin", { userScoped: false, staleMs: 5 * 60 * 1000 });

  const { data: userDsData, reload: reloadUserDs } = useCachedQuery<UserDataset[]>(
    user ? "/api/datasets/user" : null,
    { staleMs: 30_000 }
  );

  const qs = new URLSearchParams({ dataset: selected, limit: "20" });
  if (debouncedSearch) qs.set("search", debouncedSearch);
  if (rowLabel !== "all") qs.set("label", rowLabel);

  const {
    data: preview,
    loading: previewLoading,
    error: previewError,
    reload: reloadPreview,
  } = useCachedQuery<Preview>(`/api/datasets/preview?${qs.toString()}`, {
    userScoped: false,
    staleMs: 2 * 60 * 1000,
  });

  const allDatasets = registryData?.datasets || [];
  const categories = registryData?.categories || [
    "All",
    "Financial Text",
    "Investor Emotion",
    "Images & Memes",
    "Stickers & GIFs",
    "Audio",
    "Video",
    "Supporting / Reference Datasets",
  ];
  const summary = registryData?.summary;

  const qLower = catalogSearch.trim().toLowerCase();
  const filteredDatasets = allDatasets.filter((d) => {
    const matchesCat =
      activeCategory === "All" ||
      d.category === activeCategory ||
      Boolean(d.secondary_categories?.includes(activeCategory));
    if (!matchesCat) return false;
    if (!qLower) return true;
    const hay = [
      d.dataset_name,
      d.dataset_id,
      d.description,
      d.modality,
      d.original_source_name,
      d.license_name,
      d.collection_status,
      d.implementation_phase,
    ]
      .join(" ")
      .toLowerCase();
    return hay.includes(qLower);
  });

  async function handleRegistryDownload(d: RegistryDataset) {
    setDownloadingId(d.dataset_id);
    try {
      const filename =
        d.dataset_id === "financial_phrasebank" ? "FinancialPhraseBank-v1.0.zip" : `${d.dataset_id}_dataset.zip`;
      await apiDownload(`/api/datasets/download/${encodeURIComponent(d.dataset_id)}`, filename);
      notify(`Downloaded ${d.dataset_name} (${d.license_name}).`, "success");
    } catch (err: any) {
      notify(err?.message || "Dataset download failed.", "error");
    } finally {
      setDownloadingId(null);
    }
  }

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    setUploadError(null);
    setUploadResult(null);

    const ext = "." + (f.name.split(".").pop() || "").toLowerCase();
    if (![".csv", ".json"].includes(ext)) {
      setUploadError(`Unsupported file extension '${ext}'. Please upload a .csv or .json dataset.`);
      e.target.value = "";
      return;
    }
    if (f.size === 0) {
      setUploadError("The selected dataset file is empty.");
      e.target.value = "";
      return;
    }
    if (f.size > MAX_DS_BYTES) {
      setUploadError("File exceeds the 50 MB upload limit.");
      e.target.value = "";
      return;
    }

    setUploading(true);
    setUploadPct(0);
    try {
      const form = new FormData();
      form.append("file", f);
      const res = await apiUploadWithProgress("/api/datasets/upload", form, (pct) => setUploadPct(pct));
      setUploadResult(res);
      invalidateCache(["/api/datasets/user"]);
      notify("Dataset uploaded and schema validated.", "success");
      reloadUserDs();
    } catch (err: any) {
      setUploadError(err?.message || "Dataset upload failed.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  const builtin = builtinData || [];
  const userDs = user ? userDsData || [] : [];

  return (
    <WorkspaceOrPublic
      title="Dataset Explorer"
      subtitle="Explore the research datasets powering FinSentinel's multimodal financial sentiment analysis."
    >
      {regLoading ? (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
            {[...Array(6)].map((_, i) => (
              <Skeleton key={i} className="h-20 w-full" />
            ))}
          </div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {[...Array(6)].map((_, i) => (
              <Skeleton key={i} className="h-56 w-full" />
            ))}
          </div>
        </div>
      ) : regError ? (
        <ErrorState message={regError} onRetry={reloadRegistry} />
      ) : (
        <FadeIn className="space-y-10">
          {/* A. Hero Statistics Strip (computed from registry API) */}
          {summary && (
            <section aria-label="Dataset summary statistics" className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
              <Stat
                label="Catalogued"
                value={summary.total_catalogued}
                hint={`${summary.available_locally} locally stored`}
                icon={<Layers size={14} />}
              />
              <Stat
                label="Financial Text"
                value={summary.financial_text_datasets}
                hint="Core Phase 3A corpora"
                icon={<Database size={14} />}
                accent="text-accent-light"
              />
              <Stat
                label="Image / GIF / Sticker"
                value={summary.image_sticker_gif_datasets}
                hint="Includes 3 manual/unavail."
                icon={<ImageIcon size={14} />}
                accent="text-cyan-light"
              />
              <Stat
                label="Audio-Related"
                value={summary.audio_datasets}
                hint="2 trained · 2 ref"
                icon={<Mic size={14} />}
              />
              <Stat
                label="Video-Related"
                value={summary.video_related_resources}
                hint="1 sample · 1 manual · 1 ref"
                icon={<Film size={14} />}
              />
              <Stat
                label="Model Training"
                value={summary.used_for_model_training}
                hint="Phases 3A, 3B & 3C"
                icon={<Sparkles size={14} />}
                accent="text-bull"
              />
            </section>
          )}

          {/* B. Category Filters & Search */}
          <section className="space-y-4 border-t border-white/[0.08] pt-6">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div role="tablist" aria-label="Dataset categories" className="flex flex-wrap gap-1.5">
                {categories.map((cat) => {
                  const active = activeCategory === cat;
                  const count =
                    cat === "All"
                      ? allDatasets.length
                      : allDatasets.filter((d) => d.category === cat || d.secondary_categories?.includes(cat)).length;
                  return (
                    <button
                      key={cat}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      onClick={() => setActiveCategory(cat)}
                        className={`rounded border px-3 py-1.5 text-xs font-medium transition-colors ${
                          active
                            ? "border-zinc-100 bg-zinc-100 text-zinc-950"
                            : "border-white/[0.1] bg-navy-900 text-zinc-300 hover:border-white/[0.22] hover:text-white"
                        }`}
                    >
                      {cat} <span className="ml-1 font-mono text-[10px] opacity-80">{count}</span>
                    </button>
                  );
                })}
              </div>

              <div className="relative w-full lg:w-72">
                <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                <input
                  aria-label="Search datasets"
                  className="input pl-9 text-xs"
                  placeholder="Search datasets, licenses, sources…"
                  value={catalogSearch}
                  onChange={(e) => setCatalogSearch(e.target.value)}
                />
              </div>
            </div>

            {/* C. Dataset Cards Grid */}
            {filteredDatasets.length === 0 ? (
              <EmptyState
                title="No datasets matched this filter"
                description="Clear your search text or switch category tabs to view all catalogued corpora."
              />
            ) : (
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {filteredDatasets.map((d) => (
                  <DatasetCard
                    key={d.dataset_id}
                    dataset={d}
                    onSelect={setSelectedDataset}
                    onDownload={handleRegistryDownload}
                    downloading={downloadingId === d.dataset_id}
                  />
                ))}
              </div>
            )}
          </section>

          {/* Preserved Live Corpus Row Inspector */}
          <section className="border-t border-white/[0.08] pt-8">
            <SectionTitle
              title="Processed Corpus Row Inspector"
              subtitle="Verify class balance, duplicates, missing values, and sample rows from FinSentinel's baseline corpora"
              action={
                <button
                  type="button"
                  onClick={() => apiDownload(`/api/datasets/download-processed?dataset=${selected}`, `${selected}_processed.csv`)}
                  className="btn-ghost !py-1.5 text-xs"
                >
                  <Download size={13} /> Download Processed CSV
                </button>
              }
            />

            {builtinLoading ? (
              <Skeleton className="h-44 w-full" />
            ) : builtinError ? (
              <ErrorState message={builtinError} onRetry={reloadBuiltin} />
            ) : (
              <div className="mb-6 grid gap-4 md:grid-cols-2">
                {builtin.map((d) => {
                  const active = selected === d.id;
                  return (
                    <button
                      key={d.id}
                      type="button"
                      onClick={() => {
                        setSelected(d.id);
                        setRowSearch("");
                        setDebouncedSearch("");
                        setRowLabel("all");
                      }}
                      className={`rounded-lg border p-4 text-left transition-colors ${
                        active ? "border-zinc-300 bg-surface-elevated" : "border-white/[0.08] bg-surface hover:border-white/[0.2]"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-white">{d.name}</span>
                        <Badge tone={d.id === "twitter_financial_news" ? "green" : "blue"}>
                          {d.n.toLocaleString()} rows · {d.license}
                        </Badge>
                      </div>
                      <p className="mt-1.5 text-xs text-slate-400">{d.description}</p>
                      <a
                        href={d.source}
                        target="_blank"
                        rel="noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="mt-2 inline-flex items-center gap-1 text-[11px] text-accent-light hover:underline"
                      >
                        Upstream source <ExternalLink size={10} />
                      </a>
                    </button>
                  );
                })}
              </div>
            )}

            {previewError ? (
              <ErrorState message={previewError} onRetry={reloadPreview} />
            ) : (
              <div className="space-y-5">
                {preview && (
                  <>
                    <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                      <div className="border-l border-white/[0.12] pl-3.5">
                        <p className="text-[10px] uppercase tracking-wider text-slate-500">Total Records</p>
                        <p className="tabular mt-0.5 font-mono text-xl font-semibold text-white">{preview.total.toLocaleString()}</p>
                      </div>
                      <div className="border-l border-white/[0.12] pl-3.5">
                        <p className="text-[10px] uppercase tracking-wider text-slate-500">Duplicate Texts</p>
                        <p className="tabular mt-0.5 font-mono text-xl font-semibold text-amber-300">{preview.duplicates}</p>
                      </div>
                      <div className="border-l border-white/[0.12] pl-3.5">
                        <p className="text-[10px] uppercase tracking-wider text-slate-500">Missing Cells</p>
                        <p className="tabular mt-0.5 font-mono text-xl font-semibold text-slate-200">
                          {Object.values(preview.missing).reduce((a, b) => a + b, 0)}
                        </p>
                      </div>
                      <div className="border-l border-white/[0.12] pl-3.5">
                        <p className="text-[10px] uppercase tracking-wider text-slate-500">Classes</p>
                        <p className="tabular mt-0.5 font-mono text-xl font-semibold text-slate-200">
                          {Object.keys(preview.class_distribution).length}
                        </p>
                      </div>
                    </div>

                    <div className="space-y-2">
                      <p className="label">Class balance</p>
                      {Object.entries(preview.class_distribution).map(([k, v]) => {
                        const pct = (v / preview.total) * 100;
                        return (
                          <div key={k} className="flex items-center gap-3">
                            <span className="w-16 text-xs capitalize text-slate-300">{k}</span>
                            <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/[0.06]">
                              <div className="h-full rounded-full" style={{ width: `${pct}%`, backgroundColor: sentimentColor(k) }} />
                            </div>
                            <span className="tabular w-28 text-right font-mono text-xs text-slate-300">
                              {v.toLocaleString()} ({pct.toFixed(1)}%)
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  </>
                )}

                <div className="flex flex-wrap items-center gap-3">
                  <div className="relative min-w-[220px] flex-1">
                    <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                    <input
                      className="input pl-9"
                      placeholder="Filter rows by text or cashtag (e.g. AAPL, guidance)…"
                      value={rowSearch}
                      onChange={(e) => setRowSearch(e.target.value)}
                    />
                  </div>
                  <select
                    aria-label="Filter by class label"
                    className="input w-44"
                    value={rowLabel}
                    onChange={(e) => setRowLabel(e.target.value)}
                  >
                    <option value="all">All classes</option>
                    <option value="positive">Positive</option>
                    <option value="neutral">Neutral</option>
                    <option value="negative">Negative</option>
                  </select>
                  {preview?.filtered_total != null && (
                    <span className="tabular font-mono text-xs text-slate-400">
                      {preview.filtered_total.toLocaleString()} matching row(s)
                    </span>
                  )}
                </div>

                {previewLoading ? (
                  <Skeleton className="h-56 w-full" />
                ) : preview && preview.preview.length > 0 ? (
                  <div className="overflow-x-auto border-y border-white/[0.08]">
                    <table className="w-full min-w-[600px]">
                      <thead>
                        <tr className="border-b border-white/[0.08] text-[11px] uppercase tracking-wider text-slate-400">
                          {Object.keys(preview.preview[0]).map((c) => (
                            <th key={c} className="th">{c}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/[0.05]">
                        {preview.preview.map((row, i) => (
                          <tr key={i} className="hover:bg-white/[0.02]">
                            {Object.keys(preview.preview[0]).map((c) => (
                              <td key={c} className="td max-w-[340px] truncate text-xs">
                                {c === "label_str" ? (
                                  <span style={{ color: sentimentColor(String(row[c])) }} className="font-semibold capitalize">
                                    {String(row[c])}
                                  </span>
                                ) : (
                                  String(row[c] ?? "—")
                                )}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <EmptyState
                    title="No rows matched your filter"
                    description="Adjust the search text or class dropdown to inspect dataset records."
                  />
                )}
              </div>
            )}
          </section>

          {/* Preserved Custom CSV / JSON Upload */}
          <section className="border-t border-white/[0.08] pt-8">
            <SectionTitle title="Upload custom dataset" subtitle="CSV or JSON with a text column and optional label column (max 50 MB)" />
            {!user ? (
              <EmptyState
                title="Sign in to upload custom datasets"
                description="Uploaded CSV/JSON files and quality reports are stored privately under your researcher account."
                action={
                  <Link href="/login?next=/datasets" className="btn-primary text-xs">
                    Log in to upload
                  </Link>
                }
              />
            ) : (
              <div className="space-y-5">
                <label className="flex cursor-pointer flex-col items-center gap-2 rounded-xl border border-dashed border-white/[0.15] bg-white/[0.015] px-4 py-8 text-center transition-colors hover:border-accent/50">
                  <Upload size={18} className="text-zinc-300" />
                  <p className="text-sm font-medium text-slate-200">
                    {uploading ? `Uploading & inspecting (${uploadPct}%)…` : "Select a CSV or JSON file"}
                  </p>
                  <p className="text-[11px] text-slate-500">
                    Automatically detects text/sentence/tweet and label/sentiment columns
                  </p>
                  <input type="file" accept=".csv,.json" className="hidden" onChange={onUpload} disabled={uploading} />
                </label>

                {uploading && <ProgressBar value={uploadPct} color="#E4E4E7" />}
                {uploadError && <ErrorState message={uploadError} />}

                {uploadResult && (
                  <div className="rounded-xl border border-bull/30 bg-bull/[0.05] p-4">
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-bull">
                      <CheckCircle2 size={14} /> Uploaded &amp; validated: {uploadResult.name}
                    </p>
                    <div className="mt-2 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
                      <div><span className="text-slate-500">Records:</span> <span className="font-mono text-white">{uploadResult.records}</span></div>
                      <div><span className="text-slate-500">Text col:</span> <span className="font-mono text-white">{uploadResult.text_column}</span></div>
                      <div><span className="text-slate-500">Label col:</span> <span className="font-mono text-white">{uploadResult.label_column ?? "none"}</span></div>
                      <div><span className="text-slate-500">Duplicates:</span> <span className="font-mono text-white">{uploadResult.duplicates}</span></div>
                    </div>
                  </div>
                )}

                {userDs.length === 0 ? (
                  <EmptyState title="No custom uploads yet" description="Uploaded CSV/JSON datasets and quality reports appear here." icon={<FileSpreadsheet className="h-6 w-6" />} />
                ) : (
                  <div className="overflow-x-auto border-y border-white/[0.08]">
                    <table className="w-full min-w-[640px]">
                      <thead>
                        <tr className="border-b border-white/[0.08] text-[11px] uppercase tracking-wider text-slate-400">
                          <th className="th">Filename</th>
                          <th className="th">Records</th>
                          <th className="th">Class Distribution</th>
                          <th className="th">Duplicates</th>
                          <th className="th">Uploaded</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/[0.05]">
                        {userDs.map((d) => (
                          <tr key={d.id}>
                            <td className="td text-xs font-medium text-white">{d.name}</td>
                            <td className="tabular td font-mono text-xs">{d.record_count}</td>
                            <td className="td font-mono text-[11px] text-slate-400">{d.class_distribution}</td>
                            <td className="td text-xs">
                              {d.duplicate_count > 0 ? (
                                <span className="flex items-center gap-1 text-amber-300">
                                  <AlertTriangle size={12} /> {d.duplicate_count}
                                </span>
                              ) : (
                                "0"
                              )}
                            </td>
                            <td className="td text-xs text-slate-400">{fmtDate(d.created_at)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </section>
        </FadeIn>
      )}

      {/* D. Dataset Details Modal */}
      <DatasetDetailModal
        dataset={selectedDataset}
        onClose={() => setSelectedDataset(null)}
        onDownload={handleRegistryDownload}
        downloading={Boolean(selectedDataset && downloadingId === selectedDataset.dataset_id)}
      />
    </WorkspaceOrPublic>
  );
}
