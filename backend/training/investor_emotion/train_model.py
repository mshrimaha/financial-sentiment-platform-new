"""Train 12-class investor emotion models across controlled emoji ablation experiments.

Runs strictly on train.csv and validation.csv (test.csv untouched):
  Experiment A: Original text with emojis (inline emojitok_* tokens)
  Experiment B: Text with emojis removed
  Experiment C: Text TF-IDF + separate Emoji TF-IDF + scaled emoji_count channel

Compares TF-IDF + Logistic Regression vs TF-IDF + Linear SVM (unweighted & balanced),
checks pretrained transformer compatibility honestly, and selects best model via
validation Macro-F1.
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
from scipy.sparse import csr_matrix, hstack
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
from sklearn.preprocessing import MaxAbsScaler
from sklearn.svm import LinearSVC

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.investor_emotion.config import (  # noqa: E402
    CANDIDATE_MODELS,
    DATA_DIR,
    EMOJI_TFIDF_CONFIG,
    EMOTION_LABELS,
    MODELS_DIR,
    RANDOM_SEED,
    REPORTS_DIR,
    TEXT_TFIDF_CONFIG,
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
            "model_candidates": [
                "j-hartmann/emotion-english-distilroberta-base",
                "cardiffnlp/twitter-roberta-base-emotion",
            ],
            "status": "skipped_unavailable_in_environment",
            "reason": "; ".join(missing),
        }
    return {"available": True, "status": "available"}


def _build_estimator(spec: dict[str, Any]):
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
    raise ValueError(spec["family"])


def _metrics(y_true, y_pred) -> dict[str, Any]:
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(float(precision_score(y_true, y_pred, labels=EMOTION_LABELS, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_true, y_pred, labels=EMOTION_LABELS, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, labels=EMOTION_LABELS, average="macro", zero_division=0)), 4),
        "f1_weighted": round(float(f1_score(y_true, y_pred, labels=EMOTION_LABELS, average="weighted", zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=EMOTION_LABELS).tolist(),
        "per_class": classification_report(
            y_true, y_pred, labels=EMOTION_LABELS, target_names=EMOTION_LABELS, output_dict=True, zero_division=0
        ),
    }


def _featurize_fit_transform(train_df: pd.DataFrame, val_df: pd.DataFrame, exp_key: str):
    if exp_key == "exp_a_with_emoji":
        vec = TfidfVectorizer(**TEXT_TFIDF_CONFIG)
        X_tr = vec.fit_transform(train_df["text_with_emoji_clean"].fillna("").astype(str))
        X_va = vec.transform(val_df["text_with_emoji_clean"].fillna("").astype(str))
        return {"type": "single_tfidf", "vectorizer": vec}, X_tr, X_va

    if exp_key == "exp_b_no_emoji":
        vec = TfidfVectorizer(**TEXT_TFIDF_CONFIG)
        X_tr = vec.fit_transform(train_df["text_no_emoji_clean"].fillna("").astype(str))
        X_va = vec.transform(val_df["text_no_emoji_clean"].fillna("").astype(str))
        return {"type": "single_tfidf", "vectorizer": vec}, X_tr, X_va

    if exp_key == "exp_c_separate_emoji":
        text_vec = TfidfVectorizer(**TEXT_TFIDF_CONFIG)
        emoji_vec = TfidfVectorizer(**EMOJI_TFIDF_CONFIG)
        scaler = MaxAbsScaler()

        X_tr_txt = text_vec.fit_transform(train_df["text_no_emoji_clean"].fillna("").astype(str))
        X_va_txt = text_vec.transform(val_df["text_no_emoji_clean"].fillna("").astype(str))

        X_tr_emo = emoji_vec.fit_transform(train_df["emoji_tokens_str"].fillna("").astype(str))
        X_va_emo = emoji_vec.transform(val_df["emoji_tokens_str"].fillna("").astype(str))

        cnt_tr = np.log1p(train_df["emoji_count"].values.astype(np.float32)).reshape(-1, 1)
        cnt_va = np.log1p(val_df["emoji_count"].values.astype(np.float32)).reshape(-1, 1)
        cnt_tr_s = csr_matrix(scaler.fit_transform(cnt_tr))
        cnt_va_s = csr_matrix(scaler.transform(cnt_va))

        X_tr = hstack([X_tr_txt, X_tr_emo, cnt_tr_s], format="csr")
        X_va = hstack([X_va_txt, X_va_emo, cnt_va_s], format="csr")
        return {
            "type": "separate_text_and_emoji",
            "text_vectorizer": text_vec,
            "emoji_vectorizer": emoji_vec,
            "count_scaler": scaler,
        }, X_tr, X_va

    raise ValueError(exp_key)


def transform_for_bundle(bundle_featurizer: dict[str, Any], df: pd.DataFrame):
    if bundle_featurizer["type"] == "single_tfidf":
        col = bundle_featurizer["text_col"]
        return bundle_featurizer["vectorizer"].transform(df[col].fillna("").astype(str))
    X_txt = bundle_featurizer["text_vectorizer"].transform(df["text_no_emoji_clean"].fillna("").astype(str))
    X_emo = bundle_featurizer["emoji_vectorizer"].transform(df["emoji_tokens_str"].fillna("").astype(str))
    cnt = np.log1p(df["emoji_count"].values.astype(np.float32)).reshape(-1, 1)
    cnt_s = csr_matrix(bundle_featurizer["count_scaler"].transform(cnt))
    return hstack([X_txt, X_emo, cnt_s], format="csr")


def train_and_select() -> dict[str, Any]:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    train_df = pd.read_csv(DATA_DIR / "train.csv")
    val_df = pd.read_csv(DATA_DIR / "validation.csv")
    y_train = train_df["emo_label"].astype(str).values
    y_val = val_df["emo_label"].astype(str).values

    transformer_check = check_transformer_availability()
    print(f"Transformer compatibility check: {transformer_check}")

    experiments = [
        ("exp_a_with_emoji", "Experiment A: Original text with emojis", "text_with_emoji_clean"),
        ("exp_b_no_emoji", "Experiment B: Text with emojis removed", "text_no_emoji_clean"),
        ("exp_c_separate_emoji", "Experiment C: Text + separate emoji channel", None),
    ]

    all_runs: list[dict[str, Any]] = []
    saved_bundles: dict[str, dict[str, Any]] = {}

    for exp_key, exp_desc, text_col in experiments:
        print(f"\n--- {exp_desc} ---")
        featurizer, X_tr, X_va = _featurize_fit_transform(train_df, val_df, exp_key)
        if text_col:
            featurizer["text_col"] = text_col
        print(f"Feature matrix: train={X_tr.shape}, val={X_va.shape}")

        exp_models = {}
        exp_runs = []
        for spec in CANDIDATE_MODELS:
            clf = _build_estimator(spec)
            t0 = time.time()
            clf.fit(X_tr, y_train)
            train_s = round(time.time() - t0, 3)

            t1 = time.time()
            val_pred = clf.predict(X_va)
            infer_s = round(time.time() - t1, 4)

            m = _metrics(y_val, val_pred)
            run_rec = {
                "experiment": exp_key,
                "experiment_label": exp_desc,
                "run_id": f"{exp_key}__{spec['id']}",
                **spec,
                "n_features": int(X_tr.shape[1]),
                "train_time_s": train_s,
                "val_inference_time_s": infer_s,
                **m,
            }
            all_runs.append(run_rec)
            exp_runs.append(run_rec)
            exp_models[spec["id"]] = clf
            print(
                f"  [VAL] {spec['id']:22s} | acc={m['accuracy']:.4f} | macro_F1={m['f1_macro']:.4f} "
                f"| weighted_F1={m['f1_weighted']:.4f} | train={train_s:.2f}s"
            )

        best_exp = max(exp_runs, key=lambda r: r["f1_macro"])
        bundle = {
            "experiment": exp_key,
            "experiment_label": exp_desc,
            "best_candidate_id": best_exp["id"],
            "best_run_id": best_exp["run_id"],
            "featurizer": featurizer,
            "models": exp_models,
            "best_model": exp_models[best_exp["id"]],
        }
        joblib.dump(bundle, MODELS_DIR / f"{exp_key}_bundle.joblib")
        saved_bundles[exp_key] = bundle

    best_overall = max(all_runs, key=lambda r: r["f1_macro"])
    best_logreg = max([r for r in all_runs if r["family"] == "Logistic Regression"], key=lambda r: r["f1_macro"])
    best_svm = max([r for r in all_runs if r["family"] == "Linear SVM"], key=lambda r: r["f1_macro"])

    print(
        f"\nSelected on Validation Macro-F1: "
        f"best_overall={best_overall['run_id']} ({best_overall['f1_macro']:.4f}), "
        f"best_logreg={best_logreg['run_id']} ({best_logreg['f1_macro']:.4f}), "
        f"best_svm={best_svm['run_id']} ({best_svm['f1_macro']:.4f})"
    )

    win_bundle = saved_bundles[best_overall["experiment"]]
    joblib.dump(
        {
            "run_id": best_overall["run_id"],
            "experiment": best_overall["experiment"],
            "family": best_overall["family"],
            "candidate_id": best_overall["id"],
            "featurizer": win_bundle["featurizer"],
            "model": win_bundle["models"][best_overall["id"]],
            "emotion_labels": EMOTION_LABELS,
        },
        MODELS_DIR / "best_model_bundle.joblib",
    )

    metadata = {
        "schema_version": "1.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "random_seed": RANDOM_SEED,
        "emotion_labels": EMOTION_LABELS,
        "selection_criterion": "validation_macro_f1",
        "test_set_used_during_selection": False,
        "best_overall_run_id": best_overall["run_id"],
        "best_logreg_run_id": best_logreg["run_id"],
        "best_linear_svm_run_id": best_svm["run_id"],
        "best_per_experiment": {
            exp_key: saved_bundles[exp_key]["best_run_id"] for exp_key in saved_bundles
        },
        "transformer_check": transformer_check,
    }
    with open(MODELS_DIR / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    val_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "selection_criterion": "validation_macro_f1",
        "test_set_touched": False,
        "transformer_check": transformer_check,
        "best_overall_run_id": best_overall["run_id"],
        "best_logreg_run_id": best_logreg["run_id"],
        "best_linear_svm_run_id": best_svm["run_id"],
        "runs": all_runs,
    }
    with open(REPORTS_DIR / "validation_results.json", "w", encoding="utf-8") as f:
        json.dump(val_payload, f, indent=2)

    return val_payload


if __name__ == "__main__":
    train_and_select()
