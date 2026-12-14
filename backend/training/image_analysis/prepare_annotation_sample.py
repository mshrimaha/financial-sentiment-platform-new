"""Create balanced manual annotation sample & write Phase 3D Report.

Constructs annotation_sample_120.csv (30 images x 4 visual/OCR strata,
zero duplicate SHA-256 hashes, deterministic RANDOM_SEED=42) with ALL human
annotation label fields blank so associated comments or OCR tokens are NEVER
silently promoted into sentiment labels.

Also generates PHASE_3D_IMAGE_ANALYSIS_REPORT.md.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.image_analysis.config import (  # noqa: E402
    ANNOTATION_SAMPLE_SIZE,
    ANNOTATION_SCHEMA,
    RANDOM_SEED,
    REPORTS_DIR,
)


def prepare_annotation_sample() -> dict[str, Any]:
    ocr_df = pd.read_csv(REPORTS_DIR / "ocr_results_sample.csv")
    rng = np.random.default_rng(RANDOM_SEED)

    # Partition the 300 OCR-inspected unique-SHA256 images into 4 balanced strata (30 each = 120)
    b1 = ocr_df[(ocr_df["ocr_word_count"] >= 3) & (ocr_df["has_crypto_ocr_token"] == True)]
    b2 = ocr_df[(ocr_df["ocr_word_count"] >= 1) & ~ocr_df["image_id"].isin(b1["image_id"])]
    b3 = ocr_df[
        (ocr_df["ocr_word_count"] == 0)
        & ((ocr_df["hv_axis_lines"] >= 3) | (ocr_df["green_vivid_frac"] + ocr_df["red_vivid_frac"] >= 0.03))
    ]
    used_so_far = set(b1["image_id"]) | set(b2["image_id"]) | set(b3["image_id"])
    b4 = ocr_df[(ocr_df["ocr_word_count"] == 0) & ~ocr_df["image_id"].isin(used_so_far)]

    target_per_bucket = ANNOTATION_SAMPLE_SIZE // 4  # 30 each
    buckets = [
        ("stratum_1_ocr_crypto_text_rich", b1),
        ("stratum_2_ocr_general_text", b2),
        ("stratum_3_no_text_chart_or_vivid_color", b3),
        ("stratum_4_no_text_general_visual", b4),
    ]

    picked_rows = []
    picked_shas = set()
    stratum_counts = {}
    for s_name, df_b in buckets:
        df_avail = df_b[~df_b["sha256"].isin(picked_shas)].sort_values(["zip_archive", "image_id"]).reset_index(drop=True)
        n_take = min(target_per_bucket, len(df_avail))
        idxs = np.sort(rng.choice(len(df_avail), size=n_take, replace=False))
        chosen = df_avail.iloc[idxs].copy()
        chosen["sample_stratum"] = s_name
        picked_rows.append(chosen)
        picked_shas.update(chosen["sha256"].tolist())
        stratum_counts[s_name] = int(n_take)

    sample = pd.concat(picked_rows, ignore_index=True)

    # Top up deterministically to exact ANNOTATION_SAMPLE_SIZE if any stratum had < 30 items
    if len(sample) < ANNOTATION_SAMPLE_SIZE:
        rem = ocr_df[~ocr_df["sha256"].isin(picked_shas)].sort_values(["zip_archive", "image_id"]).reset_index(drop=True)
        need = min(ANNOTATION_SAMPLE_SIZE - len(sample), len(rem))
        extra_idx = np.sort(rng.choice(len(rem), size=need, replace=False))
        extra = rem.iloc[extra_idx].copy()
        extra["sample_stratum"] = "stratum_overflow_balanced"
        sample = pd.concat([sample, extra], ignore_index=True)
        stratum_counts["stratum_overflow_balanced"] = int(need)

    # Build clean human annotation sheet (ground-truth columns explicitly blank)
    ann_df = pd.DataFrame({
        "image_id": sample["image_id"],
        "zip_archive": sample["zip_archive"],
        "zip_member": sample["zip_member"],
        "sample_stratum": sample["sample_stratum"],
        "token_ticker_ref": sample["token_ticker"],
        "token_name_ref": sample["token_name"],
        "width": sample["width"],
        "height": sample["height"],
        "ocr_reference_text": sample["ocr_text"].fillna(""),
        "ocr_reference_conf": sample["ocr_confidence"],
        # Human annotation columns (MUST be filled by human annotators; NEVER auto-populated)
        "visual_content_category": "",
        "visible_text": "",
        "financial_relevance": "",
        "visual_sentiment": "",
        "confidence": "",
        "annotation_notes": "",
    })
    ann_path = REPORTS_DIR / "annotation_sample_120.csv"
    ann_df.to_csv(ann_path, index=False, encoding="utf-8")

    plan = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sample_size": int(len(ann_df)),
        "unique_sha256_in_sample": int(sample["sha256"].nunique()),
        "stratum_counts": stratum_counts,
        "allowed_values": ANNOTATION_SCHEMA,
        "rules": [
            "Label ONLY what is visibly depicted or written inside the image itself.",
            "NEVER copy coin comments or token mCap into visual_sentiment.",
            "Keep visual_content_category strictly separate from visual_sentiment.",
            "Use dual independent annotators + adjudication on >= 30% overlap (target Cohen's kappa >= 0.75).",
        ],
        "exploratory_evaluation_plan": {
            "current_status": "EXPLORATORY_UNLABELED — zero classification metrics reported.",
            "gate_condition": "Complete human annotation of >= 120 balanced images with Cohen's kappa >= 0.75 before training or evaluating classifiers.",
            "future_splits": "SHA-256 & perceptual-dHash grouped 70/15/15 train/val/test splits (preventing meme template leakage).",
            "future_baselines": [
                "Baseline 1: RapidOCR text -> Phase 3A financial text classifier (zero-shot lexical check).",
                "Baseline 2: Frozen CLIP/SigLIP image embeddings + Logistic Regression (linear probe).",
                "Baseline 3: Late fusion of CLIP visual embeddings + RapidOCR text embeddings.",
            ],
            "metrics": ["Accuracy", "Macro-F1", "Weighted-F1", "Per-category Precision/Recall/F1", "Per-stratum confusion matrix"],
        },
    }
    with open(REPORTS_DIR / "annotation_plan.json", "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)

    print(f"Exported balanced annotation sample ({len(ann_df)} unique-SHA256 images): {stratum_counts}")
    return plan


def build_report() -> str:
    audit = json.loads((REPORTS_DIR / "dataset_audit_summary.json").read_text(encoding="utf-8"))
    vis = json.loads((REPORTS_DIR / "visual_analysis_summary.json").read_text(encoding="utf-8"))
    mods = json.loads((REPORTS_DIR / "model_availability_summary.json").read_text(encoding="utf-8"))
    ann = json.loads((REPORTS_DIR / "annotation_plan.json").read_text(encoding="utf-8"))

    cm = audit["coin_meme"]
    tok = cm["tokens_metadata"]
    com = cm["comments_metadata"]
    img = cm["images"]
    sg = audit["stickers_and_gifs"]
    ocr = vis["ocr_sample"]
    hw = mods["hardware"]

    lines = [
        "# PHASE_3D_IMAGE_ANALYSIS_REPORT.md — Financial Image & Meme Analysis (Exploratory Audit)",
        "",
        f"**Generated:** {ann['generated_at']}  ",
        "**Status:** **Exploratory Analysis Only** (No supervised visual sentiment model trained; **0** fabricated metrics)  ",
        "**Scope:** `coin_meme` images/tokens/comments (`backend/datasets/raw/images/coin_meme/`) and `stickers/` (`reaction_gif`, `telegram_stickers_examples`).",
        "",
        "---",
        "",
        "## 1. CoinMeme & Sticker/GIF Dataset Audit",
        "",
        "### CoinMeme Token & Image Integrity",
        "",
        "| Metric | Verified Count / Finding |",
        "|---|---:|",
        f"| Token metadata rows (`destription+finance.csv`) | {tok['rows']} (`{tok['unique_token_address']}` unique addresses; `{tok['missing_values']['description']}` missing descriptions) |",
        f"| Real `.jpg` image files across `image1..10.zip` | **{img['total_real_images']}** (`{img['readable_images']}` Pillow-verified readable, **{img['corrupt_images']}** corrupt) |",
        f"| macOS AppleDouble junk sidecars ignored (`__MACOSX/._*`) | **{img['macosx_appledouble_sidecars_ignored']}** (+ `{img['ds_store_files_ignored']}` `.DS_Store`, `{img['zip_directory_entries_ignored']}` dir entries) |",
        f"| `copy_`-prefixed filenames resolved to `token_address` | **{img['copy_prefixed_filenames']}** (`{img['copy_and_noncopy_overlap_tokens']}` tokens have both `copy_` and plain file) |",
        f"| Tokens matched to `>=1` image | {img['matched_tokens_with_image']} / {tok['rows']} (**{img['tokens_in_csv_missing_image']}** tokens missing images; **{img['orphan_images_without_csv_token']}** orphan images) |",
        f"| Exact SHA-256 duplicates | **{img['exact_sha256_unique_count'] if 'exact_sha256_unique_count' in img else img['unique_sha256_hashes']}** unique hashes (`{img['exact_sha256_duplicate_groups']}` duplicate groups, **{img['exact_sha256_excess_duplicate_files']}** excess copies; largest identical cluster = `{img['max_identical_sha256_cluster']}`) |",
        f"| Perceptual dHash near-duplicates | **{img['unique_dhash_hashes']}** unique dHashes (`{img['perceptual_dhash_duplicate_groups']}` groups, `{img['perceptual_dhash_excess_files']}` excess copies) |",
        f"| Image formats & modes | Formats: `{img['formats']}` \\| Modes: `{img['modes']}` |",
        f"| Dimensions (`W` / `H` min–med–max px) | Width `{img['width_min_median_max'][0]}` / `{img['width_min_median_max'][1]}` / `{img['width_min_median_max'][2]}` \\| Height `{img['height_min_median_max'][0]}` / `{img['height_min_median_max'][1]}` / `{img['height_min_median_max'][2]}` |",
        "",
        "- **macOS Resource-Fork Trap:** Every `image1..10.zip` archive contains `__MACOSX/<zip>/._*.jpg` sidecars alongside real JPGs (`3,596` junk files). Naive `.jpg` suffix iteration without excluding `__MACOSX/` triggers `PIL.UnidentifiedImageError` on half of zip entries.",
        "- **`copy_` Prefix Finding:** `832` real JPGs carry a `copy_<token_address>.jpg` prefix; stripping `copy_` resolves them cleanly to `destription+finance.csv`.",
        "",
        "### CoinMeme Comment Metadata & Join Reliability",
        "",
        f"- **Total Comments (`comments.csv.zip`):** **{com['total_rows']:,}** rows across **{com['unique_tokens_with_comments']}** `token_address` entries (`{com['tokens_in_desc_with_comments']}` overlap `destription+finance.csv`, `{com['orphan_comment_tokens_not_in_desc']}` orphan comment tokens).",
        f"- **`comment_id` Integrity:** `comment_id` is identically `'{next(iter(com['comment_id_unique_values']))}'` across rows (comments per token: min `{com['comments_per_token_min']}`, median `{com['comments_per_token_median']}`, max `{com['comments_per_token_max']}`).",
        f"- **Why Comments Cannot Serve as Image Labels:** Exact `image_id` link is `{com['exact_image_id_link_column_present']}`. Moreover, **{com['tokens_with_both_bullish_and_bearish_keywords_in_thread']}** distinct token threads contain *both* bullish shilling terms (`lfg`, `moon`, `pump`, `gem`) and bearish scam/dump warnings (`rug`, `scam`, `jeet`, `dump`), reflecting token trading chatter rather than the visual meaning of the meme image.",
        "",
        "### Sticker & GIF Datasets Audit",
        "",
        f"- **`reaction_gif`:** Contains only **{sg['reaction_gif']['actual_gif_files']}** actual `.gif` (`{sg['reaction_gif']['gif_details'][0]['file']}`, `{sg['reaction_gif']['gif_details'][0]['size']}`, `{sg['reaction_gif']['gif_details'][0]['frames']}` frames), `{sg['reaction_gif']['json_text_records']:,}` tweet text records, and `{sg['reaction_gif']['unhydrated_gif_ids']}` missing hydrated IDs (`trainable_visual_dataset=False`).",
        f"- **`telegram_stickers_examples`:** Contains only **{sg['telegram_stickers_examples']['actual_image_files']}** unlabeled PNGs (`{', '.join(x['file'] + ' ' + x['size'] for x in sg['telegram_stickers_examples']['png_details'])}`) (`trainable_visual_dataset=False`).",
        "",
        "---",
        "",
        "## 2. Visual Content & RapidOCR Exploratory Analysis",
        "",
        f"- **Corpus Color Stats (`n = {vis['corpus_wide_readable_images']}`):** Mean RGB `{vis['corpus_color_stats']['mean_rgb']}`, mean brightness `{vis['corpus_color_stats']['mean_brightness_0_255']}`, mean saturation proxy `{vis['corpus_color_stats']['mean_saturation_proxy']}`.",
        f"- **OCR & Structural Sample (`n = {ocr['sample_size']}`, `{ocr['sampling_method']}`):** Ran **{ocr['engine']}** in `{ocr['elapsed_sec']}s`:",
        f"  - **Any OCR box detected:** {ocr['any_ocr_token_count']} / {ocr['sample_size']} (**{ocr['any_ocr_token_pct']}%**)",
        f"  - **Meaningful alphabetic text (`>=3` letters):** {ocr['meaningful_alpha_text_count']} / {ocr['sample_size']} (**{ocr['meaningful_alpha_text_pct']}%**, mean OCR conf `{ocr['ocr_confidence_mean']}%`)",
        f"  - **Text-rich images (`>=3` words):** {ocr['text_rich_3plus_words_count']} / {ocr['sample_size']} (**{ocr['text_rich_3plus_words_pct']}%**)",
        f"  - **Observable OCR token cues (strictly non-ground-truth):** Crypto/ticker cues `{ocr['crypto_or_ticker_cue_count']}`, chart/numeric cues `{ocr['chart_or_numeric_cue_count']}`, explicit bullish lexical cues `{ocr['explicit_bullish_word_cue_count']}`, explicit bearish lexical cues `{ocr['explicit_bearish_word_cue_count']}`.",
        f"  - **Visual geometry/color heuristics:** Chart-like H/V axis lines + vivid green/red signal `{ocr['chart_like_visual_heuristic_count']}` / {ocr['sample_size']}; vivid green `>=5%` area `{ocr['vivid_green_dominant_gt5pct']}`; vivid red `>=5%` area `{ocr['vivid_red_dominant_gt5pct']}`.",
        "",
        "### Representative Real RapidOCR Extractions (Kept Separate from Sentiment)",
        "",
        "| Image ID | Token Ticker | OCR Words | OCR Conf (%) | Extracted Text Snippet |",
        "|---|---|---:|---:|---|",
    ]
    for ex in vis["sample_ocr_extractions"][:8]:
        safe_txt = str(ex["ocr_text"]).replace("|", "/").replace("\n", " ")[:75]
        lines.append(
            f"| `{ex['image_id'][:14]}...` | `{ex['token_ticker']}` | {ex['ocr_word_count']} | {ex['ocr_confidence']} | {safe_txt} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Pretrained Model Availability & Hardware Check",
        "",
        f"- **Detected Hardware:** `{hw['cpu_cores_logical']}` logical CPU cores (`{hw['architecture']}`), `{hw['system_ram_gb']} GB` RAM, CUDA GPU = **`{hw['cuda_gpu_available']}`**.",
        f"- **Training Status:** `training_occurred={mods['training_occurred']}`, `packages_installed={mods['packages_installed_during_phase_3d']}`.",
        "",
        "| Model Family | Local Status | Dependency & Hardware Findings | Role |",
        "|---|---|---|---|",
        f"| **RapidOCR (ONNX)** | **{mods['model_assessments']['ocr_rapidocr_onnx']['status']}** | `rapidocr_onnxruntime` + `onnxruntime {mods['packages']['onnxruntime']['version']}` active on CPU | {mods['model_assessments']['ocr_rapidocr_onnx']['role']} |",
        f"| **Tesseract OCR** | `{mods['model_assessments']['ocr_tesseract']['status']}` | Binary & `pytesseract` absent | {mods['model_assessments']['ocr_tesseract']['role']} |",
        f"| **CLIP / SigLIP** | `{mods['model_assessments']['clip_siglip_embeddings']['status']}` | Missing `{', '.join(mods['model_assessments']['clip_siglip_embeddings']['missing_packages'])}` | {mods['model_assessments']['clip_siglip_embeddings']['role']} |",
        f"| **Vision-Language Models (VLM)** | `{mods['model_assessments']['vision_language_models']['status']}` | Missing `torch`/`transformers` + no CUDA VRAM (`8-24 GB` typical) | {mods['model_assessments']['vision_language_models']['role']} |",
        f"| **Supervised CNN/ViT (`timm`)** | `{mods['model_assessments']['supervised_image_classifiers']['status']}` | Missing `torch`/`timm` + 0 labeled training targets | {mods['model_assessments']['supervised_image_classifiers']['label_blocker']} |",
        "",
        "---",
        "",
        "## 4. Annotation Strategy & Exploratory Evaluation Plan",
        "",
        f"- **Exported Annotation Sheet:** [`annotation_sample_120.csv`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/training/image_analysis/reports/annotation_sample_120.csv) containing **{ann['sample_size']}** unique-SHA256 images balanced across 4 strata (`{ann['stratum_counts']}`).",
        "- **Schema Columns:** `image_id`, `visual_content_category`, `visible_text`, `financial_relevance`, `visual_sentiment` (only when clearly depicted), `confidence`, `annotation_notes` — plus non-label reference columns (`ocr_reference_text`, `token_ticker_ref`). All human label fields remain blank.",
        "- **Evaluation Protocol (Exploratory -> Gated Benchmark):**",
        "  1. Dual-annotate the `120` images (with `>=30%` overlap) requiring `Cohen's kappa >= 0.75` before any classifier benchmarking.",
        "  2. Split labeled images into `70/15/15` train/validation/test grouped strictly by **SHA-256 and perceptual dHash cluster** so identical meme templates never leak across splits.",
        "  3. Compare: (1) RapidOCR text -> Phase 3A classifier, (2) Frozen CLIP linear probe (if PyTorch/ONNX-CLIP added later), and (3) Visual + OCR late fusion, evaluated via **Macro-F1, Weighted-F1, and per-category confusion matrices**.",
        "",
        "---",
        "",
        "## 5. Limitations & Recommended Next Steps",
        "",
        "1. **No Supervised Ground-Truth Image Labels:** Neither CoinMeme nor the raw sticker/GIF folders carry verifiable visual sentiment labels.",
        f"2. **Exact & Template Duplicates:** `{img['exact_sha256_excess_duplicate_files']}` excess exact SHA-256 duplicates (`{img['perceptual_dhash_excess_files']}` excess perceptual dHash near-duplicates) exist in CoinMeme and must be grouped prior to any ML split.",
        "3. **No GPU / Vision Backbones Locally:** Deep visual embeddings (`CLIP`/`VLM`) require installing `torch` + `open_clip` (or exporting ONNX CLIP).",
        "4. **Recommended Immediate Next Steps:** Complete dual human annotation on `annotation_sample_120.csv`, use `RapidOCR` right now only as a non-sentiment *text-extraction signal* from uploaded financial images, and do **not** attach an image sentiment classifier to FinSentinel's live backend until the gated annotation benchmark passes IAA & held-out Macro-F1 validation.",
    ])
    return "\n".join(lines)


def main() -> None:
    prepare_annotation_sample()
    report_md = build_report()
    out_path = REPORTS_DIR / "PHASE_3D_IMAGE_ANALYSIS_REPORT.md"
    out_path.write_text(report_md, encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
