"use client";
import { useEffect } from "react";
import { AlertTriangle, CheckCircle2, Download, ExternalLink, FileCode2, ShieldCheck, X } from "lucide-react";
import { Badge } from "@/components/ui";
import type { RegistryDataset } from "./DatasetCard";

function formatBytes(bytes?: number) {
  if (!bytes || bytes <= 0) return "0 B (not locally stored)";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function DatasetDetailModal({
  dataset,
  onClose,
  onDownload,
  downloading,
}: {
  dataset: RegistryDataset | null;
  onClose: () => void;
  onDownload: (d: RegistryDataset) => void;
  downloading?: boolean;
}) {
  useEffect(() => {
    if (!dataset) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [dataset, onClose]);

  if (!dataset) return null;

  const canLocalDownload = dataset.download_type === "local_download" && dataset.redistribution_allowed;
  const hasExternalUrl = Boolean(dataset.official_source_url && dataset.official_source_url.startsWith("http"));

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="ds-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-lg border border-white/[0.14] bg-navy-900 p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-white/[0.08] pb-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="slate">{dataset.category}</Badge>
              <Badge tone="blue">{dataset.modality}</Badge>
              <Badge tone={dataset.redistribution_allowed ? "green" : "amber"}>
                <ShieldCheck size={11} /> {dataset.redistribution_allowed ? "Redistribution Permitted" : "Source Only / Restricted"}
              </Badge>
            </div>
            <h2 id="ds-modal-title" className="text-lg font-semibold text-white">
              {dataset.dataset_name}
            </h2>
            <p className="font-mono text-[11px] text-zinc-400">
              ID: {dataset.dataset_id} · Status: {dataset.collection_status}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dataset details"
            className="rounded border border-white/[0.12] p-1.5 text-zinc-400 hover:bg-white/[0.06] hover:text-white"
          >
            <X size={16} />
          </button>
        </div>

        <div className="mt-5 space-y-5 text-xs leading-relaxed text-zinc-300">
          <section>
            <p className="label">1. Overview</p>
            <p className="text-zinc-200">{dataset.overview || dataset.description}</p>
          </section>

          <section className="grid gap-4 rounded-lg border border-white/[0.08] bg-surface p-4 sm:grid-cols-2">
            <div>
              <p className="label">2. Original Source</p>
              <p className="text-zinc-200">{dataset.original_source_name}</p>
              {hasExternalUrl && (
                <a
                  href={dataset.official_source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-1 inline-flex items-center gap-1 text-zinc-300 underline decoration-white/30 hover:text-white"
                >
                  {dataset.official_source_url} <ExternalLink size={11} />
                </a>
              )}
            </div>
            <div>
              <p className="label">3. How Obtained</p>
              <p>{dataset.how_obtained || dataset.collection_method}</p>
            </div>
            <div>
              <p className="label">4. Collection Method</p>
              <p>{dataset.collection_method}</p>
            </div>
            <div>
              <p className="label">5. Original Format</p>
              <p className="font-mono text-zinc-200">{dataset.file_formats.join(", ")}</p>
              {dataset.local_path && <p className="mt-1 font-mono text-[11px] text-zinc-400">{dataset.local_path}</p>}
            </div>
            <div className="sm:col-span-2">
              <p className="label">6. Number of Records / Files</p>
              <p className="font-mono text-zinc-200">
                Records:{" "}
                {dataset.record_count != null
                  ? dataset.record_count.toLocaleString()
                  : dataset.reported_upstream_count != null
                  ? `${dataset.reported_upstream_count.toLocaleString()} (upstream reported; 0 local)`
                  : "Unknown / Not downloaded"}{" "}
                · Files on disk: {dataset.file_count.toLocaleString()} · Disk footprint: {formatBytes(dataset.size_bytes)}
              </p>
              {dataset.readable_images != null && (
                <p className="mt-1 font-mono text-[11px] text-zinc-400">
                  Readable JPGs: {dataset.readable_images.toLocaleString()} · Community comments:{" "}
                  {(dataset.comments_count || 0).toLocaleString()}
                </p>
              )}
              {dataset.all_agreement_subsets && (
                <p className="mt-1 font-mono text-[11px] text-zinc-400">
                  Agreement splits:{" "}
                  {Object.entries(dataset.all_agreement_subsets)
                    .map(([k, v]) => `${k}=${v.toLocaleString()}`)
                    .join(" · ")}
                </p>
              )}
            </div>
          </section>

          <section>
            <p className="label">7. Preprocessing Performed</p>
            {dataset.preprocessing_steps && dataset.preprocessing_steps.length > 0 ? (
              <ul className="list-inside list-disc space-y-1 text-zinc-300">
                {dataset.preprocessing_steps.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ul>
            ) : (
              <p className="text-zinc-400">None performed.</p>
            )}
          </section>

          <section>
            <p className="label">8. Labels &amp; Categories</p>
            {dataset.label_schema ? (
              <pre className="overflow-x-auto rounded border border-white/[0.08] bg-surface p-3 font-mono text-[11px] text-zinc-200">
                {JSON.stringify(dataset.label_schema, null, 2)}
              </pre>
            ) : (
              <p className="text-zinc-400">Unavailable (dataset not obtained).</p>
            )}
          </section>

          <section className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-white/[0.08] bg-surface p-4">
              <p className="label">9. Training / Evaluation Usage</p>
              <p className="font-medium text-white">{dataset.implementation_phase}</p>
              <p className="mt-1 text-zinc-300">{dataset.training_or_evaluation}</p>
            </div>
            <div className="rounded-lg border border-white/[0.08] bg-surface p-4">
              <p className="label">10. Quality Checks</p>
              <p>{dataset.quality_checks || "Verified during Phase 1 / Phase 2 audit."}</p>
            </div>
          </section>

          <section className="rounded-lg border border-amber-400/25 bg-amber-400/[0.04] p-4">
            <p className="label flex items-center gap-1.5 text-amber-300">
              <AlertTriangle size={12} /> 11. Limitations &amp; Modality Boundaries
            </p>
            <p className="text-amber-100/90">{dataset.limitations}</p>
          </section>

          <section className="rounded-lg border border-white/[0.08] bg-surface p-4">
            <p className="label">12. License &amp; Academic Citation</p>
            <p className="font-medium text-white">
              License: {dataset.license_name}{" "}
              {dataset.license_url && dataset.license_url !== "unknown" && (
                <a
                  href={dataset.license_url}
                  target="_blank"
                  rel="noreferrer"
                  className="ml-1 inline-flex items-center gap-1 text-[11px] font-normal text-zinc-300 underline hover:text-white"
                >
                  View terms <ExternalLink size={10} />
                </a>
              )}
            </p>
            {dataset.citation && <p className="mt-2 font-mono text-[11px] text-zinc-400">{dataset.citation}</p>}
          </section>

          <section className="rounded-lg border border-white/[0.08] bg-surface p-4">
            <p className="label flex items-center gap-1.5">
              <FileCode2 size={12} /> 13. Download &amp; Access Instructions
            </p>
            <p>{dataset.download_instructions}</p>

            <div className="mt-4 flex flex-wrap items-center gap-3">
              {canLocalDownload ? (
                <button
                  type="button"
                  disabled={downloading}
                  onClick={() => onDownload(dataset)}
                  className="btn-primary text-xs"
                >
                  <Download size={14} /> {downloading ? "Preparing download…" : "Download Verified Dataset"}
                </button>
              ) : (
                <span className="inline-flex items-center gap-1.5 rounded border border-amber-400/30 bg-amber-400/10 px-3 py-1.5 text-xs text-amber-200">
                  <CheckCircle2 size={13} className="text-amber-300" />
                  {dataset.download_type === "partial_or_unavailable"
                    ? `${dataset.collection_status} — No local full download`
                    : "Redistribution restricted — Obtain from official source"}
                </span>
              )}

              {hasExternalUrl && (
                <a href={dataset.official_source_url} target="_blank" rel="noreferrer" className="btn-ghost text-xs">
                  Visit Official Source <ExternalLink size={13} />
                </a>
              )}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
