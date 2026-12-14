"""Leakage-safe dataset preparation for Phase 3B Investor Emotion Classification.

Reads raw StockEmotions splits (train_stockemo.csv, val_stockemo.csv, test_stockemo.csv)
without modifying raw or Phase 2/3A files. Preserves all 12 original emotion categories,
preserves original text with Unicode emojis, extracts emoji tokens separately for controlled
ablation experiments, and verifies split integrity.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

import pandas as pd

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.ml_service import clean_text  # noqa: E402
from preprocessing.common import EMOJI_SEQ_RE, extract_emoji_details  # noqa: E402
from training.investor_emotion.config import (  # noqa: E402
    DATA_DIR,
    EMOTION_LABELS,
    RAW_STOCKEMO_DIR,
    REPORTS_DIR,
)

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
WS_RE = re.compile(r"\s+")


def _emoji_to_token(seq: str) -> str:
    """Convert a Unicode emoji sequence into a deterministic alphanumeric token."""
    parts = []
    for ch in seq:
        if ch in ("\uFE0F", "\uFE0E", "\u200D"):
            continue
        name = unicodedata.name(ch, f"u{ord(ch):04x}").lower()
        name = re.sub(r"[^a-z0-9]+", "_", name).strip("_")
        parts.append(name)
    return "emojitok_" + "_".join(parts)


def _clean_text_with_emojis(text: str) -> str:
    """Replace emojis with inline emojitok_* tokens before ml_service.clean_text."""
    if not isinstance(text, str) or not text:
        return ""
    replaced = EMOJI_SEQ_RE.sub(lambda m: f" {_emoji_to_token(m.group(0))} ", text)
    return clean_text(replaced)


def _clean_text_without_emojis(text: str) -> str:
    """Strip all Unicode emojis prior to ml_service.clean_text."""
    if not isinstance(text, str) or not text:
        return ""
    stripped = EMOJI_SEQ_RE.sub(" ", text)
    return clean_text(stripped)


def _url_norm(text: str) -> str:
    return WS_RE.sub(" ", URL_RE.sub(" ", str(text or ""))).strip().lower()


def prepare_emotion_data() -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    frames = []
    raw_counts = {}
    for raw_name, std_split in [("train_stockemo.csv", "train"), ("val_stockemo.csv", "validation"), ("test_stockemo.csv", "test")]:
        df_s = pd.read_csv(RAW_STOCKEMO_DIR / raw_name)
        raw_counts[std_split] = int(len(df_s))
        df_s["split"] = std_split
        frames.append(df_s)

    df = pd.concat(frames, ignore_index=True)
    total_raw = int(len(df))
    missing_raw = {k: int(v) for k, v in df.isna().sum().to_dict().items()}

    # Verify original emotion categories
    observed_emotions = sorted(df["emo_label"].astype(str).str.lower().str.strip().unique().tolist())
    assert observed_emotions == sorted(EMOTION_LABELS), f"Unexpected emotions: {observed_emotions}"

    # Check author_id availability
    author_cols = [c for c in df.columns if "author" in c.lower() or "user" in c.lower()]

    # Deduplicate prioritizing test > validation > train if any exact original duplicates existed
    df["_rank"] = df["split"].map({"test": 0, "validation": 1, "train": 2})
    df = df.sort_values(["_rank", "id"], kind="mergesort")
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["id"], keep="first")
    df = df.drop_duplicates(subset=["original"], keep="first").drop(columns=["_rank"]).reset_index(drop=True)
    removed_dupes = before_dedup - len(df)

    # Enrich fields without removing emojis from original text
    originals = df["original"].astype(str).tolist()
    em_details = [extract_emoji_details(t) for t in originals]
    emoji_token_lists = [[_emoji_to_token(seq) for seq in d["emojis"]] for d in em_details]

    out = pd.DataFrame({
        "post_id": df["id"].astype(str),
        "dataset_id": "stockemotions",
        "split": df["split"],
        "date": df["date"].astype(str),
        "ticker": df["ticker"].astype(str),
        "emo_label": df["emo_label"].astype(str).str.lower().str.strip(),
        "senti_label_original": df["senti_label"].astype(str).str.lower().str.strip(),
        "text_original": originals,
        "text_with_emoji_clean": [_clean_text_with_emojis(t) for t in originals],
        "text_no_emoji_clean": [_clean_text_without_emojis(t) for t in originals],
        "emoji_tokens_str": [" ".join(toks) for toks in emoji_token_lists],
        "emoji_sequence": [d["emoji_sequence"] for d in em_details],
        "emoji_count": [d["emoji_count"] for d in em_details],
        "text_url_norm": [_url_norm(t) for t in originals],
        "stockemo_upstream_processed": df["processed"].astype(str),
    })

    # Verify zero cross-split leakage across post_id, text_original, text_url_norm, and text_no_emoji_clean
    splits = ["train", "validation", "test"]
    leakage_report = {}
    for col in ["post_id", "text_original", "text_url_norm", "text_no_emoji_clean"]:
        sets = {sp: set(out.loc[out["split"] == sp, col]) for sp in splits}
        ov = sum(
            len(sets[s1] & sets[s2])
            for i, s1 in enumerate(splits)
            for s2 in splits[i + 1:]
        )
        leakage_report[f"cross_split_{col}_overlap"] = int(ov)
        assert ov == 0, f"Cross-split leakage on {col}: {ov}"

    # Check within-split text_no_emoji_clean duplicates (emoji-differentiated posts)
    within_no_emoji_dups = int(out.duplicated(subset=["text_no_emoji_clean"]).sum())

    # Save splits
    split_counts = {}
    for sp in splits:
        sp_df = out[out["split"] == sp].sort_values("post_id").reset_index(drop=True)
        sp_df.to_csv(DATA_DIR / f"{sp}.csv", index=False, encoding="utf-8")
        split_counts[sp] = int(len(sp_df))

    # Compute emotion distributions overall & per split
    emo_dist_overall = {k: int(v) for k, v in out["emo_label"].value_counts().reindex(EMOTION_LABELS, fill_value=0).to_dict().items()}
    emo_dist_by_split = {
        sp: {
            k: int(v)
            for k, v in out.loc[out["split"] == sp, "emo_label"].value_counts().reindex(EMOTION_LABELS, fill_value=0).to_dict().items()
        }
        for sp in splits
    }

    summary = {
        "dataset_id": "stockemotions",
        "raw_splits": raw_counts,
        "total_raw": total_raw,
        "removed_duplicates": int(removed_dupes),
        "final_total": int(len(out)),
        "split_counts": split_counts,
        "missing_values_raw": missing_raw,
        "missing_values_processed": {k: int(v) for k, v in out.isna().sum().to_dict().items()},
        "author_identifiers_available": len(author_cols) > 0,
        "author_identifier_note": "Upstream StockEmotions dataset anonymizes StockTwits authors (only post_id, date, ticker provided); zero author-ID column available.",
        "emoji_bearing_posts": int((out["emoji_count"] > 0).sum()),
        "emoji_bearing_pct": round(float((out["emoji_count"] > 0).mean() * 100), 2),
        "empty_text_with_emoji_clean": int((out["text_with_emoji_clean"] == "").sum()),
        "empty_text_no_emoji_clean": int((out["text_no_emoji_clean"] == "").sum()),
        "within_train_emoji_differentiated_pairs": within_no_emoji_dups,
        "leakage_checks": leakage_report,
        "emotion_distribution_overall": emo_dist_overall,
        "emotion_distribution_by_split": emo_dist_by_split,
        "imbalance_ratio_max_min": round(max(emo_dist_overall.values()) / max(1, min(emo_dist_overall.values())), 2),
    }

    with open(REPORTS_DIR / "data_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"Prepared StockEmotions 12-emotion splits: {split_counts}, emoji_bearing={summary['emoji_bearing_posts']}/{summary['final_total']}")
    print(f"Leakage checks: {leakage_report}")
    return summary


if __name__ == "__main__":
    prepare_emotion_data()
