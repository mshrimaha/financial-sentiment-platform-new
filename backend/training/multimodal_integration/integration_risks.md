# Phase 3E — Multimodal Integration Risks Register

Strictly read-only risk assessment separating **Verified Issues** (directly observed in code, bundles, and dry-run checks) from **Potential Risks** (expected under multi-user API or deployment conditions).

---

## 1. Incompatible Preprocessing Pipelines

- **[VERIFIED ISSUE] Emoji Destruction by `ml_service.clean_text`:**
  - `ml_service.clean_text()` runs `re.sub(r"[^a-z0-9\s]", " ", t)`, stripping all Unicode emojis.
  - Phase 3A expects `clean_text()`, whereas **Phase 3B degrades from `0.3826` to `0.2143` Macro-F1** when emojis are stripped (`Experiment B`). Passing `clean_text()` output into Phase 3B silently breaks investor emotion inference.
  - **Mitigation:** Router MUST branch from raw UTF-8 `text_original`: Phase 3A uses `clean_text()`; Phase 3B uses `extract_emoji_details()`, `_emoji_to_token()`, and `_clean_text_without_emojis()`.
- **[VERIFIED ISSUE] Phase 3B Bundle Requires External Feature Wrapper:**
  - `backend/training/investor_emotion/models/best_model_bundle.joblib` stores `featurizer` as a dict (`tfidf_text`, `tfidf_emoji`, `count_scaler`), not an `sklearn.Pipeline`. Calling `bundle["model"].predict(raw_text)` fails without `transform_for_bundle(bundle["featurizer"], df)`.
- **[VERIFIED ISSUE] Phase 3A Separate Vectorizer Artifact:**
  - `backend/training/models/best_model.joblib` (`LinearSVC`) does not include `tfidf_vectorizer.joblib` inside one pipeline. Loading one without the other fails inference.
- **[VERIFIED ISSUE] Phase 3C Audio Sample Rate & Silence Prerequisite:**
  - `extract_utterance_features()` raises `ValueError` if input WAV sample rate != `16,000 Hz`, and digital silence (like CREMA-D `1076_MTI_SAD_XX.wav`) must be rejected upstream via `inspect_wav_audio()['is_empty']`.

---

## 2. Incompatible Label Mappings & Axis Confusion

- **[VERIFIED ISSUE] Orthogonal Label Spaces Cannot Be Averaged:**
  - Phase 3A: 3-class Financial Sentiment (`-1: negative`, `0: neutral`, `1: positive`).
  - Phase 3B: 12-class Investor Emotion (`ambiguous`, `amusement`, `anger`, `anxiety`, `belief`, `confusion`, `depression`, `disgust`, `excitement`, `optimism`, `panic`, `surprise`).
  - Phase 3C: 6-class General Voice Emotion (`angry`, `disgust`, `fear`, `happy`, `neutral`, `sad`) — strictly non-financial (`general_emotion_only=True`). Plus `ravdess_8class` adds `calm` and `surprised` (`calm != neutral`).
  - Current `backend/app/main.py` merges results via `ml_service.fuse_modalities(modality_results)`. Routing Phase 3B or Phase 3C outputs into `fuse_modalities` would corrupt financial sentiment voting.
- **[VERIFIED ISSUE] Binary Ground-Truth Domain Gap (StockEmotions):**
  - Phase 3A achieves `0.7715` combined Test Macro-F1, `0.8937` on PhraseBank, and `0.7185` binary non-abstained Macro-F1 on StockEmotions (`0.4775` under strict 3-class evaluation due to zero `neutral` ground-truth labels in StockEmotions).

---

## 3. Confidence-Score Comparability Issues

- **[VERIFIED ISSUE] Uncalibrated Decision Margins vs Probabilities vs OCR Confidence:**
  - **Phase 3A `best_model.joblib` (`LinearSVC`)** has `has_predict_proba=False` (outputs signed `decision_function` margins, e.g. `[-1.0464, -1.9497, 1.2402]`), whereas **`best_logreg.joblib`** (`Test Macro-F1 = 0.7696`, only `0.0019` lower) has native `predict_proba`.
  - **Phase 3B (`12` classes, uniform chance `0.083`)** and **Phase 3C (`6` classes, uniform chance `0.167`)** produce lower absolute max-class probabilities due to higher class cardinality.
  - **Phase 3D `RapidOCR`** outputs OCR character readability confidence (`0–100`), NOT sentiment probability.
  - **Mitigation:** Report `confidence_type` alongside `confidence`, avoid cross-axis confidence thresholds/averaging, and consider preferring `best_logreg.joblib` or Platt-calibrated Phase 3A probabilities if calibrated `[0, 1]` scores are required in UI bars.

---

## 4. Missing Modality Support & False Expectations

- **[VERIFIED ISSUE] Audio & Video STT Missing in Runtime (`faster-whisper` Absent):**
  - `backend/requirements.txt` pins `faster-whisper==1.2.1`, but `import faster_whisper` fails in the active Python environment (`stt_info["available"] == False`). Voice-to-financial-sentiment (`Audio/Video -> Transcript -> Phase 3A`) works **only** when the user passes `manual_transcript`.
- **[VERIFIED ISSUE] Unlabeled Visual / Sticker / GIF / Financial Video Modalities:**
  - `coin_meme` has `0` ground-truth image sentiment labels (`1,971` tokens carry conflicting bull/bear keywords in comments); `reaction_gif` has `1` GIF; `telegram_stickers_examples` has `3` unlabeled PNGs; `ravdess_video_actor01` has `1` actor only; `fmsa_sc` requires manual Baidu download; `torch`/`open_clip` are absent.
  - **Rule:** Image support is strictly `OCR -> Phase 3A` (only meaningful for ~`20.33%` of CoinMeme images); video support is preprocessing + frame-OCR + general audio emotion only.

---

## 5. Model Loading, Concurrency & Memory Risks

- **[VERIFIED ISSUE] Legacy `backend/data/models/` Currently Empty:**
  - `ml_service.get_model_status()` returns `loaded: False` (`vectorizer.pkl not found`), causing live `/api/analyze/*` calls to fail text scoring cleanly until upgraded to load Phase 3A artifacts.
- **[VERIFIED ISSUE] Synchronous CPU Work Inside FastAPI `async def` Routes:**
  - In `backend/app/main.py`, `analyze_image`, `analyze_audio`, and `analyze_video` are declared `async def` yet call synchronous `RapidOCR`, `FFmpeg`, `OpenCV`, and `file.file.read` directly, blocking the Uvicorn event loop.
- **[POTENTIAL RISK] Video Frame OCR vs Frontend Timeout:**
  - Warm `RapidOCR` runs at `~0.94s/image` (`3.96s` cold). Scanning `12` video frames sequentially adds `~12–15s` on top of FFmpeg/OpenCV extraction (`~1.1s`), risking the `25s` JSON fetch timeout (`apiPost`) or delaying `90s`/`180s` upload routes under concurrent load.
- **[POTENTIAL RISK] Bundle RAM Bloat if Multi-Candidate Bundles Are Loaded:**
  - Combined inference-only models (`Phase 3A` `2.3 MB` + `Phase 3B` `2.6 MB` + `Phase 3C combined` `11.7 MB`) require only `~16.6 MB` disk (~`~18 MB` + ~`150 MB` ONNXRuntime RAM), well inside `15.7 GB` RAM. Loading development multi-candidate bundles (`ravdess_8class_bundle.joblib` `30.4 MB`) unnecessarily increases memory overhead.

---

## 6. Duplicate Processing, Leakage & API Compatibility Risks

- **[VERIFIED ISSUE] `comments` vs Image Leakage / ZIP Junk (`__MACOSX`, `copy_.DS_Store`):**
  - Any bulk image ingestion reading ZIPs must filter `__MACOSX/._*` (`3,596` entries) and `*.DS_Store` (`2` entries), and group by `sha256`/`dhash` (`862` exact excess duplicates in CoinMeme).
- **[POTENTIAL RISK] Repeated Text Normalization & Temp File Cleanup:**
  - Current `/api/analyze/video` calls `ml_service.predict_sentiment` separately on audio transcript, OCR text, and combined text, duplicating TF-IDF vectorization unless batched or unified cleanly; `/api/analyze/audio` deletes `temp_wav_path` in `finally:` cleanly, which should be preserved for any new audio emotion hook.
- **[VERIFIED ISSUE] Existing Frontend/DB Contract Expectations:**
  - `backend/app/database.py` stores `analyses(sentiment, confidence, emotion, modality_results, raw_metadata)` and existing `frontend/app/analyze/page.tsx` expects top-level `sentiment`, `confidence`, `fusion`, and `modality_results`. Adding Phase 3B/3C outputs must be **additive** (using `emotion`, structured sub-objects, and `raw_metadata`) rather than breaking existing fields returned to React components.
- **[POTENTIAL RISK] Serialization Drift (`scikit-learn 1.5.2`, `joblib 1.6.0`):**
  - Unpinned `joblib` in `backend/requirements.txt` and `sklearn` upgrades could trigger pickle load warnings/incompatibilities if environments drift without strict locks.
