"""Configuration for Phase 3C General Audio Emotion Classification."""
from __future__ import annotations

from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
TRAINING_DIR = MODULE_DIR.parent
BACKEND_DIR = TRAINING_DIR.parent
REPO_ROOT = BACKEND_DIR.parent

PROCESSED_AUDIO_DIR = BACKEND_DIR / "datasets" / "processed" / "audio"
RAVDESS_CSV = PROCESSED_AUDIO_DIR / "ravdess_audio_speech" / "data.csv"
CREMA_D_CSV = PROCESSED_AUDIO_DIR / "crema_d_audio" / "data.csv"

DATA_DIR = MODULE_DIR / "data"
FEATURES_DIR = MODULE_DIR / "features"
MODELS_DIR = MODULE_DIR / "models"
REPORTS_DIR = MODULE_DIR / "reports"

RANDOM_SEED = 42
TARGET_SAMPLE_RATE = 16000

# Common 6-class taxonomy compatible across RAVDESS and CREMA-D.
# RAVDESS "calm" (192) and "surprised" (192) are preserved in ravdess_8class
# and are NEVER silently merged into "neutral" in combined_6class.
COMMON_6_LABELS = ["angry", "disgust", "fear", "happy", "neutral", "sad"]

RAVDESS_8_LABELS = [
    "neutral",
    "calm",
    "happy",
    "sad",
    "angry",
    "fearful",
    "disgust",
    "surprised",
]

ORIGINAL_TO_COMMON_6 = {
    "angry": "angry",
    "disgust": "disgust",
    "fearful": "fear",
    "fear": "fear",
    "happy": "happy",
    "neutral": "neutral",
    "sad": "sad",
}

RAVDESS_EXCLUDED_FROM_COMMON_6 = {"calm", "surprised"}

# Acoustic DSP feature extraction parameters (pure NumPy/SciPy over 16 kHz mono WAVs).
# Note: raw clip duration is recorded as metadata only and excluded from X features
# so models cannot exploit corpus-length differences (RAVDESS ~3.7s vs CREMA-D ~2.5s).
FEATURE_CONFIG = {
    "sample_rate": TARGET_SAMPLE_RATE,
    "win_length": 400,       # 25 ms at 16 kHz
    "hop_length": 160,       # 10 ms at 16 kHz
    "n_fft": 512,
    "n_mels": 40,
    "fmin": 50.0,
    "fmax": 8000.0,
    "n_mfcc": 20,
    "n_chroma": 12,
    "rolloff_percent": 0.85,
}

# Candidate models spanning SVM, Random Forest, and Logistic Regression.
CANDIDATE_MODELS = [
    {
        "id": "svm_rbf_balanced_c2",
        "family": "SVM (RBF)",
        "type": "svc_rbf",
        "params": {"C": 2.0, "gamma": "scale", "class_weight": "balanced", "probability": True},
    },
    {
        "id": "svm_rbf_balanced_c5",
        "family": "SVM (RBF)",
        "type": "svc_rbf",
        "params": {"C": 5.0, "gamma": "scale", "class_weight": "balanced", "probability": True},
    },
    {
        "id": "svm_linear_balanced_c05",
        "family": "SVM (Linear)",
        "type": "linear_svc",
        "params": {"C": 0.5, "class_weight": "balanced", "max_iter": 5000, "dual": "auto"},
    },
    {
        "id": "rf_balanced_300",
        "family": "Random Forest",
        "type": "random_forest",
        "params": {"n_estimators": 300, "max_depth": None, "min_samples_leaf": 2, "class_weight": "balanced_subsample", "n_jobs": -1},
    },
    {
        "id": "rf_balanced_depth20",
        "family": "Random Forest",
        "type": "random_forest",
        "params": {"n_estimators": 300, "max_depth": 20, "min_samples_leaf": 3, "class_weight": "balanced_subsample", "n_jobs": -1},
    },
    {
        "id": "logreg_unweighted_c1",
        "family": "Logistic Regression",
        "type": "logreg",
        "params": {"C": 1.0, "class_weight": None, "max_iter": 2000},
    },
    {
        "id": "logreg_balanced_c1",
        "family": "Logistic Regression",
        "type": "logreg",
        "params": {"C": 1.0, "class_weight": "balanced", "max_iter": 2000},
    },
    {
        "id": "logreg_balanced_c01",
        "family": "Logistic Regression",
        "type": "logreg",
        "params": {"C": 0.1, "class_weight": "balanced", "max_iter": 2000},
    },
]
