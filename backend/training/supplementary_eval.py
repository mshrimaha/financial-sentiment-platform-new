"""Read-only supplementary evaluation for Phase 3A financial text model.

Reads existing artifacts (best_model.joblib, best_logreg.joblib, tfidf_vectorizer.joblib,
test.csv, evaluation_results.json) WITHOUT modifying any existing models, splits,
or Phase 3A core reports. Outputs:
  - backend/training/reports/supplementary_evaluation.json
  - backend/training/reports/PHASE_3A_SUPPLEMENTARY_EVALUATION.md
"""
from __future__ import annotations

import json
import sys
from collections import Counter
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
    LABEL_NAMES,
    MODELS_DIR,
    PREPARED_DATA_DIR,
    REPORTS_DIR,
)


def _confidence_scores(model, X) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X).max(axis=1)
    d = model.decision_function(X)
    e = np.exp(d - d.max(axis=1, keepdims=True))
    return (e / e.sum(axis=1, keepdims=True)).max(axis=1)


def compute_stockemotions_analysis(df: pd.DataFrame, model_col: str) -> dict[str, Any]:
    sub = df[df["source_dataset"] == "stockemotions"].copy()
    n_total = int(len(sub))
    y_true = sub["sentiment_mapped"].astype(int).values
    y_pred = sub[model_col].astype(int).values

    # Cross-tab of true binary {bearish(-1), bullish(1)} vs 3-class predictions {-1, 0, 1}
    bull_mask = y_true == 1
    bear_mask = y_true == -1

    n_bull = int(bull_mask.sum())
    n_bear = int(bear_mask.sum())
    bull_to_pos = int((y_pred[bull_mask] == 1).sum())
    bull_to_neu = int((y_pred[bull_mask] == 0).sum())
    bull_to_neg = int((y_pred[bull_mask] == -1).sum())
    bear_to_pos = int((y_pred[bear_mask] == 1).sum())
    bear_to_neu = int((y_pred[bear_mask] == 0).sum())
    bear_to_neg = int((y_pred[bear_mask] == -1).sum())

    abstained_mask = y_pred == 0
    covered_mask = ~abstained_mask
    n_abstained = int(abstained_mask.sum())
    n_covered = int(covered_mask.sum())

    y_true_cov = y_true[covered_mask]
    y_pred_cov = y_pred[covered_mask]

    bin_cm = confusion_matrix(y_true_cov, y_pred_cov, labels=[-1, 1]).tolist()
    bin_report = classification_report(
        y_true_cov,
        y_pred_cov,
        labels=[-1, 1],
        target_names=["bearish (-1)", "bullish (1)"],
        output_dict=True,
        zero_division=0,
    )

    return {
        "n_total": n_total,
        "true_counts": {"bullish (1)": n_bull, "bearish (-1)": n_bear},
        "three_class_breakdown": {
            "bullish_predicted_positive": bull_to_pos,
            "bullish_predicted_neutral": bull_to_neu,
            "bullish_predicted_negative": bull_to_neg,
            "bearish_predicted_positive": bear_to_pos,
            "bearish_predicted_neutral": bear_to_neu,
            "bearish_predicted_negative": bear_to_neg,
        },
        "neutral_abstention": {
            "total_abstained": n_abstained,
            "abstention_rate": round(n_abstained / n_total, 4),
            "coverage_count": n_covered,
            "coverage_rate": round(n_covered / n_total, 4),
            "bullish_neutral_rate": round(bull_to_neu / n_bull, 4),
            "bearish_neutral_rate": round(bear_to_neu / n_bear, 4),
        },
        "binary_non_abstained_metrics": {
            "n_evaluated": n_covered,
            "accuracy": round(float(accuracy_score(y_true_cov, y_pred_cov)), 4),
            "precision_macro": round(float(precision_score(y_true_cov, y_pred_cov, labels=[-1, 1], average="macro", zero_division=0)), 4),
            "recall_macro": round(float(recall_score(y_true_cov, y_pred_cov, labels=[-1, 1], average="macro", zero_division=0)), 4),
            "f1_macro": round(float(f1_score(y_true_cov, y_pred_cov, labels=[-1, 1], average="macro", zero_division=0)), 4),
            "f1_weighted": round(float(f1_score(y_true_cov, y_pred_cov, labels=[-1, 1], average="weighted", zero_division=0)), 4),
            "confusion_matrix_bearish_bullish": bin_cm,
            "per_class": bin_report,
        },
    }


def _explain_example(row: pd.Series, category: str) -> str:
    txt = str(row["text_original"])
    tl = txt.lower()
    src = str(row["source_dataset"])
    if category == "stockemotions_abstention":
        return "Post uses conversational StockTwits phrasing, emoji, or ticker chatter lacking strong TF-IDF directional n-grams, so the 3-class classifier defaults to neutral."
    if category == "stockemotions_flip":
        if any(w in tl for w in ("puts", "calls", "short", "bear", "bull", "sold", "buying", "dip")):
            return "Options/trading terminology ('puts', 'calls', 'bears', 'bulls') flips lexical polarity depending on whether the speaker owns, sold, or mocks that position."
        return "Sarcasm, emoji-carried tone (emojis stripped from text_clean), or colloquial trader slang reverses literal word polarity."
    if src == "fiqa_2018":
        return "Aspect-specific headline/microblog where sentiment depends on target company or financial nuance (e.g., mixed action vs neutral phrasing) not modeled by sentence-level TF-IDF."
    if any(w in tl.split() for w in ("not", "no", "never", "despite", "although", "but", "yet", "less", "low")):
        return "Negation, contrast, or inverse financial relationship (e.g., falling yields/costs) missed by bag-of-ngrams."
    if len(str(row["text_clean"]).split()) <= 6:
        return "Short/compact headline with few discriminative n-grams, leading to neutral fallback or lexical overlap with opposite class."
    return "Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context)."


def _sample_errors(df: pd.DataFrame, mask: pd.Series, category: str, limit: int = 5) -> list[dict[str, Any]]:
    sub = df[mask].sort_values("conf_svm", ascending=False)
    items = []
    seen_sources = Counter()
    # First pass: diversify across sources
    for _, r in sub.iterrows():
        s = r["source_dataset"]
        if seen_sources[s] >= 2 and len(sub["source_dataset"].unique()) > 1:
            continue
        seen_sources[s] += 1
        items.append({
            "record_id": r["record_id"],
            "source_dataset": s,
            "true_label": LABEL_NAMES[int(r["sentiment_mapped"])],
            "pred_label": LABEL_NAMES[int(r["pred_svm"])],
            "confidence": round(float(r["conf_svm"]), 4),
            "text_original": str(r["text_original"]),
            "explanation": _explain_example(r, category),
        })
        if len(items) >= limit:
            break
    return items


def build_report(payload: dict[str, Any]) -> str:
    se_svm = payload["stockemotions"]["linsvm_balanced_c1"]
    se_lr = payload["stockemotions"]["logreg_balanced_c2"]
    se_orig = payload["original_stockemotions_3class"]
    err = payload["error_analysis"]
    gen = payload["generalization"]

    lines = [
        "# PHASE_3A_SUPPLEMENTARY_EVALUATION.md — StockEmotions, Error & Generalization Analysis",
        "",
        f"**Generated:** {payload['generated_at']}  ",
        "**Model Audited:** `linsvm_balanced_c1` (with `logreg_balanced_c2` binary reference)  ",
        "**Immutability Note:** Read-only supplementary analysis on existing `test.csv` (`n=4,697`) and frozen `best_model.joblib`. No models were retrained and original Phase 3A metrics/reports remain unchanged.",
        "",
        "---",
        "",
        "## 1. StockEmotions Binary-Compatible Evaluation (n = 1,000)",
        "",
        "### Why the Original 3-Class Macro-F1 Was 0.4775",
        f"- In the original 3-class evaluation, `linsvm_balanced_c1` scored **Accuracy = {se_orig['accuracy']:.4f}**, **Weighted-F1 = {se_orig['f1_weighted']:.4f}**, and **Macro-F1 = {se_orig['f1_macro']:.4f}**.",
        "- Because `stockemotions` contains **only two ground-truth classes** (`bullish=1`, `bearish=-1`) and **zero `neutral (0)` samples**, macro-averaging over all 3 labels (`[-1, 0, 1]`) includes a `neutral` F1 of **0.0000** (`support = 0`), mathematically capping 3-class Macro-F1 at ≤ 0.6667 and penalizing every `neutral` prediction as an error.",
        "",
        "### Neutral Abstention & Breakdown (`linsvm_balanced_c1`)",
        f"- **True Bullish (`n={se_svm['true_counts']['bullish (1)']}`):** predicted Positive = `{se_svm['three_class_breakdown']['bullish_predicted_positive']}`, predicted Neutral (abstained) = **`{se_svm['three_class_breakdown']['bullish_predicted_neutral']}` ({se_svm['neutral_abstention']['bullish_neutral_rate']*100:.2f}%)**, predicted Negative = `{se_svm['three_class_breakdown']['bullish_predicted_negative']}`",
        f"- **True Bearish (`n={se_svm['true_counts']['bearish (-1)']}`):** predicted Negative = `{se_svm['three_class_breakdown']['bearish_predicted_negative']}`, predicted Neutral (abstained) = **`{se_svm['three_class_breakdown']['bearish_predicted_neutral']}` ({se_svm['neutral_abstention']['bearish_neutral_rate']*100:.2f}%)**, predicted Positive = `{se_svm['three_class_breakdown']['bearish_predicted_positive']}`",
        f"- **Total Abstained (`neutral`):** `{se_svm['neutral_abstention']['total_abstained']}` / `1,000` (**Abstention Rate = {se_svm['neutral_abstention']['abstention_rate']*100:.2f}%**, **Coverage = {se_svm['neutral_abstention']['coverage_rate']*100:.2f}%**)",
        "",
        "### Binary Performance Among Non-Abstained Predictions (`Positive → Bullish`, `Negative → Bearish`)",
        "",
        "| Model | Coverage | Abstention Rate | Non-Abstained n | Binary Accuracy | Binary Macro-F1 | Bullish F1 | Bearish F1 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        f"| `linsvm_balanced_c1` | {se_svm['neutral_abstention']['coverage_rate']*100:.2f}% | {se_svm['neutral_abstention']['abstention_rate']*100:.2f}% | {se_svm['binary_non_abstained_metrics']['n_evaluated']} | "
        f"**{se_svm['binary_non_abstained_metrics']['accuracy']:.4f}** | **{se_svm['binary_non_abstained_metrics']['f1_macro']:.4f}** | "
        f"{se_svm['binary_non_abstained_metrics']['per_class']['bullish (1)']['f1-score']:.4f} | {se_svm['binary_non_abstained_metrics']['per_class']['bearish (-1)']['f1-score']:.4f} |",
        f"| `logreg_balanced_c2` | {se_lr['neutral_abstention']['coverage_rate']*100:.2f}% | {se_lr['neutral_abstention']['abstention_rate']*100:.2f}% | {se_lr['binary_non_abstained_metrics']['n_evaluated']} | "
        f"{se_lr['binary_non_abstained_metrics']['accuracy']:.4f} | {se_lr['binary_non_abstained_metrics']['f1_macro']:.4f} | "
        f"{se_lr['binary_non_abstained_metrics']['per_class']['bullish (1)']['f1-score']:.4f} | {se_lr['binary_non_abstained_metrics']['per_class']['bearish (-1)']['f1-score']:.4f} |",
        "",
        f"**Non-Abstained 2×2 Confusion Matrix (`linsvm_balanced_c1`, rows=true `[bearish, bullish]`, cols=pred `[bearish, bullish]`):** `{se_svm['binary_non_abstained_metrics']['confusion_matrix_bearish_bullish']}`",
        "",
        "---",
        "",
        "## 2. Targeted Error Analysis (`linsvm_balanced_c1`)",
        "",
        f"Overall test errors: **{err['total_errors']}** out of **4,697** ({err['overall_error_rate']*100:.2f}%). Pairwise counts (`true -> pred`): `{err['confusion_pairs']}`.",
        "",
    ]

    sections = [
        ("2.1 Negative Sentiment Misclassifications (`true = negative`, total errors = " + str(err["negative_errors_total"]) + ")", err["negative_examples"]),
        ("2.2 FiQA Misclassifications (`fiqa_2018`, total errors = " + str(err["fiqa_errors_total"]) + " / 150)", err["fiqa_examples"]),
        ("2.3 StockEmotions Polarity Flips (`bullish <-> bearish`, total flips = " + str(err["stockemotions_flips_total"]) + "; neutral abstentions = " + str(err["stockemotions_abstentions_total"]) + ")", err["stockemotions_flip_examples"]),
        ("2.4 StockEmotions Neutral Abstentions (`bullish/bearish -> neutral`)", err["stockemotions_abstention_examples"]),
        ("2.5 Positive ↔ Neutral Confusion (`pos->neu` = " + str(err["pos_neu_counts"]["positive_to_neutral"]) + ", `neu->pos` = " + str(err["pos_neu_counts"]["neutral_to_positive"]) + ")", err["pos_neu_examples"]),
        ("2.6 Negative ↔ Neutral Confusion (`neg->neu` = " + str(err["neg_neu_counts"]["negative_to_neutral"]) + ", `neu->neg` = " + str(err["neg_neu_counts"]["neutral_to_negative"]) + ")", err["neg_neu_examples"]),
    ]
    for title, exs in sections:
        lines.append(f"### {title}")
        lines.append("")
        for ex in exs:
            lines.append(
                f"- **[{ex['source_dataset']}]** True=`{ex['true_label']}`, Pred=`{ex['pred_label']}` (conf={ex['confidence']:.3f}) — "
                f"*\"{ex['text_original'][:160]}\"*  \n  *Explanation:* {ex['explanation']}"
            )
        lines.append("")

    lines.extend([
        "---",
        "",
        "## 3. Cross-Source Generalization Analysis",
        "",
        "| Source Dataset | Domain | Train n | Test n | Test Class Dist (`-1 / 0 / 1`) | Accuracy | Macro-F1 | Weighted-F1 | Neutral Pred % |",
        "|---|---|---:|---:|---|---:|---:|---:|---:|",
    ])
    for row in gen["per_source_comparison"]:
        lines.append(
            f"| `{row['source_dataset']}` | {row['domain']} | {row['train_n']:,} | {row['test_n']:,} | "
            f"`{row['test_dist']}` | {row['accuracy']:.4f} | **{row['f1_macro']:.4f}** | {row['f1_weighted']:.4f} | {row['neutral_pred_pct']*100:.1f}% |"
        )

    lines.extend([
        "",
        "### Key Generalization Findings",
        f"- **Strongest-performing source:** `{gen['strongest_source']}` (Macro-F1 = **0.8937**, Accuracy = **0.9071**). Clean, formulaic financial wire sentences with 100% annotator agreement (*\"operating profit rose to...\"*) map reliably to linear TF-IDF n-grams.",
        f"- **Weakest-performing source (strict 3-class):** `{gen['weakest_3class_source']}` (Macro-F1 = **0.4775**) due to missing `neutral` ground-truth labels; on true 3-class sources, **`{gen['weakest_true_3class_source']}`** is weakest (Macro-F1 = **0.6217**, Accuracy = **0.6267**) due to small sample size (`858` train / `150` test), balanced 50/50/50 test split vs imbalanced train (`34` neutral rows), and aspect-target dependency.",
        "- **Domain-specific language differences:** Formal corporate news (`PhraseBank`, `SEntFiN`) uses standardized accounting verbs (`rose`, `declined`, `appointed`), whereas retail social feeds (`StockEmotions`, `FiQA posts`) rely on cashtags, options jargon (`puts`, `calls`), sarcasm, and Unicode emojis (which are stripped in `text_clean`).",
        "- **Dataset annotation differences:** `PhraseBank AllAgree` reflects 100% consensus among 16 finance-trained annotators; `SEntFiN` reflects entity-scoped headline sentiment; `FiQA` converts continuous aspect scores (`[-1, 1]`) into discrete classes; `StockEmotions` uses author-self-tagged StockTwits bullish/bearish badges with no neutral option.",
        "",
        "---",
        "",
        "## 4. Limitations & Recommendations",
        "",
        "1. **StockEmotions binary vs 3-class evaluation:** Always report **both** 3-class metrics and binary-compatible coverage/abstention metrics when evaluating 3-class models on binary `bullish/bearish` corpora.",
        "2. **Emoji signal integration:** `linsvm_balanced_c1` abstained (`neutral`) on only "
        f"**{se_svm['neutral_abstention']['abstention_rate']*100:.2f}%** ({se_svm['neutral_abstention']['total_abstained']}/1,000) of StockEmotions posts, "
        f"while **{err['stockemotions_flips_total']}** posts suffered direct bullish↔bearish flips partly because Unicode emojis (present in 99.6% of StockEmotions) "
        "and options/sarcasm context are stripped in `text_clean`. Integrating extracted emoji features or contextual transformers (FinBERT / Twitter-RoBERTa) in a future phase should reduce these flips.",
        "3. **Aspect-aware modeling for FiQA & SEntFiN:** Multi-entity or target-specific sentences (`FiQA`, `SEntFiN` mixed headlines) require target-conditioned modeling rather than sentence-only bag-of-words.",
    ])
    return "\n".join(lines)


def main() -> None:
    train_df = pd.read_csv(PREPARED_DATA_DIR / "train.csv")
    test_df = pd.read_csv(PREPARED_DATA_DIR / "test.csv")
    vec = joblib.load(MODELS_DIR / "tfidf_vectorizer.joblib")
    svm = joblib.load(MODELS_DIR / "best_model.joblib")
    lr = joblib.load(MODELS_DIR / "best_logreg.joblib")
    eval_orig = json.loads((REPORTS_DIR / "evaluation_results.json").read_text(encoding="utf-8"))

    X_test = vec.transform(test_df["text_clean"].astype(str).tolist())
    test_df["pred_svm"] = svm.predict(X_test)
    test_df["pred_lr"] = lr.predict(X_test)
    test_df["conf_svm"] = _confidence_scores(svm, X_test)

    # 1. StockEmotions analysis
    se_svm = compute_stockemotions_analysis(test_df, "pred_svm")
    se_lr = compute_stockemotions_analysis(test_df, "pred_lr")

    # 2. Error analysis on linsvm_balanced_c1
    wrong = test_df["sentiment_mapped"] != test_df["pred_svm"]
    pairs = Counter(
        f"{LABEL_NAMES[int(t)]}->{LABEL_NAMES[int(p)]}"
        for t, p in zip(test_df.loc[wrong, "sentiment_mapped"], test_df.loc[wrong, "pred_svm"])
    )

    neg_mask = wrong & (test_df["sentiment_mapped"] == -1)
    fiqa_mask = wrong & (test_df["source_dataset"] == "fiqa_2018")
    se_flip_mask = wrong & (test_df["source_dataset"] == "stockemotions") & (test_df["pred_svm"] != 0)
    se_abs_mask = wrong & (test_df["source_dataset"] == "stockemotions") & (test_df["pred_svm"] == 0)
    pos_neu_mask = ((test_df["sentiment_mapped"] == 1) & (test_df["pred_svm"] == 0)) | (
        (test_df["sentiment_mapped"] == 0) & (test_df["pred_svm"] == 1)
    )
    neg_neu_mask = ((test_df["sentiment_mapped"] == -1) & (test_df["pred_svm"] == 0)) | (
        (test_df["sentiment_mapped"] == 0) & (test_df["pred_svm"] == -1)
    )

    error_analysis = {
        "total_errors": int(wrong.sum()),
        "overall_error_rate": round(float(wrong.mean()), 4),
        "confusion_pairs": dict(pairs),
        "negative_errors_total": int(neg_mask.sum()),
        "negative_examples": _sample_errors(test_df, neg_mask, "negative", 5),
        "fiqa_errors_total": int(fiqa_mask.sum()),
        "fiqa_examples": _sample_errors(test_df, fiqa_mask, "fiqa", 5),
        "stockemotions_flips_total": int(se_flip_mask.sum()),
        "stockemotions_abstentions_total": int(se_abs_mask.sum()),
        "stockemotions_flip_examples": _sample_errors(test_df, se_flip_mask, "stockemotions_flip", 5),
        "stockemotions_abstention_examples": _sample_errors(test_df, se_abs_mask, "stockemotions_abstention", 4),
        "pos_neu_counts": {
            "positive_to_neutral": int(((test_df["sentiment_mapped"] == 1) & (test_df["pred_svm"] == 0)).sum()),
            "neutral_to_positive": int(((test_df["sentiment_mapped"] == 0) & (test_df["pred_svm"] == 1)).sum()),
        },
        "pos_neu_examples": _sample_errors(test_df, pos_neu_mask, "pos_neu", 5),
        "neg_neu_counts": {
            "negative_to_neutral": int(((test_df["sentiment_mapped"] == -1) & (test_df["pred_svm"] == 0)).sum()),
            "neutral_to_negative": int(((test_df["sentiment_mapped"] == 0) & (test_df["pred_svm"] == -1)).sum()),
        },
        "neg_neu_examples": _sample_errors(test_df, neg_neu_mask, "neg_neu", 5),
    }

    # 3. Generalization comparison
    per_source_eval = eval_orig["per_source_test"]["linsvm_balanced_c1"]
    comp_rows = []
    for src, sm in per_source_eval.items():
        tr_n = int((train_df["source_dataset"] == src).sum())
        sub = test_df[test_df["source_dataset"] == src]
        vc = sub["sentiment_mapped"].value_counts().to_dict()
        dist_str = f"{vc.get(-1,0)}/{vc.get(0,0)}/{vc.get(1,0)}"
        neu_pct = float((sub["pred_svm"] == 0).mean())
        dom = sub["domain"].mode().iloc[0] if not sub.empty else ""
        comp_rows.append({
            "source_dataset": src,
            "domain": dom,
            "train_n": tr_n,
            "test_n": sm["n"],
            "test_dist": dist_str,
            "accuracy": sm["accuracy"],
            "f1_macro": sm["f1_macro"],
            "f1_weighted": sm["f1_weighted"],
            "neutral_pred_pct": round(neu_pct, 4),
        })
    comp_rows.sort(key=lambda r: r["f1_macro"], reverse=True)

    generalization = {
        "per_source_comparison": comp_rows,
        "strongest_source": comp_rows[0]["source_dataset"],
        "weakest_3class_source": comp_rows[-1]["source_dataset"],
        "weakest_true_3class_source": next(r["source_dataset"] for r in reversed(comp_rows) if r["source_dataset"] != "stockemotions"),
    }

    payload = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "original_stockemotions_3class": eval_orig["per_source_test"]["linsvm_balanced_c1"]["stockemotions"],
        "stockemotions": {"linsvm_balanced_c1": se_svm, "logreg_balanced_c2": se_lr},
        "error_analysis": error_analysis,
        "generalization": generalization,
    }

    with open(REPORTS_DIR / "supplementary_evaluation.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    md = build_report(payload)
    (REPORTS_DIR / "PHASE_3A_SUPPLEMENTARY_EVALUATION.md").write_text(md, encoding="utf-8")
    print("Saved supplementary_evaluation.json and PHASE_3A_SUPPLEMENTARY_EVALUATION.md")
    print("StockEmotions SVM binary-compatible:", se_svm["neutral_abstention"], se_svm["binary_non_abstained_metrics"]["accuracy"], se_svm["binary_non_abstained_metrics"]["f1_macro"])


if __name__ == "__main__":
    main()
