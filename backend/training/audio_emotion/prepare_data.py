"""Speaker-disjoint dataset inspection & preparation for Phase 3C Audio Emotion.

Loads processed 16 kHz mono WAV metadata from ravdess_audio_speech and crema_d_audio:
  - Preserves original dataset_id, actor_id, emotion_label, sample_rate, duration_sec.
  - Verifies zero cross-split speaker leakage in every dataset and combined view.
  - Excludes CREMA-D's 1 silent recording (1076_MTI_SAD_XX.wav, rms=0.0, is_empty=True)
    and logs the exclusion explicitly.
  - Builds common 6-class manifests (angry, disgust, fear, happy, neutral, sad) WITHOUT
    merging RAVDESS calm into neutral (calm & surprised remain strictly in ravdess_8class).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.audio_emotion.config import (  # noqa: E402
    COMMON_6_LABELS,
    CREMA_D_CSV,
    DATA_DIR,
    ORIGINAL_TO_COMMON_6,
    RAVDESS_8_LABELS,
    RAVDESS_CSV,
    RAVDESS_EXCLUDED_FROM_COMMON_6,
    REPORTS_DIR,
)


def _check_speaker_leakage(df: pd.DataFrame) -> int:
    splits = ["train", "validation", "test"]
    sets = {sp: set(df.loc[df["split"] == sp, "actor_id"].astype(str)) for sp in splits}
    return (
        len(sets["train"] & sets["validation"])
        + len(sets["train"] & sets["test"])
        + len(sets["validation"] & sets["test"])
    )


def _dataset_stats(df: pd.DataFrame) -> dict[str, Any]:
    return {
        "rows": int(len(df)),
        "actors": int(df["actor_id"].nunique()),
        "splits": {k: int(v) for k, v in df["split"].value_counts().to_dict().items()},
        "actors_by_split": {
            sp: int(df.loc[df["split"] == sp, "actor_id"].nunique())
            for sp in ("train", "validation", "test")
        },
        "emotion_counts": {k: int(v) for k, v in df["emotion_label"].value_counts().to_dict().items()},
        "sample_rates": {str(k): int(v) for k, v in df["sample_rate"].value_counts().to_dict().items()},
        "channels": {str(k): int(v) for k, v in df["channels"].value_counts().to_dict().items()},
        "duration_sec": {
            "min": round(float(df["duration_sec"].min()), 3),
            "median": round(float(df["duration_sec"].median()), 3),
            "mean": round(float(df["duration_sec"].mean()), 3),
            "max": round(float(df["duration_sec"].max()), 3),
        },
        "silent_recordings": int(df["is_empty"].sum()),
        "speaker_cross_split_overlap": _check_speaker_leakage(df),
    }


def _standardize_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({
        "record_id": df["record_id"].astype(str),
        "dataset_id": df["dataset_id"].astype(str),
        "split": df["split"].astype(str),
        "actor_id": df["actor_id"].astype(str),
        "emotion_label": df["emotion_label"].astype(str),
        "common_emotion_label": df["emotion_label"].astype(str).map(ORIGINAL_TO_COMMON_6),
        "emotion_intensity": df["emotion_intensity"].astype(str),
        "audio_path_16k": df["audio_path_16k"].astype(str),
        "sample_rate": df["sample_rate"].astype(int),
        "channels": df["channels"].astype(int),
        "duration_sec": df["duration_sec"].astype(float),
        "rms": df["rms"].astype(float),
        "is_empty": df["is_empty"].astype(bool),
        "general_emotion_only": df["general_emotion_only"].astype(bool),
        "financial_sentiment_ground_truth": df["financial_sentiment_ground_truth"].astype(bool),
    })
    return out


def prepare_audio_data() -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    rav_raw = pd.read_csv(RAVDESS_CSV)
    cre_raw = pd.read_csv(CREMA_D_CSV)

    # Assert strict general-emotion-only metadata before touching any files
    assert bool(rav_raw["general_emotion_only"].all()) and not bool(rav_raw["financial_sentiment_ground_truth"].any())
    assert bool(cre_raw["general_emotion_only"].all()) and not bool(cre_raw["financial_sentiment_ground_truth"].any())

    rav = _standardize_frame(rav_raw)
    cre = _standardize_frame(cre_raw)

    # Verify all referenced 16 kHz WAVs exist on disk
    all_raw = pd.concat([rav, cre], ignore_index=True)
    missing_files = [
        p for p in all_raw["audio_path_16k"].tolist() if not (BACKEND_DIR / p).exists()
    ]
    assert not missing_files, f"Missing WAV files on disk: {missing_files[:5]}"

    raw_stats = {
        "ravdess_audio_speech": _dataset_stats(rav),
        "crema_d_audio": _dataset_stats(cre),
    }

    # Document silent exclusions explicitly
    silent_df = all_raw[all_raw["is_empty"]].copy()
    silent_exclusions = silent_df[
        ["record_id", "dataset_id", "split", "actor_id", "emotion_label", "audio_path_16k", "duration_sec", "rms"]
    ].to_dict(orient="records")

    usable_all = all_raw[~all_raw["is_empty"]].copy()

    # Track A: RAVDESS native 8-class manifest (calm & surprised retained distinctly)
    rav_8 = usable_all[usable_all["dataset_id"] == "ravdess_audio_speech"].copy()
    rav_8 = rav_8.sort_values(["split", "record_id"]).reset_index(drop=True)
    assert set(rav_8["emotion_label"].unique()) == set(RAVDESS_8_LABELS)
    assert _check_speaker_leakage(rav_8) == 0

    # Document RAVDESS calm/surprised excluded from common 6-class taxonomy
    rav_excluded_6 = rav_8[rav_8["emotion_label"].isin(RAVDESS_EXCLUDED_FROM_COMMON_6)].copy()
    rav_excluded_counts = {k: int(v) for k, v in rav_excluded_6["emotion_label"].value_counts().to_dict().items()}

    # Track B: Common 6-class manifests (non-silent + mapped to 6 common labels)
    common_6 = usable_all[usable_all["common_emotion_label"].isin(COMMON_6_LABELS)].copy()
    common_6 = common_6.sort_values(["dataset_id", "split", "record_id"]).reset_index(drop=True)
    assert _check_speaker_leakage(common_6) == 0

    rav_6 = common_6[common_6["dataset_id"] == "ravdess_audio_speech"].reset_index(drop=True)
    cre_6 = common_6[common_6["dataset_id"] == "crema_d_audio"].reset_index(drop=True)

    # Save master manifests (usable_all with common_emotion_label possibly NaN for calm/surprised, plus track CSVs)
    usable_all.sort_values(["dataset_id", "split", "record_id"]).to_csv(
        DATA_DIR / "all_usable_manifest.csv", index=False, encoding="utf-8"
    )
    rav_8.to_csv(DATA_DIR / "ravdess_8class_manifest.csv", index=False, encoding="utf-8")
    common_6.to_csv(DATA_DIR / "combined_6class_manifest.csv", index=False, encoding="utf-8")
    rav_6.to_csv(DATA_DIR / "ravdess_6class_manifest.csv", index=False, encoding="utf-8")
    cre_6.to_csv(DATA_DIR / "crema_d_6class_manifest.csv", index=False, encoding="utf-8")

    # Save combined split CSVs for strict train/val/test accounting
    for sp in ("train", "validation", "test"):
        common_6[common_6["split"] == sp].to_csv(DATA_DIR / f"combined_6class_{sp}.csv", index=False, encoding="utf-8")

    label_mapping = {
        "common_6_labels": COMMON_6_LABELS,
        "ravdess_8_labels": RAVDESS_8_LABELS,
        "original_to_common_6": ORIGINAL_TO_COMMON_6,
        "ravdess_excluded_from_common_6": {
            "labels": sorted(RAVDESS_EXCLUDED_FROM_COMMON_6),
            "counts": rav_excluded_counts,
            "policy": "Preserved in ravdess_8class; explicitly excluded from common 6-class models. Calm is NEVER merged into neutral.",
        },
        "silent_recordings_excluded": silent_exclusions,
    }
    with open(REPORTS_DIR / "label_mapping.json", "w", encoding="utf-8") as f:
        json.dump(label_mapping, f, indent=2)

    summary = {
        "raw_stats": raw_stats,
        "missing_wav_files": len(missing_files),
        "silent_exclusions": silent_exclusions,
        "tracks": {
            "combined_6class": {
                "rows": int(len(common_6)),
                "actors": int(common_6["actor_id"].nunique()),
                "splits": {k: int(v) for k, v in common_6["split"].value_counts().to_dict().items()},
                "by_dataset_and_split": {
                    ds: {sp: int(len(common_6[(common_6["dataset_id"] == ds) & (common_6["split"] == sp)])) for sp in ("train", "validation", "test")}
                    for ds in ("ravdess_audio_speech", "crema_d_audio")
                },
                "common_emotion_counts": {
                    k: int(v) for k, v in common_6["common_emotion_label"].value_counts().reindex(COMMON_6_LABELS, fill_value=0).to_dict().items()
                },
                "speaker_cross_split_overlap": _check_speaker_leakage(common_6),
            },
            "ravdess_8class": {
                "rows": int(len(rav_8)),
                "actors": int(rav_8["actor_id"].nunique()),
                "splits": {k: int(v) for k, v in rav_8["split"].value_counts().to_dict().items()},
                "emotion_counts": {
                    k: int(v) for k, v in rav_8["emotion_label"].value_counts().reindex(RAVDESS_8_LABELS, fill_value=0).to_dict().items()
                },
                "speaker_cross_split_overlap": _check_speaker_leakage(rav_8),
            },
            "ravdess_6class": {
                "rows": int(len(rav_6)),
                "actors": int(rav_6["actor_id"].nunique()),
                "splits": {k: int(v) for k, v in rav_6["split"].value_counts().to_dict().items()},
                "common_emotion_counts": {
                    k: int(v) for k, v in rav_6["common_emotion_label"].value_counts().reindex(COMMON_6_LABELS, fill_value=0).to_dict().items()
                },
                "speaker_cross_split_overlap": _check_speaker_leakage(rav_6),
            },
            "crema_d_6class": {
                "rows": int(len(cre_6)),
                "actors": int(cre_6["actor_id"].nunique()),
                "splits": {k: int(v) for k, v in cre_6["split"].value_counts().to_dict().items()},
                "common_emotion_counts": {
                    k: int(v) for k, v in cre_6["common_emotion_label"].value_counts().reindex(COMMON_6_LABELS, fill_value=0).to_dict().items()
                },
                "speaker_cross_split_overlap": _check_speaker_leakage(cre_6),
            },
        },
        "general_emotion_only": True,
        "financial_sentiment_ground_truth": False,
    }
    with open(REPORTS_DIR / "data_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("Prepared audio manifests:")
    print(f"  combined_6class: {summary['tracks']['combined_6class']['splits']} (actors={summary['tracks']['combined_6class']['actors']}, overlap=0)")
    print(f"  ravdess_8class:  {summary['tracks']['ravdess_8class']['splits']} (actors={summary['tracks']['ravdess_8class']['actors']}, overlap=0)")
    print(f"  crema_d_6class:  {summary['tracks']['crema_d_6class']['splits']} (actors={summary['tracks']['crema_d_6class']['actors']}, overlap=0)")
    print(f"  excluded silent: {[x['record_id'] for x in silent_exclusions]}")
    print(f"  excluded RAVDESS classes from 6-class: {rav_excluded_counts}")
    return summary


if __name__ == "__main__":
    prepare_audio_data()
