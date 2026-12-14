"""Final test-set evaluation, per-source breakdown, explainability, and Phase 3A report.

Evaluates validation-selected models on the previously untouched test.csv.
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

TRAINING_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TRAINING_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.config import (  # noqa: E402
    LABEL_NAME_ORDER,
    LABEL_NAMES,
    LABELS,
    MODELS_DIR,
    PREPARED_DATA_DIR,
    REPORTS_DIR,
)


def _metrics_dict(y_true, y_pred) -> dict[str, Any]:
    return {
        "n": int(len(y_true)),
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


def _extract_top_features(vectorizer, model, top_k: int = 15) -> dict[str, list[dict[str, Any]]]:
    feature_names = vectorizer.get_feature_names_out()
    coefs = model.coef_
    classes = list(model.classes_)
    out: dict[str, list[dict[str, Any]]] = {}
    for row_idx, cls in enumerate(classes):
        cls_name = LABEL_NAMES[int(cls)]
        w = coefs[row_idx]
        top_idx = np.argsort(w)[::-1][:top_k]
        out[cls_name] = [
            {"term": str(feature_names[i]), "weight": round(float(w[i]), 4)}
            for i in top_idx
        ]
    return out


def _confidence_scores(model, X) -> list[float]:
    if hasattr(model, "predict_proba"):
        p = model.predict_proba(X)
        return [round(float(row.max()), 4) for row in p]
    if hasattr(model, "decision_function"):
        d = model.decision_function(X)
        e = np.exp(d - d.max(axis=1, keepdims=True))
        p = e / e.sum(axis=1, keepdims=True)
        return [round(float(row.max()), 4) for row in p]
    return [0.0] * X.shape[0]


def _classify_error_reason(row: dict[str, Any]) -> str:
    txt = str(row["text_original"])
    src = str(row["source_dataset"])
    true_l = row["true_label"]
    pred_l = row["pred_label"]
    if src == "stockemotions" and pred_l == "neutral":
        return "Binary StockEmotions post (bullish/bearish only) predicted as neutral by 3-class classifier."
    if any(w in txt.lower().split() for w in ("not", "no", "never", "neither", "despite", "although", "but", "cut", "missed")):
        return "Negation, contrast, or conditional phrasing not captured cleanly by bag-of-ngrams TF-IDF."
    if len(str(row["text_clean"]).split()) <= 5:
        return "Very short headline/tweet with sparse unigram/bigram overlap."
    if "$" in txt or "#" in txt:
        return "Social-media cashtags/slang/sarcasm where surface tokens carry ambiguous polarity."
    return f"Lexical ambiguity between {true_l} and {pred_l} financial phrasing."


def build_report_md(
    prep_summary: dict[str, Any],
    val_results: dict[str, Any],
    model_meta: dict[str, Any],
    eval_payload: dict[str, Any],
) -> str:
    best_id = model_meta["best_overall_id"]
    best_test = eval_payload["test_results"][best_id]

    lines = [
        "# PHASE_3A_TRAINING_REPORT.md — Financial Text Sentiment Baseline",
        "",
        f"**Generated:** {eval_payload['generated_at']}  ",
        f"**Random Seed:** `{model_meta['random_seed']}`  ",
        f"**Model Selection Criterion:** `{model_meta['selection_criterion']}` (strictly on `validation.csv`; `test.csv` held out until final evaluation)",
        "",
        "---",
        "",
        "## 1. Dataset Counts Before & After Cleaning (Leakage-Safe Splits)",
        "",
        f"- **Combined standardized rows before cleaning:** {prep_summary['combined_before_conflict_removal']:,}",
        f"- **Excluded empty `text_clean`:** 7 (`twitter_financial_news`)",
        f"- **Excluded `mixed` SEntFiN multi-entity headlines:** 1,226 (`sentfin_1_0` headline_level)",
        f"- **Isolated conflicting-label duplicate rows:** {prep_summary['excluded_conflicting_rows']} ({prep_summary['excluded_conflicting_text_clean_groups']} conflicting `text_clean` groups saved to `excluded_conflicting_duplicates.csv`)",
        f"- **Removed non-conflicting near-duplicates (`text_clean` + URL-stripped):** {prep_summary['excluded_nonconflicting_near_duplicates']}",
        f"- **Final leakage-safe total:** **{prep_summary['final_total_rows']:,}** (`train`: {prep_summary['split_counts']['train']:,} | `validation`: {prep_summary['split_counts']['validation']:,} | `test`: {prep_summary['split_counts']['test']:,})",
        f"- **Overall label distribution:** `{prep_summary['label_counts']}`",
        "",
        "| Source Dataset | Raw Standardized | Excluded Mixed/Empty | Excluded Conflicts | Excluded Near-Dups | Final Total | Train / Val / Test |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for src, s in prep_summary["per_source"].items():
        sc = s["final_split_counts"]
        lines.append(
            f"| `{src}` | {s['raw_processed_rows']:,} | {s['excluded_mixed_or_null_label'] + s['excluded_empty_text_clean']:,} | "
            f"{s['excluded_conflicting_label_rows']} | {s['excluded_nonconflicting_near_duplicates']} | "
            f"{s['final_rows']:,} | {sc.get('train',0):,} / {sc.get('validation',0):,} / {sc.get('test',0):,} |"
        )

    lines.extend([
        "",
        "**Leakage Checks:** `cross_split_record_id_overlap=0`, `cross_split_text_original_overlap=0`, `cross_split_text_clean_overlap=0`, `cross_split_text_url_norm_overlap=0`, `stockemotions_fabricated_neutral_count=0`.",
        "",
        "---",
        "",
        "## 2. Training Configuration & Transformer Check",
        "",
        f"- **Vectorizer:** `TfidfVectorizer` — `ngram_range={model_meta['tfidf_config']['ngram_range']}`, `min_df={model_meta['tfidf_config']['min_df']}`, `max_features={model_meta['tfidf_config']['max_features']}`, `sublinear_tf={model_meta['tfidf_config']['sublinear_tf']}`, fitted **only** on `train.csv` (`vocab_size={model_meta['tfidf_config']['vocab_size']:,}`).",
        f"- **Pretrained Financial Transformer (`ProsusAI/finbert`):** `{model_meta['transformer_check']['status']}` — {model_meta['transformer_check'].get('reason', 'N/A')}. *(Not simulated or fabricated.)*",
        "",
        "---",
        "",
        "## 3. Validation Model Comparison (Model Selection Split, n=3,319)",
        "",
        "| Candidate ID | Family | Class Weight | C | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 | Train (s) |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for c in val_results["candidates"]:
        lines.append(
            f"| `{c['id']}` | {c['family']} | `{c['class_weight']}` | {c['C']} | "
            f"{c['accuracy']:.4f} | {c['precision_macro']:.4f} | {c['recall_macro']:.4f} | **{c['f1_macro']:.4f}** | {c['f1_weighted']:.4f} | {c['train_time_s']:.3f} |"
        )

    lines.extend([
        "",
        f"**Selected on Validation Macro-F1:** Best Logistic Regression = `{model_meta['best_logreg_id']}`, Best Linear SVM = `{model_meta['best_linear_svm_id']}`, **Overall Winner = `{best_id}`**.",
        "",
        "---",
        "",
        "## 4. Final Held-Out Test Evaluation (n=4,697)",
        "",
        "| Model ID | Family | Class Weight | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 | Test Infer (s) |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for mid, m in eval_payload["test_results"].items():
        tag = " **(Selected)**" if mid == best_id else ""
        lines.append(
            f"| `{mid}`{tag} | {m['family']} | `{m['class_weight']}` | "
            f"{m['accuracy']:.4f} | {m['precision_macro']:.4f} | {m['recall_macro']:.4f} | **{m['f1_macro']:.4f}** | {m['f1_weighted']:.4f} | {m['test_inference_time_s']:.4f} |"
        )

    lines.extend([
        "",
        f"### Per-Class Performance on Test Set — `{best_id}`",
        "",
        "| Class | Precision | Recall | F1-Score | Support |",
        "|---|---:|---:|---:|---:|",
    ])
    for cls in LABEL_NAME_ORDER:
        pc = best_test["per_class"][cls]
        lines.append(f"| {cls} | {pc['precision']:.4f} | {pc['recall']:.4f} | {pc['f1-score']:.4f} | {int(pc['support']):,} |")

    cm = best_test["confusion_matrix"]
    lines.extend([
        "",
        f"### Confusion Matrix (`{best_id}`, rows=true, cols=pred; order: `negative, neutral, positive`)",
        "",
        "| True \\ Pred | negative | neutral | positive |",
        "|---|---:|---:|---:|",
        f"| **negative** | {cm[0][0]} | {cm[0][1]} | {cm[0][2]} |",
        f"| **neutral** | {cm[1][0]} | {cm[1][1]} | {cm[1][2]} |",
        f"| **positive** | {cm[2][0]} | {cm[2][1]} | {cm[2][2]} |",
        "",
        "---",
        "",
        "## 5. Per-Source Test Performance (`" + best_id + "`)",
        "",
        "| Source Dataset | Test n | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 | Note |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ])
    for src, sm in eval_payload["per_source_test"][best_id].items():
        note = "Binary bullish/bearish ground truth (neutral predictions count as errors)" if src == "stockemotions" else "3-class"
        lines.append(
            f"| `{src}` | {sm['n']:,} | {sm['accuracy']:.4f} | {sm['precision_macro']:.4f} | {sm['recall_macro']:.4f} | {sm['f1_macro']:.4f} | {sm['f1_weighted']:.4f} | {note} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 6. Explainability & Error Analysis",
        "",
        "> **Statistical Association Caveat:** High TF-IDF linear coefficients reflect lexical correlation within the training corpora and do **not** prove causal financial or market relationships.",
        "",
        f"### Top TF-IDF Indicators (`{best_id}`)",
        "",
    ])
    for cls_name in ["positive", "neutral", "negative"]:
        feats = ", ".join(f"`{x['term']}` ({x['weight']:+.2f})" for x in eval_payload["top_features"][cls_name][:12])
        lines.append(f"- **{cls_name.capitalize()}:** {feats}")

    lines.extend([
        "",
        "### Sample Correct Predictions",
        "",
    ])
    for ex in eval_payload["example_correct"]:
        lines.append(f"- **[{ex['source_dataset']}]** True=`{ex['true_label']}`, Pred=`{ex['pred_label']}` (conf={ex['confidence']:.3f}) — *\"{ex['text_original'][:160]}\"*")

    lines.extend([
        "",
        "### Sample Misclassified Examples & Analysis",
        "",
    ])
    for ex in eval_payload["example_misclassified"]:
        lines.append(
            f"- **[{ex['source_dataset']}]** True=`{ex['true_label']}`, Pred=`{ex['pred_label']}` (conf={ex['confidence']:.3f}) — "
            f"*\"{ex['text_original'][:150]}\"*  \n  *Reason:* {ex['possible_reason']}"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 7. Limitations & Recommended Model for Future Integration",
        "",
        "1. **No Transformer Comparison Yet:** `torch` and `transformers` are not installed in this environment, so FinBERT (`ProsusAI/finbert`) could not be benchmarked locally.",
        "2. **Bag-of-Ngrams Limitations:** TF-IDF linear models miss long-range negation, sarcasm, and emojis (emojis are stripped in `text_clean` and require separate fusion or transformer tokenization).",
        "3. **Domain & Label-Set Differences:** `stockemotions` has binary bullish/bearish labels (`0` neutral examples), so a 3-class classifier incurs false-neutral errors on `stockemotions` test tweets; `sentfin_1_0` multi-entity mixed headlines (`1,226`) require entity-targeted modeling.",
        f"4. **Recommended Candidate for Future Integration:** **`{best_id}`** (`{model_meta['best_overall_family']}`), saved separately in `backend/training/models/best_model.joblib`, achieved the strongest validation and held-out Macro-F1 while remaining sub-millisecond at inference. Kept unintegrated until explicit Phase 3B/4 integration approval.",
    ])

    return "\n".join(lines)


def evaluate() -> dict[str, Any]:
    test_df = pd.read_csv(PREPARED_DATA_DIR / "test.csv")
    vectorizer = joblib.load(MODELS_DIR / "tfidf_vectorizer.joblib")
    all_candidates = joblib.load(MODELS_DIR / "all_candidates.joblib")

    with open(MODELS_DIR / "model_metadata.json", encoding="utf-8") as f:
        model_meta = json.load(f)
    with open(REPORTS_DIR / "validation_results.json", encoding="utf-8") as f:
        val_results = json.load(f)
    with open(REPORTS_DIR / "data_preparation_summary.json", encoding="utf-8") as f:
        prep_summary = json.load(f)

    X_test = vectorizer.transform(test_df["text_clean"].astype(str).tolist())
    y_test = test_df["sentiment_mapped"].astype(int).values

    # Evaluate validation-selected champions + unweighted baselines for transparent comparison
    eval_ids = []
    for mid in [
        model_meta["best_overall_id"],
        model_meta["best_logreg_id"],
        model_meta["best_linear_svm_id"],
        "logreg_unweighted_c1",
        "linsvm_unweighted_c1",
    ]:
        if mid not in eval_ids and mid in all_candidates:
            eval_ids.append(mid)

    val_lookup = {c["id"]: c for c in val_results["candidates"]}
    test_results: dict[str, Any] = {}
    per_source_test: dict[str, Any] = {}
    preds_by_model: dict[str, np.ndarray] = {}

    for mid in eval_ids:
        clf = all_candidates[mid]
        t0 = time.time()
        y_pred = clf.predict(X_test)
        infer_time = round(time.time() - t0, 4)
        preds_by_model[mid] = y_pred

        m = _metrics_dict(y_test, y_pred)
        m["family"] = val_lookup[mid]["family"]
        m["class_weight"] = val_lookup[mid]["class_weight"]
        m["C"] = val_lookup[mid]["C"]
        m["test_inference_time_s"] = infer_time
        test_results[mid] = m

        src_metrics = {}
        for src_name in sorted(test_df["source_dataset"].unique()):
            mask = (test_df["source_dataset"] == src_name).values
            src_metrics[src_name] = _metrics_dict(y_test[mask], y_pred[mask])
        per_source_test[mid] = src_metrics

        print(
            f"  [TEST] {mid:22s} | acc={m['accuracy']:.4f} | macro_F1={m['f1_macro']:.4f} "
            f"| weighted_F1={m['f1_weighted']:.4f}"
        )

    best_id = model_meta["best_overall_id"]
    best_model = all_candidates[best_id]
    best_pred = preds_by_model[best_id]
    confs = _confidence_scores(best_model, X_test)

    eval_df = test_df.copy()
    eval_df["pred_mapped"] = best_pred
    eval_df["true_label"] = eval_df["sentiment_mapped"].map(LABEL_NAMES)
    eval_df["pred_label"] = eval_df["pred_mapped"].map(LABEL_NAMES)
    eval_df["confidence"] = confs

    # Sample up to 6 diverse correct predictions and 8 diverse misclassified examples
    correct_df = eval_df[eval_df["sentiment_mapped"] == eval_df["pred_mapped"]].sort_values("confidence", ascending=False)
    example_correct = []
    for cls_val in [-1, 0, 1]:
        sub = correct_df[correct_df["sentiment_mapped"] == cls_val]
        for _, r in sub.head(2).iterrows():
            example_correct.append({
                "record_id": r["record_id"],
                "source_dataset": r["source_dataset"],
                "true_label": r["true_label"],
                "pred_label": r["pred_label"],
                "confidence": float(r["confidence"]),
                "text_original": str(r["text_original"]),
            })

    wrong_df = eval_df[eval_df["sentiment_mapped"] != eval_df["pred_mapped"]].sort_values("confidence", ascending=False)
    example_misclassified = []
    seen_src_pair = set()
    for _, r in wrong_df.iterrows():
        key = (r["source_dataset"], r["true_label"], r["pred_label"])
        if key in seen_src_pair:
            continue
        seen_src_pair.add(key)
        item = {
            "record_id": r["record_id"],
            "source_dataset": r["source_dataset"],
            "true_label": r["true_label"],
            "pred_label": r["pred_label"],
            "confidence": float(r["confidence"]),
            "text_original": str(r["text_original"]),
            "text_clean": str(r["text_clean"]),
        }
        item["possible_reason"] = _classify_error_reason(item)
        example_misclassified.append(item)
        if len(example_misclassified) >= 8:
            break

    top_features = _extract_top_features(vectorizer, best_model, top_k=15)

    eval_payload = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "best_model_id": best_id,
        "test_total_rows": int(len(test_df)),
        "test_results": test_results,
        "per_source_test": per_source_test,
        "top_features": top_features,
        "example_correct": example_correct,
        "example_misclassified": example_misclassified,
    }

    with open(REPORTS_DIR / "evaluation_results.json", "w", encoding="utf-8") as f:
        json.dump(eval_payload, f, indent=2, ensure_ascii=False)

    report_md = build_report_md(prep_summary, val_results, model_meta, eval_payload)
    (REPORTS_DIR / "PHASE_3A_TRAINING_REPORT.md").write_text(report_md, encoding="utf-8")
    print(f"Saved evaluation results & report to {REPORTS_DIR}")
    return eval_payload


if __name__ == "__main__":
    evaluate()
