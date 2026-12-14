# FinSentinel — Phase 3A Financial Text Sentiment Training

Isolated training, validation selection, evaluation, and explainability pipeline for 3-class financial sentiment (`Positive = 1`, `Neutral = 0`, `Negative = -1`).

> **Isolation Policy:** Artifacts and splits under `backend/training/` are kept completely separate from `backend/data/models/` and are **not** connected to the live FastAPI backend or Next.js frontend.

## Structure

- `config.py` — Paths, `RANDOM_SEED = 42`, label definitions, TF-IDF config, and candidate classifier specifications.
- `prepare_data.py` — Builds leakage-safe `train.csv`, `validation.csv`, `test.csv` from the 5 audited financial text sources under `backend/datasets/processed/text/` (excludes empty `text_clean`, `mixed` multi-entity headlines, conflicting-label duplicate groups, and cross-split near-duplicates).
- `train_baseline.py` — Checks transformer availability (`torch` / `transformers`), fits TF-IDF on `train.csv` only, trains Logistic Regression and Linear SVM baselines (unweighted and `class_weight="balanced"`), and selects winners strictly by validation Macro-F1.
- `evaluate.py` — Evaluates validation-selected models once on untouched `test.csv`, outputs per-source metrics, confusion matrices, TF-IDF feature weights, example predictions, error analysis, and `reports/PHASE_3A_TRAINING_REPORT.md`.
- `data/` — Prepared leakage-safe split CSVs.
- `models/` — Saved `.joblib` artifacts and `model_metadata.json`.
- `reports/` — `data_preparation_summary.json`, `excluded_conflicting_duplicates.csv`, `validation_results.json`, `evaluation_results.json`, and `PHASE_3A_TRAINING_REPORT.md`.

## Reproducing End-to-End

```bash
python backend/training/prepare_data.py
python backend/training/train_baseline.py
python backend/training/evaluate.py
```
