"""Final test-set evaluation, emoji ablation comparison, and Phase 3B report.

Evaluates validation-selected 12-class investor emotion models once on test.csv.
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

from training.investor_emotion.config import (  # noqa: E402
    DATA_DIR,
    EMOTION_LABELS,
    MODELS_DIR,
    REPORTS_DIR,
)
from training.investor_emotion.train_model import transform_for_bundle  # noqa: E402


def _metrics(y_true, y_pred) -> dict[str, Any]:
    return {
        "n": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(float(precision_score(y_true, y_pred, labels=EMOTION_LABELS, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_true, y_pred, labels=EMOTION_LABELS, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, labels=EMOTION_LABELS, average="macro", zero_division=0)), 4),
        "f1_weighted": round(float(f1_score(y_true, y_pred, labels=EMOTION_LABELS, average="weighted", zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=EMOTION_LABELS).tolist(),
        "labels_order": EMOTION_LABELS,
        "per_class": classification_report(
            y_true, y_pred, labels=EMOTION_LABELS, target_names=EMOTION_LABELS, output_dict=True, zero_division=0
        ),
    }


def _confidence_scores(model, X) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X).max(axis=1)
    d = model.decision_function(X)
    e = np.exp(d - d.max(axis=1, keepdims=True))
    return (e / e.sum(axis=1, keepdims=True)).max(axis=1)


def _top_features_from_bundle(bundle: dict[str, Any], model, top_k: int = 8) -> dict[str, list[dict[str, Any]]]:
    feat = bundle["featurizer"]
    if feat["type"] == "single_tfidf":
        names = feat["vectorizer"].get_feature_names_out().tolist()
    else:
        txt_names = [f"txt:{t}" for t in feat["text_vectorizer"].get_feature_names_out()]
        emo_names = [f"emo:{t}" for t in feat["emoji_vectorizer"].get_feature_names_out()]
        names = txt_names + emo_names + ["meta:log1p_emoji_count"]

    coefs = model.coef_
    out = {}
    for idx, cls in enumerate(model.classes_):
        w = coefs[idx]
        top_idx = np.argsort(w)[::-1][:top_k]
        out[str(cls)] = [{"term": str(names[i]), "weight": round(float(w[i]), 4)} for i in top_idx]
    return out


def _explain_emotion_error(true_emo: str, pred_emo: str, text: str) -> str:
    close_pairs = {
        frozenset({"optimism", "excitement"}): "Semantically adjacent positive arousal emotions (optimism vs excitement); surface rally words overlap.",
        frozenset({"optimism", "belief"}): "Closely related positive conviction states (belief vs optimism) differing mainly in certainty nuance.",
        frozenset({"anxiety", "panic"}): "Adjacent fear-spectrum emotions differing in intensity (anxiety vs acute panic).",
        frozenset({"anxiety", "depression"}): "Adjacent negative-valence states where bearish distress cues overlap.",
        frozenset({"anger", "disgust"}): "Closely related negative high-arousal reactions toward price action or company news.",
        frozenset({"confusion", "ambiguous"}): "Adjacent uncertainty categories where question marks or hesitant phrasing overlap.",
    }
    pair = frozenset({true_emo, pred_emo})
    if pair in close_pairs:
        return close_pairs[pair]
    return f"Lexical/emoji overlap between '{true_emo}' and '{pred_emo}' in short StockTwits post without deep contextual sarcasm modeling."


def build_report(
    data_summary: dict[str, Any],
    val_results: dict[str, Any],
    model_meta: dict[str, Any],
    eval_payload: dict[str, Any],
) -> str:
    best_run = model_meta["best_overall_run_id"]
    best_test = eval_payload["best_overall_test"]
    ablation = eval_payload["ablation_test_comparison"]

    lines = [
        "# PHASE_3B_INVESTOR_EMOTION_REPORT.md — 12-Class Investor Emotion Classification",
        "",
        f"**Generated:** {eval_payload['generated_at']}  ",
        f"**Dataset:** StockEmotions (`train`: 8,000 | `validation`: 1,000 | `test`: 1,000; 12 original emotion categories)  ",
        f"**Selection Criterion:** `{model_meta['selection_criterion']}` (validation split only; `test.csv` held out until final evaluation)  ",
        "**Axis Disclaimer:** Investor emotion outputs measure **expressed psychological/affective state** on social media. They are **not** deterministic predictors of stock price movements.",
        "",
        "---",
        "",
        "## 1. Dataset Statistics & Emotion Distribution",
        "",
        f"- **Total annotated records:** {data_summary['final_total']:,} (`0` missing values, `0` removed duplicates)",
        f"- **Emoji-bearing posts:** {data_summary['emoji_bearing_posts']:,} / {data_summary['final_total']:,} (**{data_summary['emoji_bearing_pct']}%**)",
        f"- **Author identifiers:** Not available (`author_identifiers_available={data_summary['author_identifiers_available']}` — anonymized upstream by StockEmotions authors)",
        f"- **Cross-split leakage checks:** `{data_summary['leakage_checks']}`",
        f"- **Class imbalance ratio (max / min):** **{data_summary['imbalance_ratio_max_min']}x** (`optimism` 1,624 vs `depression` 205)",
        "",
        "| Emotion Category | Train | Validation | Test | Total | Share |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    by_sp = data_summary["emotion_distribution_by_split"]
    tot_d = data_summary["emotion_distribution_overall"]
    for emo in EMOTION_LABELS:
        tot = tot_d[emo]
        lines.append(
            f"| `{emo}` | {by_sp['train'][emo]} | {by_sp['validation'][emo]} | {by_sp['test'][emo]} | {tot} | {tot/data_summary['final_total']*100:.2f}% |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 2. Preprocessing & Transformer Compatibility",
        "",
        "- **Experiment A (`text_with_emoji_clean`):** Preserves Unicode emojis by mapping each emoji sequence into deterministic `emojitok_<unicode_name>` tokens inline with `ml_service.clean_text` (`$TICKER -> ticker_xxx`).",
        "- **Experiment B (`text_no_emoji_clean`):** Strips all Unicode emojis prior to `ml_service.clean_text` (isolates text-only signal).",
        "- **Experiment C (`separate_text_and_emoji`):** Combines `TfidfVectorizer(text_no_emoji_clean)` + `TfidfVectorizer(emoji_tokens_str)` + `MaxAbsScaler(log1p(emoji_count))`.",
        f"- **Pretrained Emotion Transformer (`j-hartmann/emotion-english-distilroberta-base`, `cardiffnlp/twitter-roberta-base-emotion`):** `{model_meta['transformer_check']['status']}` — {model_meta['transformer_check'].get('reason')}. *(Not simulated or fabricated.)*",
        "",
        "---",
        "",
        "## 3. Validation Model Comparison (n = 1,000)",
        "",
        "| Experiment | Candidate ID | Family | Class Weight | C | Accuracy | Macro-F1 | Weighted-F1 | Train (s) |",
        "|---|---|---|---|---:|---:|---:|---:|---:|",
    ])
    for r in val_results["runs"]:
        lines.append(
            f"| `{r['experiment']}` | `{r['id']}` | {r['family']} | `{r['class_weight']}` | {r['C']} | "
            f"{r['accuracy']:.4f} | **{r['f1_macro']:.4f}** | {r['f1_weighted']:.4f} | {r['train_time_s']:.3f} |"
        )

    lines.extend([
        "",
        f"**Selected on Validation Macro-F1:** Overall Winner = **`{best_run}`** | Best LogReg = `{model_meta['best_logreg_run_id']}` | Best Linear SVM = `{model_meta['best_linear_svm_run_id']}`.",
        "",
        "---",
        "",
        "## 4. Controlled Emoji Ablation Results (Held-Out Test Set, n = 1,000)",
        "",
        "| Experiment Setup | Selected Candidate | Test Accuracy | Test Macro-P | Test Macro-R | Test Macro-F1 | Test Weighted-F1 | Macro-F1 Δ vs No-Emoji (B) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    b_f1 = ablation["exp_b_no_emoji"]["metrics"]["f1_macro"]
    for exp_key in ["exp_a_with_emoji", "exp_b_no_emoji", "exp_c_separate_emoji"]:
        item = ablation[exp_key]
        m = item["metrics"]
        delta = m["f1_macro"] - b_f1
        delta_str = f"{delta:+.4f}" if exp_key != "exp_b_no_emoji" else "0.0000 (ref)"
        lines.append(
            f"| {item['label']} | `{item['candidate_id']}` | {m['accuracy']:.4f} | {m['precision_macro']:.4f} | "
            f"{m['recall_macro']:.4f} | **{m['f1_macro']:.4f}** | {m['f1_weighted']:.4f} | {delta_str} |"
        )

    lines.extend([
        "",
        "### Per-Emotion F1 Ablation (Exp A vs Exp B vs Exp C on Test Set)",
        "",
        "| Emotion | Support | Exp B (No Emoji) F1 | Exp A (Inline Emoji) F1 | Exp C (Separate Emoji) F1 | Δ (A - B) | Δ (C - B) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    pc_a = ablation["exp_a_with_emoji"]["metrics"]["per_class"]
    pc_b = ablation["exp_b_no_emoji"]["metrics"]["per_class"]
    pc_c = ablation["exp_c_separate_emoji"]["metrics"]["per_class"]
    for emo in EMOTION_LABELS:
        fa = pc_a[emo]["f1-score"]
        fb = pc_b[emo]["f1-score"]
        fc = pc_c[emo]["f1-score"]
        sup = int(pc_b[emo]["support"])
        lines.append(
            f"| `{emo}` | {sup} | {fb:.4f} | {fa:.4f} | {fc:.4f} | {fa-fb:+.4f} | {fc-fb:+.4f} |"
        )

    lines.extend([
        "",
        "---",
        "",
        f"## 5. Final Held-Out Test Evaluation — `{best_run}`",
        "",
        f"- **Accuracy:** {best_test['accuracy']:.4f}",
        f"- **Macro Precision:** {best_test['precision_macro']:.4f}",
        f"- **Macro Recall:** {best_test['recall_macro']:.4f}",
        f"- **Macro F1:** **{best_test['f1_macro']:.4f}**",
        f"- **Weighted F1:** {best_test['f1_weighted']:.4f}",
        "",
        "### Per-Class Test Metrics",
        "",
        "| Emotion | Precision | Recall | F1-Score | Support |",
        "|---|---:|---:|---:|---:|",
    ])
    for emo in EMOTION_LABELS:
        pc = best_test["per_class"][emo]
        lines.append(f"| `{emo}` | {pc['precision']:.4f} | {pc['recall']:.4f} | {pc['f1-score']:.4f} | {int(pc['support'])} |")

    lines.extend([
        "",
        "### Best Logistic Regression vs Best Linear SVM (Held-Out Test Set, n = 1,000)",
        "",
        "| Role | Run ID | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for role_key, role_label in [("best_logreg", "Best Logistic Regression"), ("best_linear_svm", "Best Linear SVM")]:
        f_item = eval_payload["family_test_comparison"][role_key]
        fm = f_item["metrics"]
        lines.append(
            f"| {role_label} | `{f_item['run_id']}` | {fm['accuracy']:.4f} | {fm['precision_macro']:.4f} | "
            f"{fm['recall_macro']:.4f} | **{fm['f1_macro']:.4f}** | {fm['f1_weighted']:.4f} |"
        )

    cm = best_test["confusion_matrix"]
    short = [e[:4] for e in EMOTION_LABELS]
    lines.extend([
        "",
        "### 12×12 Confusion Matrix (rows = true, cols = predicted)",
        "",
        "| True \\ Pred | " + " | ".join(short) + " |",
        "|---|" + "|".join(["---:"] * len(short)) + "|",
    ])
    for i, emo in enumerate(EMOTION_LABELS):
        lines.append(f"| `{emo}` | " + " | ".join(str(cm[i][j]) for j in range(len(EMOTION_LABELS))) + " |")

    lines.extend([
        "",
        "### Top Features per Emotion (Statistical Association Only)",
        "",
    ])
    for emo in EMOTION_LABELS:
        feats = ", ".join(f"`{x['term']}` ({x['weight']:+.2f})" for x in eval_payload["top_features"][emo][:6])
        lines.append(f"- **`{emo}`:** {feats}")

    lines.extend([
        "",
        "### Representative Misclassified Examples",
        "",
    ])
    for ex in eval_payload["misclassified_examples"]:
        lines.append(
            f"- True=`{ex['true_emotion']}`, Pred=`{ex['pred_emotion']}` (conf={ex['confidence']:.3f}) — "
            f"*\"{ex['text_original'][:150]}\"*  \n  *Reason:* {ex['explanation']}"
        )

    rare_sorted = sorted(EMOTION_LABELS, key=lambda e: int(best_test["per_class"][e]["support"]))[:4]
    rare_str = ", ".join(f"`{e}` {int(best_test['per_class'][e]['support'])} test rows" for e in rare_sorted)
    lines.extend([
        "",
        "---",
        "",
        "## 6. Limitations & Recommended Model",
        "",
        f"1. **Fine-grained 12-class overlap & class imbalance:** Rare emotions ({rare_str}) overlap lexically with higher-support neighbors (`anxiety`, `disgust`, `optimism`), capping classical bag-of-words Macro-F1.",
        "2. **No pretrained emotion transformer locally:** `torch` and `transformers` are absent in this CPU environment.",
        "3. **No author metadata:** Upstream StockEmotions anonymized authors, so author-level split grouping cannot be verified beyond post-ID and text disjointness.",
        f"4. **Recommended Model for Separate Emotion Axis:** **`{best_run}`** (`{eval_payload['best_overall_meta']['family']}`), saved in `backend/training/investor_emotion/models/best_model_bundle.joblib`, explicitly kept separate from Phase 3A financial sentiment.",
    ])
    return "\n".join(lines)


def evaluate() -> dict[str, Any]:
    test_df = pd.read_csv(DATA_DIR / "test.csv")
    y_test = test_df["emo_label"].astype(str).values

    data_summary = json.loads((REPORTS_DIR / "data_summary.json").read_text(encoding="utf-8"))
    val_results = json.loads((REPORTS_DIR / "validation_results.json").read_text(encoding="utf-8"))
    model_meta = json.loads((MODELS_DIR / "model_metadata.json").read_text(encoding="utf-8"))

    ablation_test: dict[str, Any] = {}
    bundles = {}
    for exp_key in ["exp_a_with_emoji", "exp_b_no_emoji", "exp_c_separate_emoji"]:
        bundle = joblib.load(MODELS_DIR / f"{exp_key}_bundle.joblib")
        bundles[exp_key] = bundle
        X_te = transform_for_bundle(bundle["featurizer"], test_df)
        clf = bundle["best_model"]
        t0 = time.time()
        y_pred = clf.predict(X_te)
        infer_s = round(time.time() - t0, 4)
        ablation_test[exp_key] = {
            "label": bundle["experiment_label"],
            "run_id": bundle["best_run_id"],
            "candidate_id": bundle["best_candidate_id"],
            "test_inference_time_s": infer_s,
            "metrics": _metrics(y_test, y_pred),
        }
        print(
            f"[TEST ABLATION] {exp_key:22s} ({bundle['best_candidate_id']}) | "
            f"acc={ablation_test[exp_key]['metrics']['accuracy']:.4f} | "
            f"macro_F1={ablation_test[exp_key]['metrics']['f1_macro']:.4f}"
        )

    # Also evaluate best LogReg vs best Linear SVM overall on test.csv
    family_test: dict[str, Any] = {}
    for label_key, run_id in [
        ("best_overall", model_meta["best_overall_run_id"]),
        ("best_logreg", model_meta["best_logreg_run_id"]),
        ("best_linear_svm", model_meta["best_linear_svm_run_id"]),
    ]:
        exp_key, cand_id = run_id.split("__", 1)
        b = bundles[exp_key]
        X_te = transform_for_bundle(b["featurizer"], test_df)
        clf = b["models"][cand_id]
        y_pred = clf.predict(X_te)
        family_test[label_key] = {"run_id": run_id, "metrics": _metrics(y_test, y_pred)}

    best_bundle = joblib.load(MODELS_DIR / "best_model_bundle.joblib")
    X_best = transform_for_bundle(best_bundle["featurizer"], test_df)
    best_clf = best_bundle["model"]
    best_pred = best_clf.predict(X_best)
    best_confs = _confidence_scores(best_clf, X_best)
    best_metrics = _metrics(y_test, best_pred)

    # Representative misclassified examples
    eval_df = test_df.copy()
    eval_df["pred_emotion"] = best_pred
    eval_df["confidence"] = best_confs
    wrong = eval_df[eval_df["emo_label"] != eval_df["pred_emotion"]].sort_values("confidence", ascending=False)
    misclassified = []
    seen_pairs = set()
    for _, r in wrong.iterrows():
        pair = (r["emo_label"], r["pred_emotion"])
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        misclassified.append({
            "post_id": r["post_id"],
            "true_emotion": r["emo_label"],
            "pred_emotion": r["pred_emotion"],
            "confidence": round(float(r["confidence"]), 4),
            "text_original": str(r["text_original"]),
            "explanation": _explain_emotion_error(str(r["emo_label"]), str(r["pred_emotion"]), str(r["text_original"])),
        })
        if len(misclassified) >= 10:
            break

    win_exp = best_bundle["experiment"]
    top_features = _top_features_from_bundle(bundles[win_exp], best_clf, top_k=8)

    eval_payload = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "best_overall_meta": {"run_id": best_bundle["run_id"], "family": best_bundle["family"], "experiment": win_exp},
        "best_overall_test": best_metrics,
        "family_test_comparison": family_test,
        "ablation_test_comparison": ablation_test,
        "top_features": top_features,
        "misclassified_examples": misclassified,
    }

    with open(REPORTS_DIR / "evaluation_results.json", "w", encoding="utf-8") as f:
        json.dump(eval_payload, f, indent=2, ensure_ascii=False)

    md = build_report(data_summary, val_results, model_meta, eval_payload)
    (REPORTS_DIR / "PHASE_3B_INVESTOR_EMOTION_REPORT.md").write_text(md, encoding="utf-8")
    print(f"Saved Phase 3B evaluation & report to {REPORTS_DIR}")
    return eval_payload


if __name__ == "__main__":
    evaluate()
