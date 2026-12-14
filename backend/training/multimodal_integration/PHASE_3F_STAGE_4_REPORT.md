# PHASE_3F_STAGE_4_REPORT.md — Controlled Video Preprocessing & Multimodal Integration

**Completed:** 2026-12-13  
**Scope:** Stage 4 integration of bounded video validation, controlled keyframe extraction, per-frame **RapidOCR** + deduplicated **Phase 3A/3B** text & emoji inference, **FFmpeg** audio extraction + **Phase 3C** general voice emotion, explicit STT gating (`transcription_unavailable` when local Whisper is absent), optional `manual_transcript` routing, and Video UI presentation in [`/api/analyze/video`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/app/main.py) and [`frontend/app/analyze/page.tsx`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/frontend/app/analyze/page.tsx).  
**Non-Modification & Domain Guarantee:** No direct trained video sentiment classifier was created or fabricated (`video_level_sentiment_available=false`), general voice emotion and frame-OCR financial text sentiment are never fused into a unified score, no packages or Whisper weights were downloaded, Stages 1–3 remain functional, and all Phase 3A–3D training artifacts and datasets remain byte-for-byte unchanged.

---

## 1. Architecture & Pipeline

1. **Video Container, Duration & Resolution Validation ([`media_service.probe_video()`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/app/services/media_service.py)):**
   - Rejects empty (`0`-byte), unsupported extension, oversized (`> 50 MB`, `HTTP 413`), corrupted (`corrupted_video` -> `HTTP 400`), excessive-duration (`> 180.0s` -> `HTTP 400`), and excessive-resolution (`> 3840x2160` 4K UHD -> `HTTP 400`) uploads before heavy frame/audio work runs.
   - Extracts container metadata (`has_video_track`, `has_audio_track`, `duration_sec`, `width`, `height`) using the bundled `imageio-ffmpeg` binary (`ffmpeg-win-x86_64-v7.1.exe`) with PyAV fallback.
2. **Controlled Keyframe Extraction ([`media_service.extract_video_frames()`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/app/services/media_service.py)):**
   - Enforces `VIDEO_MIN_INTERVAL_SEC = 1.0`, `VIDEO_MAX_FRAMES = 8`, and `VIDEO_MAX_FRAME_DIM = 1280` px (downscaling larger frames while preserving aspect ratio).
   - Computes exact frame timestamps (`round(idx / fps, 3)`) and skips near-identical consecutive candidate keyframes (`48x48` grayscale MAE `< 2.5`), tracking `duplicates_skipped`.
3. **Per-Frame RapidOCR + Deduplicated Stage 1 Text/Emoji Analysis ([`_process_video_upload_sync()`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/app/main.py)):**
   - Runs `media_service.ocr_image()` per extracted frame, preserving per-frame `timestamp_sec`, `average_confidence`, `text_regions`, `frame_url`, and provenance (`video_frame_<idx>_t<ts>s`).
   - Deduplicates identical normalized OCR strings via `seen_norm_texts` so repeated static titles/overlays are not re-scored or double-counted in `aggregated_ocr_text`, `aggregated_frame_sentiment` (Phase 3A), or `aggregated_frame_emotion` (Phase 3B).
4. **Audio Extraction -> Stage 2 Phase 3C Voice Emotion & STT Gating ([`main.py`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/app/main.py)):**
   - Extracts 16 kHz mono PCM WAV via `media_service.extract_video_audio()` into a temporary file, runs `ml_service.predict_audio_emotion(..., max_duration_sec=180.0)` when valid audio is present, and always removes `tmp_audio_*.wav` in `finally`.
   - Returns `audio_emotion.status = "audio_unavailable"` when `has_audio_track=False` (or `"empty_audio"` when a container muxes a digital-silence track such as RAVDESS `02-*`), without failing the remaining frame pipeline.
   - Keeps automatic STT disabled with `transcript_analysis.status = "transcription_unavailable"` when `faster-whisper` / `openai-whisper` are absent, while routing optional `manual_transcript` cleanly through `ml_service.analyze_text_and_emoji()`.
5. **Async Offloading & Timeout:**
   - `/api/analyze/video` offloads `_process_video_upload_sync` via `starlette.concurrency.run_in_threadpool` wrapped in `asyncio.wait_for(..., timeout=VIDEO_PROCESS_TIMEOUT_SEC)` (`60.0s`, returning `HTTP 504` on timeout and cleaning uploaded/frame temp files on rejection or timeout).

---

## 2. Files Modified & Created

| File | Change Type | Purpose |
|---|---|---|
| [`backend/app/services/media_service.py`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/app/services/media_service.py) | Modified | Add `MAX_VIDEO_DURATION_SEC=180.0`, `MAX_VIDEO_RESOLUTION_WIDTH=3840`, `MAX_VIDEO_RESOLUTION_HEIGHT=2160`, `VIDEO_MAX_FRAMES=8`, `VIDEO_MIN_INTERVAL_SEC=1.0`, `VIDEO_MAX_FRAME_DIM=1280`, `VIDEO_PROCESS_TIMEOUT_SEC=60.0`; `_parse_ffmpeg_resolution()` in `probe_video()`; bounded sampling, downscaling, visual deduplication (`MAE < 2.5`), and timestamped `frame_records` in `extract_video_frames()`. |
| [`backend/app/main.py`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/app/main.py) | Modified | Add `_process_video_upload_sync()` and update `POST /api/analyze/video` with threadpool offload, `60s` timeout, `video_level_sentiment_available=False`, strictly separated `audio_emotion`, `frame_analyses`, `aggregated_ocr_text`, `aggregated_frame_sentiment`, `aggregated_frame_emotion`, `transcript_analysis`, `warnings`, `processing_time`, and video limits in `/api/models/info`. |
| [`frontend/app/analyze/page.tsx`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/frontend/app/analyze/page.tsx) | Modified | Update Video tab hint (`Max 180s · Max 4K`), render Video Metadata & Preview (`<video controls>`, duration, resolution, sampled frames, audio/STT status), Sampled Frames & Per-Frame OCR gallery (`Frame #i · t=Xs`, `average_confidence`, `text_regions`, dup badge, 3A/3B badges), Aggregated Frame OCR Analysis, shared Phase 3C General Voice Emotion card, and optional manual-transcript Investor Emotion readout. |
| [`backend/training/multimodal_integration/PHASE_3F_STAGE_4_REPORT.md`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/training/multimodal_integration/PHASE_3F_STAGE_4_REPORT.md) | Created | Stage 4 documentation, limits, live API payload, standalone model parity, regression checks, latency measurements, honest frontend toolchain limitation, and artifact SHA-256 verification. |

---

## 3. Supported Video Formats & Resource Limits

- **Supported Formats (`ALLOWED_VIDEO`):** `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`, `.m4v`, `.wmv`, `.flv` (verified locally via bundled `imageio-ffmpeg 0.6.0` + `cv2 4.10.0`; unsupported extensions rejected `HTTP 400`).
- **Maximum Upload Size:** `50 MB` (`settings.max_upload_mb` -> `HTTP 413`).
- **Maximum Video Duration:** `180.0s` (`MAX_VIDEO_DURATION_SEC` -> `HTTP 400`).
- **Maximum Video Resolution:** `3840 x 2160` (`MAX_VIDEO_RESOLUTION_WIDTH x MAX_VIDEO_RESOLUTION_HEIGHT` -> `HTTP 400`).
- **Frame Extraction Bounds:** max `8` frames (`VIDEO_MAX_FRAMES`), min interval `1.0s` (`VIDEO_MIN_INTERVAL_SEC`), max side `1280` px (`VIDEO_MAX_FRAME_DIM`), consecutive visual duplicate skip threshold `48x48` grayscale MAE `< 2.5`.
- **Processing Timeout:** `60.0s` (`VIDEO_PROCESS_TIMEOUT_SEC` -> `HTTP 504` + cleanup of uploaded video and frame directory).

---

## 4. Verified Live API Response Example (`POST /api/analyze/video`)

Measured on warm CPU run using `av_text_warm.mp4` (`2.25s`, `640x360`, 3 text/blank slides muxed with `CREMA-D 1001_DFA_ANG_XX.wav`, `manual_transcript` omitted):

```json
{
  "video_processing_status": "partial_success",
  "video_level_sentiment_available": false,
  "video_metadata": {
    "filename": "av_text_warm.mp4",
    "duration_sec": 2.25,
    "width": 640,
    "height": 360,
    "fps": 4.0,
    "total_frames": 9,
    "frames_extracted": 2,
    "duplicates_skipped": 1,
    "has_video_track": true,
    "has_audio_track": true
  },
  "audio_emotion": {
    "prediction": "happy",
    "confidence": 0.4995,
    "confidence_type": "predict_proba",
    "probabilities": {
      "happy": 0.4995,
      "angry": 0.3002,
      "fear": 0.1025,
      "disgust": 0.0522,
      "sad": 0.0314,
      "neutral": 0.0142
    },
    "model_name": "phase3c_combined_6class__svm_rbf_balanced_c2",
    "sample_rate": 16000,
    "channels": 1,
    "duration_sec": 2.3,
    "rms": 0.063978,
    "general_emotion_only": true,
    "financial_sentiment_ground_truth": false,
    "limitation": "General voice emotion trained on acted RAVDESS + CREMA-D speech; NOT financial sentiment.",
    "status": "completed"
  },
  "frame_analyses": [
    {
      "frame_index": 0,
      "timestamp_sec": 0.0,
      "frame_url": "/uploads/frames/265c70b4-2dad-4a46-8813-893181f1b7bd/frame_00.jpg",
      "width": 640,
      "height": 360,
      "ocr": {
        "status": "completed",
        "engine": "rapidocr-onnx",
        "extracted_text": "NVDA surges on beat Strongbullishoutlook",
        "average_confidence": 96.99,
        "text_regions": 2,
        "reason": null
      },
      "counted_in_aggregation": true,
      "duplicate_of_timestamp_sec": null,
      "financial_sentiment_pred": "positive",
      "investor_emotion_pred": "optimism"
    },
    {
      "frame_index": 1,
      "timestamp_sec": 2.0,
      "frame_url": "/uploads/frames/265c70b4-2dad-4a46-8813-893181f1b7bd/frame_01.jpg",
      "width": 640,
      "height": 360,
      "ocr": {
        "status": "completed",
        "engine": "rapidocr-onnx",
        "extracted_text": "Appleraised guidance Operatingprofitup18%",
        "average_confidence": 98.63,
        "text_regions": 2,
        "reason": null
      },
      "counted_in_aggregation": true,
      "duplicate_of_timestamp_sec": null,
      "financial_sentiment_pred": "positive",
      "investor_emotion_pred": "optimism"
    }
  ],
  "aggregated_ocr_text": "NVDA surges on beat Strongbullishoutlook Appleraised guidance Operatingprofitup18%",
  "aggregated_frame_sentiment": {
    "prediction": "positive",
    "label": "bullish (positive)",
    "confidence": null,
    "model_name": "phase3a_linsvm_balanced_c1",
    "provenance": "aggregated_unique_frame_ocr"
  },
  "aggregated_frame_emotion": {
    "prediction": "optimism",
    "confidence": 0.2554,
    "model_name": "exp_c_separate_emoji__logreg_balanced_c1",
    "provenance": "aggregated_unique_frame_ocr"
  },
  "transcript_analysis": {
    "status": "transcription_unavailable",
    "engine": null,
    "transcript": "",
    "financial_sentiment": null,
    "investor_emotion": null,
    "warnings": []
  },
  "processing_time": 2.388,
  "warnings": [
    "No direct trained video sentiment classifier exists; frame OCR text sentiment, investor emotion, and voice emotion remain strictly separate.",
    "Audio emotion reflects general acted speech expression (RAVDESS+CREMA-D), NOT financial sentiment.",
    "No local Whisper speech-to-text package installed. Install faster-whisper (pip install faster-whisper) or openai-whisper (pip install openai-whisper).",
    "phase3a_linsvm_balanced_c1 outputs uncalibrated LinearSVC margins (no probability score fabricated).",
    "Input contains no Unicode emojis; Phase 3B performance drops substantially on emoji-free text (Macro-F1 0.2143 vs 0.3826 with emojis)."
  ]
}
```

---

## 5. Model Parity, Latency & Regression Results

All automated checks ran against the live FastAPI ASGI application (`_AsgiClient`) backed by isolated temporary SQLite databases (`test_s*.db`) and isolated upload directories.

| Test Case / Check | Result | Verified Behaviour / Parity |
|---|---|---|
| AV financial-slide MP4 (`av_text.mp4` / `av_text_warm.mp4`) | PASS | `video_level_sentiment_available=False`; extracted `2` unique frames (`duplicates_skipped=1`); `audio_emotion` excluded from `fusion.contributors`. |
| Standalone Phase 3C parity on extracted WAV | PASS | `audio_emotion.prediction` (`"happy"`) matches direct `extract_utterance_features()` + `best_model_bundle.joblib` inference identically. |
| Standalone RapidOCR + Phase 3A/3B parity on `frame_00.jpg` | PASS | Extracted frame OCR string matches direct `RapidOCR()(frame_00.jpg)` output identically; `aggregated_frame_sentiment == "positive"`. |
| Real RAVDESS AV MP4 (`01-01-05-02-01-01-01.mp4`) + `manual_transcript` | PASS | Audio emotion predicted cleanly, `aggregated_ocr_text == ""` (`no_text_detected`), `transcript_analysis.status == "manual"`, `financial_sentiment == "negative"`. |
| RAVDESS `02-*` container (`02-01-01-01-01-01-01.mp4`, silent audio track) | PASS | Muxed digital-silence stream (`rms=0.0`) classified safely as `audio_emotion.status == "empty_audio"` (`prediction=None`); frames extracted cleanly. |
| True streamless video (`no_audio_track.avi`, zero audio stream) | PASS | Returned `audio_emotion.status == "audio_unavailable"` (`prediction=None`) while completing frame extraction (`>= 1` frame). |
| Corrupt MP4, unsupported `.txt`, empty `0 B`, oversized upload | PASS | Corrupt / unsupported / empty rejected with `HTTP 400`; oversize (`max_upload_mb=0`) rejected with `HTTP 413`. |
| Excessive duration & resolution guards | PASS | Exceeding `MAX_VIDEO_DURATION_SEC` (`1.0s` override -> `HTTP 400`) and `3900x64` (`> 3840` width -> `HTTP 400`) rejected cleanly before full decoding. |
| Frame sampling cap (`11s` synthetic AVI) | PASS | `frames_extracted <= 8` (`VIDEO_MAX_FRAMES`). |
| Partial failures & temp-file cleanup | PASS | Simulated OCR crash still returns audio emotion; simulated FFmpeg audio failure or missing Phase 3C bundle still returns frame OCR sentiment; zero leftover `tmp_audio_*.wav` files. |
| Stage 3 Image OCR regression (`test_phase3f_stage3.py`) | PASS | CoinMeme OCR (`96.62%`, 9 regions), no-text image, bomb/corrupt/oversize rejection, OCR parity (`cold=3689.69ms`, `warm=2088.39ms`). |
| Stage 2 Audio Emotion regression (`test_phase3f_stage2.py`) | PASS | RAVDESS + CREMA-D parity (`max diff=0.0`), silence/size/duration guards, manual transcript (`cold=241.35ms`, `warm=7.46–8.61ms`). |
| Stage 1 Text + Emoji regression (`test_phase3f.py`) | PASS | Phase 3A + 3B parity (`5` cases, `max diff=0.0`), missing-artifact resilience, `/api/analyze/text` & `/api/analyze/multimodal` routes. |

### Cold vs. Warm End-to-End Video Latency (CPU)

- **Cold request** (RapidOCR uninitialized, ML bundles freshly loaded): **`4.15s`** total API round-trip (`av_text.mp4`, `2.25s` video).
- **Warm request** (cached RapidOCR + in-memory joblib bundles): **`2.405s`** total API round-trip (`av_text_warm.mp4`; `2.388s` server `_process_video_upload_sync` processing time).

---

## 6. Known Limitations & Honest Frontend Verification Status

1. **No Direct Video Sentiment Model:** FinSentinel has no trained spatiotemporal video sentiment classifier; `video_level_sentiment_available` is explicitly `false`, and spoken-tone emotion (`audio_emotion`), visible text (`frame_analyses` / `aggregated_frame_*`), and optional `manual_transcript` outputs are never merged into a single score.
2. **Speech-to-Text Unavailable Locally:** Neither `faster-whisper` nor `openai-whisper` is installed in the Python environment, so automatic speech transcription reports `status: "transcription_unavailable"` unless `manual_transcript` is provided.
3. **RAVDESS `02-*` Stream Note:** RAVDESS "video-only" `.mp4` files (`02-*`) contain a valid AAC/audio stream carrying digital silence (`rms = 0.0`), so they report `empty_audio` rather than `audio_unavailable`, whereas containers without any audio stream report `audio_unavailable`.
4. **Frontend Build Toolchain Limitation:** `frontend/node_modules` is absent in this offline environment (and no packages were installed per project constraints), so Next.js TypeScript compilation (`tsc` / `next build`) and browser E2E rendering could **not** be executed. The TSX changes in [`frontend/app/analyze/page.tsx`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/frontend/app/analyze/page.tsx) were inspected by source review for brace/tag balance and response-key compatibility only.

---

## 7. Phase 3A–3D Artifact Integrity Verification

Verified via SHA-256 16-char prefixes inside `test_phase3f_stage4.py` (`PHASE 3A-3D ARTIFACT IMMUTABILITY PASS`) after all Stage 4 code edits and test runs:

| Artifact | Verified Prefix (SHA-256) | Status |
|---|---|---|
| `backend/training/models/best_model.joblib` (3A LinearSVC) | `d1d7f11654d3a35c` | Unchanged |
| `backend/training/models/best_logreg.joblib` (3A LogReg) | `4410658cd2a098a8` | Unchanged |
| `backend/training/models/tfidf_vectorizer.joblib` (3A TF-IDF) | `1c1d6bbdf8014fe1` | Unchanged |
| `backend/training/models/model_metadata.json` (3A metadata) | `6199b7b2ab7aee22` | Unchanged |
| `backend/training/investor_emotion/models/best_model_bundle.joblib` (3B) | `74fd42e65bdc2c86` | Unchanged |
| `backend/training/investor_emotion/models/model_metadata.json` (3B) | `2d41308d817cf3d3` | Unchanged |
| `backend/training/audio_emotion/models/best_model_bundle.joblib` (3C) | `60efdfdef6e263ba` | Unchanged |
| `backend/training/audio_emotion/models/model_metadata.json` (3C) | `374bd0a3184f0955` | Unchanged |
| `backend/training/image_analysis/reports/PHASE_3D_IMAGE_ANALYSIS_REPORT.md` | `d854c75c16aa85e3` | Unchanged |
| `backend/training/image_analysis/reports/annotation_sample_120.csv` | `c0b5c035c893d8eb` | Unchanged |
