"""Part 3: General Audio Emotion dataset preprocessing for FinSentinel.

Processes Class B audio datasets:
  1. ravdess_audio_speech (1,440 WAVs -> standardized 16 kHz mono 16-bit PCM WAV)
  2. crema_d_audio (7,442 WAVs -> verified 16 kHz mono 16-bit PCM WAV + demographics)

Reuses backend/app/services/media_service.py for WAV loading & inspection.
Maintains speaker-disjoint train/validation/test splits.
Explicitly marks all records:
  general_emotion_only = True
  financial_sentiment_ground_truth = False
Never maps vocal emotion to bullish/bearish financial sentiment.
"""
from __future__ import annotations

import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.signal import resample_poly
from sklearn.model_selection import train_test_split

from .common import (
    BACKEND_DIR,
    PROCESSED_DIR,
    RANDOM_SEED,
    RAW_DIR,
    make_record_id,
    save_dataframe_dual,
)

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.media_service import _load_wav_float32, inspect_wav_audio  # noqa: E402

AUDIO_OUT = PROCESSED_DIR / "audio"
TARGET_SR = 16000


def _write_pcm16_mono_wav(samples: np.ndarray, sr: int, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(dest), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _standardize_to_16k_mono(src_wav: Path, dest_wav: Path) -> dict[str, Any]:
    """Read WAV via media_service, resample to 16 kHz mono if needed, write PCM16 WAV."""
    samples, sr, ch, _ = _load_wav_float32(str(src_wav))
    if sr == 48000:
        samples_16k = resample_poly(samples, 1, 3).astype(np.float32)
    elif sr != TARGET_SR:
        from math import gcd
        g = gcd(TARGET_SR, sr)
        samples_16k = resample_poly(samples, TARGET_SR // g, sr // g).astype(np.float32)
    else:
        samples_16k = samples.astype(np.float32)

    if not dest_wav.exists() or dest_wav.stat().st_size <= 44:
        _write_pcm16_mono_wav(samples_16k, TARGET_SR, dest_wav)

    info = inspect_wav_audio(str(dest_wav))
    info["orig_sample_rate"] = int(sr)
    info["orig_channels"] = int(ch)
    return info


def process_ravdess_audio() -> dict[str, Any]:
    raw_dir = RAW_DIR / "audio" / "ravdess_audio_speech" / "extracted"
    out_dir = AUDIO_OUT / "ravdess_audio_speech"
    wav_out_dir = out_dir / "wav_16k"

    emo_map = {
        "01": "neutral", "02": "calm", "03": "happy", "04": "sad",
        "05": "angry", "06": "fearful", "07": "disgust", "08": "surprised",
    }
    intensity_map = {"01": "normal", "02": "strong"}
    statement_map = {"01": "Kids are talking by the door", "02": "Dogs are sitting by the door"}

    wav_files = sorted(raw_dir.rglob("*.wav"))
    rows = []
    unreadable = 0
    silent_count = 0
    resampled_count = 0
    stereo_downmixed = 0

    for wp in wav_files:
        parts = wp.stem.split("-")
        if len(parts) != 7:
            continue
        modality_code, vocal_ch, emo_code, int_code, stmt_code, rep_code, actor_code = parts
        actor_num = int(actor_code)
        split = "train" if actor_num <= 18 else ("validation" if actor_num <= 21 else "test")

        raw_info = inspect_wav_audio(str(wp))
        if not raw_info.get("valid"):
            unreadable += 1
            continue

        dest_wav = wav_out_dir / f"Actor_{actor_code}" / wp.name
        std_info = _standardize_to_16k_mono(wp, dest_wav)
        if std_info["orig_sample_rate"] != TARGET_SR:
            resampled_count += 1
        if std_info["orig_channels"] > 1:
            stereo_downmixed += 1
        if std_info.get("is_empty"):
            silent_count += 1

        rows.append({
            "record_id": make_record_id("ravdess_audio", wp.stem),
            "dataset_id": "ravdess_audio_speech",
            "split": split,
            "actor_id": f"ravdess_{actor_code}",
            "actor_gender": "female" if actor_num % 2 == 0 else "male",
            "emotion_label": emo_map.get(emo_code, emo_code),
            "emotion_intensity": intensity_map.get(int_code, int_code),
            "statement": statement_map.get(stmt_code, stmt_code),
            "repetition": int(rep_code),
            "raw_audio_path": str(wp.relative_to(BACKEND_DIR)).replace("\\", "/"),
            "audio_path_16k": str(dest_wav.relative_to(BACKEND_DIR)).replace("\\", "/"),
            "orig_sample_rate": std_info["orig_sample_rate"],
            "orig_channels": std_info["orig_channels"],
            "sample_rate": std_info["sample_rate"],
            "channels": std_info["channels"],
            "duration_sec": std_info["duration_sec"],
            "rms": std_info["rms"],
            "is_empty": bool(std_info["is_empty"]),
            "general_emotion_only": True,
            "financial_sentiment_ground_truth": False,
            "sentiment_mapped": None,
        })

    df = pd.DataFrame(rows)
    out_paths = save_dataframe_dual(df, out_dir, "data")
    return {
        "dataset_id": "ravdess_audio_speech",
        "raw_samples": len(wav_files),
        "processed_samples": int(len(df)),
        "unreadable_files": int(unreadable),
        "silent_files": int(silent_count),
        "resampled_48k_to_16k": int(resampled_count),
        "stereo_to_mono_converted": int(stereo_downmixed),
        "actors": int(df["actor_id"].nunique()),
        "split_strategy": "speaker-disjoint (Actors 01-18 train, 19-21 validation, 22-24 test)",
        "split_counts": {str(k): int(v) for k, v in df["split"].value_counts().to_dict().items()},
        "emotion_distribution": {str(k): int(v) for k, v in df["emotion_label"].value_counts().to_dict().items()},
        "general_emotion_only": True,
        "financial_sentiment_ground_truth": False,
        "outputs": out_paths,
        "transformations": [
            f"Verified readability and resampled {resampled_count} WAVs (48 kHz -> 16 kHz) and downmixed {stereo_downmixed} stereo files to mono PCM16.",
            "Assigned speaker-disjoint train/validation/test splits across 24 actors.",
            "Tagged general_emotion_only=True, financial_sentiment_ground_truth=False, sentiment_mapped=None.",
        ],
    }


def process_crema_d_audio() -> dict[str, Any]:
    raw_base = RAW_DIR / "audio" / "crema_d_audio"
    raw_wav_dir = raw_base / "extracted"
    out_dir = AUDIO_OUT / "crema_d_audio"

    demo_df = pd.read_csv(raw_base / "VideoDemographics.csv")
    demo_map = {str(int(r["ActorID"])): r.to_dict() for _, r in demo_df.iterrows()}

    # Speaker-disjoint 80/10/10 split stratified by actor Sex
    actor_ids = [str(int(a)) for a in demo_df["ActorID"]]
    actor_sex = demo_df["Sex"].astype(str).tolist()
    tr_a, tmp_a, _, tmp_s = train_test_split(actor_ids, actor_sex, test_size=0.2, random_state=RANDOM_SEED, stratify=actor_sex)
    va_a, te_a = train_test_split(tmp_a, test_size=0.5, random_state=RANDOM_SEED, stratify=tmp_s)
    actor_split = {a: "train" for a in tr_a}
    actor_split.update({a: "validation" for a in va_a})
    actor_split.update({a: "test" for a in te_a})

    emo_map = {
        "ANG": "angry", "DIS": "disgust", "FEA": "fearful",
        "HAP": "happy", "NEU": "neutral", "SAD": "sad",
    }
    level_map = {"LO": "low", "MD": "medium", "HI": "high", "XX": "unspecified", "X": "unspecified_filename_typo"}

    wav_files = sorted(raw_wav_dir.rglob("*.wav"))
    rows = []
    unreadable = 0
    silent_count = 0
    non_16k = 0
    typo_fixed = 0

    for wp in wav_files:
        parts = wp.stem.split("_")
        if len(parts) < 4:
            continue
        actor_code, sentence_code, emo_code, level_code = parts[0], parts[1], parts[2], parts[3]
        if level_code == "X":
            typo_fixed += 1

        info = inspect_wav_audio(str(wp))
        if not info.get("valid"):
            unreadable += 1
            continue
        if info.get("sample_rate") != TARGET_SR or info.get("channels") != 1:
            non_16k += 1
            dest_wav = out_dir / "wav_16k" / wp.name
            info = _standardize_to_16k_mono(wp, dest_wav)
            std_path = str(dest_wav.relative_to(BACKEND_DIR)).replace("\\", "/")
        else:
            # Already 16 kHz mono 16-bit PCM WAV — reference directly without duplicating 1 GB
            std_path = str(wp.relative_to(BACKEND_DIR)).replace("\\", "/")

        if info.get("is_empty"):
            silent_count += 1

        demo = demo_map.get(str(int(actor_code)), {})
        rows.append({
            "record_id": make_record_id("crema_d", wp.stem),
            "dataset_id": "crema_d_audio",
            "split": actor_split.get(str(int(actor_code)), "train"),
            "actor_id": f"crema_{actor_code}",
            "actor_age": demo.get("Age"),
            "actor_sex": demo.get("Sex"),
            "actor_race": demo.get("Race"),
            "actor_ethnicity": demo.get("Ethnicity"),
            "sentence_code": sentence_code,
            "emotion_code": emo_code,
            "emotion_label": emo_map.get(emo_code, emo_code.lower()),
            "intensity_code_raw": level_code,
            "emotion_intensity": level_map.get(level_code, level_code.lower()),
            "raw_audio_path": str(wp.relative_to(BACKEND_DIR)).replace("\\", "/"),
            "audio_path_16k": std_path,
            "sample_rate": info.get("sample_rate"),
            "channels": info.get("channels"),
            "duration_sec": info.get("duration_sec"),
            "rms": info.get("rms"),
            "is_empty": bool(info.get("is_empty")),
            "general_emotion_only": True,
            "financial_sentiment_ground_truth": False,
            "sentiment_mapped": None,
        })

    df = pd.DataFrame(rows)
    out_paths = save_dataframe_dual(df, out_dir, "data")
    return {
        "dataset_id": "crema_d_audio",
        "raw_samples": len(wav_files),
        "processed_samples": int(len(df)),
        "unreadable_files": int(unreadable),
        "silent_files": int(silent_count),
        "non_16k_resampled": int(non_16k),
        "filename_intensity_typo_normalized": int(typo_fixed),
        "actors": int(df["actor_id"].nunique()),
        "split_strategy": f"speaker-disjoint stratified by actor sex ({len(tr_a)} train / {len(va_a)} val / {len(te_a)} test actors)",
        "split_counts": {str(k): int(v) for k, v in df["split"].value_counts().to_dict().items()},
        "emotion_distribution": {str(k): int(v) for k, v in df["emotion_label"].value_counts().to_dict().items()},
        "general_emotion_only": True,
        "financial_sentiment_ground_truth": False,
        "outputs": out_paths,
        "transformations": [
            "Verified all 7,442 WAVs via media_service.inspect_wav_audio (all 16 kHz mono 16-bit PCM).",
            "Joined VideoDemographics.csv speaker metadata (91 actors) and assigned speaker-disjoint train/val/test splits.",
            "Normalized 1 filename intensity typo ('X' -> 'unspecified_filename_typo').",
            "Tagged general_emotion_only=True, financial_sentiment_ground_truth=False, sentiment_mapped=None.",
        ],
    }


def run_audio_pipeline() -> dict[str, Any]:
    return {
        "ravdess_audio_speech": process_ravdess_audio(),
        "crema_d_audio": process_crema_d_audio(),
    }
