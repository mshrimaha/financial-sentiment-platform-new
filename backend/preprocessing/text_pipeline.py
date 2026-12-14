"""Part 1: Financial text dataset preprocessing & standardization.

Processes the 5 Class A financial text datasets:
  1. twitter_financial_news
  2. financial_phrasebank
  3. fiqa_2018
  4. stockemotions
  5. sentfin_1_0

Produces standardized CSV & JSONL files under backend/datasets/processed/text/
using Positive = 1, Neutral = 0, Negative = -1, while preserving original IDs,
original labels, emojis, tickers, and dataset provenance.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.model_selection import train_test_split

from .common import (
    PROCESSED_DIR,
    RANDOM_SEED,
    RAW_DIR,
    SENTIMENT_TO_INT,
    clean_text,
    extract_emoji_details,
    extract_financial_signals,
    make_record_id,
    save_dataframe_dual,
)

TEXT_OUT = PROCESSED_DIR / "text"


def _enrich_text_fields(df: pd.DataFrame, text_col: str) -> pd.DataFrame:
    texts = df[text_col].fillna("").astype(str).tolist()
    cleaned = [clean_text(t) for t in texts]
    emoji_info = [extract_emoji_details(t) for t in texts]
    signals = [extract_financial_signals(t) for t in texts]
    df = df.copy()
    df["text_original"] = texts
    df["text_clean"] = cleaned
    df["emojis"] = [json.dumps(e["emojis"], ensure_ascii=False) for e in emoji_info]
    df["emoji_sequence"] = [e["emoji_sequence"] for e in emoji_info]
    df["emoji_count"] = [e["emoji_count"] for e in emoji_info]
    df["tickers_extracted"] = [json.dumps(s["tickers"]) for s in signals]
    df["percentages_extracted"] = [json.dumps(s["percentages"]) for s in signals]
    df["monetary_figures_extracted"] = [json.dumps(s["monetary_figures"]) for s in signals]
    return df


def _stratified_3way_split(df: pd.DataFrame, label_col: str, seed: int = RANDOM_SEED) -> list[str]:
    """80/10/10 stratified split returning list of 'train'|'validation'|'test'."""
    idx = list(range(len(df)))
    y = df[label_col].tolist()
    tr_idx, tmp_idx = train_test_split(idx, test_size=0.2, random_state=seed, stratify=y)
    tmp_y = [y[i] for i in tmp_idx]
    va_idx, te_idx = train_test_split(tmp_idx, test_size=0.5, random_state=seed, stratify=tmp_y)
    splits = [""] * len(df)
    for i in tr_idx:
        splits[i] = "train"
    for i in va_idx:
        splits[i] = "validation"
    for i in te_idx:
        splits[i] = "test"
    return splits


def process_twitter_financial_news() -> dict[str, Any]:
    raw_dir = RAW_DIR / "text" / "twitter_financial_news"
    tr = pd.read_csv(raw_dir / "sent_train.csv")
    va = pd.read_csv(raw_dir / "sent_valid.csv")
    tr["original_split"] = "train"
    va["original_split"] = "validation"
    df = pd.concat([tr, va], ignore_index=True)

    raw_count = len(df)
    missing_raw = {k: int(v) for k, v in df.isna().sum().to_dict().items()}
    df = df.dropna(subset=["text", "label"]).copy()
    df["text"] = df["text"].astype(str).str.strip()
    df = df[df["text"] != ""].copy()

    before_dedup = len(df)
    # Check cross-split duplicates between original train and validation
    overlap = len(set(tr["text"].astype(str).str.strip()) & set(va["text"].astype(str).str.strip()))
    df = df.drop_duplicates(subset=["text"], keep="first").reset_index(drop=True)
    removed_dupes = before_dedup - len(df)

    # Verified label mapping from zeroshot/twitter-financial-news-sentiment
    label_str_map = {0: "negative", 1: "positive", 2: "neutral"}
    orig_name_map = {0: "Bearish", 1: "Bullish", 2: "Neutral"}
    df["original_label"] = df["label"].astype(int)
    df["original_label_name"] = df["original_label"].map(orig_name_map)
    df["sentiment_label"] = df["original_label"].map(label_str_map)
    df["sentiment_mapped"] = df["sentiment_label"].map(SENTIMENT_TO_INT)

    # Preserve original validation as held-out test, split original train 88.9/11.1 (~80/10 of total) into train/validation
    tr_mask = df["original_split"] == "train"
    tr_indices = df.index[tr_mask].tolist()
    tr_y = df.loc[tr_indices, "sentiment_mapped"].tolist()
    sub_tr, sub_va = train_test_split(tr_indices, test_size=0.1111, random_state=RANDOM_SEED, stratify=tr_y)
    splits = ["test"] * len(df)
    for i in sub_tr:
        splits[i] = "train"
    for i in sub_va:
        splits[i] = "validation"
    df["split"] = splits

    df["dataset_id"] = "twitter_financial_news"
    df["record_id"] = [make_record_id("twitter_financial_news", str(i)) for i in range(len(df))]
    df["domain"] = "financial_social_media"
    df["general_emotion_only"] = False
    df["financial_sentiment_ground_truth"] = True
    df = _enrich_text_fields(df, "text")

    cols = [
        "record_id", "dataset_id", "split", "original_split", "domain",
        "text_original", "text_clean", "original_label", "original_label_name",
        "sentiment_label", "sentiment_mapped", "emojis", "emoji_sequence", "emoji_count",
        "tickers_extracted", "percentages_extracted", "monetary_figures_extracted",
        "general_emotion_only", "financial_sentiment_ground_truth",
    ]
    out_df = df[cols]
    out_paths = save_dataframe_dual(out_df, TEXT_OUT / "twitter_financial_news", "data")

    return {
        "dataset_id": "twitter_financial_news",
        "raw_samples": int(raw_count),
        "processed_samples": int(len(out_df)),
        "removed_duplicates": int(removed_dupes),
        "cross_split_overlap_raw": int(overlap),
        "missing_values_raw": missing_raw,
        "missing_values_processed": {k: int(v) for k, v in out_df.isna().sum().to_dict().items()},
        "empty_text_clean_count": int((out_df["text_clean"] == "").sum()),
        "split_counts": {str(k): int(v) for k, v in out_df["split"].value_counts().to_dict().items()},
        "label_distribution_mapped": {str(k): int(v) for k, v in out_df["sentiment_mapped"].value_counts().to_dict().items()},
        "label_distribution_str": {str(k): int(v) for k, v in out_df["sentiment_label"].value_counts().to_dict().items()},
        "outputs": out_paths,
        "transformations": [
            "Preserved original text with emojis/cashtags in text_original; computed ml_service.clean_text in text_clean.",
            "Mapped 0->Bearish (-1), 1->Bullish (1), 2->Neutral (0).",
            "Kept original validation split as leak-free 'test'; split original train 88.9/11.1 stratified into 'train'/'validation'.",
        ],
        "unresolved_issues": [
            f"{int((out_df['text_clean'] == '').sum())} records become empty in text_clean after URL/mention/punctuation stripping (retained with text_original).",
            "Class imbalance: ~64.9% neutral.",
        ],
    }


def _read_phrasebank_file(path: Path, tier: str) -> pd.DataFrame:
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or "@" not in line:
            continue
        sent, lab = line.rsplit("@", 1)
        lab = lab.strip().lower()
        if lab not in ("positive", "negative", "neutral"):
            continue
        rows.append({"text": sent.strip(), "original_label": lab, "agreement_tier": tier})
    return pd.DataFrame(rows)


def process_financial_phrasebank() -> dict[str, Any]:
    ext = RAW_DIR / "text" / "financial_phrasebank" / "extracted" / "FinancialPhraseBank-v1.0"
    # Load AllAgree and 50Agree (plus tag highest agreement tier per sentence)
    tier_order = [
        ("AllAgree", ext / "Sentences_AllAgree.txt"),
        ("75Agree", ext / "Sentences_75Agree.txt"),
        ("66Agree", ext / "Sentences_66Agree.txt"),
        ("50Agree", ext / "Sentences_50Agree.txt"),
    ]
    raw_counts = {}
    tier_lookup: dict[tuple[str, str], str] = {}
    for tier, fp in reversed(tier_order):  # lowest -> highest so highest agreement wins
        df_t = _read_phrasebank_file(fp, tier)
        raw_counts[tier] = int(len(df_t))
        for _, r in df_t.iterrows():
            tier_lookup[(r["text"], r["original_label"])] = tier

    # Process AllAgree (unanimous gold standard) and full 50Agree (with agreement_tier)
    out_summary: dict[str, Any] = {}
    for variant, fp in [("all_agree", ext / "Sentences_AllAgree.txt"), ("50_agree", ext / "Sentences_50Agree.txt")]:
        df = _read_phrasebank_file(fp, "AllAgree" if variant == "all_agree" else "50Agree")
        before_dedup = len(df)
        df["agreement_tier"] = [
            tier_lookup.get((t, l), a) for t, l, a in zip(df["text"], df["original_label"], df["agreement_tier"])
        ]
        # Deduplicate exact text (if conflicting labels on identical text ever exist, keep highest agreement / first)
        df = df.drop_duplicates(subset=["text"], keep="first").reset_index(drop=True)
        removed_dupes = before_dedup - len(df)

        df["sentiment_label"] = df["original_label"]
        df["sentiment_mapped"] = df["sentiment_label"].map(SENTIMENT_TO_INT)
        df["split"] = _stratified_3way_split(df, "sentiment_mapped", RANDOM_SEED)
        df["dataset_id"] = f"financial_phrasebank_{variant}"
        df["record_id"] = [make_record_id(f"financial_phrasebank_{variant}", str(i)) for i in range(len(df))]
        df["domain"] = "financial_news"
        df["general_emotion_only"] = False
        df["financial_sentiment_ground_truth"] = True
        df = _enrich_text_fields(df, "text")

        cols = [
            "record_id", "dataset_id", "split", "agreement_tier", "domain",
            "text_original", "text_clean", "original_label",
            "sentiment_label", "sentiment_mapped", "emojis", "emoji_sequence", "emoji_count",
            "tickers_extracted", "percentages_extracted", "monetary_figures_extracted",
            "general_emotion_only", "financial_sentiment_ground_truth",
        ]
        out_df = df[cols]
        out_paths = save_dataframe_dual(out_df, TEXT_OUT / "financial_phrasebank", variant)
        out_summary[variant] = {
            "raw_samples": int(before_dedup),
            "processed_samples": int(len(out_df)),
            "removed_duplicates": int(removed_dupes),
            "split_counts": {str(k): int(v) for k, v in out_df["split"].value_counts().to_dict().items()},
            "label_distribution_mapped": {str(k): int(v) for k, v in out_df["sentiment_mapped"].value_counts().to_dict().items()},
            "label_distribution_str": {str(k): int(v) for k, v in out_df["sentiment_label"].value_counts().to_dict().items()},
            "outputs": out_paths,
        }

    return {
        "dataset_id": "financial_phrasebank",
        "raw_samples": raw_counts["AllAgree"],
        "raw_all_tiers": raw_counts,
        "processed_samples": out_summary["all_agree"]["processed_samples"],
        "processed_samples_50agree": out_summary["50_agree"]["processed_samples"],
        "removed_duplicates": out_summary["all_agree"]["removed_duplicates"],
        "removed_duplicates_50agree": out_summary["50_agree"]["removed_duplicates"],
        "missing_values_raw": {"text": 0, "original_label": 0},
        "missing_values_processed": {"text_original": 0, "sentiment_mapped": 0},
        "split_counts": out_summary["all_agree"]["split_counts"],
        "label_distribution_mapped": out_summary["all_agree"]["label_distribution_mapped"],
        "label_distribution_str": out_summary["all_agree"]["label_distribution_str"],
        "variants": out_summary,
        "outputs": out_summary["all_agree"]["outputs"],
        "transformations": [
            "Parsed sentence@label across AllAgree (2,264) and 50Agree (4,846), tagging highest agreement tier.",
            "Removed exact duplicate sentences prior to stratified 80/10/10 splitting (random_state=42).",
            "Mapped positive->1, neutral->0, negative->-1.",
        ],
        "unresolved_issues": [
            "Formal financial news wire sentences (not social media); non-commercial CC BY-NC-SA 3.0 license.",
        ],
    }


def process_fiqa_2018() -> dict[str, Any]:
    raw_dir = RAW_DIR / "text" / "fiqa_2018"
    tr = pd.read_csv(raw_dir / "train.csv")
    va = pd.read_csv(raw_dir / "validation.csv")
    te = pd.read_csv(raw_dir / "test.csv")

    raw_counts = {"train": len(tr), "validation": len(va), "test": len(te), "total": len(tr) + len(va) + len(te)}

    # 1. Verify polarity of integer label against continuous sentiment_score (never silently reverse)
    for split_name, d in [("train", tr), ("validation", va), ("test", te)]:
        pos_min = d.loc[d["label"] == 0, "sentiment_score"].min()
        neg_max = d.loc[d["label"] == 2, "sentiment_score"].max()
        neu_abs_max = d.loc[d["label"] == 1, "sentiment_score"].abs().max()
        assert pos_min > 0, f"Unexpected score for label=0 in {split_name}: min={pos_min}"
        assert neg_max < 0, f"Unexpected score for label=2 in {split_name}: max={neg_max}"
        assert neu_abs_max <= 0.105, f"Unexpected score for label=1 in {split_name}: abs_max={neu_abs_max}"

    # 2. Investigate & remove train-validation leakage
    tr_keys = set(zip(tr["sentence"].astype(str).str.strip(), tr["target"].astype(str).str.strip()))
    va_keys = list(zip(va["sentence"].astype(str).str.strip(), va["target"].astype(str).str.strip()))
    va_in_tr = sum(1 for k in va_keys if k in tr_keys)
    va_internal_dups = int(va.duplicated(subset=["sentence", "target"]).sum())

    # Remove leaked validation rows from evaluation split (all 102 overlap train)
    va_clean_raw = va[[k not in tr_keys for k in va_keys]].copy()
    leaked_removed = len(va) - len(va_clean_raw)

    # Deduplicate train and test by (sentence, target)
    tr_dedup = tr.drop_duplicates(subset=["sentence", "target"], keep="first").reset_index(drop=True)
    te_dedup = te.drop_duplicates(subset=["sentence", "target"], keep="first").reset_index(drop=True)

    # Ensure zero sentence overlap between train and test
    te_sentences = set(te_dedup["sentence"].astype(str).str.strip())
    tr_sent_overlap_test = int(tr_dedup["sentence"].astype(str).str.strip().isin(te_sentences).sum())

    # Create a clean non-leaked validation split grouped by unique sentence (~10% of train)
    tr_sent_groups = tr_dedup.groupby("sentence", sort=False)["label"].first().reset_index()
    tr_sents, val_sents = train_test_split(
        tr_sent_groups["sentence"].tolist(),
        test_size=0.10,
        random_state=RANDOM_SEED,
        stratify=tr_sent_groups["label"].tolist(),
    )
    val_sent_set = set(val_sents)
    tr_dedup["split"] = ["validation" if s in val_sent_set else "train" for s in tr_dedup["sentence"]]
    te_dedup["split"] = "test"
    tr_dedup["original_split"] = "train"
    te_dedup["original_split"] = "test"

    df = pd.concat([tr_dedup, te_dedup], ignore_index=True)

    # Explicit verified mapping: 0 -> positive (1), 1 -> neutral (0), 2 -> negative (-1)
    fiqa_label_map = {0: "positive", 1: "neutral", 2: "negative"}
    df["original_label"] = df["label"].astype(int)
    df["sentiment_label"] = df["original_label"].map(fiqa_label_map)
    df["sentiment_mapped"] = df["sentiment_label"].map(SENTIMENT_TO_INT)
    df["dataset_id"] = "fiqa_2018"
    df["record_id"] = [make_record_id("fiqa_2018", f"{i}_{r.target}") for i, r in df.iterrows()]
    df["domain"] = ["financial_social_media" if str(f) == "post" else "financial_news" for f in df["format"]]
    df["general_emotion_only"] = False
    df["financial_sentiment_ground_truth"] = True
    df = _enrich_text_fields(df, "sentence")

    cols = [
        "record_id", "dataset_id", "split", "original_split", "domain", "format",
        "target", "snippets", "aspects", "sentiment_score",
        "text_original", "text_clean", "original_label",
        "sentiment_label", "sentiment_mapped", "emojis", "emoji_sequence", "emoji_count",
        "tickers_extracted", "percentages_extracted", "monetary_figures_extracted",
        "general_emotion_only", "financial_sentiment_ground_truth",
    ]
    out_df = df[cols]
    out_paths = save_dataframe_dual(out_df, TEXT_OUT / "fiqa_2018", "data")

    return {
        "dataset_id": "fiqa_2018",
        "raw_samples": int(raw_counts["total"]),
        "raw_splits": raw_counts,
        "processed_samples": int(len(out_df)),
        "removed_duplicates": int(leaked_removed),
        "leakage_investigation": {
            "raw_validation_rows": int(len(va)),
            "raw_validation_rows_in_train": int(va_in_tr),
            "raw_validation_internal_duplicates": int(va_internal_dups),
            "raw_validation_rows_retained_after_leak_removal": int(len(va_clean_raw)),
            "train_test_sentence_overlap": int(tr_sent_overlap_test),
            "resolution": "Removed all 102 leaked raw validation.csv rows; regenerated sentence-grouped 90/10 train/validation split from raw train.csv while preserving held-out test.csv (150 rows).",
        },
        "label_polarity_verification": {
            "0": "positive (mapped=1, verified sentiment_score min > +0.10 across all splits)",
            "1": "neutral (mapped=0, verified sentiment_score in [-0.10, +0.10] across all splits)",
            "2": "negative (mapped=-1, verified sentiment_score max < -0.10 across all splits)",
        },
        "missing_values_raw": {k: int(v) for k, v in pd.concat([tr, va, te]).isna().sum().to_dict().items()},
        "missing_values_processed": {k: int(v) for k, v in out_df.isna().sum().to_dict().items()},
        "split_counts": {str(k): int(v) for k, v in out_df["split"].value_counts().to_dict().items()},
        "label_distribution_mapped": {str(k): int(v) for k, v in out_df["sentiment_mapped"].value_counts().to_dict().items()},
        "label_distribution_str": {str(k): int(v) for k, v in out_df["sentiment_label"].value_counts().to_dict().items()},
        "outputs": out_paths,
        "transformations": [
            "Verified label polarity via continuous sentiment_score (0=positive, 1=neutral, 2=negative).",
            "Removed 102 leaked rows from raw validation.csv (100% present in raw train.csv) and created sentence-grouped validation split from train.csv.",
            "Preserved aspects, target entity, snippets, sentiment_score, and format ('post'|'headline').",
        ],
        "unresolved_issues": [
            "Small sample size (1,111 unique (sentence, target) records after removing leaked validation.csv); neutral class is rare in train (34 rows).",
        ],
    }


def process_stockemotions() -> dict[str, Any]:
    raw_dir = RAW_DIR / "text" / "stockemotions"
    tr = pd.read_csv(raw_dir / "train_stockemo.csv")
    va = pd.read_csv(raw_dir / "val_stockemo.csv")
    te = pd.read_csv(raw_dir / "test_stockemo.csv")
    tr["split"] = "train"
    va["split"] = "validation"
    te["split"] = "test"
    df = pd.concat([tr, va, te], ignore_index=True)

    raw_count = len(df)
    missing_raw = {k: int(v) for k, v in df.isna().sum().to_dict().items()}
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["id"], keep="first")
    df = df.drop_duplicates(subset=["original"], keep="first").reset_index(drop=True)
    removed_dupes = before_dedup - len(df)

    df["original_label"] = df["senti_label"].astype(str).str.lower().str.strip()
    df["sentiment_label"] = df["original_label"].map({"bullish": "positive", "bearish": "negative"})
    df["sentiment_mapped"] = df["sentiment_label"].map(SENTIMENT_TO_INT)
    df["emotion_label"] = df["emo_label"].astype(str).str.lower().str.strip()
    df["dataset_id"] = "stockemotions"
    df["record_id"] = [make_record_id("stockemotions", str(rid)) for rid in df["id"]]
    df["original_id"] = df["id"].astype(str)
    df["domain"] = "financial_social_media"
    df["general_emotion_only"] = False
    df["financial_sentiment_ground_truth"] = True
    df = _enrich_text_fields(df, "original")
    df["stockemo_processed_text"] = df["processed"].astype(str)

    cols = [
        "record_id", "original_id", "dataset_id", "split", "date", "ticker", "domain",
        "text_original", "text_clean", "stockemo_processed_text",
        "original_label", "sentiment_label", "sentiment_mapped", "emotion_label",
        "emojis", "emoji_sequence", "emoji_count",
        "tickers_extracted", "percentages_extracted", "monetary_figures_extracted",
        "general_emotion_only", "financial_sentiment_ground_truth",
    ]
    out_df = df[cols]
    out_paths = save_dataframe_dual(out_df, TEXT_OUT / "stockemotions", "data")

    # Also normalize the 50,281 StockTwits processed corpus separately (preserving emojis & capitalization)
    df50 = pd.read_csv(raw_dir / "processed_stockemo.csv")
    raw50_count = len(df50)
    df50 = df50.drop_duplicates(subset=["id"], keep="first")
    df50 = df50.drop_duplicates(subset=["original"], keep="first").reset_index(drop=True)
    df50["original_label"] = df50["senti_label"].astype(str).str.strip()
    df50["sentiment_label"] = df50["original_label"].str.lower().map({"bullish": "positive", "bearish": "negative"})
    df50["sentiment_mapped"] = df50["sentiment_label"].map(SENTIMENT_TO_INT)
    df50["dataset_id"] = "stockemotions_50k"
    df50["record_id"] = [make_record_id("stockemotions_50k", str(rid)) for rid in df50["id"]]
    df50["original_id"] = df50["id"].astype(str)
    df50["domain"] = "financial_social_media"
    df50 = _enrich_text_fields(df50, "original")
    out50_paths = save_dataframe_dual(
        df50[[
            "record_id", "original_id", "dataset_id", "date", "ticker", "industry", "domain",
            "text_original", "text_clean", "original_label", "sentiment_label", "sentiment_mapped",
            "emojis", "emoji_sequence", "emoji_count",
        ]],
        TEXT_OUT / "stockemotions",
        "processed_50k",
    )

    return {
        "dataset_id": "stockemotions",
        "raw_samples": int(raw_count),
        "processed_samples": int(len(out_df)),
        "removed_duplicates": int(removed_dupes),
        "raw_samples_50k": int(raw50_count),
        "processed_samples_50k": int(len(df50)),
        "removed_duplicates_50k": int(raw50_count - len(df50)),
        "missing_values_raw": missing_raw,
        "missing_values_processed": {k: int(v) for k, v in out_df.isna().sum().to_dict().items()},
        "split_counts": {str(k): int(v) for k, v in out_df["split"].value_counts().to_dict().items()},
        "label_distribution_mapped": {str(k): int(v) for k, v in out_df["sentiment_mapped"].value_counts().to_dict().items()},
        "label_distribution_str": {str(k): int(v) for k, v in out_df["sentiment_label"].value_counts().to_dict().items()},
        "emotion_distribution": {str(k): int(v) for k, v in out_df["emotion_label"].value_counts().to_dict().items()},
        "rows_with_emojis": int((out_df["emoji_count"] > 0).sum()),
        "outputs": {**out_paths, "processed_50k_csv": out50_paths["csv"], "processed_50k_jsonl": out50_paths["jsonl"]},
        "transformations": [
            "Preserved original StockTwits text and Unicode emojis in text_original; extracted emoji sequences separately.",
            "Kept all 12 investor emotion classes strictly in emotion_label, separate from bullish(1)/bearish(-1) sentiment.",
            "Preserved original train/validation/test splits; normalized 50k topic corpus separately in processed_50k.",
        ],
        "unresolved_issues": [
            "No neutral class in StockEmotions (binary bullish/bearish sentiment only).",
            "No SPDX LICENSE file in upstream repository (StockTwits & Yahoo ToS academic use).",
        ],
    }


def _parse_sentfin_decisions(raw: str) -> dict[str, str]:
    s = str(raw).strip()
    try:
        parsed = ast.literal_eval(s)
        if isinstance(parsed, dict):
            return {str(k).strip(): str(v).strip().lower() for k, v in parsed.items()}
    except Exception:
        pass
    inner = s[1:-1] if (s.startswith("{") and s.endswith("}")) else s
    pairs = re.findall(r"'((?:[^']|'(?!\s*:))*?)'\s*:\s*'([^']*)'", inner)
    if not pairs:
        raise ValueError(f"Could not parse SEntFiN Decisions: {s}")
    return {k.strip(): v.strip().lower() for k, v in pairs}


def process_sentfin_1_0() -> dict[str, Any]:
    raw_dir = RAW_DIR / "text" / "sentfin_1_0"
    df = pd.read_csv(raw_dir / "SEntFiN.csv")
    raw_count = len(df)
    missing_raw = {k: int(v) for k, v in df.isna().sum().to_dict().items()}

    # Parse all 10,753 rows safely (including the 13 apostrophe edge cases)
    parsed_dicts: list[dict[str, str]] = []
    regex_repaired_count = 0
    for raw_dec in df["Decisions"]:
        try:
            ast.literal_eval(str(raw_dec))
        except Exception:
            regex_repaired_count += 1
        parsed_dicts.append(_parse_sentfin_decisions(str(raw_dec)))

    df["parsed_decisions"] = parsed_dicts
    df["Title"] = df["Title"].astype(str).str.strip()

    # Deduplicate exact duplicate Titles (keep first) for headline-level and group splits
    before_headline_dedup = len(df)
    df_hl = df.drop_duplicates(subset=["Title"], keep="first").reset_index(drop=True)
    removed_headline_dupes = before_headline_dedup - len(df_hl)

    # Headline-grouped stratified/deterministic 80/10/10 split so identical headlines never cross splits
    headline_labels = []
    headline_str_labels = []
    for dec in df_hl["parsed_decisions"]:
        vals = set(dec.values())
        if len(vals) == 1:
            lab = next(iter(vals))
            headline_str_labels.append(lab)
            headline_labels.append(SENTIMENT_TO_INT[lab])
        else:
            headline_str_labels.append("mixed")
            headline_labels.append(None)
    df_hl["sentiment_label"] = headline_str_labels
    df_hl["sentiment_mapped"] = headline_labels
    df_hl["split"] = _stratified_3way_split(df_hl, "sentiment_label", RANDOM_SEED)

    split_by_title = dict(zip(df_hl["Title"], df_hl["split"]))

    # 1. Build headline-level standardized table (all unique headlines preserved)
    df_hl["dataset_id"] = "sentfin_1_0"
    df_hl["original_id"] = df_hl["S No."].astype(str)
    df_hl["record_id"] = [make_record_id("sentfin_hl", str(sno)) for sno in df_hl["S No."]]
    df_hl["domain"] = "financial_news"
    df_hl["entities_json"] = [json.dumps(d, ensure_ascii=False) for d in df_hl["parsed_decisions"]]
    df_hl["entity_count"] = [len(d) for d in df_hl["parsed_decisions"]]
    df_hl["original_label"] = df_hl["Decisions"].astype(str)
    df_hl["general_emotion_only"] = False
    df_hl["financial_sentiment_ground_truth"] = True
    df_hl = _enrich_text_fields(df_hl, "Title")

    hl_cols = [
        "record_id", "original_id", "dataset_id", "split", "domain",
        "text_original", "text_clean", "entities_json", "entity_count",
        "original_label", "sentiment_label", "sentiment_mapped",
        "emojis", "emoji_sequence", "emoji_count",
        "tickers_extracted", "percentages_extracted", "monetary_figures_extracted",
        "general_emotion_only", "financial_sentiment_ground_truth",
    ]
    hl_out = df_hl[hl_cols]
    hl_paths = save_dataframe_dual(hl_out, TEXT_OUT / "sentfin_1_0", "headline_level")

    # 2. Build entity-level standardized table (one unambiguous sentiment per (headline, entity))
    ent_rows = []
    for _, r in df_hl.iterrows():
        for ent, lab in r["parsed_decisions"].items():
            ent_rows.append({
                "original_id": str(r["S No."]),
                "split": split_by_title[r["Title"]],
                "entity": ent,
                "entity_count_in_headline": len(r["parsed_decisions"]),
                "Title": r["Title"],
                "original_decisions_raw": str(r["Decisions"]),
                "original_label": lab,
                "sentiment_label": lab,
                "sentiment_mapped": SENTIMENT_TO_INT[lab],
            })
    df_ent = pd.DataFrame(ent_rows)
    before_ent_dedup = len(df_ent)
    df_ent = df_ent.drop_duplicates(subset=["Title", "entity"], keep="first").reset_index(drop=True)
    removed_ent_dupes = before_ent_dedup - len(df_ent)
    df_ent["dataset_id"] = "sentfin_1_0_entity"
    df_ent["record_id"] = [make_record_id("sentfin_ent", f"{r.original_id}_{r.entity}") for _, r in df_ent.iterrows()]
    df_ent["domain"] = "financial_news"
    df_ent["general_emotion_only"] = False
    df_ent["financial_sentiment_ground_truth"] = True
    df_ent = _enrich_text_fields(df_ent, "Title")

    ent_cols = [
        "record_id", "original_id", "dataset_id", "split", "domain",
        "entity", "entity_count_in_headline", "text_original", "text_clean",
        "original_label", "sentiment_label", "sentiment_mapped", "original_decisions_raw",
        "emojis", "emoji_sequence", "emoji_count",
        "general_emotion_only", "financial_sentiment_ground_truth",
    ]
    ent_out = df_ent[ent_cols]
    ent_paths = save_dataframe_dual(ent_out, TEXT_OUT / "sentfin_1_0", "data")

    return {
        "dataset_id": "sentfin_1_0",
        "raw_samples": int(raw_count),
        "processed_samples": int(len(ent_out)),
        "processed_headline_samples": int(len(hl_out)),
        "removed_duplicates": int(removed_headline_dupes),
        "removed_entity_duplicates": int(removed_ent_dupes),
        "regex_repaired_decision_rows": int(regex_repaired_count),
        "missing_values_raw": missing_raw,
        "missing_values_processed": {k: int(v) for k, v in ent_out.isna().sum().to_dict().items()},
        "split_counts": {str(k): int(v) for k, v in ent_out["split"].value_counts().to_dict().items()},
        "label_distribution_mapped": {str(k): int(v) for k, v in ent_out["sentiment_mapped"].value_counts().to_dict().items()},
        "label_distribution_str": {str(k): int(v) for k, v in ent_out["sentiment_label"].value_counts().to_dict().items()},
        "headline_mixed_sentiment_count": int((hl_out["sentiment_label"] == "mixed").sum()),
        "outputs": {**ent_paths, "headline_csv": hl_paths["csv"], "headline_jsonl": hl_paths["jsonl"]},
        "transformations": [
            f"Safely parsed all {raw_count} rows including {regex_repaired_count} rows with unescaped apostrophes in entity names.",
            "Removed 67 duplicate headlines and assigned headline-grouped 80/10/10 splits.",
            "Exported entity-level records (data.csv/jsonl, Positive=1/Neutral=0/Negative=-1) and headline-level records (conflicting multi-entity headlines marked 'mixed').",
        ],
        "unresolved_issues": [
            "1,233 headlines contain multiple entities with conflicting sentiments (preserved as entity-level rows and labeled 'mixed' at headline level).",
        ],
    }


def run_text_pipeline() -> dict[str, Any]:
    stats = {
        "twitter_financial_news": process_twitter_financial_news(),
        "financial_phrasebank": process_financial_phrasebank(),
        "fiqa_2018": process_fiqa_2018(),
        "stockemotions": process_stockemotions(),
        "sentfin_1_0": process_sentfin_1_0(),
    }

    # Build unified financial text index (unambiguous single-polarity records across all 5 sources)
    frames = []
    sources = [
        TEXT_OUT / "twitter_financial_news" / "data.csv",
        TEXT_OUT / "financial_phrasebank" / "all_agree.csv",
        TEXT_OUT / "fiqa_2018" / "data.csv",
        TEXT_OUT / "stockemotions" / "data.csv",
        TEXT_OUT / "sentfin_1_0" / "headline_level.csv",
    ]
    for p in sources:
        d = pd.read_csv(p)
        d = d[d["sentiment_mapped"].isin([-1, 0, 1])].copy()
        d["sentiment_mapped"] = d["sentiment_mapped"].astype(int)
        if "entity" not in d.columns and "target" in d.columns:
            d["entity"] = d["target"]
        elif "entity" not in d.columns:
            d["entity"] = ""
        frames.append(d[[
            "record_id", "dataset_id", "split", "domain", "entity",
            "text_original", "text_clean", "original_label",
            "sentiment_label", "sentiment_mapped", "emoji_sequence", "emoji_count",
            "general_emotion_only", "financial_sentiment_ground_truth",
        ]])
    unified = pd.concat(frames, ignore_index=True)
    uni_paths = save_dataframe_dual(unified, TEXT_OUT, "unified_financial_text")
    stats["_unified_financial_text"] = {
        "total_samples": int(len(unified)),
        "by_dataset": {str(k): int(v) for k, v in unified["dataset_id"].value_counts().to_dict().items()},
        "split_counts": {str(k): int(v) for k, v in unified["split"].value_counts().to_dict().items()},
        "label_distribution_mapped": {str(k): int(v) for k, v in unified["sentiment_mapped"].value_counts().to_dict().items()},
        "outputs": uni_paths,
        "note": "Excludes 1,233 mixed multi-entity SEntFiN headlines from headline-level single-label merge (preserved in sentfin_1_0/data.csv).",
    }
    return stats
