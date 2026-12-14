"""Configuration for Phase 3B: 12-class Investor Emotion Classification."""
from __future__ import annotations

from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
TRAINING_DIR = MODULE_DIR.parent
BACKEND_DIR = TRAINING_DIR.parent

RAW_STOCKEMO_DIR = BACKEND_DIR / "datasets" / "raw" / "text" / "stockemotions"
DATA_DIR = MODULE_DIR / "data"
MODELS_DIR = MODULE_DIR / "models"
REPORTS_DIR = MODULE_DIR / "reports"

RANDOM_SEED = 42

# Exact 12 original emotion categories from StockEmotions (preserved unchanged)
EMOTION_LABELS = [
    "ambiguous",
    "amusement",
    "anger",
    "anxiety",
    "belief",
    "confusion",
    "depression",
    "disgust",
    "excitement",
    "optimism",
    "panic",
    "surprise",
]

TEXT_TFIDF_CONFIG = {
    "ngram_range": (1, 2),
    "min_df": 2,
    "max_features": 30000,
    "sublinear_tf": True,
}

EMOJI_TFIDF_CONFIG = {
    "ngram_range": (1, 2),
    "min_df": 1,
    "max_features": 5000,
    "sublinear_tf": True,
}

CANDIDATE_MODELS = [
    {"id": "logreg_unweighted_c1", "family": "Logistic Regression", "class_weight": None, "C": 1.0, "max_iter": 1000},
    {"id": "logreg_balanced_c1", "family": "Logistic Regression", "class_weight": "balanced", "C": 1.0, "max_iter": 1000},
    {"id": "logreg_balanced_c2", "family": "Logistic Regression", "class_weight": "balanced", "C": 2.0, "max_iter": 1000},
    {"id": "linsvm_unweighted_c1", "family": "Linear SVM", "class_weight": None, "C": 1.0, "max_iter": 3000},
    {"id": "linsvm_balanced_c05", "family": "Linear SVM", "class_weight": "balanced", "C": 0.5, "max_iter": 3000},
    {"id": "linsvm_balanced_c1", "family": "Linear SVM", "class_weight": "balanced", "C": 1.0, "max_iter": 3000},
]
