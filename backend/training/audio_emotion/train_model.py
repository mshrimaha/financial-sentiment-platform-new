"""Model training and validation selection for Phase 3C Audio Emotion Classification.

Trains and compares SVM (RBF & Linear), Random Forest, and Logistic Regression
candidates strictly using training and validation splits (test split untouched).
Selects models strictly on Validation Macro-F1 across four tracks:
  1. combined_6class   (RAVDESS + CREMA-D common 6 emotions)
  2. ravdess_8class    (RAVDESS native 8 emotions: calm & surprised kept distinct)
  3. ravdess_6class    (RAVDESS on common 6 emotions, for cross-dataset eval)
  4. crema_d_6class    (CREMA-D on common 6 emotions, for in-domain & cross-dataset eval)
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
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC, LinearSVC

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.audio_emotion.config import (  # noqa: E402
    CANDIDATE_MODELS,
    COMMON_6_LABELS,
    DATA_DIR,
    FEATURES_DIR,
    MODELS_DIR,
    RANDOM_SEED,
    RAVDESS_8_LABELS,
    REPORTS_DIR,
)


TRACK_SPECS = [
    {
        "track_id": "combined_6class",
        "manifest": "combined_6class_manifest.csv",
        "target_col": "common_emotion_label",
        "labels": COMMON_6_LABELS,
        "description": "Combined RAVDESS + CREMA-D (6 shared emotions; silent CREMA-D excluded; calm/surprised excluded)",
    },
    {
        "track_id": "ravdess_8class",
        "manifest": "ravdess_8class_manifest.csv",
        "target_col": "emotion_label",
        "labels": RAVDESS_8_LABELS,
        "description": "RAVDESS native 8 emotions (calm and surprised preserved distinctly)",
    },
    {
        "track_id": "ravdess_6class",
        "manifest": "ravdess_6class_manifest.csv",
        "target_col": "common_emotion_label",
        "labels": COMMON_6_LABELS,
        "description": "RAVDESS 6 shared emotions (in-domain & RAVDESS->CREMA-D transfer)",
    },
    {
        "track_id": "crema_d_6class",
        "manifest": "crema_d_6class_manifest.csv",
        "target_col": "common_emotion_label",
        "labels": COMMON_6_LABELS,
        "description": "CREMA-D 6 shared emotions (in-domain & CREMA-D->RAVDESS transfer)",
    },
]


def _build_estimator(spec: dict[str, Any]) -> Pipeline:
    mtype = spec["type"]
    p = dict(spec["params"])
    if mtype == "svc_rbf":
        clf = SVC(**p, random_state=RANDOM_SEED)
    elif mtype == "linear_svc":
        clf = LinearSVC(**p, random_state=RANDOM_SEED)
    elif mtype == "random_forest":
        clf = RandomForestClassifier(**p, random_state=RANDOM_SEED)
    elif mtype == "logreg":
        clf = LogisticRegression(**p, random_state=RANDOM_SEED)
    else:
        raise ValueError(f"Unknown candidate type: {mtype}")
    return Pipeline([("scaler", StandardScaler()), ("clf", clf)])


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "f1_weighted": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
    }


def load_feature_store() -> tuple[dict[str, int], np.ndarray, list[str]]:
    npz = np.load(FEATURES_DIR / "audio_features.npz", allow_pickle=True)
    rec_ids = [str(r) for r in npz["record_id"]]
    X = npz["X"].astype(np.float32)
    fnames = [str(f) for f in npz["feature_names"]]
    idx_map = {rid: i for i, rid in enumerate(rec_ids)}
    return idx_map, X, fnames


def slice_xy(
    df: pd.DataFrame,
    idx_map: dict[str, int],
    X_all: np.ndarray,
    target_col: str,
) -> tuple[np.ndarray, np.ndarray]:
    rows = [idx_map[rid] for rid in df["record_id"].astype(str)]
    return X_all[rows], df[target_col].astype(str).values


def train_and_select() -> dict[str, Any]:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    idx_map, X_all, fnames = load_feature_store()
    all_runs: dict[str, list[dict[str, Any]]] = {}
    track_selections: dict[str, Any] = {}

    for spec in TRACK_SPECS:
        tid = spec["track_id"]
        manifest = pd.read_csv(DATA_DIR / spec["manifest"])
        tr_df = manifest[manifest["split"] == "train"]
        va_df = manifest[manifest["split"] == "validation"]

        # Verify zero speaker leakage before fitting
        tr_actors = set(tr_df["actor_id"].astype(str))
        va_actors = set(va_df["actor_id"].astype(str))
        te_actors = set(manifest.loc[manifest["split"] == "test", "actor_id"].astype(str))
        assert not (tr_actors & va_actors) and not (tr_actors & te_actors) and not (va_actors & te_actors)

        X_tr, y_tr = slice_xy(tr_df, idx_map, X_all, spec["target_col"])
        X_va, y_va = slice_xy(va_df, idx_map, X_all, spec["target_col"])

        print(f"\n--- Track: {tid} (train={len(tr_df)}, val={len(va_df)}, classes={len(spec['labels'])}) ---")
        models_dict = {}
        runs = []
        for cand in CANDIDATE_MODELS:
            pipe = _build_estimator(cand)
            t0 = time.time()
            pipe.fit(X_tr, y_tr)
            train_s = round(time.time() - t0, 3)

            y_val_pred = pipe.predict(X_va)
            m = _metrics(y_va, y_val_pred)
            rec = {
                "track_id": tid,
                "candidate_id": cand["id"],
                "family": cand["family"],
                "params": cand["params"],
                "train_time_s": train_s,
                **m,
            }
            runs.append(rec)
            models_dict[cand["id"]] = pipe
            print(
                f"  [VAL] {cand['id']:24s} ({cand['family']:19s}) | "
                f"acc={m['accuracy']:.4f} | macro_F1={m['f1_macro']:.4f} | weighted_F1={m['f1_weighted']:.4f} | t={train_s:.2f}s"
            )

        best_overall = max(runs, key=lambda r: (r["f1_macro"], r["accuracy"]))
        best_svm = max([r for r in runs if "SVM" in r["family"]], key=lambda r: (r["f1_macro"], r["accuracy"]))
        best_rf = max([r for r in runs if r["family"] == "Random Forest"], key=lambda r: (r["f1_macro"], r["accuracy"]))
        best_lr = max([r for r in runs if r["family"] == "Logistic Regression"], key=lambda r: (r["f1_macro"], r["accuracy"]))

        bundle = {
            "track_id": tid,
            "description": spec["description"],
            "target_col": spec["target_col"],
            "labels": spec["labels"],
            "feature_names": fnames,
            "best_candidate_id": best_overall["candidate_id"],
            "best_family": best_overall["family"],
            "best_by_family": {
                "best_svm": best_svm["candidate_id"],
                "best_rf": best_rf["candidate_id"],
                "best_logreg": best_lr["candidate_id"],
            },
            "models": models_dict,
        }
        joblib.dump(bundle, MODELS_DIR / f"{tid}_bundle.joblib")

        all_runs[tid] = runs
        track_selections[tid] = {
            "best_overall": best_overall["candidate_id"],
            "best_overall_val_macro_f1": best_overall["f1_macro"],
            "best_svm": best_svm["candidate_id"],
            "best_svm_val_macro_f1": best_svm["f1_macro"],
            "best_rf": best_rf["candidate_id"],
            "best_rf_val_macro_f1": best_rf["f1_macro"],
            "best_logreg": best_lr["candidate_id"],
            "best_logreg_val_macro_f1": best_lr["f1_macro"],
        }
        print(
            f"  => Selected {tid}: overall={best_overall['candidate_id']} ({best_overall['f1_macro']:.4f}) | "
            f"SVM={best_svm['candidate_id']} | RF={best_rf['candidate_id']} | LogReg={best_lr['candidate_id']}"
        )

    # Save primary combined model bundle cleanly
    comb_bundle = joblib.load(MODELS_DIR / "combined_6class_bundle.joblib")
    best_id = comb_bundle["best_candidate_id"]
    joblib.dump(
        {
            "track_id": "combined_6class",
            "candidate_id": best_id,
            "family": comb_bundle["best_family"],
            "labels": comb_bundle["labels"],
            "feature_names": fnames,
            "model": comb_bundle["models"][best_id],
            "general_emotion_only": True,
            "financial_sentiment_ground_truth": False,
        },
        MODELS_DIR / "best_model_bundle.joblib",
    )

    metadata = {
        "schema_version": "1.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "random_seed": RANDOM_SEED,
        "selection_criterion": "validation_macro_f1",
        "test_set_used_during_selection": False,
        "general_emotion_only": True,
        "financial_sentiment_ground_truth": False,
        "feature_dim": len(fnames),
        "track_selections": track_selections,
    }
    with open(MODELS_DIR / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    val_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "selection_criterion": "validation_macro_f1",
        "test_set_touched": False,
        "track_selections": track_selections,
        "runs_by_track": all_runs,
    }
    with open(REPORTS_DIR / "validation_results.json", "w", encoding="utf-8") as f:
        json.dump(val_payload, f, indent=2)

    return val_payload


if __name__ == "__main__":
    train_and_select()
