"""Reproducible acoustic feature extraction for Phase 3C Audio Emotion Classification.

Extracts fixed-length utterance-level acoustic descriptors using only existing
workspace dependencies (NumPy, SciPy, media_service._load_wav_float32):
  - MFCCs (20 coefs: mean, std, median, IQR = 80) + Delta-MFCCs (mean, std = 40)
  - Log-Mel Spectrogram (40 bands: mean, std = 80)
  - Chroma STFT (12 pitch classes: mean, std = 24)
  - Spectral Centroid (4), Bandwidth (2), 85% Rolloff (2), Flatness (2)
  - Zero-Crossing Rate (2)
  - RMS Energy & dB-RMS (6)
Total = 242 numeric features (clip duration excluded to prevent corpus-length leakage).
"""
from __future__ import annotations

import json
import sys
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from scipy.fft import dct, rfft, rfftfreq
from scipy.signal.windows import hann

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.media_service import _load_wav_float32  # noqa: E402
from training.audio_emotion.config import (  # noqa: E402
    DATA_DIR,
    FEATURE_CONFIG,
    FEATURES_DIR,
    REPORTS_DIR,
)


def _hz_to_mel(hz: np.ndarray | float) -> np.ndarray | float:
    return 2595.0 * np.log10(1.0 + np.asarray(hz) / 700.0)


def _mel_to_hz(mel: np.ndarray | float) -> np.ndarray | float:
    return 700.0 * (10.0 ** (np.asarray(mel) / 2595.0) - 1.0)


@lru_cache(maxsize=1)
def _get_dsp_banks() -> dict[str, Any]:
    sr = FEATURE_CONFIG["sample_rate"]
    win_len = FEATURE_CONFIG["win_length"]
    n_fft = FEATURE_CONFIG["n_fft"]
    n_mels = FEATURE_CONFIG["n_mels"]
    n_chroma = FEATURE_CONFIG["n_chroma"]

    window = hann(win_len, sym=False).astype(np.float32)
    freqs = rfftfreq(n_fft, d=1.0 / sr).astype(np.float32)

    # Triangular Mel filterbank
    mel_pts = np.linspace(
        _hz_to_mel(FEATURE_CONFIG["fmin"]),
        _hz_to_mel(FEATURE_CONFIG["fmax"]),
        n_mels + 2,
    )
    hz_pts = _mel_to_hz(mel_pts)
    bins = np.floor((n_fft + 1) * hz_pts / sr).astype(int)
    bins = np.clip(bins, 0, len(freqs) - 1)

    mel_fb = np.zeros((n_mels, len(freqs)), dtype=np.float32)
    for m in range(1, n_mels + 1):
        left, center, right = bins[m - 1], bins[m], bins[m + 1]
        if center > left:
            mel_fb[m - 1, left:center] = (np.arange(left, center) - left) / float(center - left)
        if right > center:
            mel_fb[m - 1, center:right] = (right - np.arange(center, right)) / float(right - center)
        # Slaney-style area normalization
        enorm = 2.0 / max(hz_pts[m + 1] - hz_pts[m - 1], 1e-6)
        mel_fb[m - 1] *= enorm

    # 12-semitone Chroma projection over pitch range [80 Hz, 4000 Hz]
    chroma_fb = np.zeros((n_chroma, len(freqs)), dtype=np.float32)
    valid_mask = (freqs >= 80.0) & (freqs <= 4000.0)
    midi = 69.0 + 12.0 * np.log2(np.maximum(freqs[valid_mask], 1e-6) / 440.0)
    pitch_class = np.mod(np.round(midi).astype(int), 12)
    for idx, pc in zip(np.where(valid_mask)[0], pitch_class):
        chroma_fb[pc, idx] = 1.0
    row_sums = np.maximum(chroma_fb.sum(axis=1, keepdims=True), 1.0)
    chroma_fb = chroma_fb / row_sums

    return {
        "sr": sr,
        "win_len": win_len,
        "hop_len": FEATURE_CONFIG["hop_length"],
        "n_fft": n_fft,
        "window": window,
        "freqs": freqs,
        "mel_fb_T": mel_fb.T,
        "chroma_fb_T": chroma_fb.T,
    }


def get_feature_names() -> list[str]:
    n_mfcc = FEATURE_CONFIG["n_mfcc"]
    n_mels = FEATURE_CONFIG["n_mels"]
    n_chroma = FEATURE_CONFIG["n_chroma"]
    chroma_notes = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

    names: list[str] = []
    for stat in ("mean", "std", "median", "iqr"):
        for i in range(n_mfcc):
            names.append(f"mfcc_{i:02d}_{stat}")
    for stat in ("mean", "std"):
        for i in range(n_mfcc):
            names.append(f"delta_mfcc_{i:02d}_{stat}")
    for stat in ("mean", "std"):
        for i in range(n_mels):
            names.append(f"logmel_{i:02d}_{stat}")
    for stat in ("mean", "std"):
        for note in chroma_notes[:n_chroma]:
            names.append(f"chroma_{note}_{stat}")
    for stat in ("mean", "std", "median", "iqr"):
        names.append(f"spec_centroid_{stat}")
    names.extend(["spec_bandwidth_mean", "spec_bandwidth_std"])
    names.extend(["spec_rolloff85_mean", "spec_rolloff85_std"])
    names.extend(["spec_flatness_mean", "spec_flatness_std"])
    names.extend(["zcr_mean", "zcr_std"])
    names.extend(["rms_mean", "rms_std", "rms_p90", "rms_p10", "db_rms_mean", "db_rms_std"])
    return names


def extract_utterance_features(wav_path: str | Path) -> np.ndarray:
    """Compute the 242-dim acoustic feature vector for one 16 kHz mono WAV."""
    banks = _get_dsp_banks()
    samples, sr, _, _ = _load_wav_float32(str(wav_path))
    if sr != banks["sr"]:
        raise ValueError(f"Expected {banks['sr']} Hz WAV, got {sr} Hz for {wav_path}")

    win_len = banks["win_len"]
    hop_len = banks["hop_len"]
    if len(samples) < win_len:
        samples = np.pad(samples, (0, win_len - len(samples)))
    samples = (samples - float(np.mean(samples))).astype(np.float32)

    frames = sliding_window_view(samples, win_len)[::hop_len]
    if len(frames) < 2:
        frames = np.vstack([frames, frames])

    eps = 1e-10
    # Time-domain energy & ZCR
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    db_rms = 20.0 * np.log10(rms + 1e-6)
    zcr = np.mean(np.abs(np.diff(np.signbit(frames), axis=1)), axis=1).astype(np.float32)

    # Frequency-domain STFT
    windowed = frames * banks["window"][None, :]
    mag = np.abs(rfft(windowed, n=banks["n_fft"], axis=1)).astype(np.float32)
    power = mag * mag

    freqs = banks["freqs"]
    mag_sum = np.maximum(mag.sum(axis=1), eps)
    centroid = (mag @ freqs) / mag_sum
    diff_f = freqs[None, :] - centroid[:, None]
    bandwidth = np.sqrt(np.maximum(((mag * (diff_f * diff_f)).sum(axis=1)) / mag_sum, 0.0))

    cum_pow = np.cumsum(power, axis=1)
    thresh = FEATURE_CONFIG["rolloff_percent"] * np.maximum(cum_pow[:, -1], eps)
    rolloff_idx = np.argmax(cum_pow >= thresh[:, None], axis=1)
    rolloff = freqs[rolloff_idx]

    geo_mean = np.exp(np.mean(np.log(power + eps), axis=1))
    arith_mean = np.maximum(np.mean(power, axis=1), eps)
    flatness = geo_mean / arith_mean

    # Log-Mel & MFCC + Delta-MFCC
    mel_spec = np.maximum(power @ banks["mel_fb_T"], 1e-8)
    log_mel = np.log(mel_spec)
    n_mfcc = FEATURE_CONFIG["n_mfcc"]
    mfcc = dct(log_mel, type=2, axis=1, norm="ortho")[:, :n_mfcc]
    delta_mfcc = np.gradient(mfcc, axis=0)

    # Chroma (L1-normalized per frame)
    chroma_raw = power @ banks["chroma_fb_T"]
    chroma = chroma_raw / np.maximum(chroma_raw.sum(axis=1, keepdims=True), eps)

    # Utterance-level aggregations
    mfcc_q75, mfcc_q50, mfcc_q25 = np.percentile(mfcc, [75, 50, 25], axis=0)
    cent_q75, cent_q50, cent_q25 = np.percentile(centroid, [75, 50, 25])
    rms_p90, rms_p10 = np.percentile(rms, [90, 10])

    vec = np.concatenate([
        mfcc.mean(axis=0),
        mfcc.std(axis=0),
        mfcc_q50,
        mfcc_q75 - mfcc_q25,
        delta_mfcc.mean(axis=0),
        delta_mfcc.std(axis=0),
        log_mel.mean(axis=0),
        log_mel.std(axis=0),
        chroma.mean(axis=0),
        chroma.std(axis=0),
        np.array([centroid.mean(), centroid.std(), cent_q50, cent_q75 - cent_q25], dtype=np.float32),
        np.array([bandwidth.mean(), bandwidth.std()], dtype=np.float32),
        np.array([rolloff.mean(), rolloff.std()], dtype=np.float32),
        np.array([flatness.mean(), flatness.std()], dtype=np.float32),
        np.array([zcr.mean(), zcr.std()], dtype=np.float32),
        np.array([rms.mean(), rms.std(), rms_p90, rms_p10, db_rms.mean(), db_rms.std()], dtype=np.float32),
    ]).astype(np.float32)
    return vec


def extract_all_features() -> dict[str, Any]:
    FEATURES_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    manifest = pd.read_csv(DATA_DIR / "all_usable_manifest.csv")
    feature_names = get_feature_names()
    n_clips = len(manifest)
    n_dims = len(feature_names)
    X = np.zeros((n_clips, n_dims), dtype=np.float32)

    t0 = time.time()
    for i, rel_path in enumerate(manifest["audio_path_16k"].tolist()):
        X[i] = extract_utterance_features(BACKEND_DIR / rel_path)
    elapsed = round(time.time() - t0, 3)

    nan_count = int(np.isnan(X).sum())
    inf_count = int(np.isinf(X).sum())
    assert nan_count == 0 and inf_count == 0, f"Invalid features: NaN={nan_count}, Inf={inf_count}"

    np.savez_compressed(
        FEATURES_DIR / "audio_features.npz",
        record_id=np.array(manifest["record_id"].astype(str).tolist()),
        X=X,
        feature_names=np.array(feature_names),
    )

    summary = {
        "total_clips_extracted": int(n_clips),
        "feature_dimensions": int(n_dims),
        "extraction_time_sec": elapsed,
        "nan_count": nan_count,
        "inf_count": inf_count,
        "feature_groups": {
            "mfcc_20_stats_mean_std_med_iqr": 80,
            "delta_mfcc_20_mean_std": 40,
            "log_mel_40_mean_std": 80,
            "chroma_12_mean_std": 24,
            "spectral_centroid_bandwidth_rolloff_flatness": 10,
            "zero_crossing_rate": 2,
            "rms_and_db_rms_energy": 6,
        },
        "config": FEATURE_CONFIG,
    }
    with open(REPORTS_DIR / "feature_extraction_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"Extracted acoustic features matrix {X.shape} in {elapsed}s (NaN={nan_count}, Inf={inf_count})")
    return summary


if __name__ == "__main__":
    extract_all_features()
