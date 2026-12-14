"use client";
import { AlertTriangle, Download, ExternalLink, Eye } from "lucide-react";
import { Badge } from "@/components/ui";

export type RegistryDataset = {
  dataset_id: string;
  dataset_name: string;
  category: string;
  secondary_categories?: string[];
  modality: string;
  description: string;
  overview?: string;
  original_source_name: string;
  official_source_url: string;
  citation?: string;
  collection_method: string;
  how_obtained?: string;
  collection_status: string;
  is_available_locally: boolean;
  used_for_model_training: boolean;
  local_path?: string | null;
  processed_path?: string | null;
  file_formats: string[];
  record_count: number | null;
  file_count: number;
  size_bytes?: number;
  label_schema?: Record<string, any> | null;
  preprocessing_steps?: string[];
  implementation_phase: string;
  usage_type: string;
  training_or_evaluation: string;
  quality_checks?: string;
  limitations?: string;
  license_name: string;
  license_url: string;
  redistribution_allowed: boolean;
  download_type: "local_download" | "official_source_only" | "partial_or_unavailable";
  download_instructions?: string;
  all_agreement_subsets?: Record<string, number>;
  readable_images?: number;
  comments_count?: number;
  additional_unlabeled_records?: number;
  usable_record_count?: number;
  actual_gif_files?: number;
  upstream_record_count?: number;
  reported_upstream_count?: number;
};

function statusTone(status: string, downloadType: string): "green" | "blue" | "cyan" | "amber" | "red" | "slate" {
  const s = status.toLowerCase();
  if (downloadType === "partial_or_unavailable" && s.includes("unavailable")) return "red";
  if (s.includes("partial") || s.includes("sample") || s.includes("text splits") || s.includes("manual") || s.includes("metadata")) {
    return "amber";
  }
  if (s.includes("exploratory")) return "cyan";
  if (s.includes("processed")) return "green";
  return "slate";
}

function partialBadgeLabel(item: RegistryDataset): string {
  const s = item.collection_status.toLowerCase();
  if (s.includes("unavailable") || s.includes("404")) return "Unavailable";
  if (s.includes("metadata")) return "Metadata Only";
  return "Partial Collection";
}

export function DatasetCard({
  dataset,
  onSelect,
  onDownload,
  downloading,
}: {
  dataset: RegistryDataset;
  onSelect: (d: RegistryDataset) => void;
  onDownload: (d: RegistryDataset) => void;
  downloading?: boolean;
}) {
  const canLocalDownload = dataset.download_type === "local_download" && dataset.redistribution_allowed;
  const isOfficialOnly = dataset.download_type === "official_source_only";
  const hasExternalUrl = Boolean(dataset.official_source_url && dataset.official_source_url.startsWith("http"));

  return (
    <article className="flex h-full flex-col justify-between rounded-lg border border-white/[0.08] bg-surface p-5 transition-colors hover:border-white/[0.2]">
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <span className="font-mono text-[10px] font-medium uppercase tracking-[0.06em] text-zinc-400">
            {dataset.modality}
          </span>
          <Badge tone={statusTone(dataset.collection_status, dataset.download_type)}>
            {dataset.collection_status}
          </Badge>
        </div>

        <h3 className="text-[14px] font-semibold leading-snug text-white">{dataset.dataset_name}</h3>

        <p className="text-xs leading-relaxed text-zinc-400">{dataset.description}</p>

        <dl className="grid grid-cols-2 gap-x-3 gap-y-2 border-t border-white/[0.06] pt-3 text-[11px]">
          <div>
            <dt className="text-[10px] uppercase tracking-[0.05em] text-zinc-500">Source</dt>
            <dd className="mt-0.5 truncate text-zinc-200" title={dataset.original_source_name}>
              {dataset.original_source_name}
            </dd>
          </div>
          <div>
            <dt className="text-[10px] uppercase tracking-[0.05em] text-zinc-500">Verified Count</dt>
            <dd className="tabular mt-0.5 font-mono text-zinc-200">
              {dataset.record_count != null
                ? `${dataset.record_count.toLocaleString()} records`
                : dataset.reported_upstream_count != null
                ? `${dataset.reported_upstream_count.toLocaleString()} upstream`
                : "Not downloaded"}
            </dd>
          </div>
          <div>
            <dt className="text-[10px] uppercase tracking-[0.05em] text-zinc-500">Role</dt>
            <dd className="mt-0.5 truncate text-zinc-300" title={`${dataset.usage_type} · ${dataset.implementation_phase}`}>
              {dataset.usage_type}
            </dd>
          </div>
          <div>
            <dt className="text-[10px] uppercase tracking-[0.05em] text-zinc-500">License &amp; Format</dt>
            <dd className="mt-0.5 truncate font-mono text-zinc-300" title={`${dataset.license_name} · ${dataset.file_formats.join(", ")}`}>
              {dataset.license_name.split(" (")[0]} · {dataset.file_formats[0]}
            </dd>
          </div>
        </dl>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.06] pt-3">
        <button
          type="button"
          onClick={() => onSelect(dataset)}
          className="btn-ghost !px-3 !py-1.5 text-xs"
        >
          <Eye size={13} /> Details
        </button>

        {canLocalDownload ? (
          <button
            type="button"
            disabled={downloading}
            onClick={() => onDownload(dataset)}
            className="btn-primary !px-3 !py-1.5 text-xs"
          >
            <Download size={13} /> {downloading ? "Preparing…" : "Download"}
          </button>
        ) : isOfficialOnly && hasExternalUrl ? (
          <a
            href={dataset.official_source_url}
            target="_blank"
            rel="noreferrer"
            className="btn-ghost !px-3 !py-1.5 text-xs text-zinc-200"
          >
            Official Source <ExternalLink size={12} />
          </a>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded border border-amber-400/25 bg-amber-400/10 px-2 py-1 text-[11px] font-medium text-amber-300">
              <AlertTriangle size={11} /> {partialBadgeLabel(dataset)}
            </span>
            {hasExternalUrl && (
              <a
                href={dataset.official_source_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-[11px] font-medium text-zinc-300 hover:text-white hover:underline"
              >
                Source <ExternalLink size={11} />
              </a>
            )}
          </div>
        )}
      </div>
    </article>
  );
}
