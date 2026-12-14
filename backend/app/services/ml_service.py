"""ML service: Phase 3A financial sentiment, Phase 3B investor emotion, preprocessing, and fusion."""
import json
import os
import pickle
import re
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

_SERVICES_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _SERVICES_DIR.parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

MODEL_DIR = os.path.abspath(os.path.join(str(_BACKEND_DIR), "data", "models"))
PHASE3A_DIR = _BACKEND_DIR / "training" / "models"
PHASE3B_BUNDLE_PATH = _BACKEND_DIR / "training" / "investor_emotion" / "models" / "best_model_bundle.joblib"
PHASE3C_BUNDLE_PATH = _BACKEND_DIR / "training" / "audio_emotion" / "models" / "best_model_bundle.joblib"

PHASE3A_PRIMARY_NAME = "phase3a_linsvm_balanced_c1"
PHASE3A_LOGREG_NAME = "phase3a_logreg_balanced_c2"
PHASE3B_MODEL_NAME = "phase3b_exp_c_separate_emoji__logreg_balanced_c1"
PHASE3C_MODEL_NAME = "phase3c_combined_6class__svm_rbf_balanced_c2"
MAX_AUDIO_DURATION_SEC = 180.0
AUDIO_PROCESS_TIMEOUT_SEC = 45.0

_SENTIMENT_INT_TO_STR = {-1: "negative", 0: "neutral", 1: "positive", "-1": "negative", "0": "neutral", "1": "positive"}
_SENTIMENT_LABEL_MAP = {"positive": "bullish (positive)", "negative": "bearish (negative)", "neutral": "neutral"}

_vectorizer = None
_best_model = None
_all_models: dict[str, Any] | None = None
_model_info: dict[str, Any] = {}
_load_errors: list[str] = []

_phase3b_bundle: dict[str, Any] | None = None
_phase3b_error: str | None = None

_phase3c_bundle: dict[str, Any] | None = None
_phase3c_error: str | None = None


def load_models(force: bool = False) -> bool:
    """Load Phase 3A sentiment, Phase 3B investor emotion, Phase 3C audio emotion, and legacy fallback."""
    global _vectorizer, _best_model, _all_models, _model_info, _load_errors
    global _phase3b_bundle, _phase3b_error
    global _phase3c_bundle, _phase3c_error

    if (
        not force
        and _vectorizer is not None
        and _best_model is not None
        and _phase3b_bundle is not None
        and _phase3c_bundle is not None
    ):
        return True

    _load_errors = []
    _phase3b_error = None
    _phase3c_error = None
    _all_models = None
    _model_info = {}

    # 1. Try Phase 3A primary artifacts (tfidf_vectorizer.joblib + best_model.joblib + best_logreg.joblib)
    p3a_vec_path = PHASE3A_DIR / "tfidf_vectorizer.joblib"
    p3a_svm_path = PHASE3A_DIR / "best_model.joblib"
    p3a_lr_path = PHASE3A_DIR / "best_logreg.joblib"
    p3a_meta_path = PHASE3A_DIR / "model_metadata.json"

    if p3a_vec_path.exists() and p3a_svm_path.exists():
        try:
            _vectorizer = joblib.load(p3a_vec_path)
            _best_model = joblib.load(p3a_svm_path)
            models_map: dict[str, Any] = {PHASE3A_PRIMARY_NAME: _best_model}
            if p3a_lr_path.exists():
                try:
                    models_map[PHASE3A_LOGREG_NAME] = joblib.load(p3a_lr_path)
                except Exception as e:
                    _load_errors.append(f"Optional {p3a_lr_path.name}: {e}")
            _all_models = models_map
            if p3a_meta_path.exists():
                try:
                    _model_info = json.loads(p3a_meta_path.read_text(encoding="utf-8"))
                except Exception:
                    _model_info = {}
            _model_info["best_model"] = PHASE3A_PRIMARY_NAME
        except Exception as e:
            _vectorizer = None
            _best_model = None
            _load_errors.append(f"Phase 3A load error: {e}")
    else:
        # Fallback to legacy data/models/ artifacts if present
        def _try_legacy(fname, loader):
            path = os.path.join(MODEL_DIR, fname)
            if not os.path.exists(path):
                return None, f"{fname} not found at {path}"
            try:
                with open(path, "rb") as f:
                    return loader(f), None
            except Exception as e:
                return None, f"{fname}: {e}"

        vec, err = _try_legacy("vectorizer.pkl", pickle.load)
        if err:
            _vectorizer = None
            _best_model = None
            _load_errors.append(f"Phase 3A artifacts missing at {PHASE3A_DIR}; legacy {err}")
        else:
            best, err2 = _try_legacy("best_model.pkl", pickle.load)
            if err2:
                _vectorizer = None
                _best_model = None
                _load_errors.append(f"Phase 3A artifacts missing at {PHASE3A_DIR}; legacy {err2}")
            else:
                _vectorizer = vec
                _best_model = best
                all_m, _ = _try_legacy("all_models.pkl", pickle.load)
                _all_models = all_m
                info_path = os.path.join(MODEL_DIR, "model_info.json")
                if os.path.exists(info_path):
                    try:
                        with open(info_path, "r", encoding="utf-8") as f:
                            _model_info = json.load(f)
                    except Exception:
                        _model_info = {}

    # 2. Load Phase 3B investor emotion bundle independently
    if PHASE3B_BUNDLE_PATH.exists():
        try:
            _phase3b_bundle = joblib.load(PHASE3B_BUNDLE_PATH)
        except Exception as e:
            _phase3b_bundle = None
            _phase3b_error = f"Phase 3B bundle load failed: {e}"
    else:
        _phase3b_bundle = None
        _phase3b_error = f"Phase 3B bundle not found at {PHASE3B_BUNDLE_PATH}"

    # 3. Load Phase 3C general audio emotion bundle independently
    if PHASE3C_BUNDLE_PATH.exists():
        try:
            _phase3c_bundle = joblib.load(PHASE3C_BUNDLE_PATH)
        except Exception as e:
            _phase3c_bundle = None
            _phase3c_error = f"Phase 3C audio bundle load failed: {e}"
    else:
        _phase3c_bundle = None
        _phase3c_error = f"Phase 3C audio bundle not found at {PHASE3C_BUNDLE_PATH}"

    return _vectorizer is not None and _best_model is not None


def _load():
    load_models(force=False)


def get_model_status() -> dict:
    p3a_loaded = _vectorizer is not None and _best_model is not None
    p3b_loaded = _phase3b_bundle is not None
    p3c_loaded = _phase3c_bundle is not None
    errors = list(_load_errors)
    if _phase3b_error:
        errors.append(_phase3b_error)
    if _phase3c_error:
        errors.append(_phase3c_error)
    return {
        "loaded": p3a_loaded,
        "phase3a_loaded": p3a_loaded,
        "phase3b_loaded": p3b_loaded,
        "phase3c_loaded": p3c_loaded,
        "model_dir": str(PHASE3A_DIR) if PHASE3A_DIR.exists() else MODEL_DIR,
        "best_model": _model_info.get("best_model", PHASE3A_PRIMARY_NAME) if p3a_loaded else None,
        "available_models": list(_all_models.keys()) if _all_models else ([_model_info.get("best_model", PHASE3A_PRIMARY_NAME)] if p3a_loaded else []),
        "phase3b_model": PHASE3B_MODEL_NAME if p3b_loaded else None,
        "phase3c_model": (
            f"phase3c_{_phase3c_bundle.get('track_id', 'combined_6class')}__{_phase3c_bundle.get('candidate_id', 'svm_rbf_balanced_c2')}"
            if p3c_loaded
            else None
        ),
        "errors": errors,
    }


load_models()


def clean_text(text: str) -> str:
    if not text:
        return ""
    t = text.lower()
    t = re.sub(r"https?://\S+|www\.\S+", " ", t)
    t = re.sub(r"@\w+", " ", t)
    t = re.sub(r"\$([a-z]{1,5})\b", r" ticker_\1 ", t)
    t = re.sub(r"#(\w+)", r" \1 ", t)
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


TICKER_RE = re.compile(r"\$([A-Za-z]{1,5})\b")
KNOWN_TICKERS = {"AAPL", "TSLA", "NVDA", "MSFT", "AMZN", "GOOGL", "META", "AMD", "NFLX", "JPM", "BYND", "CCL", "RCL", "DELL", "HPE", "ALLY", "SAN", "CX", "ESS", "PRTY"}


def extract_tickers(text: str):
    if not text:
        return []
    found = [m.upper() for m in TICKER_RE.findall(text)]
    for tok in KNOWN_TICKERS:
        if re.search(rf"\b{tok}\b", text) and tok not in found:
            found.append(tok)
    return sorted(set(found))


PERCENT_RE = re.compile(r"(?<!\w)[+-]?\d+(?:\.\d+)?%")
MONEY_RE = re.compile(r"\$\d+(?:,\d{3})*(?:\.\d+)?(?:\s?[BMKTbmkt](?:illion|n)?)?")


def extract_financial_signals(text: str) -> dict:
    """Extract structured financial mentions (tickers, % changes, monetary figures) from text."""
    if not text:
        return {"tickers": [], "percentages": [], "monetary_figures": []}
    return {
        "tickers": extract_tickers(text),
        "percentages": sorted(set(PERCENT_RE.findall(text))),
        "monetary_figures": sorted(set(MONEY_RE.findall(text))),
    }


def extract_tfidf_keywords(X, top_n: int = 8) -> list[dict]:
    """Extract highest-weighted TF-IDF terms actually matched in the input vector."""
    if _vectorizer is None or X is None:
        return []
    try:
        names = _vectorizer.get_feature_names_out()
        row = X.tocoo()
        pairs = sorted(zip(row.col, row.data), key=lambda p: p[1], reverse=True)
        out = []
        for idx, weight in pairs[:top_n]:
            term = str(names[idx])
            out.append({"term": term, "weight": round(float(weight), 4)})
        return out
    except Exception:
        return []


EMOJI_SENTIMENT_HINT = {
    "🚀": "bullish", "📈": "bullish", "💰": "bullish", "🔥": "bullish", "🤑": "bullish",
    "📉": "bearish", "💀": "bearish", "😱": "bearish", "🔻": "bearish",
    "😂": "amusement", "🤣": "amusement", "😍": "positive_emotion", "❤️": "positive_emotion",
    "😡": "anger", "👎": "negative_emotion", "👍": "positive_emotion", "😢": "sadness",
    "😮": "surprise", "🤔": "uncertainty",
}


def emoji_analysis(text: str):
    if not text:
        return {"emojis_found": [], "emotion_hint": None, "note": "No text provided."}
    emojis = []
    for ch in text:
        if ch in EMOJI_SENTIMENT_HINT:
            emojis.append({"emoji": ch, "hint": EMOJI_SENTIMENT_HINT[ch]})
    return {
        "emojis_found": emojis,
        "emotion_hint": emojis[0]["hint"] if emojis else None,
        "note": "Emoji hints are engagement/emotion signals only — NOT financial sentiment labels.",
    }


def _normalize_sentiment_label(raw_pred: Any) -> str:
    return _SENTIMENT_INT_TO_STR.get(raw_pred, _SENTIMENT_INT_TO_STR.get(str(raw_pred), str(raw_pred)))


def predict_sentiment(text: str, model_name: str = None, cleaned_text: str | None = None):
    """Run Phase 3A financial sentiment inference using exact Phase 3A preprocessing and artifacts.

    LinearSVC decision margins are NEVER converted into fake probabilities (confidence=None);
    when available, audited Phase 3A LogisticRegression output is returned as probabilistic_reference.
    """
    if _vectorizer is None or _best_model is None:
        load_models(force=False)
    if _vectorizer is None or _best_model is None:
        detail = "; ".join(_load_errors) if _load_errors else "Phase 3A artifacts unavailable."
        return {"error": f"Model not loaded ({detail}).", "sentiment": None}
    if not isinstance(text, str) or not text.strip():
        return {"error": "No analyzable text provided.", "sentiment": None}

    cleaned = clean_text(text) if cleaned_text is None else cleaned_text
    if not cleaned.strip():
        return {"error": "No analyzable text remains after preprocessing.", "sentiment": None}

    X = _vectorizer.transform([cleaned])
    if X.nnz == 0:
        return {"error": "No recognizable terms matched the trained financial vocabulary.", "sentiment": None}

    model = _best_model
    used = _model_info.get("best_model", PHASE3A_PRIMARY_NAME)
    if model_name and _all_models and model_name in _all_models:
        model = _all_models[model_name]
        used = model_name

    raw_pred = model.predict(X)[0]
    sent_str = _normalize_sentiment_label(raw_pred)
    probs: dict[str, float] = {}
    decision_margins: dict[str, float] = {}
    conf: float | None = None
    conf_type = "unavailable"

    if hasattr(model, "predict_proba"):
        try:
            p = model.predict_proba(X)[0]
            classes = [_normalize_sentiment_label(c) for c in model.classes_]
            probs = {c: round(float(v), 4) for c, v in zip(classes, p)}
            conf = round(float(probs[sent_str]), 4) if sent_str in probs else None
            conf_type = "predict_proba"
        except Exception:
            probs = {}
    elif hasattr(model, "decision_function"):
        # Explicitly keep confidence=None: LinearSVC margins must NOT be presented as probabilities
        conf = None
        conf_type = "uncalibrated_margin"
        try:
            d = model.decision_function(X)[0]
            classes = [_normalize_sentiment_label(c) for c in model.classes_]
            if hasattr(d, "__len__"):
                decision_margins = {c: round(float(v), 4) for c, v in zip(classes, d)}
        except Exception:
            decision_margins = {}

    prob_ref = None
    if not hasattr(model, "predict_proba") and _all_models and PHASE3A_LOGREG_NAME in _all_models:
        try:
            lr_clf = _all_models[PHASE3A_LOGREG_NAME]
            lr_raw = lr_clf.predict(X)[0]
            lr_sent = _normalize_sentiment_label(lr_raw)
            lr_p = lr_clf.predict_proba(X)[0]
            lr_classes = [_normalize_sentiment_label(c) for c in lr_clf.classes_]
            lr_probs = {c: round(float(v), 4) for c, v in zip(lr_classes, lr_p)}
            prob_ref = {
                "prediction": lr_sent,
                "label": _SENTIMENT_LABEL_MAP.get(lr_sent, lr_sent),
                "confidence": round(float(lr_probs.get(lr_sent, 0.0)), 4),
                "probabilities": lr_probs,
                "model_name": PHASE3A_LOGREG_NAME,
            }
        except Exception:
            prob_ref = None

    available_models = list(_all_models.keys()) if _all_models else [used]
    return {
        "sentiment": sent_str,
        "prediction_id": int(raw_pred) if str(raw_pred).lstrip("-").isdigit() else str(raw_pred),
        "sentiment_label": _SENTIMENT_LABEL_MAP.get(sent_str, sent_str),
        "confidence": conf,
        "confidence_type": conf_type,
        "probabilities": probs,
        "decision_margins": decision_margins,
        "probabilistic_reference": prob_ref,
        "model_used": used,
        "available_models": available_models,
        "cleaned_text": cleaned,
        "keywords": extract_tfidf_keywords(X),
        "tickers": extract_tickers(text),
    }


def predict_investor_emotion(raw_text: str) -> dict[str, Any]:
    """Run Phase 3B 12-class investor emotion inference directly on raw text WITH emojis."""
    if _phase3b_bundle is None:
        load_models(force=False)
    if _phase3b_bundle is None:
        return {
            "prediction": None,
            "label": None,
            "confidence": None,
            "confidence_type": None,
            "probabilities": {},
            "model_name": PHASE3B_MODEL_NAME,
            "emoji_count": 0,
            "emojis_detected": [],
            "error": _phase3b_error or "Phase 3B investor emotion model bundle not loaded.",
        }
    if not isinstance(raw_text, str) or not raw_text.strip():
        return {
            "prediction": None,
            "label": None,
            "confidence": None,
            "confidence_type": None,
            "probabilities": {},
            "model_name": PHASE3B_MODEL_NAME,
            "emoji_count": 0,
            "emojis_detected": [],
            "error": "No text provided for investor emotion analysis.",
        }

    from preprocessing.common import extract_emoji_details
    from training.investor_emotion.prepare_data import _clean_text_without_emojis, _emoji_to_token
    from training.investor_emotion.train_model import transform_for_bundle

    em_details = extract_emoji_details(raw_text)
    emo_tok_str = " ".join(_emoji_to_token(seq) for seq in em_details["emojis"])
    text_no_emoji_clean = _clean_text_without_emojis(raw_text)

    row_df = pd.DataFrame([
        {
            "text_no_emoji_clean": text_no_emoji_clean,
            "emoji_tokens_str": emo_tok_str,
            "emoji_count": em_details["emoji_count"],
        }
    ])
    X_3b = transform_for_bundle(_phase3b_bundle["featurizer"], row_df)
    if X_3b.nnz == 0:
        return {
            "prediction": None,
            "label": None,
            "confidence": None,
            "confidence_type": None,
            "probabilities": {},
            "model_name": _phase3b_bundle.get("run_id", PHASE3B_MODEL_NAME),
            "emoji_count": em_details["emoji_count"],
            "emojis_detected": em_details["emojis"],
            "error": "No recognizable text or emoji tokens matched the Phase 3B vocabulary.",
        }

    clf = _phase3b_bundle["model"]
    probs_arr = clf.predict_proba(X_3b)[0]
    classes = [str(c) for c in clf.classes_]
    top_idx = int(np.argmax(probs_arr))
    pred_emo = classes[top_idx]
    probs_sorted = {
        c: round(float(v), 4)
        for c, v in sorted(zip(classes, probs_arr), key=lambda kv: kv[1], reverse=True)
    }

    return {
        "prediction": pred_emo,
        "label": pred_emo,
        "confidence": round(float(probs_arr[top_idx]), 4),
        "confidence_type": "predict_proba",
        "probabilities": probs_sorted,
        "model_name": _phase3b_bundle.get("run_id", PHASE3B_MODEL_NAME),
        "emoji_count": int(em_details["emoji_count"]),
        "emojis_detected": em_details["emojis"],
        "text_no_emoji_clean": text_no_emoji_clean,
        "limitation": "Measures expressed social-media investor emotion across 12 StockEmotions classes; not a deterministic market-movement predictor.",
    }


def analyze_text_and_emoji(text: str, model_name: str | None = None) -> dict[str, Any]:
    """Branch raw text cleanly into Phase 3A (financial sentiment) & Phase 3B (investor emotion)."""
    warnings: list[str] = []
    sent_raw = predict_sentiment(text, model_name=model_name)
    emo_raw = predict_investor_emotion(text)

    if sent_raw.get("error"):
        warnings.append(f"Financial sentiment unavailable: {sent_raw['error']}")
    elif sent_raw.get("confidence") is None:
        warnings.append(
            f"{sent_raw.get('model_used')} outputs uncalibrated LinearSVC margins (no probability score fabricated)."
        )

    if emo_raw.get("error"):
        warnings.append(f"Investor emotion unavailable: {emo_raw['error']}")
    elif emo_raw.get("emoji_count", 0) == 0:
        warnings.append(
            "Input contains no Unicode emojis; Phase 3B performance drops substantially on emoji-free text (Macro-F1 0.2143 vs 0.3826 with emojis)."
        )

    if sent_raw.get("error") and emo_raw.get("error"):
        processing_status = "error"
    elif sent_raw.get("error") or emo_raw.get("error"):
        processing_status = "partial_success"
    else:
        processing_status = "success"

    financial_sentiment = (
        {
            "prediction": None,
            "label": None,
            "confidence": None,
            "model_name": None,
            "error": sent_raw.get("error"),
        }
        if sent_raw.get("error")
        else {
            "prediction": sent_raw["sentiment"],
            "prediction_id": sent_raw.get("prediction_id"),
            "label": sent_raw["sentiment_label"],
            "confidence": sent_raw["confidence"],
            "confidence_type": sent_raw.get("confidence_type"),
            "probabilities": sent_raw.get("probabilities", {}),
            "decision_margins": sent_raw.get("decision_margins", {}),
            "probabilistic_reference": sent_raw.get("probabilistic_reference"),
            "model_name": sent_raw["model_used"],
        }
    )

    return {
        "financial_sentiment": financial_sentiment,
        "investor_emotion": emo_raw,
        "processing_status": processing_status,
        "warnings": warnings,
        "_raw_sentiment": sent_raw,
    }


def predict_audio_emotion(wav_16k_path: str, max_duration_sec: float = MAX_AUDIO_DURATION_SEC) -> dict[str, Any]:
    """Run Phase 3C 6-class general voice emotion inference on a verified 16 kHz mono WAV."""
    base_stub = {
        "prediction": None,
        "confidence": None,
        "confidence_type": None,
        "probabilities": {},
        "model_name": PHASE3C_MODEL_NAME,
        "general_emotion_only": True,
        "financial_sentiment_ground_truth": False,
    }
    if _phase3c_bundle is None:
        load_models(force=False)
    if _phase3c_bundle is None:
        return {**base_stub, "error": _phase3c_error or "Phase 3C audio emotion bundle not loaded."}

    from app.services.media_service import inspect_wav_audio
    from training.audio_emotion.extract_features import extract_utterance_features

    wav_info = inspect_wav_audio(wav_16k_path)
    if not wav_info.get("valid"):
        return {**base_stub, "error": wav_info.get("reason") or "Invalid or corrupted WAV audio."}
    if wav_info.get("is_empty"):
        return {
            **base_stub,
            "is_empty": True,
            "duration_sec": wav_info.get("duration_sec"),
            "error": wav_info.get("reason") or "Audio contains only digital silence or is under 0.1s.",
        }

    dur = float(wav_info.get("duration_sec") or 0.0)
    if dur > max_duration_sec:
        return {
            **base_stub,
            "duration_sec": dur,
            "duration_exceeded": True,
            "error": f"Audio duration ({dur:.2f}s) exceeds maximum allowed limit of {max_duration_sec:.0f}s.",
        }

    # Verify 16 kHz mono prerequisite cleanly (in-memory resample guard if caller bypassed FFmpeg)
    target_path = wav_16k_path
    temp_resampled = None
    if wav_info.get("sample_rate") != 16000 or wav_info.get("channels") != 1:
        import tempfile
        from preprocessing.audio_pipeline import _standardize_to_16k_mono

        fd, temp_resampled = tempfile.mkstemp(prefix="fs_p3c_16k_", suffix=".wav")
        os.close(fd)
        _standardize_to_16k_mono(Path(wav_16k_path), Path(temp_resampled))
        target_path = temp_resampled

    try:
        vec = extract_utterance_features(target_path)
        if np.isnan(vec).any() or np.isinf(vec).any():
            return {**base_stub, "error": "Extracted acoustic features contain invalid NaN/Inf values."}
        X = vec.reshape(1, -1)
        clf = _phase3c_bundle["model"]
        pred = str(clf.predict(X)[0])
        model_label = f"phase3c_{_phase3c_bundle.get('track_id', 'combined_6class')}__{_phase3c_bundle.get('candidate_id', 'svm_rbf_balanced_c2')}"

        if hasattr(clf, "predict_proba"):
            probs_arr = clf.predict_proba(X)[0]
            classes = [str(c) for c in clf.classes_]
            prob_map = {
                c: round(float(v), 4)
                for c, v in sorted(zip(classes, probs_arr), key=lambda kv: kv[1], reverse=True)
            }
            conf = round(float(prob_map.get(pred, 0.0)), 4)
            conf_type = "predict_proba"
        else:
            prob_map = {}
            conf = None
            conf_type = "uncalibrated_margin"

        return {
            "prediction": pred,
            "confidence": conf,
            "confidence_type": conf_type,
            "probabilities": prob_map,
            "model_name": model_label,
            "sample_rate": 16000,
            "channels": 1,
            "duration_sec": dur,
            "rms": wav_info.get("rms"),
            "general_emotion_only": bool(_phase3c_bundle.get("general_emotion_only", True)),
            "financial_sentiment_ground_truth": bool(_phase3c_bundle.get("financial_sentiment_ground_truth", False)),
            "limitation": "General voice emotion trained on acted RAVDESS + CREMA-D speech; NOT financial sentiment.",
        }
    except Exception as e:
        return {**base_stub, "error": f"Audio feature extraction/inference failed: {e}"}
    finally:
        if temp_resampled and os.path.exists(temp_resampled):
            try:
                os.remove(temp_resampled)
            except OSError:
                pass


def engagement_score(reactions: dict) -> dict:
    """reactions: {like, love, angry, sad, laugh, surprise, thumbs_up, ...} -> engagement score 0-100.
    Engagement is SEPARATE from sentiment."""
    if not reactions:
        return {"engagement_score": None, "total_reactions": 0, "level": "unknown",
                "note": "No reaction data supplied."}
    weights = {"like": 1, "thumbs_up": 1, "love": 2, "heart": 2, "fire": 2, "laugh": 1,
               "angry": 1, "sad": 1, "dislike": 1, "thumbs_down": 1, "surprise": 1}
    total = sum(int(v or 0) for v in reactions.values())
    weighted = sum(int(v or 0) * weights.get(k.lower(), 1) for k, v in reactions.items())
    import math
    score = min(100.0, (math.log1p(weighted) / math.log1p(1000)) * 100) if weighted > 0 else 0.0
    level = "high" if score >= 66 else ("medium" if score >= 33 else "low")
    emotion_groups = {
        "positive_emotion": sum(int(reactions.get(k, 0) or 0) for k in ["like", "love", "heart", "fire", "thumbs_up"]),
        "negative_emotion": sum(int(reactions.get(k, 0) or 0) for k in ["dislike", "angry", "sad", "thumbs_down"]),
        "amusement": int(reactions.get("laugh", 0) or 0),
        "surprise": int(reactions.get("surprise", 0) or 0),
    }
    return {"engagement_score": round(float(score), 2), "total_reactions": total,
            "level": level, "emotion_distribution": emotion_groups,
            "note": "Reactions measure engagement/emotion, not bullish/bearish opinion."}


def fuse_modalities(modality_results: list) -> dict:
    """Late fusion: weighted vote by confidence over positive/negative/neutral.
    Missing or failed modalities are excluded (never treated as neutral).
    Supports predictions without calibrated probabilities (confidence=None) when a single polarity exists
    without fabricating a numeric confidence score.
    """
    present = [
        m for m in modality_results
        if m.get("sentiment") in ("positive", "negative", "neutral")
    ]
    valid = [m for m in present if m.get("confidence") is not None]
    if not valid and not present:
        return {
            "overall_sentiment": None,
            "overall_confidence": None,
            "vote_share": None,
            "weighted_scores": {},
            "contributors": [],
            "disagreement": False,
            "disagreement_note": None,
            "explanation": "No modality produced usable financial evidence. Returning Unclassified instead of guessing Neutral.",
        }
    if not valid and present:
        distinct_present = {m["sentiment"] for m in present}
        overall = present[0]["sentiment"] if len(distinct_present) == 1 else max(
            ("positive", "neutral", "negative"),
            key=lambda lbl: sum(1 for m in present if m["sentiment"] == lbl),
        )
        return {
            "overall_sentiment": overall,
            "overall_confidence": None,
            "vote_share": None,
            "weighted_scores": {},
            "contributors": [m["modality"] for m in present],
            "disagreement": len(distinct_present) > 1,
            "disagreement_note": "Multiple uncalibrated predictions disagreed." if len(distinct_present) > 1 else None,
            "explanation": (
                f"Predicted {overall} using {', '.join(m['modality'] for m in present)} "
                "(uncalibrated LinearSVC decision margins; no calibrated probability fabricated)."
            ),
        }

    weights = {"text": 0.5, "image_ocr_text": 0.3, "audio_transcript": 0.3, "video_transcript": 0.3, "video_ocr": 0.2}
    scores = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
    conf_sum = 0.0
    w_sum = 0.0
    for m in valid:
        w = weights.get(m["modality"], 0.25)
        conf = float(m["confidence"])
        scores[m["sentiment"]] += w * conf
        conf_sum += conf * w
        w_sum += w

    total = sum(scores.values()) or 1.0
    for k in scores:
        scores[k] /= total

    mean_conf = conf_sum / w_sum if w_sum else None
    overall = max(scores, key=scores.get)
    sorted_scores = sorted(scores.values(), reverse=True)
    is_close_tie = len(sorted_scores) >= 2 and (sorted_scores[0] - sorted_scores[1]) < 0.15

    distinct_preds = {m["sentiment"] for m in valid}
    disagreement = len(distinct_preds) > 1
    disagreement_note = None
    if disagreement:
        parts = [
            f"{m['modality'].replace('_', ' ')} predicted {m['sentiment']} ({float(m['confidence']) * 100:.1f}%)"
            for m in valid
        ]
        disagreement_note = (
            "Modality disagreement detected: "
            + " vs ".join(parts)
            + f". Resolved to {overall} via confidence-weighted late fusion"
            + (" (close split)." if is_close_tie else ".")
        )

    fused_conf = round(float(scores[overall] * mean_conf), 4) if mean_conf is not None else None
    explanation = (
        f"Fused {len(valid)} modality prediction(s) via confidence-weighted late fusion "
        f"({', '.join(m['modality'] for m in valid)}). "
        f"Unavailable modalities ignored (never counted as neutral)."
    )
    if disagreement_note:
        explanation = f"{disagreement_note} {explanation}"

    return {
        "overall_sentiment": overall,
        "overall_confidence": fused_conf,
        "vote_share": round(float(scores[overall]), 4),
        "weighted_scores": {k: round(float(v), 4) for k, v in scores.items()},
        "contributors": [m["modality"] for m in valid],
        "disagreement": disagreement,
        "disagreement_note": disagreement_note,
        "explanation": explanation,
    }
