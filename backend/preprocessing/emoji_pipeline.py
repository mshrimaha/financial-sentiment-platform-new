"""Part 2: Emoji & Affect dataset preprocessing for FinSentinel.

Processes:
  1. Financial-specific emoji data from StockEmotions -> processed/emoji/stockemotions_emoji/
  2. General-purpose SemEval/TweetEval (emoji, emotion, sentiment) -> processed/emoji/tweet_eval_semeval/

Keeps financial-specific datasets strictly separate from general-purpose Twitter benchmarks.
Never assigns financial sentiment based on an emoji dictionary.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from .common import (
    PROCESSED_DIR,
    RAW_DIR,
    SENTIMENT_TO_INT,
    clean_text,
    extract_emoji_details,
    make_record_id,
    save_dataframe_dual,
)

EMOJI_OUT = PROCESSED_DIR / "emoji"


def process_stockemotions_emoji() -> dict[str, Any]:
    """Extract financial social-media records with preserved Unicode emoji sequences from StockEmotions."""
    raw_dir = RAW_DIR / "text" / "stockemotions"
    tr = pd.read_csv(raw_dir / "train_stockemo.csv")
    va = pd.read_csv(raw_dir / "val_stockemo.csv")
    te = pd.read_csv(raw_dir / "test_stockemo.csv")
    tr["split"] = "train"
    va["split"] = "validation"
    te["split"] = "test"
    df = pd.concat([tr, va, te], ignore_index=True)

    raw_count = len(df)
    df = df.drop_duplicates(subset=["id"], keep="first")
    df = df.drop_duplicates(subset=["original"], keep="first").reset_index(drop=True)

    texts = df["original"].fillna("").astype(str).tolist()
    em_details = [extract_emoji_details(t) for t in texts]
    df["emojis"] = [json.dumps(e["emojis"], ensure_ascii=False) for e in em_details]
    df["emoji_sequence"] = [e["emoji_sequence"] for e in em_details]
    df["emoji_names"] = [json.dumps(e["emoji_names"], ensure_ascii=False) for e in em_details]
    df["emoji_count"] = [e["emoji_count"] for e in em_details]

    # Filter to records actually containing Unicode emojis while preserving full surrounding text
    df_em = df[df["emoji_count"] > 0].copy().reset_index(drop=True)
    df_em["dataset_id"] = "stockemotions_emoji"
    df_em["original_id"] = df_em["id"].astype(str)
    df_em["record_id"] = [make_record_id("stockemotions_emoji", str(rid)) for rid in df_em["id"]]
    df_em["text_original"] = df_em["original"].astype(str)
    df_em["text_clean"] = [clean_text(t) for t in df_em["text_original"]]
    df_em["original_label"] = df_em["senti_label"].astype(str).str.lower().str.strip()
    df_em["sentiment_label"] = df_em["original_label"].map({"bullish": "positive", "bearish": "negative"})
    df_em["sentiment_mapped"] = df_em["sentiment_label"].map(SENTIMENT_TO_INT)
    df_em["emotion_label"] = df_em["emo_label"].astype(str).str.lower().str.strip()
    df_em["domain"] = "financial_social_media"
    df_em["general_emotion_only"] = False
    df_em["financial_sentiment_ground_truth"] = True

    cols = [
        "record_id", "original_id", "dataset_id", "split", "date", "ticker", "domain",
        "text_original", "text_clean", "emojis", "emoji_sequence", "emoji_names", "emoji_count",
        "original_label", "sentiment_label", "sentiment_mapped", "emotion_label",
        "general_emotion_only", "financial_sentiment_ground_truth",
    ]
    out_df = df_em[cols]
    out_paths = save_dataframe_dual(out_df, EMOJI_OUT / "stockemotions_emoji", "data")

    # Top 15 observed emoji frequencies
    freq: dict[str, int] = {}
    for e_json in out_df["emojis"]:
        for ch in json.loads(e_json):
            freq[ch] = freq.get(ch, 0) + 1
    top_emojis = sorted(freq.items(), key=lambda kv: kv[1], reverse=True)[:15]

    return {
        "dataset_id": "stockemotions_emoji",
        "raw_samples_annotated": int(raw_count),
        "processed_samples_with_emoji": int(len(out_df)),
        "records_without_emoji": int(len(df) - len(out_df)),
        "unique_emojis_found": len(freq),
        "top_15_emojis": [{"emoji": k, "count": int(v)} for k, v in top_emojis],
        "split_counts": {str(k): int(v) for k, v in out_df["split"].value_counts().to_dict().items()},
        "label_distribution_mapped": {str(k): int(v) for k, v in out_df["sentiment_mapped"].value_counts().to_dict().items()},
        "emotion_distribution": {str(k): int(v) for k, v in out_df["emotion_label"].value_counts().to_dict().items()},
        "missing_values_processed": {k: int(v) for k, v in out_df.isna().sum().to_dict().items()},
        "outputs": out_paths,
        "transformations": [
            "Extracted Unicode emoji sequences, counts, and Unicode names while preserving full original StockTwits text.",
            "Kept financial bullish(1)/bearish(-1) sentiment and 12 behavioral emotion labels separately without dictionary-based sentiment overrides.",
        ],
    }


def _load_tweeteval_mapping(path: Path) -> dict[int, dict[str, str]]:
    mapping: dict[int, dict[str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("\t")
        idx = int(parts[0])
        if len(parts) >= 3:
            mapping[idx] = {"label_symbol": parts[1].strip(), "label_name": parts[2].strip()}
        else:
            mapping[idx] = {"label_symbol": parts[1].strip(), "label_name": parts[1].strip()}
    return mapping


def process_tweet_eval_semeval() -> dict[str, Any]:
    raw_dir = RAW_DIR / "emoji" / "tweet_eval_semeval"
    summary: dict[str, Any] = {}

    for task in ["emoji", "emotion", "sentiment"]:
        td = raw_dir / task
        mapping = _load_tweeteval_mapping(td / "mapping.txt")
        frames = []
        raw_total = 0
        for sp_raw, sp_std in [("train", "train"), ("val", "validation"), ("test", "test")]:
            texts = (td / f"{sp_raw}_text.txt").read_text(encoding="utf-8", errors="replace").splitlines()
            labels = (td / f"{sp_raw}_labels.txt").read_text(encoding="utf-8", errors="replace").splitlines()
            assert len(texts) == len(labels), f"Line mismatch in {task}/{sp_raw}"
            raw_total += len(texts)
            frames.append(pd.DataFrame({
                "text_original": texts,
                "original_label": [int(x.strip()) for x in labels],
                "split": sp_std,
            }))

        df = pd.concat(frames, ignore_index=True)
        before_dedup = len(df)
        df["text_original"] = df["text_original"].astype(str).str.strip()
        df = df[df["text_original"] != ""].copy()
        # Deduplicate exact (text_original, original_label) pairs while keeping first split order (train -> validation -> test)
        df = df.drop_duplicates(subset=["text_original", "original_label"], keep="first").reset_index(drop=True)
        removed_dupes = before_dedup - len(df)

        em_details = [extract_emoji_details(t) for t in df["text_original"]]
        df["dataset_id"] = f"tweet_eval_{task}"
        df["record_id"] = [make_record_id(f"tweet_eval_{task}", str(i)) for i in range(len(df))]
        df["domain"] = "general_social_media"
        df["text_clean"] = [clean_text(t) for t in df["text_original"]]
        df["target_symbol"] = [mapping[l]["label_symbol"] for l in df["original_label"]]
        df["target_label_name"] = [mapping[l]["label_name"] for l in df["original_label"]]
        df["emojis_in_text"] = [json.dumps(e["emojis"], ensure_ascii=False) for e in em_details]
        df["emoji_count_in_text"] = [e["emoji_count"] for e in em_details]
        # General Twitter dataset: never treat as financial sentiment ground truth
        df["general_emotion_only"] = True
        df["financial_sentiment_ground_truth"] = False

        cols = [
            "record_id", "dataset_id", "split", "domain",
            "text_original", "text_clean", "original_label", "target_symbol", "target_label_name",
            "emojis_in_text", "emoji_count_in_text",
            "general_emotion_only", "financial_sentiment_ground_truth",
        ]
        out_df = df[cols]
        out_paths = save_dataframe_dual(out_df, EMOJI_OUT / "tweet_eval_semeval" / task, "data")
        summary[task] = {
            "raw_samples": int(raw_total),
            "processed_samples": int(len(out_df)),
            "removed_duplicates": int(removed_dupes),
            "split_counts": {str(k): int(v) for k, v in out_df["split"].value_counts().to_dict().items()},
            "label_distribution": {str(k): int(v) for k, v in out_df["target_label_name"].value_counts().to_dict().items()},
            "missing_values_processed": {k: int(v) for k, v in out_df.isna().sum().to_dict().items()},
            "general_emotion_only": True,
            "financial_sentiment_ground_truth": False,
            "outputs": out_paths,
        }

    return summary


def run_emoji_pipeline() -> dict[str, Any]:
    return {
        "stockemotions_emoji": process_stockemotions_emoji(),
        "tweet_eval_semeval": process_tweet_eval_semeval(),
    }
