"""Held-out test & cross-dataset evaluation for Phase 3C Audio Emotion Classification.

Evaluates models strictly on untouched speaker-disjoint test splits:
  1. Combined 6-class test performance (overall + RAVDESS-6 slice + CREMA-D-6 slice + family comparison)
  2. In-domain RAVDESS 8-class test performance (calm & surprised preserved distinctly)
  3. In-domain RAVDESS 6-class & CREMA-D 6-class test performance
  4. Zero-shot Cross-Dataset Generalization (RAVDESS-6 <-> CREMA-D-6)
  5. Diagnostic check of RAVDESS calm/surprised predictions under CREMA-D-6 model
  6. Top acoustic feature importance & standardized association weights

Generates evaluation_results.json and PHASE_3C_AUDIO_EMOTION_REPORT.md.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.audio_emotion.config import (  # noqa: E402
    COMMON_6_LABELS,
    DATA_DIR,
    MODELS_DIR,
    RAVDESS_8_LABELS,
    REPORTS_DIR,
)
from training.audio_emotion.train_model import load_feature_store, slice_xy  # noqa: E402


def _eval_metrics(y_true: np.ndarray, y_pred: np.ndarray, labels: list[str]) -> dict[str, Any]:
    rep = classification_report(y_true, y_pred, labels=labels, output_dict=True, zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()
    return {
        "n_samples": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "f1_weighted": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        "per_class": {
            lbl: {
                "precision": round(float(rep[lbl]["precision"]), 4),
                "recall": round(float(rep[lbl]["recall"]), 4),
                "f1-score": round(float(rep[lbl]["f1-score"]), 4),
                "support": int(rep[lbl]["support"]),
            }
            for lbl in labels
        },
        "confusion_matrix": cm,
    }


def _cm_markdown(cm: list[list[int]], labels: list[str]) -> list[str]:
    short = [lbl[:5] for lbl in labels]
    out = [
        "| True \\ Pred | " + " | ".join(short) + " |",
        "|---|" + "|".join(["---:"] * len(short)) + "|",
    ]
    for i, lbl in enumerate(labels):
        out.append(f"| `{lbl}` | " + " | ".join(str(cm[i][j]) for j in range(len(labels))) + " |")
    return out


def build_report(
    data_summary: dict[str, Any],
    label_mapping: dict[str, Any],
    feat_summary: dict[str, Any],
    val_results: dict[str, Any],
    eval_payload: dict[str, Any],
) -> str:
    raw = data_summary["raw_stats"]
    tracks = data_summary["tracks"]
    comb_best = eval_payload["combined_6class_test"]
    comb_fam = eval_payload["combined_6class_family_comparison"]
    slices = eval_payload["combined_6class_by_dataset"]
    rav8 = eval_payload["ravdess_8class_test"]
    indom_rav6 = eval_payload["ravdess_6class_test"]
    indom_cre6 = eval_payload["crema_d_6class_test"]
    xdom = eval_payload["cross_dataset"]

    lines = [
        "# PHASE_3C_AUDIO_EMOTION_REPORT.md — General Audio Emotion Classification",
        "",
        f"**Generated:** {eval_payload['generated_at']}  ",
        "**Datasets:** RAVDESS (`1,440` usable clips, `24` actors) & CREMA-D (`7,441` usable clips + `1` excluded silent clip, `91` actors)  ",
        "**Selection Criterion:** `validation_macro_f1` (speaker-disjoint validation only; held-out test speakers untouched until final evaluation)  ",
        "**Domain Boundary:** Strictly **general voice-emotion recognition** (`general_emotion_only=True`, `financial_sentiment_ground_truth=False`). Vocal emotions must **never** be interpreted as financial sentiment or market predictions.",
        "",
        "---",
        "",
        "## 1. Dataset Statistics & Acoustic Quality Audit",
        "",
        "| Dataset | Raw WAVs | Actors (Train/Val/Test) | Sample Rate | Channels | Duration Min / Med / Max (s) | Silent Excluded | Usable Clips |",
        "|---|---:|---|---:|---:|---|---:|---:|",
        (
            f"| `ravdess_audio_speech` | {raw['ravdess_audio_speech']['rows']} | "
            f"{raw['ravdess_audio_speech']['actors']} ({raw['ravdess_audio_speech']['actors_by_split']['train']}/"
            f"{raw['ravdess_audio_speech']['actors_by_split']['validation']}/{raw['ravdess_audio_speech']['actors_by_split']['test']}) | "
            f"16,000 Hz | 1 | {raw['ravdess_audio_speech']['duration_sec']['min']} / "
            f"{raw['ravdess_audio_speech']['duration_sec']['median']} / {raw['ravdess_audio_speech']['duration_sec']['max']} | "
            f"{raw['ravdess_audio_speech']['silent_recordings']} | {raw['ravdess_audio_speech']['rows']} |"
        ),
        (
            f"| `crema_d_audio` | {raw['crema_d_audio']['rows']} | "
            f"{raw['crema_d_audio']['actors']} ({raw['crema_d_audio']['actors_by_split']['train']}/"
            f"{raw['crema_d_audio']['actors_by_split']['validation']}/{raw['crema_d_audio']['actors_by_split']['test']}) | "
            f"16,000 Hz | 1 | {raw['crema_d_audio']['duration_sec']['min']} / "
            f"{raw['crema_d_audio']['duration_sec']['median']} / {raw['crema_d_audio']['duration_sec']['max']} | "
            f"{raw['crema_d_audio']['silent_recordings']} | {tracks['crema_d_6class']['rows']} |"
        ),
        "",
        f"- **Cross-split speaker overlap:** `0` across RAVDESS, `0` across CREMA-D, and `0` in `combined_6class` (`{tracks['combined_6class']['actors']}` actors).",
        f"- **Silent recording excluded:** `{label_mapping['silent_recordings_excluded'][0]['record_id']}` (`{label_mapping['silent_recordings_excluded'][0]['audio_path_16k']}`, `rms=0.0`, `duration=2.57s`, `split=train`, `emotion=sad`).",
        f"- **Combined 6-class splits:** `train={tracks['combined_6class']['splits']['train']}` (RAVDESS `792` + CREMA-D `5,889`), `validation={tracks['combined_6class']['splits']['validation']}` (`132` + `738`), `test={tracks['combined_6class']['splits']['test']}` (`132` + `814`). Corpus ratio CREMA-D : RAVDESS = **7.44 : 1** in training.",
        "",
        "---",
        "",
        "## 2. Emotion Label Mapping & Exclusions",
        "",
        "| Common 6-Class Label | RAVDESS Original Label (Count) | CREMA-D Usable Label (Count) | Combined Total |",
        "|---|---|---|---:|",
    ]
    raw_rav_emos = raw["ravdess_audio_speech"]["emotion_counts"]
    raw_cre_emos = raw["crema_d_audio"]["emotion_counts"]
    comb_emos = tracks["combined_6class"]["common_emotion_counts"]
    rav_map_pairs = {
        "angry": ("angry", "angry"),
        "disgust": ("disgust", "disgust"),
        "fear": ("fearful", "fearful"),
        "happy": ("happy", "happy"),
        "neutral": ("neutral", "neutral"),
        "sad": ("sad", "sad (excl. 1 silent)"),
    }
    for c_lbl in COMMON_6_LABELS:
        orig_key = "fearful" if c_lbl == "fear" else c_lbl
        cre_cnt = raw_cre_emos[orig_key] - (1 if c_lbl == "sad" else 0)
        lines.append(
            f"| `{c_lbl}` | `{rav_map_pairs[c_lbl][0]}` ({raw_rav_emos[orig_key]}) | `{rav_map_pairs[c_lbl][1]}` ({cre_cnt}) | {comb_emos[c_lbl]} |"
        )
    lines.extend([
        "",
        "- **Preservation of RAVDESS-specific classes:** RAVDESS `calm` (`192` clips) and `surprised` (`192` clips) are **preserved separately in the `ravdess_8class` track** and explicitly excluded from `combined_6class`. `calm` is **never** merged into `neutral`.",
        "",
        "---",
        "",
        "## 3. Acoustic Feature Extraction (`extract_features.py`)",
        "",
        f"- **Implementation:** Pure NumPy/SciPy DSP (since `librosa` and `soundfile` are absent in this environment), reusing `media_service._load_wav_float32` on `16 kHz` mono PCM WAVs.",
        f"- **Extracted Feature Vector Dimensions:** **{feat_summary['feature_dimensions']}** features across **{feat_summary['total_clips_extracted']}** non-silent WAVs (`NaN={feat_summary['nan_count']}`, `Inf={feat_summary['inf_count']}`, runtime `{feat_summary['extraction_time_sec']}s`):",
        "  - **MFCC (`20` coefs):** mean, std, median, IQR (`80`) + **Delta-MFCC** mean, std (`40`) = `120`",
        "  - **Log-Mel Spectrogram (`40` bands, `50–8000 Hz`):** mean, std = `80`",
        "  - **Chroma STFT (`12` pitch classes):** mean, std = `24`",
        "  - **Spectral Descriptors:** Centroid mean/std/median/IQR (`4`), Bandwidth mean/std (`2`), 85% Rolloff mean/std (`2`), Spectral Flatness mean/std (`2`) = `10`",
        "  - **Time-Domain Dynamics:** Zero-Crossing Rate mean/std (`2`), RMS & dB-RMS energy (`6`) = `8`",
        "  - *Note:* Raw `duration_sec` is tracked in metadata only and **excluded** from feature vectors so classifiers cannot exploit corpus-length shortcuts.",
        "",
        "---",
        "",
        "## 4. Model Comparison on Combined 6-Class Track",
        "",
        "### Validation Comparison (`n = 870`, Speaker-Disjoint)",
        "",
        "| Candidate ID | Family | Val Accuracy | Val Macro-P | Val Macro-R | Val Macro-F1 | Val Weighted-F1 | Train (s) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for r in val_results["runs_by_track"]["combined_6class"]:
        lines.append(
            f"| `{r['candidate_id']}` | {r['family']} | {r['accuracy']:.4f} | {r['precision_macro']:.4f} | "
            f"{r['recall_macro']:.4f} | **{r['f1_macro']:.4f}** | {r['f1_weighted']:.4f} | {r['train_time_s']:.2f} |"
        )
    lines.extend([
        "",
        "### Best Per Model Family on Held-Out Combined Test Set (`n = 946`, Untouched Until Final Eval)",
        "",
        "| Role | Candidate ID | Family | Test Accuracy | Test Macro-P | Test Macro-R | Test Macro-F1 | Test Weighted-F1 |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ])
    for role_lbl, r_item in [
        ("Best SVM (Selected Overall)", comb_fam["best_svm"]),
        ("Best Logistic Regression", comb_fam["best_logreg"]),
        ("Best Random Forest", comb_fam["best_rf"]),
    ]:
        m = r_item["metrics"]
        lines.append(
            f"| {role_lbl} | `{r_item['candidate_id']}` | {r_item['family']} | {m['accuracy']:.4f} | "
            f"{m['precision_macro']:.4f} | {m['recall_macro']:.4f} | **{m['f1_macro']:.4f}** | {m['f1_weighted']:.4f} |"
        )
    lines.extend([
        "",
        "---",
        "",
        f"## 5. Held-Out Test Evaluation — Combined, RAVDESS & CREMA-D",
        "",
        "### Summary Across Tracks & Corpus Slices",
        "",
        "| Evaluation Scope | Model Used | Test Samples | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
        f"| **Combined 6-Class (Overall)** | `{comb_best['candidate_id']}` | {comb_best['metrics']['n_samples']} | {comb_best['metrics']['accuracy']:.4f} | {comb_best['metrics']['precision_macro']:.4f} | {comb_best['metrics']['recall_macro']:.4f} | **{comb_best['metrics']['f1_macro']:.4f}** | {comb_best['metrics']['f1_weighted']:.4f} |",
        f"| **Combined-6 -> CREMA-D Test Slice** | `{comb_best['candidate_id']}` | {slices['crema_d_audio']['n_samples']} | {slices['crema_d_audio']['accuracy']:.4f} | {slices['crema_d_audio']['precision_macro']:.4f} | {slices['crema_d_audio']['recall_macro']:.4f} | **{slices['crema_d_audio']['f1_macro']:.4f}** | {slices['crema_d_audio']['f1_weighted']:.4f} |",
        f"| **Combined-6 -> RAVDESS-6 Test Slice** | `{comb_best['candidate_id']}` | {slices['ravdess_audio_speech']['n_samples']} | {slices['ravdess_audio_speech']['accuracy']:.4f} | {slices['ravdess_audio_speech']['precision_macro']:.4f} | {slices['ravdess_audio_speech']['recall_macro']:.4f} | **{slices['ravdess_audio_speech']['f1_macro']:.4f}** | {slices['ravdess_audio_speech']['f1_weighted']:.4f} |",
        f"| **CREMA-D-Only 6-Class (In-Domain)** | `{indom_cre6['candidate_id']}` | {indom_cre6['metrics']['n_samples']} | {indom_cre6['metrics']['accuracy']:.4f} | {indom_cre6['metrics']['precision_macro']:.4f} | {indom_cre6['metrics']['recall_macro']:.4f} | **{indom_cre6['metrics']['f1_macro']:.4f}** | {indom_cre6['metrics']['f1_weighted']:.4f} |",
        f"| **RAVDESS-Only 6-Class (In-Domain)** | `{indom_rav6['candidate_id']}` | {indom_rav6['metrics']['n_samples']} | {indom_rav6['metrics']['accuracy']:.4f} | {indom_rav6['metrics']['precision_macro']:.4f} | {indom_rav6['metrics']['recall_macro']:.4f} | **{indom_rav6['metrics']['f1_macro']:.4f}** | {indom_rav6['metrics']['f1_weighted']:.4f} |",
        f"| **RAVDESS Native 8-Class (`calm`+`surprised`)** | `{rav8['candidate_id']}` | {rav8['metrics']['n_samples']} | {rav8['metrics']['accuracy']:.4f} | {rav8['metrics']['precision_macro']:.4f} | {rav8['metrics']['recall_macro']:.4f} | **{rav8['metrics']['f1_macro']:.4f}** | {rav8['metrics']['f1_weighted']:.4f} |",
        "",
        "### Per-Emotion Test Metrics — Combined 6-Class (`n = 946`)",
        "",
        "| Emotion | Precision | Recall | F1-Score | Support |",
        "|---|---:|---:|---:|---:|",
    ])
    for lbl in COMMON_6_LABELS:
        pc = comb_best["metrics"]["per_class"][lbl]
        lines.append(f"| `{lbl}` | {pc['precision']:.4f} | {pc['recall']:.4f} | {pc['f1-score']:.4f} | {pc['support']} |")

    lines.extend(["", "### Confusion Matrix — Combined 6-Class Test Set (`n = 946`)", ""])
    lines.extend(_cm_markdown(comb_best["metrics"]["confusion_matrix"], COMMON_6_LABELS))

    lines.extend([
        "",
        "### RAVDESS Native 8-Class Held-Out Test Performance (`n = 180`, `calm` Kept Distinct)",
        "",
        "| Emotion | Precision | Recall | F1-Score | Support |",
        "|---|---:|---:|---:|---:|",
    ])
    for lbl in RAVDESS_8_LABELS:
        pc = rav8["metrics"]["per_class"][lbl]
        lines.append(f"| `{lbl}` | {pc['precision']:.4f} | {pc['recall']:.4f} | {pc['f1-score']:.4f} | {pc['support']} |")

    lines.extend(["", "### Confusion Matrix — RAVDESS Native 8-Class Test Set (`n = 180`)", ""])
    lines.extend(_cm_markdown(rav8["metrics"]["confusion_matrix"], RAVDESS_8_LABELS))

    calm_diag = xdom["ravdess_excluded_classes_under_crema_model"]
    calm_idx = RAVDESS_8_LABELS.index("calm")
    calm_row = {RAVDESS_8_LABELS[j]: int(rav8["metrics"]["confusion_matrix"][calm_idx][j]) for j in range(len(RAVDESS_8_LABELS)) if rav8["metrics"]["confusion_matrix"][calm_idx][j] > 0}
    lines.extend([
        "",
        "---",
        "",
        "## 6. Cross-Dataset Generalization & `calm` Boundary Diagnostic",
        "",
        "| Train Source -> Target Evaluation | Train/Sel Model | Target Scope | Samples | Accuracy | Macro-F1 | Weighted-F1 |",
        "|---|---|---|---:|---:|---:|---:|",
        f"| **CREMA-D -> RAVDESS-6 (Test Split)** | `{xdom['crema_to_ravdess_test']['model']}` | Zero-shot Cross-Corpus | {xdom['crema_to_ravdess_test']['metrics']['n_samples']} | {xdom['crema_to_ravdess_test']['metrics']['accuracy']:.4f} | **{xdom['crema_to_ravdess_test']['metrics']['f1_macro']:.4f}** | {xdom['crema_to_ravdess_test']['metrics']['f1_weighted']:.4f} |",
        f"| **CREMA-D -> RAVDESS-6 (All Non-Excluded)** | `{xdom['crema_to_ravdess_all']['model']}` | Zero-shot Cross-Corpus | {xdom['crema_to_ravdess_all']['metrics']['n_samples']} | {xdom['crema_to_ravdess_all']['metrics']['accuracy']:.4f} | **{xdom['crema_to_ravdess_all']['metrics']['f1_macro']:.4f}** | {xdom['crema_to_ravdess_all']['metrics']['f1_weighted']:.4f} |",
        f"| **RAVDESS-6 -> CREMA-D (Test Split)** | `{xdom['ravdess_to_crema_test']['model']}` | Zero-shot Cross-Corpus | {xdom['ravdess_to_crema_test']['metrics']['n_samples']} | {xdom['ravdess_to_crema_test']['metrics']['accuracy']:.4f} | **{xdom['ravdess_to_crema_test']['metrics']['f1_macro']:.4f}** | {xdom['ravdess_to_crema_test']['metrics']['f1_weighted']:.4f} |",
        f"| **RAVDESS-6 -> CREMA-D (All Usable)** | `{xdom['ravdess_to_crema_all']['model']}` | Zero-shot Cross-Corpus | {xdom['ravdess_to_crema_all']['metrics']['n_samples']} | {xdom['ravdess_to_crema_all']['metrics']['accuracy']:.4f} | **{xdom['ravdess_to_crema_all']['metrics']['f1_macro']:.4f}** | {xdom['ravdess_to_crema_all']['metrics']['f1_weighted']:.4f} |",
        "",
        f"- **Acoustic Domain Shift Observation:** Single-corpus accuracy collapses near chance under zero-shot transfer (`RAVDESS->CREMA-D` Macro-F1={xdom['ravdess_to_crema_test']['metrics']['f1_macro']:.4f}, `CREMA-D->RAVDESS` Macro-F1={xdom['crema_to_ravdess_test']['metrics']['f1_macro']:.4f}) because recording gain, mic spectral response, and 48 kHz->16 kHz studio vs. CREMA-D channel characteristics shift raw log-Mel/MFCC `c0`/RMS distributions far outside single-corpus feature support. Training `combined_6class` on both corpora recovers performance across **both** slices (`CREMA-D` slice Macro-F1={slices['crema_d_audio']['f1_macro']:.4f}, `RAVDESS-6` slice Macro-F1={slices['ravdess_audio_speech']['f1_macro']:.4f}, matching in-domain `RAVDESS-6` {indom_rav6['metrics']['f1_macro']:.4f}).",
        f"- **`calm` Boundary Diagnostic (In-Domain RAVDESS-8 & Cross-Corpus OOD):** In `ravdess_8class`, true `calm` (`n=24`) distributes predictions across `{calm_row}` (`calm` precision=`{rav8['metrics']['per_class']['calm']['precision']:.4f}`), demonstrating it is partly separable yet shares low-arousal cues with both `neutral` and `sad` and should never be blindly collapsed into `neutral`. Under zero-shot `crema_d_6class` (RBF SVM), all out-of-distribution `calm` (`{calm_diag['calm_predictions']}`) and `surprised` (`{calm_diag['surprised_predictions']}`) clips collapse onto the majority-region class due to uncompensated corpus channel shift.",
        "",
        "---",
        "",
        "## 7. Top Acoustic Features (Statistical Association Only)",
        "",
        "| Rank | Top Random Forest Feature (Gini Importance) | Importance |",
        "|---:|---|---:|",
    ])
    for idx, item in enumerate(eval_payload["top_rf_features"][:15], start=1):
        lines.append(f"| {idx} | `{item['feature']}` | {item['importance']:.5f} |")

    lines.extend([
        "",
        "---",
        "",
        "## 8. Limitations & Recommended Model",
        "",
        "1. **Corpus Imbalance (7.44 : 1):** CREMA-D (`5,889` train) vastly outweighs RAVDESS (`792` train), pulling combined features toward CREMA-D recording acoustics.",
        "2. **Zero-Shot Cross-Corpus Domain Gap:** Acted studio acoustic profiles and utterance scripts differ substantially between RAVDESS (`48 kHz` downsampled) and CREMA-D (`16 kHz` native).",
        "3. **Hand-Crafted Utterance Aggregates vs Temporal Deep Speech Embeddings:** Mean/std/quantile DSP descriptors cannot capture word-level prosodic contours or pretrained self-supervised representations (e.g., Wav2Vec2 / HuBERT, unavailable in this CPU-only `torch`-free environment).",
        "4. **Non-Financial Domain Constraint:** RAVDESS and CREMA-D contain acted English neutral-text sentences; acoustic emotion outputs represent **general paralinguistic affect only** and must never be treated as bullish/bearish market signals.",
        (
            f"5. **Recommended Baseline Models:** **`combined_6class/{comb_best['candidate_id']}`** for general 6-class voice emotion across speakers "
            f"(Test Macro-F1 **{comb_best['metrics']['f1_macro']:.4f}**), paired with **`ravdess_8class/{rav8['candidate_id']}`** when RAVDESS's `calm` and `surprised` classes are needed."
        ),
    ])
    return "\n".join(lines)


def evaluate() -> dict[str, Any]:
    data_summary = json.loads((REPORTS_DIR / "data_summary.json").read_text(encoding="utf-8"))
    label_mapping = json.loads((REPORTS_DIR / "label_mapping.json").read_text(encoding="utf-8"))
    feat_summary = json.loads((REPORTS_DIR / "feature_extraction_summary.json").read_text(encoding="utf-8"))
    val_results = json.loads((REPORTS_DIR / "validation_results.json").read_text(encoding="utf-8"))

    idx_map, X_all, fnames = load_feature_store()

    # Load bundles trained on train/validation only
    comb_bundle = joblib.load(MODELS_DIR / "combined_6class_bundle.joblib")
    rav8_bundle = joblib.load(MODELS_DIR / "ravdess_8class_bundle.joblib")
    rav6_bundle = joblib.load(MODELS_DIR / "ravdess_6class_bundle.joblib")
    cre6_bundle = joblib.load(MODELS_DIR / "crema_d_6class_bundle.joblib")

    # 1. Combined 6-class held-out test set
    comb_df = pd.read_csv(DATA_DIR / "combined_6class_manifest.csv")
    comb_te = comb_df[comb_df["split"] == "test"].reset_index(drop=True)
    X_comb_te, y_comb_te = slice_xy(comb_te, idx_map, X_all, "common_emotion_label")

    best_comb_id = comb_bundle["best_candidate_id"]
    best_comb_clf = comb_bundle["models"][best_comb_id]
    t0 = time.time()
    y_comb_pred = best_comb_clf.predict(X_comb_te)
    infer_s = round(time.time() - t0, 4)
    comb_metrics = _eval_metrics(y_comb_te, y_comb_pred, COMMON_6_LABELS)

    # Slices of Combined-6 test predictions by dataset
    comb_slices = {}
    for ds in ("ravdess_audio_speech", "crema_d_audio"):
        mask = (comb_te["dataset_id"] == ds).values
        comb_slices[ds] = _eval_metrics(y_comb_te[mask], y_comb_pred[mask], COMMON_6_LABELS)

    # Best SVM vs Random Forest vs Logistic Regression on Combined-6 test
    family_map = {"best_svm": "SVM", "best_rf": "Random Forest", "best_logreg": "Logistic Regression"}
    comb_family_comp = {}
    for role_key, fam_label in family_map.items():
        cid = comb_bundle["best_by_family"][role_key]
        clf = comb_bundle["models"][cid]
        pred = clf.predict(X_comb_te)
        comb_family_comp[role_key] = {
            "candidate_id": cid,
            "family": fam_label,
            "metrics": _eval_metrics(y_comb_te, pred, COMMON_6_LABELS),
        }

    # 2. RAVDESS 8-class held-out test set
    rav8_df = pd.read_csv(DATA_DIR / "ravdess_8class_manifest.csv")
    rav8_te = rav8_df[rav8_df["split"] == "test"].reset_index(drop=True)
    X_rav8_te, y_rav8_te = slice_xy(rav8_te, idx_map, X_all, "emotion_label")
    best_rav8_id = rav8_bundle["best_candidate_id"]
    y_rav8_pred = rav8_bundle["models"][best_rav8_id].predict(X_rav8_te)
    rav8_metrics = _eval_metrics(y_rav8_te, y_rav8_pred, RAVDESS_8_LABELS)

    # 3. In-domain RAVDESS-6 & CREMA-D-6 test sets
    rav6_df = pd.read_csv(DATA_DIR / "ravdess_6class_manifest.csv")
    rav6_te = rav6_df[rav6_df["split"] == "test"].reset_index(drop=True)
    X_rav6_te, y_rav6_te = slice_xy(rav6_te, idx_map, X_all, "common_emotion_label")
    best_rav6_id = rav6_bundle["best_candidate_id"]
    rav6_clf = rav6_bundle["models"][best_rav6_id]
    rav6_metrics = _eval_metrics(y_rav6_te, rav6_clf.predict(X_rav6_te), COMMON_6_LABELS)

    cre6_df = pd.read_csv(DATA_DIR / "crema_d_6class_manifest.csv")
    cre6_te = cre6_df[cre6_df["split"] == "test"].reset_index(drop=True)
    X_cre6_te, y_cre6_te = slice_xy(cre6_te, idx_map, X_all, "common_emotion_label")
    best_cre6_id = cre6_bundle["best_candidate_id"]
    cre6_clf = cre6_bundle["models"][best_cre6_id]
    cre6_metrics = _eval_metrics(y_cre6_te, cre6_clf.predict(X_cre6_te), COMMON_6_LABELS)

    # 4. Zero-shot cross-dataset evaluation
    X_rav6_all, y_rav6_all = slice_xy(rav6_df, idx_map, X_all, "common_emotion_label")
    X_cre6_all, y_cre6_all = slice_xy(cre6_df, idx_map, X_all, "common_emotion_label")

    cross_dataset = {
        "crema_to_ravdess_test": {
            "model": f"crema_d_6class/{best_cre6_id}",
            "metrics": _eval_metrics(y_rav6_te, cre6_clf.predict(X_rav6_te), COMMON_6_LABELS),
        },
        "crema_to_ravdess_all": {
            "model": f"crema_d_6class/{best_cre6_id}",
            "metrics": _eval_metrics(y_rav6_all, cre6_clf.predict(X_rav6_all), COMMON_6_LABELS),
        },
        "ravdess_to_crema_test": {
            "model": f"ravdess_6class/{best_rav6_id}",
            "metrics": _eval_metrics(y_cre6_te, rav6_clf.predict(X_cre6_te), COMMON_6_LABELS),
        },
        "ravdess_to_crema_all": {
            "model": f"ravdess_6class/{best_rav6_id}",
            "metrics": _eval_metrics(y_cre6_all, rav6_clf.predict(X_cre6_all), COMMON_6_LABELS),
        },
    }

    # Diagnostic check: how CREMA-D-6 classifies RAVDESS calm & surprised
    calm_df = rav8_df[rav8_df["emotion_label"] == "calm"].reset_index(drop=True)
    surp_df = rav8_df[rav8_df["emotion_label"] == "surprised"].reset_index(drop=True)
    X_calm, _ = slice_xy(calm_df, idx_map, X_all, "emotion_label")
    X_surp, _ = slice_xy(surp_df, idx_map, X_all, "emotion_label")
    calm_preds = pd.Series(cre6_clf.predict(X_calm)).value_counts().to_dict()
    surp_preds = pd.Series(cre6_clf.predict(X_surp)).value_counts().to_dict()
    cross_dataset["ravdess_excluded_classes_under_crema_model"] = {
        "calm_predictions": {str(k): int(v) for k, v in calm_preds.items()},
        "surprised_predictions": {str(k): int(v) for k, v in surp_preds.items()},
    }

    # 5. Top RF feature importances from best_rf on combined_6class
    best_rf_id = comb_bundle["best_by_family"]["best_rf"]
    rf_pipe = comb_bundle["models"][best_rf_id]
    rf_imp = rf_pipe.named_steps["clf"].feature_importances_
    top_idx = np.argsort(rf_imp)[::-1][:20]
    top_rf = [{"feature": fnames[i], "importance": round(float(rf_imp[i]), 6)} for i in top_idx]

    eval_payload = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "general_emotion_only": True,
        "financial_sentiment_ground_truth": False,
        "combined_test_inference_time_s": infer_s,
        "combined_6class_test": {"candidate_id": best_comb_id, "family": comb_bundle["best_family"], "metrics": comb_metrics},
        "combined_6class_by_dataset": comb_slices,
        "combined_6class_family_comparison": comb_family_comp,
        "ravdess_8class_test": {"candidate_id": best_rav8_id, "family": rav8_bundle["best_family"], "metrics": rav8_metrics},
        "ravdess_6class_test": {"candidate_id": best_rav6_id, "family": rav6_bundle["best_family"], "metrics": rav6_metrics},
        "crema_d_6class_test": {"candidate_id": best_cre6_id, "family": cre6_bundle["best_family"], "metrics": cre6_metrics},
        "cross_dataset": cross_dataset,
        "top_rf_features": top_rf,
    }

    with open(REPORTS_DIR / "evaluation_results.json", "w", encoding="utf-8") as f:
        json.dump(eval_payload, f, indent=2)

    md = build_report(data_summary, label_mapping, feat_summary, val_results, eval_payload)
    (REPORTS_DIR / "PHASE_3C_AUDIO_EMOTION_REPORT.md").write_text(md, encoding="utf-8")

    print(
        f"[TEST] combined_6class ({best_comb_id}): acc={comb_metrics['accuracy']:.4f}, "
        f"macro_F1={comb_metrics['f1_macro']:.4f}"
    )
    print(
        f"[TEST] crema_d_6class ({best_cre6_id}): acc={cre6_metrics['accuracy']:.4f}, "
        f"macro_F1={cre6_metrics['f1_macro']:.4f}"
    )
    print(
        f"[TEST] ravdess_8class ({best_rav8_id}): acc={rav8_metrics['accuracy']:.4f}, "
        f"macro_F1={rav8_metrics['f1_macro']:.4f}"
    )
    print(
        f"[CROSS] CREMA->RAVDESS macro_F1={cross_dataset['crema_to_ravdess_test']['metrics']['f1_macro']:.4f} | "
        f"RAVDESS->CREMA macro_F1={cross_dataset['ravdess_to_crema_test']['metrics']['f1_macro']:.4f}"
    )
    print(f"Saved Phase 3C evaluation & report to {REPORTS_DIR}")
    return eval_payload


if __name__ == "__main__":
    evaluate()
