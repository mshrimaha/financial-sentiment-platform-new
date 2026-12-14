# Phase 3E — Proposed Multimodal Integration Architecture

Non-invasive target architecture connecting existing FinSentinel FastAPI endpoints to isolated Phase 3A–3D processors while enforcing strict **multi-axis separation**, **honest degradation**, and **zero premature multimodal score fusion**.

---

## 1. End-to-End Architecture Diagram

```mermaid
flowchart TD
    FE["Frontend Input Layer - Next.js Analyze UI"] --> API["FastAPI Endpoints - /api/analyze/*"]
    API --> ROUTER["Backend Modality Router - offloaded via threadpool"]

    ROUTER -->|"Text branch"| P3A_CLEAN["ml_service.clean_text + URL strip"]
    ROUTER -->|"Raw text with emojis"| P3B_PREP["extract_emoji_details + no-emoji clean"]
    ROUTER -->|"Audio upload"| AUD_PREP["imageio-ffmpeg 16kHz Mono + Silence Guard"]
    ROUTER -->|"Image upload"| IMG_OCR["RapidOCR ONNX Text Extraction"]
    ROUTER -->|"Video upload"| VID_PREP["OpenCV Keyframes + imageio-ffmpeg Audio"]

    P3A_CLEAN --> M3A["Phase 3A - TF-IDF + LogReg/LinearSVC"]
    P3B_PREP --> M3B["Phase 3B - Exp C Separate Emoji LogReg"]
    AUD_PREP -->|"Non-silent WAV"| M3C["Phase 3C - 242-DSP + RBF SVM"]
    AUD_PREP -->|"STT if faster-whisper present else manual"| M3A
    IMG_OCR -->|"alpha_chars >= 3 -> ocr_text"| P3A_CLEAN
    IMG_OCR -->|"no meaningful text"| UNSUP_IMG["No Visual Sentiment Fabricated"]
    VID_PREP -->|"Frames -> OCR"| IMG_OCR
    VID_PREP -->|"Extracted non-silent WAV"| M3C

    M3A --> AXIS1["Axis 1 - Financial Sentiment (-1, 0, +1)"]
    M3B --> AXIS2["Axis 2 - Investor Emotion (12 StockEmotions)"]
    M3C --> AXIS3["Axis 3 - General Voice Emotion (6 Vocal Classes)"]
    UNSUP_IMG --> RESP["Standardized Multi-Axis Response Builder"]
    AXIS1 --> RESP
    AXIS2 --> RESP
    AXIS3 --> RESP
    RESP --> FE
```

---

## 2. Independent Modality Routing Rules

| Route | Trigger Input | Exact Upstream Processing | Target Model / Service | Output Scope Guard |
|---|---|---|---|---|
| **A. Text** | `text` non-empty | Strip URLs + `clean_text()` | Phase 3A (`best_logreg` / `best_model`) | **Financial Sentiment** (`-1/0/1`) |
| **B. Emoji** | Raw `text` (must precede `clean_text`) | `extract_emoji_details()` + `_emoji_to_token()` + `_clean_text_without_emojis()` | Phase 3B (`best_model_bundle.joblib`) | **Investor Emotion** (`12` classes; not price predictor) |
| **C. Audio** | `.wav/.mp3/.m4a/.ogg/.flac` | `preprocess_audio_to_wav()` -> `inspect_wav_audio()` non-empty check -> `extract_utterance_features()` | Phase 3C (`best_model_bundle.joblib`) | **General Voice Emotion** (`general_emotion_only=True`, `6` classes); transcript track gated on `faster-whisper` or `manual_transcript` |
| **D. Image** | `.jpg/.png/.webp/.bmp/.gif` | `ocr_image()` (`RapidOCR ONNX`); exclude ZIP junk if batching | OCR -> Route A (`Phase 3A`) **only if** `alpha_chars >= 3` | Labeled strictly `ocr_text_financial_sentiment`; direct visual sentiment = `unavailable` |
| **E. Video** | `.mp4/.mov/.webm/...` | `probe_video()` -> `extract_video_audio()` + `extract_video_frames()` | Frames -> Route D (OCR); Audio -> Route C (voice emotion) + STT if installed | Preprocessing + independent sub-axes only; native multimodal video score = `unavailable` |

---

## 3. Standardized Multi-Axis Response Contract

Instead of collapsing heterogeneous outputs into a single financial score, each analyzed sub-component emits a standardized object collected under an array (e.g., `axis_results`), while preserving legacy fields (`sentiment`, `confidence`, `emotion`, `raw_metadata`) for backward frontend/DB compatibility:

```json
{
  "request_id": "uuid",
  "overall_status": "completed | completed_with_warnings | partially_unsupported",
  "financial_sentiment": {
    "modality": "text",
    "analysis_axis": "financial_sentiment",
    "financial_sentiment_ground_truth": true,
    "general_emotion_only": false,
    "prediction": "positive",
    "prediction_id": 1,
    "confidence": 0.9493,
    "confidence_type": "predict_proba",
    "model_name": "phase3a_logreg_balanced_c2",
    "processing_status": "completed",
    "extracted_text": null,
    "warnings": [],
    "limitations": ["Bag-of-ngrams TF-IDF may miss sarcasm or complex negation."]
  },
  "investor_emotion": {
    "modality": "emoji_text",
    "analysis_axis": "investor_emotion",
    "financial_sentiment_ground_truth": false,
    "general_emotion_only": false,
    "prediction": "excitement",
    "prediction_id": "excitement",
    "confidence": 0.3295,
    "confidence_type": "predict_proba",
    "model_name": "phase3b_exp_c_separate_emoji__logreg_balanced_c1",
    "processing_status": "completed",
    "extracted_text": null,
    "warnings": [],
    "limitations": ["Measures expressed StockTwits emotion (12 classes); not a guaranteed market movement signal."]
  },
  "general_voice_emotion": {
    "modality": "audio_acoustic",
    "analysis_axis": "general_voice_emotion",
    "financial_sentiment_ground_truth": false,
    "general_emotion_only": true,
    "prediction": "angry",
    "prediction_id": "angry",
    "confidence": 0.8298,
    "confidence_type": "predict_proba",
    "model_name": "phase3c_combined_6class__svm_rbf_balanced_c2",
    "processing_status": "completed",
    "extracted_text": null,
    "warnings": ["Acoustic emotion trained on acted RAVDESS+CREMA-D speech; cross-microphone domain shift applies."],
    "limitations": ["Strictly general voice emotion; NOT financial bullish/bearish sentiment."]
  },
  "unsupported_or_blocked_subtracks": [
    {
      "modality": "audio_speech_to_text",
      "processing_status": "transcription_unavailable",
      "warnings": ["faster-whisper is not installed locally; provide manual_transcript to score spoken words."]
    }
  ]
}
```

---

## 4. Error & Unsupported-Modality Handling Rules
1. **Empty / Silent Media:** Reject `0`-byte uploads (`HTTP 400`) and digital silence (`inspect_wav_audio()['is_empty'] == True` -> `processing_status="empty_audio"`, never call Phase 3C `SVC`).
2. **No-Text Images / Meme Visuals:** When `ocr_image()` yields `< 3` alphabetic chars, return `processing_status="no_text_detected"`, `prediction=null`, and explicit limitation noting no visual meme classifier is trained.
3. **Missing Runtime Dependencies (`faster-whisper`, `torch`/`open_clip`):** Return structured status (`transcription_unavailable` / `unsupported_modality`) while allowing sibling tracks (e.g., Phase 3C vocal emotion or frame OCR) to succeed independently.
4. **Corrupt Files & Timeout Guard:** Wrap CPU-heavy OCR/FFmpeg/DSP work in `starlette.concurrency.run_in_threadpool` (with per-job frame caps `max_frames <= 8` on video OCR) so Uvicorn remains responsive and stays well below frontend `90s`/`180s` timeouts.
