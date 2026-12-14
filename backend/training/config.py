"""Configuration for FinSentinel Phase 3A financial text sentiment training."""
from __future__ import annotations

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
TRAINING_DIR = Path(__file__).resolve().parent
PROCESSED_TEXT_DIR = BACKEND_DIR / "datasets" / "processed" / "text"

PREPARED_DATA_DIR = TRAINING_DIR / "data"
MODELS_DIR = TRAINING_DIR / "models"
REPORTS_DIR = TRAINING_DIR / "reports"

RANDOM_SEED = 42

LABELS = [-1, 0, 1]
LABEL_NAMES = {-1: "negative", 0: "neutral", 1: "positive"}
LABEL_NAME_ORDER = ["negative", "neutral", "positive"]

SOURCE_DATASETS = {
    "twitter_financial_news": PROCESSED_TEXT_DIR / "twitter_financial_news" / "data.csv",
    "financial_phrasebank_all_agree": PROCESSED_TEXT_DIR / "financial_phrasebank" / "all_agree.csv",
    "fiqa_2018": PROCESSED_TEXT_DIR / "fiqa_2018" / "data.csv",
    "stockemotions": PROCESSED_TEXT_DIR / "stockemotions" / "data.csv",
    "sentfin_1_0": PROCESSED_TEXT_DIR / "sentfin_1_0" / "headline_level.csv",
}

TFIDF_CONFIG = {
    "ngram_range": (1, 2),
    "min_df": 2,
    "max_features": 40000,
    "sublinear_tf": True,
    "strip_accents": "unicode",
}

CANDIDATE_MODELS = [
    {"id": "logreg_unweighted_c1", "family": "Logistic Regression", "class_weight": None, "C": 1.0, "max_iter": 1000},
    {"id": "logreg_balanced_c1", "family": "Logistic Regression", "class_weight": "balanced", "C": 1.0, "max_iter": 1000},
    {"id": "logreg_balanced_c2", "family": "Logistic Regression", "class_weight": "balanced", "C": 2.0, "max_iter": 1000},
    {"id": "linsvm_unweighted_c1", "family": "Linear SVM", "class_weight": None, "C": 1.0, "max_iter": 3000},
    {"id": "linsvm_balanced_c05", "family": "Linear SVM", "class_weight": "balanced", "C": 0.5, "max_iter": 3000},
    {"id": "linsvm_balanced_c1", "family": "Linear SVM", "class_weight": "balanced", "C": 1.0, "max_iter": 3000},
]
