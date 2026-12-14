# FinSentinel — Phase 3B Investor Emotion Classification

Isolated 12-class investor emotion classification pipeline trained on StockEmotions (`ambiguous`, `amusement`, `anger`, `anxiety`, `belief`, `confusion`, `depression`, `disgust`, `excitement`, `optimism`, `panic`, `surprise`).

> **Axis & Isolation Policy:** Investor emotion models predict expressed psychological affect and remain strictly separate from Phase 3A financial sentiment (`Positive`/`Neutral`/`Negative`), Phase 3A artifacts, and live backend/frontend application code.

## Structure

- `config.py` — Paths, `RANDOM_SEED = 42`, original 12 emotion labels, TF-IDF configs, and classifier grid.
- `prepare_data.py` — Validates splits, checks duplicates and emoji preservation, keeps original emojis and separate `emojitok_*` sequences, and writes `data/{train,validation,test}.csv`.
- `train_model.py` — Runs Logistic Regression and Linear SVM across controlled Emoji Ablation Experiments A (with inline emojis), B (emojis removed), and C (separate text + emoji channels), selecting winners strictly by validation Macro-F1.
- `evaluate.py` — Evaluates validation-selected models once on `test.csv`, reports 12-class metrics, confusion matrix, per-emotion ablation deltas, top features, error analysis, and `reports/PHASE_3B_INVESTOR_EMOTION_REPORT.md`.

## Reproduction

```bash
python backend/training/investor_emotion/prepare_data.py
python backend/training/investor_emotion/train_model.py
python backend/training/investor_emotion/evaluate.py
```
