"""Train baseline financial sentiment models and select best model on validation split.

Strictly uses train.csv and validation.csv ONLY; test.csv is never touched here.
Checks for pretrained financial transformer compatibility (torch + transformers)
and logs exact environment availability without fabricating results.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.svm import LinearSVC

TRAINING_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TRAINING_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.config import (  # noqa: E402
    CANDIDATE_MODELS,
    LABEL_NAME_ORDER,
    LABEL_NAMES,
    LABELS,
    MODELS_DIR,
    PREPARED_DATA_DIR,
    RANDOM_SEED,
    REPORTS_DIR,
    TFIDF_CONFIG,
)


def check_transformer_availability() -> dict[str, Any]:
    missing = []
    for pkg in ("torch", "transformers"):
        try:
            __import__(pkg)
        except Exception as e:
            missing.append(f"{pkg}: {e}")
    if missing:
        return {
            "available": False,
            "model_candidate": "ProsusAI/finbert",
            "status": "skipped_unavailable_in_environment",
            "reason": "; ".join(missing),
        }
    import torch
    return {
        "available": True,
        "model_candidate": "ProsusAI/finbert",
        "status": "available",
        "cuda_available": bool(torch.cuda.is_available()),
    }


def build_estimator(spec: dict[str, Any]):
    if spec["family"] == "Logistic Regression":
        return LogisticRegression(
            C=spec["C"],
            class_weight=spec["class_weight"],
            max_iter=spec["max_iter"],
            solver="lbfgs",
            random_state=RANDOM_SEED,
        )
    if spec["family"] == "Linear SVM":
        return LinearSVC(
            C=spec["C"],
            class_weight=spec["class_weight"],
            max_iter=spec["max_iter"],
            dual="auto",
            random_state=RANDOM_SEED,
        )
    raise ValueError(f"Unsupported family: {spec['family']}")


def compute_metrics(y_true, y_pred) -> dict[str, Any]:
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(float(precision_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)), 4),
        "f1_weighted": round(float(f1_score(y_true, y_pred, labels=LABELS, average="weighted", zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=LABELS).tolist(),
        "labels_order": LABEL_NAME_ORDER,
        "per_class": classification_report(
            y_true, y_pred, labels=LABELS, target_names=LABEL_NAME_ORDER, output_dict=True, zero_division=0
        ),
    }


def train_and_select() -> dict[str, Any]:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    train_df = pd.read_csv(PREPARED_DATA_DIR / "train.csv")
    val_df = pd.read_csv(PREPARED_DATA_DIR / "validation.csv")

    transformer_check = check_transformer_availability()
    print(f"Transformer compatibility check: {transformer_check}")

    X_train_text = train_df["text_clean"].astype(str).tolist()
    y_train = train_df["sentiment_mapped"].astype(int).values
    X_val_text = val_df["text_clean"].astype(str).tolist()
    y_val = val_df["sentiment_mapped"].astype(int).values

    t_vec0 = time.time()
    vectorizer = TfidfVectorizer(**TFIDF_CONFIG)
    X_train = vectorizer.fit_transform(X_train_text)
    X_val = vectorizer.transform(X_val_text)
    vec_time = round(time.time() - t_vec0, 3)
    print(f"TF-IDF fitted on train ({X_train.shape[0]:,} rows x {X_train.shape[1]:,} features) in {vec_time}s")

    candidates_out = []
    trained_models = {}

    for spec in CANDIDATE_MODELS:
        clf = build_estimator(spec)
        t0 = time.time()
        clf.fit(X_train, y_train)
        train_time = round(time.time() - t0, 3)

        t1 = time.time()
        val_pred = clf.predict(X_val)
        val_infer_time = round(time.time() - t1, 4)

        metrics = compute_metrics(y_val, val_pred)
        rec = {
            **spec,
            "train_time_s": train_time,
            "val_inference_time_s": val_infer_time,
            "n_train": int(len(train_df)),
            "n_validation": int(len(val_df)),
            **metrics,
        }
        candidates_out.append(rec)
        trained_models[spec["id"]] = clf
        print(
            f"  [VAL] {spec['id']:22s} | acc={rec['accuracy']:.4f} | macro_F1={rec['f1_macro']:.4f} "
            f"| weighted_F1={rec['f1_weighted']:.4f} | train={train_time:.2f}s"
        )

    best_logreg = max(
        [c for c in candidates_out if c["family"] == "Logistic Regression"],
        key=lambda c: c["f1_macro"],
    )
    best_svm = max(
        [c for c in candidates_out if c["family"] == "Linear SVM"],
        key=lambda c: c["f1_macro"],
    )
    best_overall = max(candidates_out, key=lambda c: c["f1_macro"])

    print(
        f"\nSelected on validation Macro-F1: "
        f"best_logreg={best_logreg['id']} ({best_logreg['f1_macro']:.4f}), "
        f"best_svm={best_svm['id']} ({best_svm['f1_macro']:.4f}), "
        f"best_overall={best_overall['id']} ({best_overall['f1_macro']:.4f})"
    )

    # Save artifacts separately under backend/training/models/
    joblib.dump(vectorizer, MODELS_DIR / "tfidf_vectorizer.joblib")
    joblib.dump(trained_models[best_logreg["id"]], MODELS_DIR / "best_logreg.joblib")
    joblib.dump(trained_models[best_svm["id"]], MODELS_DIR / "best_linear_svm.joblib")
    joblib.dump(trained_models[best_overall["id"]], MODELS_DIR / "best_model.joblib")
    joblib.dump(trained_models, MODELS_DIR / "all_candidates.joblib")

    metadata = {
        "schema_version": "1.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "random_seed": RANDOM_SEED,
        "selection_criterion": "validation_macro_f1",
        "test_set_used_during_selection": False,
        "tfidf_config": {**TFIDF_CONFIG, "ngram_range": list(TFIDF_CONFIG["ngram_range"]), "vocab_size": int(X_train.shape[1])},
        "labels": LABEL_NAMES,
        "best_logreg_id": best_logreg["id"],
        "best_linear_svm_id": best_svm["id"],
        "best_overall_id": best_overall["id"],
        "best_overall_family": best_overall["family"],
        "transformer_check": transformer_check,
    }
    with open(MODELS_DIR / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    val_report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "selection_criterion": "validation_macro_f1",
        "test_set_touched": False,
        "transformer_check": transformer_check,
        "best_logreg_id": best_logreg["id"],
        "best_linear_svm_id": best_svm["id"],
        "best_overall_id": best_overall["id"],
        "candidates": candidates_out,
    }
    with open(REPORTS_DIR / "validation_results.json", "w", encoding="utf-8") as f:
        json.dump(val_report, f, indent=2)

    return val_report


if __name__ == "__main__":
    train_and_select()
