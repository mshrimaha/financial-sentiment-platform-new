"""Shared preprocessing utilities for FinSentinel Phase 2 pipelines.

Reuses existing backend text cleaning and signal extraction from
backend/app/services/ml_service.py without altering runtime API code.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BACKEND_DIR / "datasets" / "raw"
PROCESSED_DIR = BACKEND_DIR / "datasets" / "processed"
META_DIR = BACKEND_DIR / "datasets" / "metadata"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.ml_service import clean_text, extract_financial_signals, extract_tickers  # noqa: E402

RANDOM_SEED = 42

# Standard unified financial sentiment numeric mapping
SENTIMENT_TO_INT = {
    "positive": 1,
    "bullish": 1,
    "neutral": 0,
    "negative": -1,
    "bearish": -1,
}

# Comprehensive Unicode emoji pattern (covers emoticons, pictographs, symbols, flags, ZWJ sequences)
EMOJI_SEQ_RE = re.compile(
    "(?:"
    "[\U0001F1E6-\U0001F1FF]{2}"  # regional indicator flags
    "|[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U00002300-\U000023FF\U00002B00-\U00002BFF]"
    "(?:\uFE0F|\uFE0E|[\U0001F3FB-\U0001F3FF])?"
    "(?:\u200D[\U0001F300-\U0001FAFF\U00002600-\U000027BF\u2640\u2642\u2764]\uFE0F?)*"
    ")"
)


def extract_emoji_details(text: str) -> dict[str, Any]:
    """Extract Unicode emoji sequences without modifying or stripping surrounding text."""
    if not isinstance(text, str) or not text:
        return {"emojis": [], "emoji_sequence": "", "emoji_count": 0, "emoji_names": []}
    found = EMOJI_SEQ_RE.findall(text)
    names = []
    for seq in found:
        parts = []
        for ch in seq:
            if ch in ("\uFE0F", "\uFE0E", "\u200D"):
                continue
            parts.append(unicodedata.name(ch, f"U+{ord(ch):04X}").lower())
        names.append("+".join(parts))
    return {
        "emojis": found,
        "emoji_sequence": " ".join(found),
        "emoji_count": len(found),
        "emoji_names": names,
    }


def make_record_id(dataset_id: str, idx_or_key: str) -> str:
    digest = hashlib.sha1(f"{dataset_id}:{idx_or_key}".encode("utf-8")).hexdigest()[:16]
    return f"{dataset_id}_{digest}"


def save_dataframe_dual(df: pd.DataFrame, out_dir: Path, stem: str = "data") -> dict[str, str]:
    """Save a processed DataFrame as both UTF-8 CSV and JSONL."""
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"{stem}.csv"
    jsonl_path = out_dir / f"{stem}.jsonl"
    df.to_csv(csv_path, index=False, encoding="utf-8")
    df.to_json(jsonl_path, orient="records", lines=True, force_ascii=False)
    return {
        "csv": str(csv_path.relative_to(BACKEND_DIR)).replace("\\", "/"),
        "jsonl": str(jsonl_path.relative_to(BACKEND_DIR)).replace("\\", "/"),
    }


def save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
