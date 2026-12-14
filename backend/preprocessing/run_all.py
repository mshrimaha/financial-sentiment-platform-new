"""Master runner for Phase 2 preprocessing & documentation generation.

Executes text, emoji, and audio preprocessing pipelines (Class A and Class B datasets only).
Skips stickers/GIFs, images, and video datasets per quality audit findings.
Writes:
  - backend/datasets/processed/dataset_statistics.json
  - backend/datasets/processed/label_mapping.json
  - backend/datasets/processed/preprocessing_config.json
  - backend/datasets/processed/preprocessing_report.md
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from preprocessing.audio_pipeline import TARGET_SR, run_audio_pipeline  # noqa: E402
from preprocessing.common import META_DIR, PROCESSED_DIR, RANDOM_SEED, SENTIMENT_TO_INT, save_json  # noqa: E402
from preprocessing.emoji_pipeline import run_emoji_pipeline  # noqa: E402
from preprocessing.text_pipeline import run_text_pipeline  # noqa: E402


def build_label_mapping() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "unified_financial_sentiment": {
            "Positive": 1,
            "Neutral": 0,
            "Negative": -1,
            "notes": "Applied exclusively to financial-domain text/emoji datasets with verified sentiment ground truth.",
        },
        "per_dataset_mappings": {
            "twitter_financial_news": {
                "raw_to_canonical": {"0": "negative (-1, Bearish)", "1": "positive (1, Bullish)", "2": "neutral (0, Neutral)"},
                "axis": "financial_sentiment",
            },
            "financial_phrasebank": {
                "raw_to_canonical": {"positive": 1, "neutral": 0, "negative": -1},
                "axis": "financial_sentiment",
            },
            "fiqa_2018": {
                "raw_to_canonical": {
                    "0": "positive (1, verified sentiment_score > +0.10)",
                    "1": "neutral (0, verified sentiment_score in [-0.10, +0.10])",
                    "2": "negative (-1, verified sentiment_score < -0.10)",
                },
                "axis": "financial_sentiment",
                "polarity_note": "Inverted relative to twitter_financial_news; verified directly against continuous sentiment_score.",
            },
            "stockemotions": {
                "raw_sentiment_to_canonical": {"bullish": 1, "bearish": -1},
                "emotion_categories_12": [
                    "ambiguous", "amusement", "anger", "anxiety", "belief", "confusion",
                    "depression", "disgust", "excitement", "optimism", "panic", "surprise",
                ],
                "axis": "financial_sentiment + investor_emotion (kept separate)",
            },
            "sentfin_1_0": {
                "raw_to_canonical": {"positive": 1, "neutral": 0, "negative": -1},
                "headline_mixed_tag": "mixed (sentiment_mapped=null for 1,233 conflicting multi-entity headlines)",
                "axis": "entity_financial_sentiment",
            },
            "tweet_eval_semeval": {
                "emoji": "20 emoji classes (0-19 via emoji/mapping.txt); general_emotion_only=true",
                "emotion": {"0": "anger", "1": "joy", "2": "optimism", "3": "sadness"},
                "sentiment": {"0": "negative", "1": "neutral", "2": "positive"},
                "axis": "general_affect_only (NOT financial sentiment)",
            },
            "ravdess_audio_speech": {
                "emotion_codes": {
                    "01": "neutral", "02": "calm", "03": "happy", "04": "sad",
                    "05": "angry", "06": "fearful", "07": "disgust", "08": "surprised",
                },
                "intensity_codes": {"01": "normal", "02": "strong"},
                "axis": "general_vocal_emotion_only (financial_sentiment_ground_truth=false)",
            },
            "crema_d_audio": {
                "emotion_codes": {
                    "ANG": "angry", "DIS": "disgust", "FEA": "fearful",
                    "HAP": "happy", "NEU": "neutral", "SAD": "sad",
                },
                "intensity_codes": {"LO": "low", "MD": "medium", "HI": "high", "XX": "unspecified", "X": "unspecified_filename_typo"},
                "axis": "general_vocal_emotion_only (financial_sentiment_ground_truth=false)",
            },
        },
    }


def build_config() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "random_seed": RANDOM_SEED,
        "text_cleaning": {
            "function": "backend.app.services.ml_service.clean_text",
            "steps": [
                "lowercase",
                "remove URLs (http/https/www)",
                "remove @mentions",
                "convert $TICKER -> ticker_<sym>",
                "strip # from hashtags while keeping keyword",
                "strip non-alphanumeric punctuation and collapse whitespace",
            ],
            "original_text_preserved_in": "text_original (retains Unicode emojis and cashtags)",
        },
        "emoji_extraction": {
            "function": "backend.preprocessing.common.extract_emoji_details",
            "preserves_surrounding_text": True,
            "dictionary_sentiment_override": False,
        },
        "audio_standardization": {
            "target_sample_rate_hz": TARGET_SR,
            "target_channels": 1,
            "target_sample_width_bytes": 2,
            "target_codec": "PCM signed 16-bit little-endian WAV",
            "resampler": "scipy.signal.resample_poly",
            "validator": "backend.app.services.media_service.inspect_wav_audio",
            "split_strategy": "speaker-disjoint",
        },
        "skipped_modalities": {
            "stickers": "Skipped (ReactionGIF has only 1 GIF on disk; Telegram Stickers has only 3 sample PNGs; CSMSA requires manual approval).",
            "images": "Skipped (Coin-Meme has 0 sentiment/emotion labels; SentiBank/Memotion require manual access; SM-MSD returned 404).",
            "video": "Skipped (RAVDESS Video has only Actor 01; FMSA-SC requires manual Baidu Cloud download).",
        },
    }


def build_markdown_report(stats: dict[str, Any], sources: dict[str, Any]) -> str:
    lines = [
        "# Preprocessing Report — Phase 2 Standardization (FinSentinel)",
        "",
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}  ",
        "**Scope:** Class A (Ready for preprocessing) & Class B (General emotion recognition only) datasets from `DATASET_QUALITY_REPORT.md`.",
        "**Excluded:** Stickers/GIFs, Images (`coin_meme`), and Video (`ravdess_video_actor01`, `fmsa_sc`) were intentionally **not** processed pending annotation or manual acquisition.",
        "",
        "---",
        "",
        "## 1. Summary Table",
        "",
        "| Modality | Dataset | Raw Samples | Processed Samples | Removed Dupes / Leaked | Domain & Axis |",
        "|---|---|---:|---:|---:|---|",
    ]

    t = stats["text"]
    for k in ["twitter_financial_news", "financial_phrasebank", "fiqa_2018", "stockemotions", "sentfin_1_0"]:
        d = t[k]
        lines.append(
            f"| Text | `{k}` | {d['raw_samples']:,} | {d['processed_samples']:,} | {d['removed_duplicates']:,} | Financial Sentiment (`1`/`0`/`-1`) |"
        )
    lines.append(
        f"| Text (Merged) | `unified_financial_text` | — | {t['_unified_financial_text']['total_samples']:,} | — | Unified Financial (`1`/`0`/`-1`) |"
    )

    e = stats["emoji"]
    se = e["stockemotions_emoji"]
    lines.append(
        f"| Emoji (Financial) | `stockemotions_emoji` | {se['raw_samples_annotated']:,} | {se['processed_samples_with_emoji']:,} | {se['records_without_emoji']:,} (no emoji) | Financial Social + Emoji + 12 Emotions |"
    )
    for sub in ["emoji", "emotion", "sentiment"]:
        d = e["tweet_eval_semeval"][sub]
        lines.append(
            f"| Emoji/Affect (General) | `tweet_eval_semeval/{sub}` | {d['raw_samples']:,} | {d['processed_samples']:,} | {d['removed_duplicates']:,} | General Twitter (`general_emotion_only=true`) |"
        )

    a = stats["audio"]
    for k in ["ravdess_audio_speech", "crema_d_audio"]:
        d = a[k]
        lines.append(
            f"| Audio (General) | `{k}` | {d['raw_samples']:,} | {d['processed_samples']:,} | 0 (unreadable={d['unreadable_files']}) | General Vocal Emotion (`general_emotion_only=true`) |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 2. Dataset-by-Dataset Transformation, Splits & Provenance Details",
        "",
        "### Part 1: Financial Text Datasets (`backend/datasets/processed/text/`)",
        "",
    ])

    for k in ["twitter_financial_news", "financial_phrasebank", "fiqa_2018", "stockemotions", "sentfin_1_0"]:
        d = t[k]
        src_key = {
            "twitter_financial_news": "src_twitter_financial_news",
            "financial_phrasebank": "src_financial_phrasebank",
            "fiqa_2018": "src_fiqa_2018",
            "stockemotions": "src_stockemotions",
            "sentfin_1_0": "src_sentfin",
        }[k]
        src = sources.get(src_key, {})
        lines.append(f"#### `{k}`")
        lines.append(f"- **Provenance:** {src.get('title')} — {src.get('authors')} ({src.get('download_url')})")
        lines.append(f"- **Counts:** raw={d['raw_samples']:,}, processed={d['processed_samples']:,}, removed_duplicates={d['removed_duplicates']:,}")
        lines.append(f"- **Splits:** `{d['split_counts']}`")
        lines.append(f"- **Label Distribution (`1/0/-1`):** `{d['label_distribution_mapped']}` (`{d['label_distribution_str']}`)")
        if k == "fiqa_2018":
            lines.append(f"- **Leakage Audit:** `{d['leakage_investigation']}`")
            lines.append(f"- **Polarity Verification:** `{d['label_polarity_verification']}`")
        if k == "stockemotions":
            lines.append(f"- **12 Investor Emotions:** `{d['emotion_distribution']}`")
            lines.append(f"- **50k Processed Corpus:** `{d['processed_samples_50k']:,}` rows saved separately to `processed_50k.csv/.jsonl`")
        if k == "sentfin_1_0":
            lines.append(f"- **Headline-Level Records:** `{d['processed_headline_samples']:,}` unique headlines (`{d['headline_mixed_sentiment_count']:,}` mixed multi-entity), `{d['regex_repaired_decision_rows']}` apostrophe rows repaired with 0 dropped records.")
        lines.append(f"- **Transformations:** {'; '.join(d['transformations'])}")
        lines.append(f"- **Unresolved Issues:** {'; '.join(d['unresolved_issues'])}")
        lines.append("")

    lines.extend([
        "### Part 2: Emoji Datasets (`backend/datasets/processed/emoji/`)",
        "",
        f"#### `stockemotions_emoji` (Financial Social Media)",
        f"- **Counts:** {se['processed_samples_with_emoji']:,} emoji-bearing posts out of {se['raw_samples_annotated']:,} annotated rows ({se['unique_emojis_found']} unique Unicode emojis).",
        f"- **Splits:** `{se['split_counts']}` | **Sentiment (`1/-1`):** `{se['label_distribution_mapped']}`",
        f"- **Top Emojis:** `{se['top_15_emojis'][:8]}`",
        "",
        "#### `tweet_eval_semeval` (General Social Media — `general_emotion_only=true`, `financial_sentiment_ground_truth=false`)",
    ])
    for sub in ["emoji", "emotion", "sentiment"]:
        d = e["tweet_eval_semeval"][sub]
        lines.append(f"- **`{sub}`:** raw={d['raw_samples']:,}, processed={d['processed_samples']:,}, removed_dups={d['removed_duplicates']:,}, splits=`{d['split_counts']}`")

    lines.extend([
        "",
        "### Part 3: Audio Datasets (`backend/datasets/processed/audio/`)",
        "",
        "Both audio datasets are strictly tagged `general_emotion_only=true` and `financial_sentiment_ground_truth=false`.",
        "",
    ])
    for k in ["ravdess_audio_speech", "crema_d_audio"]:
        d = a[k]
        lines.append(f"#### `{k}`")
        lines.append(f"- **Counts:** raw={d['raw_samples']:,}, processed={d['processed_samples']:,}, unreadable={d['unreadable_files']}, silent={d['silent_files']}, actors={d['actors']}")
        lines.append(f"- **Split Strategy:** {d['split_strategy']} -> `{d['split_counts']}`")
        lines.append(f"- **Emotion Distribution:** `{d['emotion_distribution']}`")
        lines.append(f"- **Transformations:** {'; '.join(d['transformations'])}")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    print("Running Phase 2 Part 1: Financial Text Preprocessing...")
    text_stats = run_text_pipeline()
    print("Running Phase 2 Part 2: Emoji Preprocessing...")
    emoji_stats = run_emoji_pipeline()
    print("Running Phase 2 Part 3: Audio Emotion Preprocessing...")
    audio_stats = run_audio_pipeline()

    all_stats = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "text": text_stats,
        "emoji": emoji_stats,
        "audio": audio_stats,
    }

    with open(META_DIR / "source_information.json", encoding="utf-8") as f:
        sources = json.load(f).get("sources", {})

    save_json(PROCESSED_DIR / "dataset_statistics.json", all_stats)
    save_json(PROCESSED_DIR / "label_mapping.json", build_label_mapping())
    save_json(PROCESSED_DIR / "preprocessing_config.json", build_config())
    (PROCESSED_DIR / "preprocessing_report.md").write_text(
        build_markdown_report(all_stats, sources), encoding="utf-8"
    )
    print("Phase 2 preprocessing & documentation complete.")


if __name__ == "__main__":
    main()
