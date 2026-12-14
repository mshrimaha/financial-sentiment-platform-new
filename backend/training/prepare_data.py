"""Leakage-safe dataset preparation for Phase 3A financial text sentiment training.

Reads standardized outputs from backend/datasets/processed/text/ (never modifying them),
excludes empty text_clean and mixed multi-entity rows, isolates conflicting-label
text_clean/URL-stripped groups, deduplicates across splits (preserving test > validation > train),
and verifies zero train/validation/test leakage.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd

TRAINING_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TRAINING_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.config import (  # noqa: E402
    LABEL_NAMES,
    PREPARED_DATA_DIR,
    REPORTS_DIR,
    SOURCE_DATASETS,
)

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
WS_RE = re.compile(r"\s+")
SPLIT_PRIORITY = {"test": 0, "validation": 1, "train": 2}


def normalize_url_stripped(text: str) -> str:
    s = URL_RE.sub(" ", str(text or ""))
    s = WS_RE.sub(" ", s).strip().lower()
    return s


def prepare_datasets() -> dict[str, Any]:
    PREPARED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    source_audit: dict[str, Any] = {}
    frames: list[pd.DataFrame] = []

    for ds_name, path in SOURCE_DATASETS.items():
        df = pd.read_csv(path)
        raw_rows = int(len(df))

        # 1. Exclude mixed / non-integer sentiment_mapped (e.g. 1,226 mixed SEntFiN headlines)
        valid_mask = df["sentiment_mapped"].isin([-1, 0, 1])
        excluded_mixed = int((~valid_mask).sum())
        df = df[valid_mask].copy()
        df["sentiment_mapped"] = df["sentiment_mapped"].astype(int)

        # 2. Exclude empty or null text_clean
        df["text_clean"] = df["text_clean"].fillna("").astype(str).str.strip()
        empty_mask = df["text_clean"] == ""
        excluded_empty_clean = int(empty_mask.sum())
        df = df[~empty_mask].copy()

        df["text_url_norm"] = [normalize_url_stripped(t) for t in df["text_original"]]
        df["source_dataset"] = ds_name

        keep_cols = [
            "record_id", "source_dataset", "dataset_id", "split", "domain",
            "text_original", "text_clean", "text_url_norm",
            "original_label", "sentiment_label", "sentiment_mapped",
            "emoji_sequence", "emoji_count",
        ]
        for c in keep_cols:
            if c not in df.columns:
                df[c] = ""
        df = df[keep_cols].copy()
        frames.append(df)

        source_audit[ds_name] = {
            "raw_processed_rows": raw_rows,
            "excluded_mixed_or_null_label": excluded_mixed,
            "excluded_empty_text_clean": excluded_empty_clean,
            "remaining_before_dedup": int(len(df)),
        }

    combined = pd.concat(frames, ignore_index=True)
    before_conflict_rows = int(len(combined))

    # 3. Identify & isolate conflicting-label groups by text_clean OR text_url_norm
    tc_nuniq = combined.groupby("text_clean")["sentiment_mapped"].transform("nunique")
    un_nuniq = combined.groupby("text_url_norm")["sentiment_mapped"].transform("nunique")
    conflict_mask = (tc_nuniq > 1) | (un_nuniq > 1)

    conflict_df = combined[conflict_mask].copy()
    conflict_df.to_csv(REPORTS_DIR / "excluded_conflicting_duplicates.csv", index=False, encoding="utf-8")

    for ds_name in SOURCE_DATASETS:
        source_audit[ds_name]["excluded_conflicting_label_rows"] = int((conflict_df["source_dataset"] == ds_name).sum())

    clean_pool = combined[~conflict_mask].copy()

    # 4. Deduplicate non-conflicting near-duplicates deterministically
    # Order by split priority (test > validation > train) and record_id so test set stays intact
    clean_pool["_split_rank"] = clean_pool["split"].map(SPLIT_PRIORITY)
    clean_pool = clean_pool.sort_values(["_split_rank", "source_dataset", "record_id"], kind="mergesort")

    before_tc_dedup = int(len(clean_pool))
    dup_tc_mask = clean_pool.duplicated(subset=["text_clean"], keep="first")
    dedup_tc_excluded = clean_pool[dup_tc_mask].copy()
    clean_pool = clean_pool[~dup_tc_mask].copy()

    dup_un_mask = clean_pool.duplicated(subset=["text_url_norm"], keep="first")
    dedup_un_excluded = clean_pool[dup_un_mask].copy()
    clean_pool = clean_pool[~dup_un_mask].copy()

    all_dup_excluded = pd.concat([dedup_tc_excluded, dedup_un_excluded], ignore_index=True)
    for ds_name in SOURCE_DATASETS:
        source_audit[ds_name]["excluded_nonconflicting_near_duplicates"] = int(
            (all_dup_excluded["source_dataset"] == ds_name).sum()
        )
        final_sub = clean_pool[clean_pool["source_dataset"] == ds_name]
        source_audit[ds_name]["final_rows"] = int(len(final_sub))
        source_audit[ds_name]["final_split_counts"] = {
            str(k): int(v) for k, v in final_sub["split"].value_counts().to_dict().items()
        }
        source_audit[ds_name]["final_label_counts"] = {
            LABEL_NAMES[int(k)]: int(v) for k, v in final_sub["sentiment_mapped"].value_counts().to_dict().items()
        }

    clean_pool = clean_pool.drop(columns=["_split_rank"]).reset_index(drop=True)

    # 5. Strict leakage & sanity assertions
    assert not (clean_pool["text_clean"] == "").any(), "Found empty text_clean after filtering!"
    assert clean_pool["sentiment_mapped"].isin([-1, 0, 1]).all(), "Invalid sentiment_mapped!"
    se_labels = set(clean_pool.loc[clean_pool["source_dataset"] == "stockemotions", "sentiment_mapped"])
    assert 0 not in se_labels, "StockEmotions must never receive fabricated neutral (0) labels!"

    splits = ["train", "validation", "test"]
    for col in ["record_id", "text_original", "text_clean", "text_url_norm"]:
        sets = {sp: set(clean_pool.loc[clean_pool["split"] == sp, col]) for sp in splits}
        for i, s1 in enumerate(splits):
            for s2 in splits[i + 1:]:
                ov = len(sets[s1] & sets[s2])
                assert ov == 0, f"Leakage detected in '{col}' between {s1} and {s2}: {ov}"

    # 6. Export split CSVs
    split_counts = {}
    for sp in splits:
        sp_df = clean_pool[clean_pool["split"] == sp].sort_values(["source_dataset", "record_id"]).reset_index(drop=True)
        sp_df.to_csv(PREPARED_DATA_DIR / f"{sp}.csv", index=False, encoding="utf-8")
        split_counts[sp] = int(len(sp_df))

    summary = {
        "combined_before_conflict_removal": before_conflict_rows,
        "excluded_conflicting_rows": int(len(conflict_df)),
        "excluded_conflicting_text_clean_groups": int(conflict_df["text_clean"].nunique()),
        "excluded_nonconflicting_near_duplicates": int(before_tc_dedup - len(clean_pool)),
        "final_total_rows": int(len(clean_pool)),
        "split_counts": split_counts,
        "label_counts": {LABEL_NAMES[int(k)]: int(v) for k, v in clean_pool["sentiment_mapped"].value_counts().to_dict().items()},
        "per_source": source_audit,
        "leakage_checks": {
            "cross_split_record_id_overlap": 0,
            "cross_split_text_original_overlap": 0,
            "cross_split_text_clean_overlap": 0,
            "cross_split_text_url_norm_overlap": 0,
            "stockemotions_fabricated_neutral_count": 0,
        },
    }
    with open(REPORTS_DIR / "data_preparation_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"Prepared leakage-safe dataset: {summary['final_total_rows']:,} rows -> splits={split_counts}")
    print(f"Excluded conflicting rows={summary['excluded_conflicting_rows']}, non-conflicting near-dups={summary['excluded_nonconflicting_near_duplicates']}")
    return summary


if __name__ == "__main__":
    prepare_datasets()
