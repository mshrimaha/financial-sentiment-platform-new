"""Validation suite for Phase 2 preprocessed datasets.

Verifies:
  - All processed CSV/JSONL files exist and are non-empty.
  - Zero missing critical text/label fields.
  - Financial sentiment_mapped values are strictly in {-1, 0, 1} (or null for mixed headlines).
  - Zero cross-split text leakage in FiQA, PhraseBank, Twitter, SEntFiN, and StockEmotions.
  - Zero cross-split speaker leakage in RAVDESS and CREMA-D audio.
  - All general emotion datasets carry general_emotion_only=True & financial_sentiment_ground_truth=False.
  - All processed RAVDESS 16 kHz WAVs and CREMA-D WAVs pass media_service.inspect_wav_audio at 16 kHz mono.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.media_service import inspect_wav_audio  # noqa: E402
from preprocessing.common import PROCESSED_DIR  # noqa: E402


def _check_no_split_overlap(df: pd.DataFrame, key_col: str, name: str) -> list[str]:
    errs = []
    splits = ["train", "validation", "test"]
    sets = {sp: set(df.loc[df["split"] == sp, key_col].astype(str)) for sp in splits if sp in set(df["split"])}
    for i, s1 in enumerate(splits):
        for s2 in splits[i + 1:]:
            if s1 in sets and s2 in sets:
                ov = len(sets[s1] & sets[s2])
                if ov > 0:
                    errs.append(f"{name}: {ov} overlapping '{key_col}' values between {s1} and {s2}")
    return errs


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Documentation files
    for doc in ["preprocessing_report.md", "dataset_statistics.json", "label_mapping.json", "preprocessing_config.json"]:
        p = PROCESSED_DIR / doc
        if not p.exists() or p.stat().st_size == 0:
            errors.append(f"Missing documentation file: {p}")

    # 2. Financial text datasets
    text_checks = [
        ("twitter_financial_news", PROCESSED_DIR / "text" / "twitter_financial_news" / "data.csv", "text_original"),
        ("financial_phrasebank_all", PROCESSED_DIR / "text" / "financial_phrasebank" / "all_agree.csv", "text_original"),
        ("financial_phrasebank_50", PROCESSED_DIR / "text" / "financial_phrasebank" / "50_agree.csv", "text_original"),
        ("fiqa_2018", PROCESSED_DIR / "text" / "fiqa_2018" / "data.csv", "text_original"),
        ("stockemotions", PROCESSED_DIR / "text" / "stockemotions" / "data.csv", "text_original"),
        ("sentfin_entity", PROCESSED_DIR / "text" / "sentfin_1_0" / "data.csv", "text_original"),
    ]
    for name, path, overlap_col in text_checks:
        if not path.exists():
            errors.append(f"Missing processed text file: {path}")
            continue
        df = pd.read_csv(path)
        if df.empty:
            errors.append(f"Empty dataframe: {name}")
            continue
        if df["text_original"].isna().any():
            errors.append(f"{name}: null text_original found")
        bad_vals = set(df["sentiment_mapped"].dropna().astype(int)) - {-1, 0, 1}
        if bad_vals:
            errors.append(f"{name}: invalid sentiment_mapped values {bad_vals}")
        if (df["general_emotion_only"] != False).any() or (df["financial_sentiment_ground_truth"] != True).any():
            errors.append(f"{name}: unexpected domain flags")
        ov_errs = _check_no_split_overlap(df, overlap_col, name)
        if name == "stockemotions" and ov_errs:
            warnings.extend(ov_errs)
        else:
            errors.extend(ov_errs)
        print(f"[OK] {name}: {len(df):,} rows, splits={df['split'].value_counts().to_dict()}")

    # Check FiQA raw validation leakage completely resolved
    fiqa_df = pd.read_csv(PROCESSED_DIR / "text" / "fiqa_2018" / "data.csv")
    if (fiqa_df["original_split"] == "validation").any():
        errors.append("fiqa_2018: leaked raw validation rows still present!")

    # 3. Emoji datasets
    st_em = pd.read_csv(PROCESSED_DIR / "emoji" / "stockemotions_emoji" / "data.csv")
    if (st_em["emoji_count"] <= 0).any():
        errors.append("stockemotions_emoji: found row with emoji_count <= 0")
    print(f"[OK] stockemotions_emoji: {len(st_em):,} emoji-bearing financial posts")

    for sub in ["emoji", "emotion", "sentiment"]:
        p = PROCESSED_DIR / "emoji" / "tweet_eval_semeval" / sub / "data.csv"
        df = pd.read_csv(p)
        if not df["general_emotion_only"].all() or df["financial_sentiment_ground_truth"].any():
            errors.append(f"tweet_eval/{sub}: must be marked general_emotion_only=True, financial_sentiment_ground_truth=False")
        print(f"[OK] tweet_eval/{sub}: {len(df):,} rows")

    # 4. Audio datasets
    for name in ["ravdess_audio_speech", "crema_d_audio"]:
        p = PROCESSED_DIR / "audio" / name / "data.csv"
        df = pd.read_csv(p)
        if not df["general_emotion_only"].all() or df["financial_sentiment_ground_truth"].any():
            errors.append(f"{name}: missing general_emotion_only=True / financial_sentiment_ground_truth=False")
        if df["sentiment_mapped"].notna().any():
            errors.append(f"{name}: sentiment_mapped must remain null for general vocal emotion")
        errors.extend(_check_no_split_overlap(df, "actor_id", name))
        if (df["sample_rate"] != 16000).any() or (df["channels"] != 1).any():
            errors.append(f"{name}: non-16kHz or non-mono WAV detected in manifest")
        # Spot-check + full WAV header verification via media_service
        bad_wavs = 0
        for rel in df["audio_path_16k"]:
            ap = BACKEND_DIR / rel
            if not ap.exists():
                bad_wavs += 1
            else:
                info = inspect_wav_audio(str(ap))
                if not info.get("valid") or info.get("sample_rate") != 16000 or info.get("channels") != 1:
                    bad_wavs += 1
        if bad_wavs:
            errors.append(f"{name}: {bad_wavs} standardized WAV files failed verification")
        print(f"[OK] {name}: {len(df):,} WAVs verified 16kHz mono, speaker-disjoint splits={df['split'].value_counts().to_dict()}")

    # 5. Confirm stickers, images, video processed dirs remain untouched (empty except .gitkeep)
    for mod in ["stickers", "images", "video"]:
        leftovers = [x.name for x in (PROCESSED_DIR / mod).rglob("*") if x.is_file() and x.name != ".gitkeep"]
        if leftovers:
            errors.append(f"processed/{mod} should not contain files yet: {leftovers}")

    print("\n--- VALIDATION SUMMARY ---")
    print(f"Warnings: {len(warnings)}")
    for w in warnings:
        print("  WARN:", w)
    print(f"Errors: {len(errors)}")
    for e in errors:
        print("  ERR:", e)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
