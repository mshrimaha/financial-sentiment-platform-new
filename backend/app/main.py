"""FastAPI application — Multimodal Financial Social Media Analytics Platform."""
import asyncio, os, json, csv, io, re, shutil, sqlite3, time
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form, Request, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from starlette.concurrency import run_in_threadpool

from .config import settings
from .database import init_db, get_conn, now_iso, uid
from .auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    validate_password_strength,
)
from .services import ml_service, media_service

app = FastAPI(
    title=settings.app_name,
    version="1.1.0",
    description=(
        "Multimodal financial sentiment analysis: text, reactions, images, audio, video. "
        "Text models trained on genuine Twitter Financial News Sentiment + Financial PhraseBank."
    ),
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Never expose raw stack traces or sensitive internals to clients."""
    if isinstance(exc, HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    print(f"[unhandled_error] {request.method} {request.url.path}: {type(exc).__name__}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Please try again shortly."},
    )


os.makedirs(settings.upload_dir, exist_ok=True)
init_db()

MODEL_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "models"))
DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))


@app.on_event("startup")
def verify_models_on_startup():
    ok = ml_service.load_models(force=True)
    st = ml_service.get_model_status()
    if ok:
        print(f"[startup] ML models loaded: best={st['best_model']} | available={st['available_models']}")
    else:
        print(f"[startup] WARNING: ML models not loaded ({st['errors']}). Run scripts/train_models.py.")

_JSON_CACHE: dict[str, tuple[float, dict]] = {}
_DATASET_CACHE: dict[str, tuple[float, dict]] = {}
_STOCK_INDEX_CACHE: tuple[float, dict] | None = None


def _read_json_cached(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    mtime = os.path.getmtime(path)
    cached = _JSON_CACHE.get(path)
    if cached and cached[0] == mtime:
        return cached[1]
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    _JSON_CACHE[path] = (mtime, data)
    return data


def _get_dataset_cached(dataset: str) -> dict:
    fname = "processed_twitter.csv" if dataset == "twitter_financial_news" else "processed_phrasebank.csv"
    path = os.path.join(DATA_DIR, fname)
    if not os.path.exists(path):
        raise HTTPException(404, "Processed dataset not found. Run scripts/train_models.py.")
    mtime = os.path.getmtime(path)
    cached = _DATASET_CACHE.get(dataset)
    if cached and cached[0] == mtime:
        return cached[1]
    import pandas as pd

    df = pd.read_csv(path)
    entry = {
        "df": df,
        "total": int(len(df)),
        "class_distribution": {str(k): int(v) for k, v in df["label_str"].value_counts().to_dict().items()},
        "missing": {str(k): int(v) for k, v in df.isna().sum().to_dict().items()},
        "duplicates": int(df.duplicated(subset=["text"]).sum()),
        "text_lower": df["text"].astype(str).str.lower(),
        "label_lower": df["label_str"].astype(str).str.lower(),
    }
    _DATASET_CACHE[dataset] = (mtime, entry)
    return entry


def _get_twitter_stock_index() -> dict:
    global _STOCK_INDEX_CACHE
    path = os.path.join(DATA_DIR, "processed_twitter.csv")
    if not os.path.exists(path):
        return {"top": [], "by_ticker": {}}
    mtime = os.path.getmtime(path)
    if _STOCK_INDEX_CACHE and _STOCK_INDEX_CACHE[0] == mtime:
        return _STOCK_INDEX_CACHE[1]

    from collections import Counter, defaultdict

    ds = _get_dataset_cached("twitter_financial_news")
    df = ds["df"]
    counts = Counter()
    dist_map: dict[str, Counter] = defaultdict(Counter)
    samples_map: dict[str, list[dict]] = defaultdict(list)

    texts = df["text"].tolist()
    labels = df["label_str"].tolist()
    for text, label in zip(texts, labels):
        if not isinstance(text, str):
            continue
        found = {m.upper() for m in re.findall(r"\$([A-Za-z]{1,5})\b", text)}
        for ticker in found:
            counts[ticker] += 1
            if label:
                dist_map[ticker][str(label)] += 1
            if len(samples_map[ticker]) < 8:
                samples_map[ticker].append({"text": text, "label_str": str(label)})

    index_data = {
        "top": [{"ticker": k, "mentions": v} for k, v in counts.most_common(60)],
        "counts": dict(counts),
        "dist": {k: dict(v) for k, v in dist_map.items()},
        "samples": dict(samples_map),
    }
    _STOCK_INDEX_CACHE = (mtime, index_data)
    return index_data


# ---------- Schemas ----------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    confirm_password: Optional[str] = None
    full_name: Optional[str] = Field(default=None, max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class UpdateProfileIn(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    email: Optional[EmailStr] = None


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: Optional[str] = None


class AnalyzeTextIn(BaseModel):
    model_config = {"protected_namespaces": ()}
    text: str
    ticker: Optional[str] = None
    platform: Optional[str] = None
    reactions: Optional[dict] = None
    model_name: Optional[str] = None


class ReportGenerateIn(BaseModel):
    report_type: Optional[str] = "summary"  # summary | ticker | models | multimodal
    ticker: Optional[str] = None


class CollectionIn(BaseModel):
    platform: str
    text: str
    ticker: Optional[str] = None
    timestamp: Optional[str] = None
    media_type: Optional[str] = "text"
    annotator1_label: Optional[str] = None
    annotator2_label: Optional[str] = None
    final_label: Optional[str] = None
    notes: Optional[str] = None


class MethodologyIn(BaseModel):
    platform: str
    method: str
    date_range: str
    keywords: str
    tickers: str
    sampling: str
    inclusion: str
    exclusion: str
    annotation_guidelines: str
    annotators: str
    kappa: Optional[float] = None
    ethics: str
    storage: str


# ---------- Health / info ----------
@app.get("/api/health")
def health():
    stt_info = media_service.get_stt_engine_info()
    ffmpeg_info = media_service.get_ffmpeg_info()
    model_st = ml_service.get_model_status()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": "1.1.0",
        "models_loaded": model_st["loaded"],
        "model_status": model_st,
        "ocr_available": media_service.check_ocr_available()[0],
        "audio_emotion_available": model_st.get("phase3c_loaded", False),
        "audio_emotion_model": model_st.get("phase3c_model"),
        "whisper_available": stt_info["available"],
        "stt_engine": stt_info["engine"],
        "ffmpeg_available": ffmpeg_info["available"],
        "ffmpeg_source": ffmpeg_info["source"],
    }


@app.get("/api/info")
def info():
    return {
        "title": settings.app_name,
        "description": (
            "Multimodal financial social media analytics. Text sentiment via TF-IDF + classical ML "
            "trained on genuine public datasets. Image/audio/video pipelines with honest fallbacks."
        ),
        "datasets": [
            {
                "name": "Twitter Financial News Sentiment",
                "source": "https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment",
                "license": "MIT",
                "n": 11931,
                "role": "training_and_eval",
                "labels": {"0": "Bearish/negative", "1": "Bullish/positive", "2": "Neutral"},
                "note": "Main financial social-media text dataset. Collected via Twitter API.",
            },
            {
                "name": "Financial PhraseBank (AllAgree)",
                "source": "https://huggingface.co/datasets/takala/financial_phrasebank",
                "license": "CC BY-NC-SA 3.0",
                "n": 2264,
                "role": "cross_domain_eval",
                "labels": ["positive", "negative", "neutral"],
                "note": "Financial NEWS sentences (Malo et al. 2014). NOT social media, NOT reactions/images/voice. Cross-domain eval only.",
            },
            {
                "name": "CMU-MOSEI (via CMU Multimodal SDK)",
                "source": "https://github.com/A2Zadeh/CMU-MultimodalSDK",
                "role": "referenced_only",
                "note": "General multimodal emotion resource. NOT financial sentiment. Referenced only — not bundled.",
            },
            {
                "name": "RAVDESS",
                "source": "https://zenodo.org/records/1188976",
                "role": "referenced_only",
                "note": "General audio emotion dataset. NOT financial voice messages. Referenced only — not bundled.",
            },
        ],
        "disclaimer": "Sentiment analysis is NOT stock-price prediction or financial advice.",
    }


# ---------- Auth ----------
@app.post("/api/auth/register")
def register(payload: RegisterIn):
    email = str(payload.email).strip().lower()
    full_name = payload.full_name.strip() if payload.full_name else None
    if payload.confirm_password is not None and payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")
    pw_errors = validate_password_strength(payload.password)
    if pw_errors:
        raise HTTPException(status_code=400, detail=" ".join(pw_errors))

    conn = get_conn()
    try:
        existing = conn.execute("SELECT id FROM users WHERE lower(email)=?", (email,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="An account with this email is already registered.")
        user_id = uid()
        created = now_iso()
        conn.execute(
            "INSERT INTO users (id, email, hashed_password, full_name, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            (user_id, email, hash_password(payload.password), full_name, created, created),
        )
        conn.commit()
    except HTTPException:
        raise
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="An account with this email is already registered.")
    except Exception as exc:
        print(f"[auth/register] DB error: {exc}")
        raise HTTPException(status_code=500, detail="Unable to complete registration right now. Please try again.")
    finally:
        conn.close()

    token = create_access_token({"sub": user_id})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user_id, "email": email, "full_name": full_name, "created_at": created},
    }


@app.post("/api/auth/login")
def login(payload: LoginIn):
    email = str(payload.email).strip().lower()
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM users WHERE lower(email)=?", (email,)).fetchone()
    finally:
        conn.close()
    if not row or not verify_password(payload.password, row["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token({"sub": row["id"]}, remember_me=payload.remember_me)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": row["id"],
            "email": row["email"],
            "full_name": row["full_name"],
            "created_at": row["created_at"],
        },
    }


@app.get("/api/auth/me")
def me(user=Depends(get_current_user)):
    return user


@app.put("/api/auth/profile")
def update_profile(payload: UpdateProfileIn, user=Depends(get_current_user)):
    new_name = payload.full_name.strip() if payload.full_name is not None else user.get("full_name")
    new_email = str(payload.email).strip().lower() if payload.email is not None else user["email"]
    if not new_email:
        raise HTTPException(status_code=400, detail="Email address cannot be empty.")

    conn = get_conn()
    try:
        if new_email != user["email"].lower():
            dup = conn.execute(
                "SELECT id FROM users WHERE lower(email)=? AND id!=?",
                (new_email, user["id"]),
            ).fetchone()
            if dup:
                raise HTTPException(status_code=409, detail="That email address is already in use by another account.")
        updated = now_iso()
        conn.execute(
            "UPDATE users SET full_name=?, email=?, updated_at=? WHERE id=?",
            (new_name, new_email, updated, user["id"]),
        )
        conn.commit()
        row = conn.execute("SELECT id, email, full_name, created_at FROM users WHERE id=?", (user["id"],)).fetchone()
    except HTTPException:
        raise
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="That email address is already in use.")
    finally:
        conn.close()
    return {"user": dict(row), "message": "Profile updated successfully."}


@app.post("/api/auth/change-password")
def change_password(payload: ChangePasswordIn, user=Depends(get_current_user)):
    if payload.confirm_password is not None and payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="New passwords do not match.")
    pw_errors = validate_password_strength(payload.new_password)
    if pw_errors:
        raise HTTPException(status_code=400, detail=" ".join(pw_errors))

    conn = get_conn()
    try:
        row = conn.execute("SELECT hashed_password FROM users WHERE id=?", (user["id"],)).fetchone()
        if not row or not verify_password(payload.current_password, row["hashed_password"]):
            raise HTTPException(status_code=400, detail="Current password is incorrect.")
        if verify_password(payload.new_password, row["hashed_password"]):
            raise HTTPException(status_code=400, detail="New password must be different from your current password.")
        conn.execute(
            "UPDATE users SET hashed_password=?, updated_at=? WHERE id=?",
            (hash_password(payload.new_password), now_iso(), user["id"]),
        )
        conn.commit()
    finally:
        conn.close()
    return {"message": "Password changed successfully."}


def _fmt_conf(conf) -> str:
    return f"{float(conf):.3f}" if conf is not None else "uncalibrated (LinearSVC margin)"


# ---------- Text analysis ----------
@app.post("/api/analyze/text")
def analyze_text(payload: AnalyzeTextIn, user=Depends(get_current_user)):
    if not payload.text or not payload.text.strip():
        raise HTTPException(status_code=400, detail="Enter financial text to analyze.")
    stage1 = ml_service.analyze_text_and_emoji(payload.text, payload.model_name)
    if stage1["processing_status"] == "error":
        err_msg = stage1["financial_sentiment"].get("error") or stage1["investor_emotion"].get("error") or "Analysis failed."
        raise HTTPException(status_code=400, detail=err_msg)

    sent_obj = stage1["financial_sentiment"]
    emo_obj = stage1["investor_emotion"]
    result = stage1["_raw_sentiment"]
    sent_valid = not bool(result.get("error"))

    eng = ml_service.engagement_score(payload.reactions or {})
    emo_legacy = ml_service.emoji_analysis(payload.text)
    tickers = list(result.get("tickers", [])) if sent_valid else ml_service.extract_tickers(payload.text)
    if payload.ticker and payload.ticker.strip():
        t_clean = payload.ticker.strip().upper().lstrip("$")
        if t_clean and t_clean not in tickers:
            tickers.append(t_clean)

    modality_results = (
        [{"modality": "text", "sentiment": result["sentiment"], "confidence": result["confidence"]}]
        if sent_valid
        else []
    )
    fusion = ml_service.fuse_modalities(modality_results)

    if sent_valid:
        explanation = (
            f"Financial sentiment classified as {result['sentiment']} ({result['sentiment_label']}) "
            f"[{_fmt_conf(result['confidence'])}] using {result['model_used']} (Phase 3A TF-IDF). "
        )
    else:
        explanation = f"Financial sentiment unavailable ({result.get('error')}). "
    if emo_obj.get("prediction"):
        explanation += (
            f"Investor emotion classified separately as {emo_obj['prediction']} "
            f"(confidence {emo_obj['confidence']:.3f}, {emo_obj['model_name']}; expressed emotion axis only). "
        )
    explanation += (
        f"Engagement level: {eng['level']} (score {eng['engagement_score']}). "
        "Reactions and investor emotions remain separate from financial bullish/bearish sentiment."
    )

    aid = uid()
    created = now_iso()
    probs_out = result.get("probabilities", {}) if sent_valid else {}
    cleaned_out = result.get("cleaned_text", "") if sent_valid else ml_service.clean_text(payload.text)
    kws_out = result.get("keywords", []) if sent_valid else []
    model_used_out = result.get("model_used") if sent_valid else emo_obj.get("model_name")
    status_out = "completed" if stage1["processing_status"] == "success" else "completed_with_warnings"

    raw_meta = {
        "financial_sentiment": sent_obj,
        "investor_emotion": emo_obj,
        "processing_status": stage1["processing_status"],
        "warnings": stage1["warnings"],
        "probabilities": probs_out,
        "keywords": kws_out,
        "cleaned_text": cleaned_out,
        "engagement": eng,
        "emoji_analysis": emo_legacy,
        "fusion": fusion,
        "platform": payload.platform,
    }
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO analyses (id, user_id, modality, input_text, extracted_text, sentiment, confidence,
            emotion, engagement_score, tickers, modality_results, explanation, status, created_at,
            platform, model_used, keywords, probabilities, raw_metadata)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                aid,
                user["id"],
                "text",
                payload.text,
                payload.text,
                result["sentiment"] if sent_valid else None,
                result["confidence"] if sent_valid else None,
                emo_obj.get("prediction") or emo_legacy.get("emotion_hint"),
                eng.get("engagement_score"),
                json.dumps(tickers),
                json.dumps(modality_results),
                explanation,
                status_out,
                created,
                payload.platform,
                model_used_out,
                json.dumps(kws_out),
                json.dumps(probs_out),
                json.dumps(raw_meta),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": aid,
        "modality": "text",
        "input_text": payload.text,
        "platform": payload.platform,
        "financial_sentiment": sent_obj,
        "investor_emotion": emo_obj,
        "processing_status": stage1["processing_status"],
        "warnings": stage1["warnings"],
        "sentiment": result["sentiment"] if sent_valid else None,
        "sentiment_label": result.get("sentiment_label") if sent_valid else None,
        "confidence": result.get("confidence") if sent_valid else None,
        "probabilities": probs_out,
        "model_used": model_used_out,
        "available_models": result.get("available_models", ml_service.get_model_status().get("available_models", [])),
        "cleaned_text": cleaned_out,
        "keywords": kws_out,
        "tickers": tickers,
        "engagement": eng,
        "emoji_analysis": emo_legacy,
        "modality_results": modality_results,
        "fusion": fusion,
        "explanation": explanation,
        "status": status_out,
        "created_at": created,
    }


# ---------- Image / sticker / GIF / Audio / Video ----------
ALLOWED_IMAGE = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
ALLOWED_AUDIO = {".wav", ".mp3", ".m4a", ".ogg", ".flac"}
ALLOWED_VIDEO = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".wmv", ".flv"}


def _sanitize_filename(name: Optional[str]) -> str:
    base = os.path.basename(name or "upload")
    return re.sub(r"[^A-Za-z0-9._-]", "_", base)[:100] or "upload"


def _save_upload(file: UploadFile, subdir: str) -> tuple:
    safe_name = _sanitize_filename(file.filename)
    ext = os.path.splitext(safe_name)[1].lower()
    fname = f"{uid()}_{safe_name}"
    dest = os.path.join(settings.upload_dir, subdir)
    os.makedirs(dest, exist_ok=True)
    path = os.path.join(dest, fname)
    max_bytes = settings.max_upload_mb * 1024 * 1024
    total_read = 0
    try:
        with open(path, "wb") as f:
            while chunk := file.file.read(1024 * 1024):
                total_read += len(chunk)
                if total_read > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum allowed size of {settings.max_upload_mb} MB.",
                    )
                f.write(chunk)
    except HTTPException:
        if os.path.exists(path):
            os.remove(path)
        raise
    if total_read == 0:
        if os.path.exists(path):
            os.remove(path)
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    return path, ext


def _process_image_upload_sync(path: str) -> dict:
    """Validate image safety/dimensions, run RapidOCR, and route meaningful text via Stage 1."""
    val = media_service.validate_image_file(path)
    if val.get("status") == "dimensions_exceeded":
        return {"dimensions_exceeded": True, "validation": val}
    if not val.get("valid"):
        return {
            "dimensions_exceeded": False,
            "validation": val,
            "basic": {"status": "failed", "reason": val.get("reason")},
            "ocr": {
                "status": val.get("status", "corrupted_image"),
                "extracted_text": "",
                "confidence": None,
                "average_confidence": None,
                "text_regions": 0,
                "reason": val.get("reason"),
            },
            "stage1": None,
        }

    basic = media_service.analyze_image_basic(path)
    ocr = media_service.ocr_image(path)
    extracted = (ocr.get("extracted_text") or "").strip()
    stage1 = ml_service.analyze_text_and_emoji(extracted) if (ocr.get("status") == "completed" and extracted) else None
    return {
        "dimensions_exceeded": False,
        "validation": val,
        "basic": basic,
        "ocr": ocr,
        "stage1": stage1,
    }


@app.post("/api/analyze/image")
async def analyze_image(
    file: UploadFile = File(...),
    ticker: Optional[str] = Form(None),
    platform: Optional[str] = Form(None),
    user=Depends(get_current_user),
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_IMAGE:
        raise HTTPException(status_code=400, detail=f"Unsupported image type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_IMAGE))}")
    path, _ = _save_upload(file, "images")

    try:
        proc = await asyncio.wait_for(
            run_in_threadpool(_process_image_upload_sync, path),
            timeout=media_service.IMAGE_PROCESS_TIMEOUT_SEC,
        )
    except asyncio.TimeoutError:
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
        raise HTTPException(
            status_code=504,
            detail=f"Image OCR processing timed out after {int(media_service.IMAGE_PROCESS_TIMEOUT_SEC)}s.",
        )

    if proc.get("dimensions_exceeded"):
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
        raise HTTPException(status_code=400, detail=proc["validation"]["reason"])

    basic = proc["basic"]
    ocr = proc["ocr"]
    stage1 = proc.get("stage1")
    extracted = (ocr.get("extracted_text") or "").strip()

    fin_sent = None
    inv_emo = None
    sentiment_result = None
    modality_results = []

    if stage1:
        raw_sent = stage1["_raw_sentiment"]
        if not raw_sent.get("error"):
            sentiment_result = raw_sent
            modality_results.append(
                {
                    "modality": "image_ocr_text",
                    "sentiment": raw_sent["sentiment"],
                    "confidence": raw_sent["confidence"],
                }
            )
        fin_sent = {
            **stage1["financial_sentiment"],
            "provenance": "ocr_extracted_text",
            "note": "Predicted from OCR-extracted image text, not direct visual sentiment.",
        }
        if stage1["investor_emotion"]:
            inv_emo = {
                **stage1["investor_emotion"],
                "provenance": "ocr_extracted_text",
                "note": "Predicted from OCR-extracted image text, not direct visual meme interpretation.",
            }

    valid_sent = sentiment_result if sentiment_result and not sentiment_result.get("error") else None
    tickers = list(valid_sent.get("tickers", [])) if valid_sent else (ml_service.extract_tickers(extracted) if extracted else [])
    if ticker and ticker.strip():
        t_clean = ticker.strip().upper().lstrip("$")
        if t_clean and t_clean not in tickers:
            tickers.append(t_clean)
    fusion = ml_service.fuse_modalities(modality_results)

    warnings: list[str] = [
        "Direct visual meme/chart sentiment classification is not available (CoinMeme lacks verified ground-truth image labels)."
    ]
    if ocr.get("status") == "no_text_detected":
        processing_status = "no_text_detected"
        warnings.append(ocr.get("note") or "No meaningful alphabetic text detected; no sentiment fabricated.")
    elif ocr.get("status") in ("corrupted_image", "empty_image", "ocr_unavailable", "failed"):
        processing_status = ocr["status"]
        if ocr.get("reason"):
            warnings.append(ocr["reason"])
    elif stage1:
        processing_status = stage1["processing_status"]
        warnings.extend(stage1.get("warnings", []))
    else:
        processing_status = "no_text_detected"

    image_analysis = {
        "processing_status": processing_status,
        "ocr": {
            "status": ocr.get("status"),
            "engine": ocr.get("engine"),
            "extracted_text": extracted,
            "average_confidence": ocr.get("average_confidence", ocr.get("confidence")),
            "text_regions": int(ocr.get("text_regions", 0)),
        },
        "financial_sentiment": fin_sent,
        "investor_emotion": inv_emo,
        "visual_sentiment_available": False,
        "warnings": warnings,
    }

    status = "completed" if (ocr.get("status") == "completed" and (valid_sent or (inv_emo and inv_emo.get("prediction")))) else (
        ocr.get("status", "completed_with_warnings") if ocr.get("status") != "completed" else "completed_with_warnings"
    )
    explanation = (
        f"Image validated ({basic.get('width')}x{basic.get('height')}). OCR status: {ocr.get('status')}. "
        + (
            f"OCR-text financial sentiment: {valid_sent['sentiment']} [{_fmt_conf(valid_sent.get('confidence'))}]. "
            if valid_sent
            else "No usable OCR text sentiment — direct visual meme/chart sentiment is not currently available. "
        )
        + (
            f"OCR-text investor emotion: {inv_emo['prediction']} ({inv_emo['confidence']:.3f})."
            if inv_emo and inv_emo.get("prediction")
            else ""
        )
    ).strip()

    aid = uid()
    created = now_iso()
    file_url = f"/uploads/images/{os.path.basename(path)}"
    raw_meta = {
        "image_info": basic,
        "ocr": ocr,
        "image_analysis": image_analysis,
        "financial_sentiment": fin_sent,
        "investor_emotion": inv_emo,
        "processing_status": processing_status,
        "warnings": warnings,
        "fusion": fusion,
        "platform": platform,
        "file_url": file_url,
    }
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO analyses (id, user_id, modality, input_text, extracted_text, sentiment, confidence,
            emotion, engagement_score, tickers, modality_results, explanation, status, created_at,
            platform, model_used, keywords, probabilities, raw_metadata)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                aid,
                user["id"],
                "image",
                file.filename,
                extracted,
                valid_sent.get("sentiment") if valid_sent else None,
                valid_sent.get("confidence") if valid_sent else None,
                inv_emo.get("prediction") if inv_emo else None,
                None,
                json.dumps(tickers),
                json.dumps(modality_results),
                explanation,
                status,
                created,
                platform,
                valid_sent.get("model_used") if valid_sent else (inv_emo.get("model_name") if inv_emo else None),
                json.dumps(valid_sent.get("keywords", []) if valid_sent else []),
                json.dumps(valid_sent.get("probabilities", {}) if valid_sent else {}),
                json.dumps(raw_meta),
            ),
        )
        conn.execute(
            "INSERT INTO media_uploads (id, user_id, filename, file_path, media_type, mime_type, file_size, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (uid(), user["id"], file.filename, path, "image", file.content_type, os.path.getsize(path), created),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": aid,
        "modality": "image",
        "input_text": file.filename,
        "platform": platform,
        "file_path": path,
        "file_url": file_url,
        "image_info": basic,
        "ocr": ocr,
        "image_analysis": image_analysis,
        "financial_sentiment": fin_sent,
        "investor_emotion": inv_emo,
        "processing_status": processing_status,
        "warnings": warnings,
        "tickers": tickers,
        "keywords": valid_sent.get("keywords", []) if valid_sent else [],
        "sentiment": valid_sent,
        "modality_results": modality_results,
        "fusion": fusion,
        "explanation": explanation,
        "status": status,
        "created_at": created,
    }


def _process_audio_upload_sync(path: str, temp_wav_path: str, manual_text: str) -> dict:
    """CPU/subprocess audio standardization, Phase 3C emotion inference, and optional transcript scoring."""
    audio_emo = {
        "prediction": None,
        "confidence": None,
        "confidence_type": None,
        "probabilities": {},
        "model_name": ml_service.PHASE3C_MODEL_NAME,
        "general_emotion_only": True,
        "financial_sentiment_ground_truth": False,
    }
    prep_res = media_service.preprocess_audio_to_wav(path, temp_wav_path)
    dur = prep_res.get("duration_sec")
    if dur is not None and float(dur) > ml_service.MAX_AUDIO_DURATION_SEC:
        return {
            "duration_exceeded": True,
            "duration_sec": float(dur),
            "prep_res": prep_res,
            "audio_emotion": {
                **audio_emo,
                "duration_sec": float(dur),
                "error": f"Audio duration ({float(dur):.2f}s) exceeds maximum allowed {ml_service.MAX_AUDIO_DURATION_SEC:.0f}s.",
            },
            "transcription": {"status": "skipped", "transcript": "", "engine": None},
            "stage1_transcript": None,
        }

    # Phase 3C General Voice Emotion on verified non-silent 16 kHz mono WAV
    if prep_res.get("status") == "completed":
        wav_target = prep_res.get("audio_path") or path
        audio_emo = ml_service.predict_audio_emotion(wav_target)
    else:
        audio_emo["error"] = prep_res.get("reason") or f"Audio preprocessing status: {prep_res.get('status')}"

    # Transcript path: manual_transcript first; automatic STT strictly gated on verified engine availability
    if manual_text:
        transcription = {"status": "manual", "transcript": manual_text, "engine": "manual"}
    elif prep_res.get("status") == "completed":
        stt_info = media_service.get_stt_engine_info()
        if stt_info.get("available"):
            transcription = media_service.transcribe_audio(prep_res.get("audio_path") or path)
        else:
            transcription = {
                "status": "transcription_unavailable",
                "transcript": "",
                "confidence": None,
                "reason": stt_info.get("detail"),
                "engine": None,
            }
    else:
        transcription = {
            "status": prep_res.get("status", "failed"),
            "transcript": "",
            "duration_sec": prep_res.get("duration_sec"),
            "reason": prep_res.get("reason"),
            "engine": None,
        }

    transcript = (transcription.get("transcript") or "").strip()
    stage1_transcript = ml_service.analyze_text_and_emoji(transcript) if transcript else None
    return {
        "duration_exceeded": False,
        "prep_res": prep_res,
        "audio_emotion": audio_emo,
        "transcription": transcription,
        "transcript": transcript,
        "stage1_transcript": stage1_transcript,
    }


@app.post("/api/analyze/audio")
async def analyze_audio(
    file: UploadFile = File(...),
    manual_transcript: Optional[str] = Form(None),
    ticker: Optional[str] = Form(None),
    platform: Optional[str] = Form(None),
    user=Depends(get_current_user),
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_AUDIO:
        raise HTTPException(status_code=400, detail=f"Unsupported audio type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO))}")
    path, _ = _save_upload(file, "audio")
    manual_text = (manual_transcript or "").strip()
    temp_wav_path = os.path.join(settings.upload_dir, "audio", f"tmp_{uid()}.wav")

    try:
        try:
            proc = await asyncio.wait_for(
                run_in_threadpool(_process_audio_upload_sync, path, temp_wav_path, manual_text),
                timeout=ml_service.AUDIO_PROCESS_TIMEOUT_SEC,
            )
        except asyncio.TimeoutError:
            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
            raise HTTPException(
                status_code=504,
                detail=f"Audio processing timed out after {int(ml_service.AUDIO_PROCESS_TIMEOUT_SEC)}s.",
            )
    finally:
        if os.path.exists(temp_wav_path):
            try:
                os.remove(temp_wav_path)
            except OSError:
                pass

    if proc.get("duration_exceeded"):
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
        raise HTTPException(status_code=400, detail=proc["audio_emotion"]["error"])

    prep_res = proc["prep_res"]
    audio_emo = proc["audio_emotion"]
    transcription = proc["transcription"]
    transcript = proc.get("transcript", "")
    stage1_tx = proc.get("stage1_transcript")

    # Transcript sentiment & investor emotion (strictly separate from Phase 3C vocal emotion)
    sentiment_result = stage1_tx["_raw_sentiment"] if stage1_tx else None
    valid_sent = sentiment_result if sentiment_result and not sentiment_result.get("error") else None
    tx_fin_sent = stage1_tx["financial_sentiment"] if stage1_tx else None
    tx_inv_emo = stage1_tx["investor_emotion"] if stage1_tx else None

    modality_results = []
    if valid_sent:
        modality_results.append(
            {
                "modality": "audio_transcript",
                "sentiment": valid_sent["sentiment"],
                "confidence": valid_sent["confidence"],
            }
        )

    tickers = list(valid_sent.get("tickers", [])) if valid_sent else (ml_service.extract_tickers(transcript) if transcript else [])
    if ticker and ticker.strip():
        t_clean = ticker.strip().upper().lstrip("$")
        if t_clean and t_clean not in tickers:
            tickers.append(t_clean)
    fusion = ml_service.fuse_modalities(modality_results)
    audio_duration = prep_res.get("duration_sec") or transcription.get("duration_sec")
    failure_reason = (
        None if valid_sent
        else (
            sentiment_result.get("error") if sentiment_result and sentiment_result.get("error")
            else (transcription.get("reason") or prep_res.get("reason"))
        )
    )

    warnings: list[str] = []
    if audio_emo.get("error"):
        warnings.append(f"Audio emotion unavailable: {audio_emo['error']}")
    else:
        warnings.append(
            "Audio emotion reflects general acted human vocal expression (RAVDESS + CREMA-D), NOT financial sentiment."
        )
    if transcription.get("status") == "transcription_unavailable":
        warnings.append(
            transcription.get("reason") or "Automatic speech-to-text unavailable; supply manual_transcript for financial text analysis."
        )
    if stage1_tx and stage1_tx.get("warnings"):
        warnings.extend(stage1_tx["warnings"])

    has_audio_emo = audio_emo.get("prediction") is not None
    if has_audio_emo and (not transcript or valid_sent):
        processing_status = "success" if not transcription.get("status") == "transcription_unavailable" else "partial_success"
    elif has_audio_emo or valid_sent:
        processing_status = "partial_success"
    elif prep_res.get("status") == "empty_audio":
        processing_status = "empty_audio"
    else:
        processing_status = "failed"

    audio_analysis = {
        "audio_extraction_status": prep_res.get("status"),
        "has_audio_track": True,
        "audio_duration_sec": audio_duration,
        "sample_rate": prep_res.get("sample_rate"),
        "channels": prep_res.get("channels"),
        "audio_emotion": audio_emo,
        "transcription_status": transcription.get("status"),
        "transcription_engine": transcription.get("engine"),
        "language": transcription.get("language"),
        "speech_confidence": transcription.get("speech_confidence"),
        "transcript": transcript,
        "sentiment": valid_sent.get("sentiment") if valid_sent else None,
        "sentiment_label": valid_sent.get("sentiment_label") if valid_sent else None,
        "confidence": valid_sent.get("confidence") if valid_sent else None,
        "probabilities": valid_sent.get("probabilities", {}) if valid_sent else {},
        "keywords": valid_sent.get("keywords", []) if valid_sent else [],
        "tickers": valid_sent.get("tickers", []) if valid_sent else [],
        "model_used": valid_sent.get("model_used") if valid_sent else None,
        "failure_reason": failure_reason,
    }
    status = "completed" if (has_audio_emo and valid_sent) else ("completed_with_warnings" if has_audio_emo or valid_sent else prep_res.get("status", "failed"))

    explanation = (
        f"Audio preprocessing: {prep_res.get('status')}. "
        + (
            f"General voice emotion: {audio_emo['prediction']} (confidence {audio_emo['confidence']:.3f}, {audio_emo['model_name']}; non-financial affect). "
            if has_audio_emo
            else f"General voice emotion unavailable ({audio_emo.get('error', 'unprocessed')}). "
        )
        + f"Transcription: {transcription.get('status')}. "
        + (
            f"Transcript financial sentiment: {valid_sent['sentiment']} [{_fmt_conf(valid_sent.get('confidence'))}]."
            if valid_sent
            else "No transcript financial sentiment produced — general voice emotion is never converted into financial sentiment."
        )
    )

    aid = uid()
    created = now_iso()
    raw_meta = {
        "audio_preprocessing": {k: v for k, v in prep_res.items() if k != "audio_path"},
        "audio_emotion": audio_emo,
        "financial_sentiment": tx_fin_sent,
        "investor_emotion": tx_inv_emo,
        "processing_status": processing_status,
        "warnings": warnings,
        "transcription": transcription,
        "audio_analysis": audio_analysis,
        "fusion": fusion,
        "platform": platform,
        "file_url": f"/uploads/audio/{os.path.basename(path)}",
    }
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO analyses (id, user_id, modality, input_text, extracted_text, sentiment, confidence,
            emotion, engagement_score, tickers, modality_results, explanation, status, created_at,
            platform, model_used, keywords, probabilities, raw_metadata)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                aid,
                user["id"],
                "audio",
                file.filename,
                transcript,
                valid_sent.get("sentiment") if valid_sent else None,
                valid_sent.get("confidence") if valid_sent else None,
                audio_emo.get("prediction") or (tx_inv_emo.get("prediction") if tx_inv_emo else None),
                None,
                json.dumps(tickers),
                json.dumps(modality_results),
                explanation,
                status,
                created,
                platform,
                (valid_sent.get("model_used") if valid_sent else audio_emo.get("model_name")) if (valid_sent or has_audio_emo) else None,
                json.dumps(valid_sent.get("keywords", []) if valid_sent else []),
                json.dumps(valid_sent.get("probabilities", {}) if valid_sent else {}),
                json.dumps(raw_meta),
            ),
        )
        conn.execute(
            "INSERT INTO media_uploads (id, user_id, filename, file_path, media_type, mime_type, file_size, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (uid(), user["id"], file.filename, path, "audio", file.content_type, os.path.getsize(path), created),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": aid,
        "modality": "audio",
        "input_text": file.filename,
        "platform": platform,
        "file_path": path,
        "file_url": f"/uploads/audio/{os.path.basename(path)}",
        "audio_emotion": audio_emo,
        "financial_sentiment": tx_fin_sent,
        "investor_emotion": tx_inv_emo,
        "processing_status": processing_status,
        "warnings": warnings,
        "transcription": transcription,
        "audio_analysis": audio_analysis,
        "transcript": transcript,
        "tickers": tickers,
        "keywords": valid_sent.get("keywords", []) if valid_sent else [],
        "sentiment": valid_sent,
        "modality_results": modality_results,
        "fusion": fusion,
        "explanation": explanation,
        "status": status,
        "created_at": created,
        "note": "General voice emotion (Phase 3C) and optional manual-transcript sentiment (Phase 3A/3B) remain strictly separate axes.",
    }


def _process_video_upload_sync(path: str, frame_dir: str, frame_sub: str, manual_text: str) -> dict:
    """Threadpool-offloaded video validation, bounded frame extraction, per-frame OCR,
    deduplicated Stage 1 text/emoji inference, audio extraction, Phase 3C voice emotion,
    and optional manual transcript analysis. Never invents video-level sentiment."""
    t_start = time.perf_counter()

    # 1. Validate container, tracks, duration, and resolution
    probe_res = media_service.probe_video(path)
    if probe_res.get("status") == "corrupted_video":
        return {"reject_status": 400, "reject_detail": probe_res.get("reason") or "Corrupted or unreadable video file.", "probe_res": probe_res}
    if not probe_res.get("valid"):
        return {"reject_status": 400, "reject_detail": probe_res.get("reason") or "Video processing tools unavailable.", "probe_res": probe_res}

    p_dur = probe_res.get("duration_sec")
    p_w = probe_res.get("width")
    p_h = probe_res.get("height")
    if p_dur is not None and float(p_dur) > media_service.MAX_VIDEO_DURATION_SEC:
        return {
            "reject_status": 400,
            "reject_detail": f"Video duration ({float(p_dur):.2f}s) exceeds maximum allowed limit of {media_service.MAX_VIDEO_DURATION_SEC:.0f}s.",
            "probe_res": probe_res,
        }
    if (
        (p_w is not None and p_w > media_service.MAX_VIDEO_RESOLUTION_WIDTH)
        or (p_h is not None and p_h > media_service.MAX_VIDEO_RESOLUTION_HEIGHT)
    ):
        return {
            "reject_status": 400,
            "reject_detail": (
                f"Video resolution ({p_w}x{p_h}) exceeds maximum allowed limit "
                f"({media_service.MAX_VIDEO_RESOLUTION_WIDTH}x{media_service.MAX_VIDEO_RESOLUTION_HEIGHT})."
            ),
            "probe_res": probe_res,
        }

    # 2. Controlled keyframe extraction (bounded count, min interval, max dim, timestamps)
    if probe_res.get("has_video_track") is False:
        frames_res = {"status": "no_video_track", "frames": [], "frame_records": [], "duration_sec": p_dur}
    else:
        frames_res = media_service.extract_video_frames(path, frame_dir)

    if frames_res.get("status") in ("resolution_exceeded", "duration_exceeded"):
        return {"reject_status": 400, "reject_detail": frames_res.get("reason") or "Video limit exceeded.", "probe_res": probe_res}
    if frames_res.get("status") == "corrupted_video" and not frames_res.get("frames"):
        return {"reject_status": 400, "reject_detail": frames_res.get("reason") or "Corrupted or unreadable video.", "probe_res": probe_res}

    # 3. Per-frame RapidOCR + deduplicated Phase 3A/3B analysis
    frame_records = frames_res.get("frame_records") or []
    frame_analyses: list[dict] = []
    seen_norm_texts: dict[str, dict] = {}
    unique_ocr_texts: list[str] = []
    ocr_confs: list[float] = []
    ocr_engine_used = None
    ocr_error_note = None

    for rec in frame_records:
        fp = rec["path"]
        ts_sec = rec["timestamp_sec"]
        f_idx = rec["frame_index"]
        f_url = f"/uploads/frames/{frame_sub}/{os.path.basename(fp)}"
        try:
            f_ocr = media_service.ocr_image(fp)
        except Exception as e:
            f_ocr = {"status": "failed", "extracted_text": "", "average_confidence": None, "text_regions": 0, "reason": str(e)}

        ocr_engine_used = ocr_engine_used or f_ocr.get("engine")
        if f_ocr.get("status") in ("failed", "ocr_unavailable") and not ocr_error_note:
            ocr_error_note = f_ocr.get("reason")

        txt = (f_ocr.get("extracted_text") or "").strip()
        avg_conf = f_ocr.get("average_confidence", f_ocr.get("confidence"))
        text_regions = int(f_ocr.get("text_regions", 0))

        frame_fin_sent = None
        frame_inv_emo = None
        counted = False
        dup_of_ts = None

        if f_ocr.get("status") == "completed" and txt:
            if avg_conf is not None:
                ocr_confs.append(float(avg_conf))
            norm = re.sub(r"\s+", " ", txt.lower()).strip()
            provenance_tag = f"video_frame_{f_idx}_t{ts_sec:.2f}s"
            if norm in seen_norm_texts:
                cached_s1 = seen_norm_texts[norm]
                dup_of_ts = cached_s1["first_timestamp_sec"]
                if cached_s1["financial_sentiment"]:
                    frame_fin_sent = {**cached_s1["financial_sentiment"], "provenance": provenance_tag, "duplicate_of_timestamp_sec": dup_of_ts}
                if cached_s1["investor_emotion"]:
                    frame_inv_emo = {**cached_s1["investor_emotion"], "provenance": provenance_tag, "duplicate_of_timestamp_sec": dup_of_ts}
            else:
                s1 = ml_service.analyze_text_and_emoji(txt)
                frame_fin_sent = {**s1["financial_sentiment"], "provenance": provenance_tag}
                frame_inv_emo = {**s1["investor_emotion"], "provenance": provenance_tag}
                seen_norm_texts[norm] = {
                    "first_timestamp_sec": ts_sec,
                    "financial_sentiment": s1["financial_sentiment"],
                    "investor_emotion": s1["investor_emotion"],
                    "stage1_raw": s1,
                }
                unique_ocr_texts.append(txt)
                counted = True

        frame_analyses.append({
            "frame_index": f_idx,
            "timestamp_sec": ts_sec,
            "frame_url": f_url,
            "width": rec["width"],
            "height": rec["height"],
            "ocr": {
                "status": f_ocr.get("status"),
                "engine": f_ocr.get("engine"),
                "extracted_text": txt,
                "average_confidence": avg_conf,
                "text_regions": text_regions,
                "reason": f_ocr.get("reason") or f_ocr.get("note"),
            },
            "counted_in_aggregation": counted,
            "duplicate_of_timestamp_sec": dup_of_ts,
            "financial_sentiment": frame_fin_sent,
            "investor_emotion": frame_inv_emo,
        })

    aggregated_ocr_text = " ".join(unique_ocr_texts).strip()
    if len(unique_ocr_texts) == 1:
        only_norm = re.sub(r"\s+", " ", unique_ocr_texts[0].lower()).strip()
        agg_stage1 = seen_norm_texts[only_norm]["stage1_raw"]
    elif len(unique_ocr_texts) > 1:
        agg_stage1 = ml_service.analyze_text_and_emoji(aggregated_ocr_text)
    else:
        agg_stage1 = None

    agg_ocr_status = (
        "completed" if unique_ocr_texts
        else ("no_frames" if not frame_records else (
            "ocr_unavailable" if (ocr_error_note and any(fa["ocr"]["status"] == "ocr_unavailable" for fa in frame_analyses))
            else ("failed" if (ocr_error_note and all(fa["ocr"]["status"] == "failed" for fa in frame_analyses)) else "no_text_detected")
        ))
    )
    frame_ocr = {
        "status": agg_ocr_status,
        "engine": ocr_engine_used,
        "frames_scanned": len(frame_records),
        "unique_text_frames": len(unique_ocr_texts),
        "extracted_text": aggregated_ocr_text,
        "average_confidence": round(sum(ocr_confs) / len(ocr_confs), 2) if ocr_confs else None,
        "confidence": round(sum(ocr_confs) / len(ocr_confs), 2) if ocr_confs else None,
        "reason": ocr_error_note,
    }

    # 4. Audio extraction -> Phase 3C General Voice Emotion + STT check (temp WAV always cleaned up)
    temp_audio_path = os.path.join(frame_dir, f"tmp_audio_{uid()}.wav")
    audio_emo = {
        "prediction": None,
        "confidence": None,
        "confidence_type": None,
        "probabilities": {},
        "model_name": ml_service.PHASE3C_MODEL_NAME,
        "general_emotion_only": True,
        "financial_sentiment_ground_truth": False,
        "status": "audio_unavailable",
    }
    try:
        audio_res = media_service.extract_video_audio(path, temp_audio_path)
        if audio_res.get("status") == "completed":
            emo_res = ml_service.predict_audio_emotion(temp_audio_path, max_duration_sec=media_service.MAX_VIDEO_DURATION_SEC)
            audio_emo = {
                **emo_res,
                "status": "completed" if emo_res.get("prediction") else ("empty_audio" if emo_res.get("is_empty") else "failed"),
            }
        elif audio_res.get("status") in ("no_audio_track", "empty_audio"):
            audio_emo["status"] = "audio_unavailable" if audio_res.get("status") == "no_audio_track" else "empty_audio"
            audio_emo["error"] = audio_res.get("reason")
        else:
            audio_emo["status"] = audio_res.get("status", "audio_unavailable")
            audio_emo["error"] = audio_res.get("reason")

        if manual_text:
            transcription = {"status": "manual", "transcript": manual_text, "engine": "manual"}
        elif audio_res.get("status") == "completed":
            stt_info = media_service.get_stt_engine_info()
            if stt_info.get("available"):
                transcription = media_service.transcribe_audio(temp_audio_path)
            else:
                transcription = {
                    "status": "transcription_unavailable",
                    "transcript": "",
                    "confidence": None,
                    "reason": stt_info.get("detail"),
                    "engine": None,
                }
        else:
            transcription = {
                "status": "audio_unavailable" if audio_res.get("status") == "no_audio_track" else audio_res.get("status", "transcription_unavailable"),
                "transcript": "",
                "duration_sec": audio_res.get("duration_sec"),
                "reason": audio_res.get("reason"),
                "engine": None,
            }
    except Exception as e:
        audio_res = {"status": "failed", "has_audio_track": None, "reason": str(e)}
        audio_emo["status"] = "failed"
        audio_emo["error"] = str(e)
        transcription = (
            {"status": "manual", "transcript": manual_text, "engine": "manual"}
            if manual_text
            else {"status": "failed", "transcript": "", "reason": str(e)}
        )
    finally:
        if os.path.exists(temp_audio_path):
            try:
                os.remove(temp_audio_path)
            except OSError:
                pass
        audio_res.pop("audio_path", None)

    transcript = (transcription.get("transcript") or "").strip()
    tx_stage1 = ml_service.analyze_text_and_emoji(transcript) if transcript else None

    elapsed_s = round(time.perf_counter() - t_start, 3)
    return {
        "reject_status": None,
        "probe_res": probe_res,
        "frames_res": frames_res,
        "frame_analyses": frame_analyses,
        "aggregated_ocr_text": aggregated_ocr_text,
        "frame_ocr": frame_ocr,
        "agg_stage1": agg_stage1,
        "audio_res": audio_res,
        "audio_emotion": audio_emo,
        "transcription": transcription,
        "transcript": transcript,
        "tx_stage1": tx_stage1,
        "processing_time": elapsed_s,
    }


@app.post("/api/analyze/video")
async def analyze_video(
    file: UploadFile = File(...),
    manual_transcript: Optional[str] = Form(None),
    ticker: Optional[str] = Form(None),
    platform: Optional[str] = Form(None),
    user=Depends(get_current_user),
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_VIDEO:
        raise HTTPException(status_code=400, detail=f"Unsupported video type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_VIDEO))}")
    path, _ = _save_upload(file, "video")
    frame_sub = uid()
    frame_dir = os.path.join(settings.upload_dir, "frames", frame_sub)
    manual_text = (manual_transcript or "").strip()

    try:
        proc = await asyncio.wait_for(
            run_in_threadpool(_process_video_upload_sync, path, frame_dir, frame_sub, manual_text),
            timeout=media_service.VIDEO_PROCESS_TIMEOUT_SEC,
        )
    except asyncio.TimeoutError:
        for clean_p in (path,):
            if os.path.exists(clean_p):
                try:
                    os.remove(clean_p)
                except OSError:
                    pass
        if os.path.exists(frame_dir):
            shutil.rmtree(frame_dir, ignore_errors=True)
        raise HTTPException(
            status_code=504,
            detail=f"Video processing timed out after {int(media_service.VIDEO_PROCESS_TIMEOUT_SEC)}s.",
        )

    if proc.get("reject_status"):
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
        if os.path.exists(frame_dir):
            shutil.rmtree(frame_dir, ignore_errors=True)
        raise HTTPException(status_code=proc["reject_status"], detail=proc["reject_detail"])

    probe_res = proc["probe_res"]
    frames_res = proc["frames_res"]
    frame_analyses = proc["frame_analyses"]
    aggregated_ocr_text = proc["aggregated_ocr_text"]
    frame_ocr = proc["frame_ocr"]
    agg_stage1 = proc["agg_stage1"]
    audio_res = proc["audio_res"]
    audio_emo = proc["audio_emotion"]
    transcription = proc["transcription"]
    transcript = proc["transcript"]
    tx_stage1 = proc["tx_stage1"]
    processing_time = proc["processing_time"]

    # Build strictly separate frame-OCR and transcript text/emotion records (never combined with audio_emotion)
    valid_audio_sent = tx_stage1["_raw_sentiment"] if (tx_stage1 and not tx_stage1["_raw_sentiment"].get("error")) else None
    valid_ocr_sent = agg_stage1["_raw_sentiment"] if (agg_stage1 and not agg_stage1["_raw_sentiment"].get("error")) else None

    agg_frame_fin_sent = (
        {**agg_stage1["financial_sentiment"], "provenance": "aggregated_unique_frame_ocr"}
        if agg_stage1 else None
    )
    agg_frame_inv_emo = (
        {**agg_stage1["investor_emotion"], "provenance": "aggregated_unique_frame_ocr"}
        if agg_stage1 else None
    )

    transcript_analysis = {
        "status": transcription.get("status"),
        "engine": transcription.get("engine"),
        "transcript": transcript,
        "financial_sentiment": tx_stage1["financial_sentiment"] if tx_stage1 else None,
        "investor_emotion": tx_stage1["investor_emotion"] if tx_stage1 else None,
        "warnings": tx_stage1.get("warnings", []) if tx_stage1 else [],
    }

    # Text-derived financial evidence ONLY (audio_emotion NEVER enters modality_results or fusion)
    modality_results = []
    if valid_audio_sent:
        modality_results.append({"modality": "video_transcript", "sentiment": valid_audio_sent["sentiment"], "confidence": valid_audio_sent["confidence"]})
    if valid_ocr_sent:
        modality_results.append({"modality": "video_ocr", "sentiment": valid_ocr_sent["sentiment"], "confidence": valid_ocr_sent["confidence"]})

    sentiment_result = valid_audio_sent or valid_ocr_sent
    combined_text = (transcript + " " + aggregated_ocr_text).strip()
    audio_signals = ml_service.extract_financial_signals(transcript)
    ocr_signals = ml_service.extract_financial_signals(aggregated_ocr_text)
    tickers_set = set()
    for src in (valid_audio_sent, valid_ocr_sent):
        if src:
            tickers_set.update(src.get("tickers", []))
    tickers_set.update(audio_signals.get("tickers", []))
    tickers_set.update(ocr_signals.get("tickers", []))
    if ticker and ticker.strip():
        t_clean = ticker.strip().upper().lstrip("$")
        if t_clean:
            tickers_set.add(t_clean)
    tickers = sorted(tickers_set)

    merged_keywords = []
    seen_kw = set()
    for src in (valid_audio_sent, valid_ocr_sent):
        if src:
            for kw in src.get("keywords", []):
                if kw["term"] not in seen_kw:
                    seen_kw.add(kw["term"])
                    merged_keywords.append(kw)

    audio_duration = (
        audio_res.get("duration_sec")
        or transcription.get("duration_sec")
        or probe_res.get("duration_sec")
        or frames_res.get("duration_sec")
    )
    duration_display = frames_res.get("duration_sec") if frames_res.get("duration_sec") is not None else audio_duration
    video_metadata = {
        "filename": file.filename,
        "duration_sec": duration_display,
        "width": frames_res.get("width") or probe_res.get("width"),
        "height": frames_res.get("height") or probe_res.get("height"),
        "fps": frames_res.get("fps"),
        "total_frames": frames_res.get("total_frames"),
        "frames_extracted": len(frames_res.get("frames", [])),
        "duplicates_skipped": frames_res.get("duplicates_skipped", 0),
        "has_video_track": probe_res.get("has_video_track"),
        "has_audio_track": probe_res.get("has_audio_track"),
    }

    audio_failure_reason = (
        None if valid_audio_sent
        else (
            tx_stage1["_raw_sentiment"].get("error")
            if tx_stage1 and tx_stage1["_raw_sentiment"].get("error")
            else (transcription.get("reason") or audio_res.get("reason"))
        )
    )
    ocr_failure_reason = (
        None if valid_ocr_sent
        else (
            agg_stage1["_raw_sentiment"].get("error")
            if agg_stage1 and agg_stage1["_raw_sentiment"].get("error")
            else (frame_ocr.get("reason") or ("No readable text detected in video frames." if not aggregated_ocr_text else None))
        )
    )

    warnings: list[str] = [
        "No direct trained video sentiment classifier exists; frame OCR text sentiment, investor emotion, and voice emotion remain strictly separate."
    ]
    if audio_emo.get("prediction") is not None:
        warnings.append("Audio emotion reflects general acted speech expression (RAVDESS+CREMA-D), NOT financial sentiment.")
    elif audio_emo.get("error"):
        warnings.append(f"Audio emotion: {audio_emo['error']}")
    if transcription.get("status") == "transcription_unavailable":
        warnings.append(transcription.get("reason") or "Automatic STT unavailable; supply manual_transcript for spoken text analysis.")
    if ocr_failure_reason:
        warnings.append(f"Frame OCR: {ocr_failure_reason}")
    if agg_stage1 and agg_stage1.get("warnings"):
        warnings.extend(agg_stage1["warnings"])
    if tx_stage1 and tx_stage1.get("warnings"):
        warnings.extend(tx_stage1["warnings"])

    has_any_signal = bool(
        audio_emo.get("prediction") is not None
        or valid_ocr_sent
        or (agg_frame_inv_emo and agg_frame_inv_emo.get("prediction"))
        or valid_audio_sent
    )
    all_tracks_clean = bool(
        audio_emo.get("prediction") is not None
        and (not aggregated_ocr_text or valid_ocr_sent)
        and transcription.get("status") != "transcription_unavailable"
    )
    video_processing_status = "success" if all_tracks_clean else ("partial_success" if has_any_signal else "completed_with_warnings")
    status = "completed" if all_tracks_clean else "completed_with_warnings"

    fusion = ml_service.fuse_modalities(modality_results)
    if fusion.get("explanation"):
        fusion["explanation"] += " General audio emotion is excluded (separate non-financial axis)."

    audio_analysis = {
        "audio_extraction_status": audio_res.get("status"),
        "has_audio_track": probe_res.get("has_audio_track"),
        "audio_duration_sec": audio_duration,
        "sample_rate": audio_res.get("sample_rate"),
        "channels": audio_res.get("channels"),
        "audio_emotion": audio_emo,
        "transcription_status": transcription.get("status"),
        "transcription_engine": transcription.get("engine"),
        "language": transcription.get("language"),
        "speech_confidence": transcription.get("speech_confidence"),
        "transcript": transcript,
        "sentiment": valid_audio_sent.get("sentiment") if valid_audio_sent else None,
        "sentiment_label": valid_audio_sent.get("sentiment_label") if valid_audio_sent else None,
        "confidence": valid_audio_sent.get("confidence") if valid_audio_sent else None,
        "probabilities": valid_audio_sent.get("probabilities", {}) if valid_audio_sent else {},
        "keywords": valid_audio_sent.get("keywords", []) if valid_audio_sent else [],
        "signals": audio_signals,
        "tickers": valid_audio_sent.get("tickers", []) if valid_audio_sent else [],
        "model_used": valid_audio_sent.get("model_used") if valid_audio_sent else None,
        "failure_reason": audio_failure_reason,
    }
    ocr_analysis = {
        "ocr_status": frame_ocr.get("status"),
        "ocr_engine": frame_ocr.get("engine"),
        "frames_scanned": frame_ocr.get("frames_scanned", 0),
        "unique_text_frames": frame_ocr.get("unique_text_frames", 0),
        "ocr_confidence": frame_ocr.get("average_confidence"),
        "extracted_text": aggregated_ocr_text,
        "sentiment": valid_ocr_sent.get("sentiment") if valid_ocr_sent else None,
        "sentiment_label": valid_ocr_sent.get("sentiment_label") if valid_ocr_sent else None,
        "confidence": valid_ocr_sent.get("confidence") if valid_ocr_sent else None,
        "probabilities": valid_ocr_sent.get("probabilities", {}) if valid_ocr_sent else {},
        "keywords": valid_ocr_sent.get("keywords", []) if valid_ocr_sent else [],
        "signals": ocr_signals,
        "model_used": valid_ocr_sent.get("model_used") if valid_ocr_sent else None,
        "failure_reason": ocr_failure_reason,
    }

    explanation = (
        f"Video: {duration_display}s, {len(frames_res.get('frames', []))} representative frame(s) sampled ({frame_ocr.get('unique_text_frames', 0)} unique text frame(s)). "
        f"Audio emotion: {audio_emo.get('prediction') or audio_emo.get('status')}. "
        f"Frame OCR financial sentiment: {valid_ocr_sent['sentiment'] if valid_ocr_sent else frame_ocr.get('status')}. "
        "No unified video-level sentiment score is claimed."
    )

    frame_urls = [fa["frame_url"] for fa in frame_analyses]
    aid = uid()
    created = now_iso()
    file_url = f"/uploads/video/{os.path.basename(path)}"
    raw_meta = {
        "video_processing_status": video_processing_status,
        "video_metadata": video_metadata,
        "video_level_sentiment_available": False,
        "audio_emotion": audio_emo,
        "frame_analyses": frame_analyses,
        "aggregated_ocr_text": aggregated_ocr_text,
        "aggregated_frame_sentiment": agg_frame_fin_sent,
        "aggregated_frame_emotion": agg_frame_inv_emo,
        "transcript_analysis": transcript_analysis,
        "processing_time": processing_time,
        "frames": {**frames_res, "frame_urls": frame_urls},
        "audio_extraction": audio_res,
        "transcription": transcription,
        "audio_analysis": audio_analysis,
        "ocr_analysis": ocr_analysis,
        "frame_ocr": frame_ocr,
        "ocr_sentiment": valid_ocr_sent,
        "warnings": warnings,
        "fusion": fusion,
        "platform": platform,
        "file_url": file_url,
    }
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO analyses (id, user_id, modality, input_text, extracted_text, sentiment, confidence,
            emotion, engagement_score, tickers, modality_results, explanation, status, created_at,
            platform, model_used, keywords, probabilities, raw_metadata)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                aid,
                user["id"],
                "video",
                file.filename,
                combined_text,
                sentiment_result.get("sentiment") if sentiment_result else None,
                sentiment_result.get("confidence") if sentiment_result else None,
                audio_emo.get("prediction") or (agg_frame_inv_emo.get("prediction") if agg_frame_inv_emo else None),
                None,
                json.dumps(tickers),
                json.dumps(modality_results),
                explanation,
                status,
                created,
                platform,
                sentiment_result.get("model_used") if sentiment_result else (audio_emo.get("model_name") if audio_emo.get("prediction") else None),
                json.dumps(merged_keywords),
                json.dumps(sentiment_result.get("probabilities", {}) if sentiment_result else {}),
                json.dumps(raw_meta),
            ),
        )
        conn.execute(
            "INSERT INTO media_uploads (id, user_id, filename, file_path, media_type, mime_type, file_size, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (uid(), user["id"], file.filename, path, "video", file.content_type, os.path.getsize(path), created),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": aid,
        "modality": "video",
        "input_text": file.filename,
        "platform": platform,
        "file_path": path,
        "file_url": file_url,
        "video_processing_status": video_processing_status,
        "video_level_sentiment_available": False,
        "video_metadata": video_metadata,
        "audio_emotion": audio_emo,
        "frame_analyses": frame_analyses,
        "aggregated_ocr_text": aggregated_ocr_text,
        "aggregated_frame_sentiment": agg_frame_fin_sent,
        "aggregated_frame_emotion": agg_frame_inv_emo,
        "transcript_analysis": transcript_analysis,
        "warnings": warnings,
        "processing_time": processing_time,
        "frames": {**{k: v for k, v in frames_res.items() if k != "frame_records"}, "frame_urls": frame_urls},
        "audio_extraction": audio_res,
        "transcription": transcription,
        "audio_analysis": audio_analysis,
        "ocr_analysis": ocr_analysis,
        "frame_ocr": frame_ocr,
        "ocr_sentiment": valid_ocr_sent,
        "transcript": transcript,
        "tickers": tickers,
        "keywords": merged_keywords,
        "sentiment": sentiment_result,
        "modality_results": modality_results,
        "fusion": fusion,
        "explanation": explanation,
        "status": status,
        "created_at": created,
    }


@app.post("/api/analyze/multimodal")
def analyze_multimodal(payload: AnalyzeTextIn, user=Depends(get_current_user)):
    """Text + Investor Emotion + reactions reported separately. For image/audio/video use dedicated endpoints."""
    if not payload.text or not payload.text.strip():
        raise HTTPException(status_code=400, detail="Enter financial text to analyze.")
    stage1 = ml_service.analyze_text_and_emoji(payload.text, payload.model_name)
    if stage1["processing_status"] == "error":
        err_msg = stage1["financial_sentiment"].get("error") or stage1["investor_emotion"].get("error") or "Analysis failed."
        raise HTTPException(status_code=400, detail=err_msg)
    text_res = stage1["_raw_sentiment"]
    eng = ml_service.engagement_score(payload.reactions or {})
    emo = ml_service.emoji_analysis(payload.text)
    modality_results = (
        [{"modality": "text", "sentiment": text_res["sentiment"], "confidence": text_res["confidence"]}]
        if not text_res.get("error")
        else []
    )
    fusion = ml_service.fuse_modalities(modality_results)
    return {
        "financial_sentiment": stage1["financial_sentiment"],
        "investor_emotion": stage1["investor_emotion"],
        "processing_status": stage1["processing_status"],
        "warnings": stage1["warnings"],
        "text": text_res,
        "engagement": eng,
        "emoji": emo,
        "fusion": fusion,
        "note": "Financial sentiment, investor emotion, and engagement remain strictly separate axes.",
    }


# ---------- History ----------
def _hydrate_analysis(row) -> dict:
    d = dict(row)
    for col, default in [
        ("tickers", []),
        ("modality_results", []),
        ("keywords", []),
        ("probabilities", {}),
        ("raw_metadata", {}),
    ]:
        raw = d.get(col)
        if isinstance(raw, str) and raw:
            try:
                d[col] = json.loads(raw)
            except Exception:
                d[col] = default
        elif raw is None:
            d[col] = default
    return d


@app.get("/api/analyses")
def list_analyses(
    user=Depends(get_current_user),
    limit: int = Query(default=100, ge=1, le=500),
    search: Optional[str] = None,
    sentiment: Optional[str] = None,
    modality: Optional[str] = None,
    ticker: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sort: str = "newest",
):
    clauses = ["user_id=?"]
    params: list = [user["id"]]
    if search and search.strip():
        q = f"%{search.strip()}%"
        clauses.append("(input_text LIKE ? OR extracted_text LIKE ? OR tickers LIKE ? OR explanation LIKE ?)")
        params.extend([q, q, q, q])
    if sentiment and sentiment != "all":
        if sentiment == "unclassified":
            clauses.append("sentiment IS NULL")
        else:
            clauses.append("sentiment=?")
            params.append(sentiment)
    if modality and modality != "all":
        clauses.append("modality=?")
        params.append(modality)
    if ticker and ticker.strip():
        clauses.append("tickers LIKE ?")
        params.append(f"%{ticker.strip().upper()}%")
    if date_from:
        clauses.append("created_at >= ?")
        params.append(date_from)
    if date_to:
        clauses.append("created_at <= ?")
        params.append(f"{date_to}T23:59:59")

    order_map = {
        "newest": "created_at DESC",
        "oldest": "created_at ASC",
        "confidence_desc": "COALESCE(confidence, -1) DESC, created_at DESC",
    }
    order_sql = order_map.get(sort, "created_at DESC")
    sql = f"SELECT * FROM analyses WHERE {' AND '.join(clauses)} ORDER BY {order_sql} LIMIT ?"
    params.append(limit)

    conn = get_conn()
    try:
        rows = conn.execute(sql, tuple(params)).fetchall()
    finally:
        conn.close()
    return [_hydrate_analysis(r) for r in rows]


@app.get("/api/analyses/{analysis_id}")
def get_analysis(analysis_id: str, user=Depends(get_current_user)):
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM analyses WHERE id=? AND user_id=?",
            (analysis_id, user["id"]),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Analysis record not found.")
    return _hydrate_analysis(row)


@app.delete("/api/analyses/{analysis_id}")
def delete_analysis(analysis_id: str, user=Depends(get_current_user)):
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id FROM analyses WHERE id=? AND user_id=?",
            (analysis_id, user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Analysis record not found.")
        conn.execute("DELETE FROM analyses WHERE id=? AND user_id=?", (analysis_id, user["id"]))
        conn.commit()
    finally:
        conn.close()
    return {"deleted": True, "id": analysis_id}


# ---------- Datasets ----------
@app.get("/api/datasets/builtin")
def builtin_datasets(response: Response):
    response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"
    eval_path = os.path.join(MODEL_DIR, "evaluation_results.json")
    info = _read_json_cached(eval_path).get("dataset_info", {})
    return [
        {
            "id": "twitter_financial_news",
            "name": "Twitter Financial News Sentiment",
            "source": "https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment",
            "license": "MIT",
            "role": "training_and_eval",
            "n": info.get("twitter_financial_news", {}).get("n", 11931),
            "class_distribution": info.get("twitter_financial_news", {}).get("dist", {}),
            "columns": ["text", "label"],
            "label_mapping": {"0": "Bearish/negative", "1": "Bullish/positive", "2": "Neutral"},
            "description": "Finance-related tweets annotated for sentiment. Main training and in-domain evaluation corpus.",
        },
        {
            "id": "financial_phrasebank",
            "name": "Financial PhraseBank (AllAgree)",
            "source": "https://huggingface.co/datasets/takala/financial_phrasebank",
            "license": "CC BY-NC-SA 3.0",
            "role": "evaluation",
            "n": info.get("financial_phrasebank", {}).get("n", 2264),
            "class_distribution": info.get("financial_phrasebank", {}).get("dist", {}),
            "columns": ["sentence", "label"],
            "label_mapping": {"positive": "positive", "negative": "negative", "neutral": "neutral"},
            "description": "Financial NEWS sentences (Malo et al. 2014). NOT social media. Cross-domain evaluation only.",
        },
    ]


@app.get("/api/datasets/preview")
def dataset_preview(
    dataset: str = "twitter_financial_news",
    limit: int = 20,
    search: Optional[str] = None,
    label: Optional[str] = None,
):
    entry = _get_dataset_cached(dataset)
    df = entry["df"]

    mask = None
    if label and label != "all":
        mask = entry["label_lower"] == label.lower()
    if search and search.strip():
        q = search.strip().lower()
        s_mask = entry["text_lower"].str.contains(q, na=False, regex=False)
        mask = s_mask if mask is None else (mask & s_mask)

    filtered = df if mask is None else df[mask]

    return {
        "dataset": dataset,
        "total": entry["total"],
        "filtered_total": int(len(filtered)),
        "class_distribution": entry["class_distribution"],
        "missing": entry["missing"],
        "duplicates": entry["duplicates"],
        "preview": filtered.head(limit).fillna("").to_dict("records"),
    }


@app.post("/api/datasets/upload")
async def upload_dataset(file: UploadFile = File(...), user=Depends(get_current_user)):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in (".csv", ".json"):
        raise HTTPException(400, "Only CSV/JSON supported for dataset upload.")
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"Dataset file exceeds {settings.max_upload_mb} MB limit.")
    try:
        import pandas as pd

        if ext == ".csv":
            df = pd.read_csv(io.BytesIO(content))
        else:
            df = pd.read_json(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(400, f"Could not parse file: {e}")
    if df.empty:
        raise HTTPException(400, "Uploaded file is empty.")
    text_col = next((c for c in df.columns if c.lower() in ("text", "sentence", "tweet", "content", "message")), df.columns[0])
    label_col = next((c for c in df.columns if c.lower() in ("label", "sentiment", "target", "class")), None)
    missing = {str(k): int(v) for k, v in df.isna().sum().to_dict().items()}
    dupes = int(df.duplicated().sum())
    did = uid()
    created = now_iso()
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO datasets (id, name, source, license, record_count, class_distribution, columns, missing_report, duplicate_count, created_at, user_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                did,
                file.filename,
                "user_upload",
                "user-provided",
                int(len(df)),
                json.dumps({str(k): int(v) for k, v in df[label_col].value_counts().to_dict().items()}) if label_col else "{}",
                json.dumps(list(df.columns)),
                json.dumps(missing),
                dupes,
                created,
                user["id"],
            ),
        )
        batch = [
            (uid(), did, str(row[text_col]), str(row[label_col]) if label_col else None, created)
            for _, row in df.head(5000).iterrows()
        ]
        conn.executemany(
            "INSERT INTO dataset_records (id, dataset_id, text, label, created_at) VALUES (?,?,?,?,?)",
            batch,
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": did,
        "name": file.filename,
        "records": int(len(df)),
        "columns": list(df.columns),
        "text_column": text_col,
        "label_column": label_col,
        "missing": missing,
        "duplicates": dupes,
        "class_distribution": {str(k): int(v) for k, v in df[label_col].value_counts().to_dict().items()} if label_col else {},
        "preview": df.head(10).fillna("").to_dict("records"),
    }


@app.get("/api/datasets/user")
def user_datasets(user=Depends(get_current_user)):
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM datasets WHERE user_id=? ORDER BY created_at DESC", (user["id"],)).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


@app.get("/api/datasets/download-processed")
def download_processed(dataset: str = "twitter_financial_news"):
    fname = "processed_twitter.csv" if dataset == "twitter_financial_news" else "processed_phrasebank.csv"
    path = os.path.join(DATA_DIR, fname)
    if not os.path.exists(path):
        raise HTTPException(404, "Processed dataset not found.")
    return FileResponse(path, filename=fname, media_type="text/csv")


def _load_central_dataset_registry() -> dict:
    backend_dir = os.path.dirname(DATA_DIR)
    reg_path = os.path.join(backend_dir, "datasets", "dataset_registry.json")
    if not os.path.exists(reg_path):
        raise HTTPException(500, "Dataset registry file missing.")
    return _read_json_cached(reg_path)


def _compute_registry_summary(datasets: list[dict]) -> dict:
    return {
        "total_catalogued": len(datasets),
        "available_locally": sum(1 for d in datasets if d.get("is_available_locally")),
        "financial_text_datasets": sum(
            1 for d in datasets
            if d.get("category") == "Financial Text" or "Financial Text" in d.get("secondary_categories", [])
        ),
        "image_sticker_gif_datasets": sum(
            1 for d in datasets if d.get("category") in ("Images & Memes", "Stickers & GIFs")
        ),
        "audio_datasets": sum(
            1 for d in datasets
            if d.get("category") == "Audio" or "Audio" in d.get("secondary_categories", [])
        ),
        "video_related_resources": sum(
            1 for d in datasets
            if d.get("category") == "Video" or "Video" in d.get("secondary_categories", [])
        ),
        "used_for_model_training": sum(1 for d in datasets if d.get("used_for_model_training")),
        "local_downloadable": sum(
            1 for d in datasets if d.get("download_type") == "local_download" and d.get("redistribution_allowed")
        ),
    }


def _sanitize_registry_item(item: dict) -> dict:
    return {k: v for k, v in item.items() if k != "download_bundle_files"}


@app.get("/api/datasets/registry")
def get_dataset_registry(response: Response):
    response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"
    reg = _load_central_dataset_registry()
    datasets = reg.get("datasets", [])
    return {
        "schema_version": reg.get("schema_version", "2.0"),
        "generated_at": reg.get("generated_at"),
        "categories": reg.get("categories", ["All"]),
        "summary": _compute_registry_summary(datasets),
        "datasets": [_sanitize_registry_item(d) for d in datasets],
    }


@app.get("/api/datasets/registry/{dataset_id}")
def get_dataset_registry_item(dataset_id: str, response: Response):
    response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"
    reg = _load_central_dataset_registry()
    for d in reg.get("datasets", []):
        if d.get("dataset_id") == dataset_id:
            return _sanitize_registry_item(d)
    raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found in registry.")


@app.get("/api/datasets/download/{dataset_id}")
def download_registered_dataset(dataset_id: str):
    """Serve license-permitted dataset bundles strictly from the audited raw/data allowlist."""
    reg = _load_central_dataset_registry()
    entry = next((d for d in reg.get("datasets", []) if d.get("dataset_id") == dataset_id), None)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")

    if not entry.get("redistribution_allowed") or entry.get("download_type") != "local_download":
        raise HTTPException(
            status_code=403,
            detail=(
                f"Local redistribution is disabled for '{entry.get('dataset_name')}' "
                f"(status: {entry.get('collection_status')}, license: {entry.get('license_name')}). "
                f"Use the official source: {entry.get('official_source_url')}"
            ),
        )

    bundle_specs = entry.get("download_bundle_files") or []
    if not bundle_specs:
        raise HTTPException(status_code=403, detail="No locally redistributable files configured for this dataset.")

    backend_dir = os.path.dirname(DATA_DIR)
    repo_root = os.path.dirname(backend_dir)
    raw_root = os.path.abspath(os.path.join(backend_dir, "datasets", "raw"))
    legacy_data_root = os.path.abspath(DATA_DIR)

    resolved: list[tuple[str, str]] = []
    for spec in bundle_specs:
        rel_p = str(spec.get("path", "")).replace("\\", "/").lstrip("/")
        arcname = os.path.basename(str(spec.get("arcname") or rel_p))
        candidate = os.path.abspath(os.path.join(repo_root, rel_p))

        # Strict containment check inside backend/datasets/raw or fallback backend/data/ for bundled datasets
        allowed_roots = [raw_root, legacy_data_root]
        if not any(os.path.commonpath([candidate, root]) == root for root in allowed_roots):
            raise HTTPException(status_code=403, detail="Requested dataset path violates safety allowlist.")

        if not os.path.exists(candidate) and dataset_id in ("twitter_financial_news", "financial_phrasebank"):
            fallback = os.path.abspath(os.path.join(legacy_data_root, arcname))
            if os.path.commonpath([fallback, legacy_data_root]) == legacy_data_root and os.path.exists(fallback):
                candidate = fallback

        if os.path.isfile(candidate):
            resolved.append((candidate, arcname))

    if not resolved:
        raise HTTPException(
            status_code=404,
            detail=f"Local files for '{dataset_id}' are not present on disk in this clone. Fetch from: {entry.get('official_source_url')}",
        )

    if len(resolved) == 1:
        fpath, fname = resolved[0]
        media_type = "application/zip" if fname.lower().endswith(".zip") else "application/octet-stream"
        return FileResponse(fpath, filename=fname, media_type=media_type)

    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fpath, fname in resolved:
            zf.write(fpath, arcname=fname)
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{dataset_id}_dataset.zip"'},
    )


# ---------- Models ----------
@app.get("/api/models/results")
def model_results(response: Response):
    response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"
    path = os.path.join(MODEL_DIR, "evaluation_results.json")
    if not os.path.exists(path):
        raise HTTPException(404, "Evaluation results not found. Run scripts/train_models.py.")
    return _read_json_cached(path)


@app.get("/api/models/info")
def model_info(response: Response):
    response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"
    path = os.path.join(MODEL_DIR, "model_info.json")
    info_data = dict(_read_json_cached(path))
    if not info_data:
        p3a_meta = os.path.join(os.path.dirname(os.path.dirname(MODEL_DIR)), "training", "models", "model_metadata.json")
        info_data = dict(_read_json_cached(p3a_meta))
    st = ml_service.get_model_status()
    info_data["best_model"] = st.get("best_model") or info_data.get("best_model", ml_service.PHASE3A_PRIMARY_NAME)
    info_data["available_models"] = st.get("available_models") or [info_data["best_model"]]
    info_data["phase3b_model"] = st.get("phase3b_model")
    info_data["phase3c_model"] = st.get("phase3c_model")
    info_data["limits"] = {
        "max_upload_mb": settings.max_upload_mb,
        "max_audio_duration_sec": ml_service.MAX_AUDIO_DURATION_SEC,
        "audio_timeout_sec": ml_service.AUDIO_PROCESS_TIMEOUT_SEC,
        "max_image_dimension_px": media_service.MAX_IMAGE_DIMENSION,
        "max_image_pixels": media_service.MAX_IMAGE_PIXELS,
        "image_timeout_sec": media_service.IMAGE_PROCESS_TIMEOUT_SEC,
        "max_video_duration_sec": media_service.MAX_VIDEO_DURATION_SEC,
        "max_video_resolution": f"{media_service.MAX_VIDEO_RESOLUTION_WIDTH}x{media_service.MAX_VIDEO_RESOLUTION_HEIGHT}",
        "video_max_frames": media_service.VIDEO_MAX_FRAMES,
        "video_min_interval_sec": media_service.VIDEO_MIN_INTERVAL_SEC,
        "video_timeout_sec": media_service.VIDEO_PROCESS_TIMEOUT_SEC,
    }
    return info_data


# ---------- Dashboard / stocks ----------
@app.get("/api/dashboard/stats")
def dashboard_stats(user=Depends(get_current_user)):
    conn = get_conn()
    try:
        analyses = conn.execute(
            "SELECT sentiment, modality, confidence, tickers FROM analyses WHERE user_id=?",
            (user["id"],),
        ).fetchall()
        uploads = conn.execute("SELECT media_type, COUNT(*) c FROM media_uploads WHERE user_id=? GROUP BY media_type", (user["id"],)).fetchall()
    finally:
        conn.close()
    from collections import Counter

    sentiments = Counter(a["sentiment"] for a in analyses if a["sentiment"])
    modalities = Counter(a["modality"] for a in analyses)
    tickers = Counter()
    confs = []
    for a in analyses:
        if a["confidence"] is not None:
            confs.append(float(a["confidence"]))
        raw_t = a["tickers"]
        if raw_t:
            try:
                for t in json.loads(raw_t):
                    tickers[t] += 1
            except Exception:
                pass
    dataset_dist = {}
    try:
        dataset_dist = _get_dataset_cached("twitter_financial_news")["class_distribution"]
    except Exception:
        pass
    return {
        "total_analyses": len(analyses),
        "average_confidence": round(sum(confs) / len(confs), 4) if confs else None,
        "sentiment_counts": dict(sentiments),
        "modality_counts": dict(modalities),
        "media_counts": {r["media_type"]: r["c"] for r in uploads},
        "top_tickers": tickers.most_common(10),
        "dataset_sentiment_distribution": dataset_dist,
        "note": "User analysis counts reflect YOUR persisted analyses. Dataset distribution is from genuine Twitter Financial News Sentiment (11,931 tweets).",
    }


@app.get("/api/stocks/{ticker}")
def stock_sentiment(ticker: str, user=Depends(get_current_user)):
    ticker = ticker.strip().upper().lstrip("$")
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM analyses WHERE user_id=? AND tickers LIKE ? ORDER BY created_at DESC",
            (user["id"], f"%{ticker}%"),
        ).fetchall()
    finally:
        conn.close()
    from collections import Counter

    hydrated = []
    for r in rows:
        item = _hydrate_analysis(r)
        if ticker in item.get("tickers", []):
            hydrated.append(item)

    sentiments = Counter(r["sentiment"] for r in hydrated if r["sentiment"])
    modalities = Counter(r["modality"] for r in hydrated)
    confs = [float(r["confidence"]) for r in hydrated if r["confidence"] is not None]

    idx = _get_twitter_stock_index()
    builtin_count = idx.get("counts", {}).get(ticker, 0)
    builtin_dist = idx.get("dist", {}).get(ticker, {})
    builtin_samples = idx.get("samples", {}).get(ticker, [])
    return {
        "ticker": ticker,
        "user_posts": len(hydrated),
        "user_sentiment": dict(sentiments),
        "user_modalities": dict(modalities),
        "average_confidence": round(sum(confs) / len(confs), 4) if confs else None,
        "builtin_dataset_posts": builtin_count,
        "builtin_sentiment": builtin_dist,
        "builtin_samples": builtin_samples,
        "related": hydrated[:30],
        "disclaimer": "Sentiment is NOT a stock-price prediction, market price feed, or financial advice.",
    }


@app.get("/api/stocks")
def list_stocks(response: Response):
    response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"
    try:
        return _get_twitter_stock_index().get("top", [])
    except Exception as e:
        raise HTTPException(500, str(e))


# ---------- Collection ----------
@app.post("/api/collection/records")
def add_collection_record(payload: CollectionIn, user=Depends(get_current_user)):
    rid = uid()
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO collection_records (id, user_id, platform, text, ticker, timestamp, media_type,
            annotator1_label, annotator2_label, final_label, notes, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                rid,
                user["id"],
                payload.platform,
                payload.text,
                payload.ticker,
                payload.timestamp,
                payload.media_type,
                payload.annotator1_label,
                payload.annotator2_label,
                payload.final_label,
                payload.notes,
                now_iso(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return {"id": rid, "status": "saved"}


@app.get("/api/collection/records")
def list_collection_records(user=Depends(get_current_user)):
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM collection_records WHERE user_id=? ORDER BY created_at DESC", (user["id"],)).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


@app.post("/api/collection/methodology")
def save_methodology(payload: MethodologyIn, user=Depends(get_current_user)):
    mid = uid()
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO collection_methodology (id, user_id, platform, method, date_range, keywords, tickers,
            sampling, inclusion, exclusion, annotation_guidelines, annotators, kappa, ethics, storage, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                mid,
                user["id"],
                payload.platform,
                payload.method,
                payload.date_range,
                payload.keywords,
                payload.tickers,
                payload.sampling,
                payload.inclusion,
                payload.exclusion,
                payload.annotation_guidelines,
                payload.annotators,
                payload.kappa,
                payload.ethics,
                payload.storage,
                now_iso(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return {"id": mid, "status": "saved"}


@app.get("/api/collection/methodology")
def get_methodology(user=Depends(get_current_user)):
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM collection_methodology WHERE user_id=? ORDER BY created_at DESC", (user["id"],)).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


@app.get("/api/collection/agreement")
def agreement(user=Depends(get_current_user)):
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT annotator1_label, annotator2_label FROM collection_records WHERE user_id=? AND annotator1_label IS NOT NULL AND annotator2_label IS NOT NULL",
            (user["id"],),
        ).fetchall()
    finally:
        conn.close()
    if len(rows) < 2:
        return {"kappa": None, "n": len(rows), "note": "Need at least 2 doubly-annotated records to compute Cohen's kappa."}
    from sklearn.metrics import cohen_kappa_score

    y1 = [r["annotator1_label"] for r in rows]
    y2 = [r["annotator2_label"] for r in rows]
    kappa = float(cohen_kappa_score(y1, y2))
    return {"kappa": round(kappa, 4), "n": len(rows), "note": "Cohen's kappa on annotator1 vs annotator2 labels."}


# ---------- Research ----------
RESEARCH_ARTICLES = [
    {
        "title": "Twitter mood predicts the stock market",
        "authors": "J. Bollen, H. Mao, X. Zeng",
        "year": 2011,
        "venue": "Journal of Computational Science",
        "dataset": "Twitter mood (OpinionFinder + Google-Profile of Mood States)",
        "modality": "Text (Twitter)",
        "methodology": "Lexicon-based mood classification aggregated to predict DJIA direction",
        "algorithms": "OpinionFinder, GPOMS",
        "metrics": "Directional accuracy (not directly comparable)",
        "findings": "Aggregated Twitter mood showed predictive signal for DJIA movements.",
        "limitations": "Mood states are general, not finance-specific; lexicon-based.",
        "differs": "Our platform uses finance-specific supervised classifiers + multimodal fusion.",
        "link": "https://doi.org/10.1016/j.jocs.2011.02.001",
        "verified": True,
    },
    {
        "title": "When is a liability not a liability? Textual analysis, dictionaries, and 10-Ks",
        "authors": "T. Loughran, B. McDonald",
        "year": 2011,
        "venue": "The Journal of Finance",
        "dataset": "10-K filings (finance lexicon)",
        "modality": "Text (financial disclosures)",
        "methodology": "Finance-specific sentiment dictionary",
        "algorithms": "Loughran-McDonald lexicon",
        "metrics": "Lexicon validation",
        "findings": "General dictionaries misclassify finance words (e.g. liability, tax).",
        "limitations": "Lexicon only; no contextual understanding.",
        "differs": "We use learned TF-IDF classifiers trained on social-media finance text.",
        "link": "https://doi.org/10.1111/j.1540-6261.2010.00395.x",
        "verified": True,
    },
    {
        "title": "FinBERT: Financial sentiment analysis with pre-trained language models",
        "authors": "D. Araci",
        "year": 2019,
        "venue": "arXiv:1908.10063",
        "dataset": "Financial PhraseBank + other finance corpora",
        "modality": "Text (financial news/phrases)",
        "methodology": "BERT pre-trained/fine-tuned on financial text",
        "algorithms": "BERT (transformer)",
        "metrics": "Accuracy / F1 (dataset-dependent)",
        "findings": "Transformer fine-tuning outperforms lexicon and classical bag-of-words on finance benchmarks.",
        "limitations": "Higher compute cost; benchmark-dependent.",
        "differs": "We benchmark classical TF-IDF models as a lightweight baseline; FinBERT is a future comparison (not bundled).",
        "link": "https://arxiv.org/abs/1908.10063",
        "verified": True,
    },
    {
        "title": "Good debt or bad debt: Detecting semantic orientations in economic texts",
        "authors": "P. Malo, A. Sinha, P. Korhonen, J. Wallenius, P. Takala",
        "year": 2014,
        "venue": "Journal of the Association for Information Science and Technology",
        "dataset": "Financial PhraseBank (4,840 sentences)",
        "modality": "Text (financial news sentences)",
        "methodology": "Human-annotated benchmark (16 annotators)",
        "algorithms": "Multiple (benchmark)",
        "metrics": "Accuracy",
        "findings": "Established a high-quality finance sentiment benchmark.",
        "limitations": "News sentences, not social media; small scale.",
        "differs": "We use PhraseBank for cross-domain evaluation, Twitter data for main training.",
        "link": "https://doi.org/10.1002/asi.23258",
        "verified": True,
    },
    {
        "title": "Attention is all you need",
        "authors": "A. Vaswani et al.",
        "year": 2017,
        "venue": "NeurIPS",
        "dataset": "General (machine translation)",
        "modality": "Text (general)",
        "methodology": "Transformer architecture",
        "algorithms": "Transformer",
        "metrics": "BLEU etc.",
        "findings": "Foundation for BERT/FinBERT.",
        "limitations": "Not finance-specific.",
        "differs": "Background only.",
        "link": "https://arxiv.org/abs/1706.03762",
        "verified": True,
    },
    {
        "title": "BERT: Pre-training of deep bidirectional transformers for language understanding",
        "authors": "J. Devlin, M.-W. Chang, K. Lee, K. Toutanova",
        "year": 2019,
        "venue": "NAACL-HLT",
        "dataset": "General corpora",
        "modality": "Text (general)",
        "methodology": "Pre-trained transformer",
        "algorithms": "BERT",
        "metrics": "GLUE etc.",
        "findings": "Contextual embeddings foundation.",
        "limitations": "Not finance-specific.",
        "differs": "Background for FinBERT comparison.",
        "link": "https://arxiv.org/abs/1810.04805",
        "verified": True,
    },
]


@app.get("/api/research/articles")
def research_articles(response: Response):
    response.headers["Cache-Control"] = "public, max-age=600, stale-while-revalidate=1200"
    return RESEARCH_ARTICLES


# ---------- Reports ----------
@app.get("/api/reports/export-csv")
def export_csv(user=Depends(get_current_user), ticker: Optional[str] = None, modality: Optional[str] = None):
    clauses = ["user_id=?"]
    params: list = [user["id"]]
    if ticker and ticker.strip():
        clauses.append("tickers LIKE ?")
        params.append(f"%{ticker.strip().upper()}%")
    if modality and modality != "all":
        clauses.append("modality=?")
        params.append(modality)

    conn = get_conn()
    try:
        rows = conn.execute(
            f"SELECT * FROM analyses WHERE {' AND '.join(clauses)} ORDER BY created_at DESC",
            tuple(params),
        ).fetchall()
    finally:
        conn.close()

    out = io.StringIO()
    w = csv.writer(out)
    w.writerow([
        "id", "modality", "model_used", "platform", "input_text", "extracted_text",
        "sentiment", "confidence", "emotion", "engagement_score", "tickers", "status", "created_at",
    ])
    for r in rows:
        d = dict(r)
        w.writerow([
            d.get("id"), d.get("modality"), d.get("model_used"), d.get("platform"),
            d.get("input_text"), d.get("extracted_text"), d.get("sentiment"), d.get("confidence"),
            d.get("emotion"), d.get("engagement_score"), d.get("tickers"), d.get("status"), d.get("created_at"),
        ])
    path = os.path.join(settings.upload_dir, f"export_{user['id']}.csv")
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        f.write(out.getvalue())
    return FileResponse(path, filename="finsentinel_analyses.csv", media_type="text/csv")


@app.post("/api/reports/generate-pdf")
def generate_pdf(payload: Optional[ReportGenerateIn] = None, user=Depends(get_current_user)):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from textwrap import wrap

    rtype = (payload.report_type if payload and payload.report_type else "summary").lower()
    ticker_filter = payload.ticker.strip().upper().lstrip("$") if payload and payload.ticker else None

    conn = get_conn()
    try:
        if ticker_filter:
            analyses = conn.execute(
                "SELECT * FROM analyses WHERE user_id=? AND tickers LIKE ? ORDER BY created_at DESC LIMIT 60",
                (user["id"], f"%{ticker_filter}%"),
            ).fetchall()
        elif rtype == "multimodal":
            analyses = conn.execute(
                "SELECT * FROM analyses WHERE user_id=? AND modality IN ('image','audio','video') ORDER BY created_at DESC LIMIT 60",
                (user["id"],),
            ).fetchall()
        else:
            analyses = conn.execute(
                "SELECT * FROM analyses WHERE user_id=? ORDER BY created_at DESC LIMIT 60",
                (user["id"],),
            ).fetchall()
    finally:
        conn.close()

    eval_path = os.path.join(MODEL_DIR, "evaluation_results.json")
    eval_data = {}
    if os.path.exists(eval_path):
        with open(eval_path, encoding="utf-8") as f:
            eval_data = json.load(f)

    rid = uid()
    path = os.path.join(settings.upload_dir, f"report_{rid}.pdf")
    c = canvas.Canvas(path, pagesize=A4)
    width, height = A4
    y = height - 50

    def ensure_space(need: int = 20):
        nonlocal y
        if y < 60 + need:
            c.showPage()
            y = height - 50

    def draw_wrapped(text: str, font="Helvetica", size=9, leading=13, indent=50, max_chars=96):
        nonlocal y
        c.setFont(font, size)
        for line in wrap(text, max_chars) or [""]:
            ensure_space(leading)
            c.drawString(indent, y, line)
            y -= leading

    title_map = {
        "summary": "FinSentinel — Financial Sentiment Analysis Summary",
        "models": "FinSentinel — Model Evaluation & Benchmark Report",
        "ticker": f"FinSentinel — Ticker Sentiment Report (${ticker_filter or 'ALL'})",
        "multimodal": "FinSentinel — Multimodal Analysis Report",
    }
    report_title = title_map.get(rtype, title_map["summary"])

    c.setFont("Helvetica-Bold", 15)
    c.drawString(50, y, report_title)
    y -= 22
    c.setFont("Helvetica", 9)
    c.drawString(50, y, f"Generated: {now_iso()} | Researcher: {user.get('full_name') or user['email']} ({user['email']})")
    y -= 14
    draw_wrapped(
        "Research Disclaimer: Sentiment analysis describes expressed opinion in analysed content. "
        "It is NOT stock-price prediction, a trading signal, or financial advice.",
        font="Helvetica-Oblique",
        size=8.5,
    )
    y -= 10

    if rtype in ("summary", "models"):
        ensure_space(40)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(50, y, "Measured Model Evaluation (Twitter Financial News, 80:20 stratified split)")
        y -= 16
        for r in eval_data.get("results", []):
            if r["dataset"] == "twitter_financial_news":
                draw_wrapped(
                    f"{r['model']}: Acc={r['accuracy']:.4f} | Macro-P={r['precision_macro']:.4f} | "
                    f"Macro-R={r['recall_macro']:.4f} | Macro-F1={r['f1_macro']:.4f} | Train={r['train_time_s']}s",
                    size=8.5,
                )
        y -= 10

    if rtype != "models":
        ensure_space(40)
        c.setFont("Helvetica-Bold", 11)
        section_label = f"Included Analyses ({len(analyses)})"
        if ticker_filter:
            section_label += f" — Ticker ${ticker_filter}"
        c.drawString(50, y, section_label)
        y -= 16
        if not analyses:
            draw_wrapped("No persisted analyses matched this report filter.", size=9)
        else:
            for a in analyses:
                conf_txt = f"{a['confidence']:.3f}" if a["confidence"] is not None else "n/a"
                sent_txt = a["sentiment"] or "unclassified"
                snippet = (a["input_text"] or a["extracted_text"] or "").replace("\n", " ").strip()
                draw_wrapped(
                    f"[{a['created_at'][:19]}] {a['modality'].upper()} | {sent_txt} (conf: {conf_txt}) — {snippet[:140]}",
                    size=8.5,
                    leading=11.5,
                )
                y -= 2

    c.save()
    created = now_iso()
    summary = f"{len(analyses)} analyses included" + (f" (${ticker_filter})" if ticker_filter else "")
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO reports (id, user_id, title, report_type, file_path, summary, created_at) VALUES (?,?,?,?,?,?,?)",
            (rid, user["id"], report_title, rtype, path, summary, created),
        )
        conn.commit()
    finally:
        conn.close()
    return FileResponse(path, filename=f"finsentinel_{rtype}_report.pdf", media_type="application/pdf")


@app.get("/api/reports/{report_id}/download")
def download_report(report_id: str, user=Depends(get_current_user)):
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM reports WHERE id=? AND user_id=?",
            (report_id, user["id"]),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = row["file_path"]
    if not path or not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Generated report file is no longer available on disk.")
    return FileResponse(path, filename=f"finsentinel_{row['report_type']}_report.pdf", media_type="application/pdf")


@app.get("/api/reports")
def list_reports(user=Depends(get_current_user)):
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM reports WHERE user_id=? ORDER BY created_at DESC", (user["id"],)).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


# Serve uploads (for previewing uploaded media in frontend)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
