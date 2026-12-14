# DATASET_AUDIT.md — FinSentinel Dataset & Modality Audit

**Project:** FinSentinel — Multimodal Financial Social Media Analytics Platform  
**Repository:** `https://github.com/mshrimaha/financial-sentiment-platform-new`  
**Audit Scope:** Full read-only inspection of existing files, datasets, models, backend APIs, database schemas, and frontend pages. No existing source code, datasets, or trained model artifacts were modified.

---

## 1. Executive Summary: Verified vs. Unknown / Missing

### Verified in Current Workspace
- **Text datasets present on disk (`backend/data/`):**
  1. `sent_train.csv` (9,543 rows) and `sent_valid.csv` (2,388 rows) — combined into `processed_twitter.csv` (11,931 rows).
  2. `FinancialPhraseBank-v1.0.zip` (containing 4 agreement splits: `Sentences_50Agree.txt`, `Sentences_66Agree.txt`, `Sentences_75Agree.txt`, `Sentences_AllAgree.txt`) and `processed_phrasebank.csv` (2,264 rows from `Sentences_AllAgree.txt`).
- **Model evaluation metadata present (`backend/data/models/`):**
  - `evaluation_results.json` and `model_info.json` are present and document real scikit-learn training runs on the two text corpora above.
- **Independently trained models:**
  - **Text only** (4 classical TF-IDF classifiers: Multinomial Naive Bayes, Logistic Regression, Linear SVM, Random Forest).
  - **No other modality** (emoji, reactions, stickers/GIFs, images, audio, or video) has an independently trained model in this repository. Non-text pipelines either compute heuristics/metadata or extract text (via OCR or speech-to-text) and reuse the tweet-trained text classifier.

### Missing or Unknown in Current Workspace
- **Serialized `.pkl` model binaries are absent:** `vectorizer.pkl`, `best_model.pkl`, and `all_models.pkl` are ignored by `.gitignore` (`backend/data/models/*.pkl`) and do **not** exist in the current workspace clone. Running the backend right now will report `models_loaded: false` until `scripts/train_models.py` is executed.
- **Unzipped PhraseBank folder is absent:** `backend/data/phrasebank_raw/` is ignored by `.gitignore` and does **not** exist in the workspace. Note that `scripts/train_models.py` reads `backend/data/phrasebank_raw/FinancialPhraseBank-v1.0/Sentences_AllAgree.txt` directly without unzipping `FinancialPhraseBank-v1.0.zip`.
- **Original download session provenance (Google Arena):** The exact date/timestamp, download script, or Google Arena session logs used to originally fetch `sent_train.csv`, `sent_valid.csv`, and `FinancialPhraseBank-v1.0.zip` are **not** stored in the repository (only the upstream Hugging Face source URLs and licenses are documented).
- **Non-text datasets:** No image/meme/chart dataset, sticker/GIF dataset, audio/speech dataset, video dataset, or aligned multimodal financial social-media dataset exists in the repository. `CMU-MOSEI` and `RAVDESS` are referenced in documentation/UI only and are not bundled.
- **Live social-media collection:** No X/Twitter, Reddit, StockTwits, or YouTube API ingestion pipeline exists; collection is manual/upload-only.

---

## 2. Existing Datasets Inventory

### 2.1 Twitter Financial News Sentiment (Bundled & Used for Training)

| Attribute | Verified Value |
|---|---|
| **Dataset Name** | Twitter Financial News Sentiment |
| **Documented Source** | `https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment` (documented in `README.md`, `docs/methodology.md`, `scripts/train_models.py`, `backend/app/main.py`, `evaluation_results.json`) |
| **License** | MIT (documented in `README.md`, `docs/methodology.md`, `evaluation_results.json`) |
| **Local Download / Storage Location** | `backend/data/sent_train.csv` (868,584 bytes), `backend/data/sent_valid.csv` (219,865 bytes), `backend/data/processed_twitter.csv` (2,305,206 bytes) |
| **Original Download Provenance** | Downloaded externally during earlier Google Arena development; exact download script/timestamp **unknown** (not recorded in repo) |
| **Number of Samples (Verified)** | **11,931** total (`sent_train.csv`: 9,543; `sent_valid.csv`: 2,388; `processed_twitter.csv`: 11,931). *Note: `scripts/train_models.py` concatenates train+valid (11,931) and re-splits 80:20 into 9,544 train / 2,387 test.* |
| **Dataset Format** | Raw: CSV (`text`, `label`). Processed: CSV (`text`, `text_clean`, `label_str`, `source`). Note: 7 rows in `processed_twitter.csv` have `NaN`/empty `text_clean` after regex cleaning. |
| **Available Sentiment Labels** | Raw integer labels: `0` = Bearish (`negative`), `1` = Bullish (`positive`), `2` = Neutral (`neutral`). Combined distribution: **neutral: 7,744 (64.91%)**, **positive: 2,398 (20.10%)**, **negative: 1,789 (14.99%)**. (`sent_train.csv`: `{2: 6178, 1: 1923, 0: 1442}`; `sent_valid.csv`: `{2: 1566, 1: 475, 0: 347}`). |
| **Modality** | Text (short financial tweets / market news snippets with `$TICKER` cashtags and URLs) |
| **Existing Model Using Dataset** | Multinomial Naive Bayes, Logistic Regression, Linear SVM (`LinearSVC`), Random Forest (all trained via `scripts/train_models.py`; Linear SVM selected as `best_model` in `model_info.json`). |

### 2.2 Financial PhraseBank v1.0 (Bundled; `Sentences_AllAgree` Used for Evaluation)

| Attribute | Verified Value |
|---|---|
| **Dataset Name** | Financial PhraseBank v1.0 (Malo et al., 2014) |
| **Documented Source** | `https://huggingface.co/datasets/takala/financial_phrasebank` (original archive `FinancialPhraseBank-v1.0.zip` downloaded from HF file listing, per `docs/methodology.md` §10.2) |
| **License** | CC BY-NC-SA 3.0 (verified inside `FinancialPhraseBank-v1.0/License.txt` inside the ZIP) |
| **Local Download / Storage Location** | `backend/data/FinancialPhraseBank-v1.0.zip` (681,890 bytes); `backend/data/processed_phrasebank.csv` (614,731 bytes). Extracted folder `backend/data/phrasebank_raw/` is **missing** (gitignored). |
| **Original Download Provenance** | Downloaded externally during earlier development; exact download script/timestamp **unknown** |
| **Number of Samples (Verified)** | In ZIP: `Sentences_AllAgree.txt` (**2,264** lines), `Sentences_75Agree.txt` (**3,453** lines), `Sentences_66Agree.txt` (**4,217** lines), `Sentences_50Agree.txt` (**4,846** lines). **Only `Sentences_AllAgree.txt` (2,264 rows)** is processed into `processed_phrasebank.csv` and used in evaluation (`1,811` train / `453` test). The other 3 agreement files (`50%`, `66%`, `75%`) are **unused**. |
| **Dataset Format** | Raw in ZIP: `@`-delimited UTF-8/plain text (`sentence@sentiment`), plus `README.txt` and `License.txt`. Processed: CSV (`text`, `text_clean`, `label_str`, `source`). |
| **Available Sentiment Labels** | `positive`, `negative`, `neutral`. Distribution in `processed_phrasebank.csv` (`Sentences_AllAgree`): **neutral: 1,391 (61.44%)**, **positive: 570 (25.18%)**, **negative: 303 (13.38%)**. |
| **Modality** | Text (formal financial news sentences — **not** social media posts) |
| **Existing Model Using Dataset** | Evaluated with all 4 classical TF-IDF models (in-domain 80:20 split on PhraseBank) and Logistic Regression cross-domain experiments (`Twitter → PhraseBank` and `PhraseBank → Twitter`). **Not** used for the production `best_model.pkl` inference model. |

### 2.3 Referenced-Only Corpora (NOT Bundled, NOT Downloaded, NOT Used in Training)

| Dataset Name | Documented Source | License | Local Status | Sample Count | Modality | Model Using It |
|---|---|---|---|---|---|---|
| **CMU-MOSEI** (via CMU Multimodal SDK) | `https://github.com/A2Zadeh/CMU-MultimodalSDK` | See upstream repo (not verified locally) | **Not bundled / not downloaded** | **Unknown locally** (not present in workspace) | Language + Visual + Acoustic (general emotion/sentiment) | **None** (referenced as future/conceptual architecture only) |
| **RAVDESS** | `https://zenodo.org/records/1188976` | CC BY-NC-SA 4.0 (per `README.md`) | **Not bundled / not downloaded** | **Unknown locally** (not present in workspace) | Acted emotional speech audio/video (general emotion) | **None** (referenced as future audio-emotion extension only) |

### 2.4 User-Uploaded & Primary-Collection Datasets (Runtime SQLite Only)

- **User dataset uploads (`/api/datasets/upload`):** Stored dynamically in SQLite (`datasets` and `dataset_records` tables, capped at first 5,000 rows inserted into `dataset_records`), tagged `source="user_upload"`, `license="user-provided"`. No pre-existing local SQLite database (`backend/financial_platform.db`) exists in the repo.
- **Primary collection records (`/api/collection/records`):** Stored dynamically in SQLite (`collection_records` table) with dual-annotator labels (`annotator1_label`, `annotator2_label`, `final_label`) and live Cohen's κ computation. Neither uploaded datasets nor primary collection records trigger model retraining.

---

## 3. Modality Capability Matrix (Trained Models vs. Preprocessing / Extraction Only)

| Modality | Independently Trained Model? | Current Implementation in Codebase |
|---|---|---|
| **Text** | **Yes** (4 classical scikit-learn models; TF-IDF) | `scripts/train_models.py` + `ml_service.predict_sentiment()`: regex cleaning (`$AAPL → ticker_aapl`), TF-IDF (1–2 grams, `min_df=2`, `max_features=20000`, `sublinear_tf=True`), MultinomialNB / LogisticRegression / LinearSVC / RandomForest. No FinBERT/transformer model. |
| **Emoji** | **No** | `ml_service.emoji_analysis()`: static 19-emoji lookup dict (`EMOJI_SENTIMENT_HINT`). Excluded from TF-IDF and sentiment fusion; reported as emotion hint only. |
| **Reactions** | **No** | `ml_service.engagement_score()`: log-scaled weighted reaction sum (`0–100`) and static emotion bucket grouping. Excluded from sentiment fusion. |
| **Stickers & GIFs** | **No** | **No dedicated endpoint or model.** `.gif` and `.webp` are permitted in `ALLOWED_IMAGE` on `/api/analyze/image`, which runs single-frame Pillow stats + OCR only. Multi-frame GIF parsing does not exist; textless stickers/GIFs return `sentiment: null` (`Unclassified`). |
| **Images (Charts / Memes / Screenshots)** | **No** (text-model reuse via OCR) | `media_service.analyze_image_basic()` (Pillow size/format/mean RGB/brightness) + `media_service.ocr_image()` (RapidOCR ONNX or Tesseract). Extracted text is passed to the **tweet-trained TF-IDF text model** (`image_ocr_text`). No CNN/ViT/CLIP visual classifier. |
| **Audio / Voice** | **No** (text-model reuse via STT) | `media_service.preprocess_audio_to_wav()` (FFmpeg/`imageio-ffmpeg` → 16 kHz mono WAV + RMS/peak silence check) + `transcribe_audio()` (`openai-whisper` or `faster-whisper` or `manual_transcript`). Transcript is passed to the **tweet-trained TF-IDF text model** (`audio_transcript`). No acoustic/vocal emotion model. |
| **Video / Reels** | **No** (text-model reuse via OCR + STT) | `media_service.probe_video()` + `extract_video_frames()` (OpenCV adaptive sampling + near-duplicate frame skipping) + `ocr_video_frames()` + `extract_video_audio()` + `transcribe_audio()`. Produces `video_transcript` and `video_ocr`, both classified by the **tweet-trained TF-IDF text model** and fused. No video action/visual model. |
| **Multimodal Fusion** | **No** (rule-based late fusion) | `ml_service.fuse_modalities()`: fixed heuristic weights (`text: 0.5`, `image_ocr_text: 0.3`, `audio_transcript: 0.3`, `video_transcript: 0.3`, `video_ocr: 0.2`) × model confidence. Missing/failed modalities are ignored (never imputed neutral). No learned meta-classifier or cross-modal attention. |

---

## 4. Missing Datasets & Functionality Gaps

### 4.1 Missing Datasets
1. **Fresh, live financial social-media corpora (2024–2026+):** Current text models are trained only on `zeroshot/twitter-financial-news-sentiment` (11,931 tweets), which is heavily neutral-skewed (64.9%) and skewed toward financial news headlines with cashtags rather than broader retail discourse on Reddit (`r/wallstreetbets`, `r/stocks`, `r/investing`), StockTwits, YouTube comments, or modern X/Twitter posts.
2. **Unused PhraseBank splits:** `Sentences_50Agree.txt` (4,846), `Sentences_66Agree.txt` (4,217), and `Sentences_75Agree.txt` (3,453) are already inside `FinancialPhraseBank-v1.0.zip` but completely unused.
3. **Additional authentic financial NLP benchmarks:** E.g., FiQA (Aspect-Based Financial Sentiment / Opinion), StockTwits-labeled datasets, Reddit WallStreetBets / financial social sentiment corpora, or SemEval financial sentiment tasks are absent.
4. **Financial visual / meme / chart datasets:** No dataset of labeled trading charts, financial memes, or social-media stickers/GIFs exists, leaving visual-only posts (`Unclassified`) without any visual classifier.
5. **Financial speech / earnings-call / video datasets:** No financial audio or video corpus (e.g., earnings call audio/transcripts, financial YouTube/FinTok clips, or speech emotion benchmarks) is integrated.
6. **Aligned multimodal financial sentiment benchmark:** There is no multimodal dataset pairing text + image/meme/GIF + audio/video + reactions with gold-standard financial sentiment labels, so end-to-end multimodal fusion accuracy cannot be quantitatively evaluated.
7. **Emoji & financial slang lexicon / labeled emoji-rich corpus:** `clean_text()` strips all non-alphanumeric characters (`[^a-z0-9\s]`), discarding emojis before TF-IDF, while `EMOJI_SENTIMENT_HINT` covers only 19 characters.

### 4.2 Missing Functionality & Codebase Gaps
1. **Missing trained model artifacts in repo clone:** `.pkl` files and `phrasebank_raw/` are gitignored; `scripts/train_models.py` fails unless `FinancialPhraseBank-v1.0.zip` is manually unzipped into `backend/data/phrasebank_raw/` first.
2. **No Transformer / FinBERT model:** `transformers` and `torch` are commented out in `backend/requirements.txt`; no FinBERT, RoBERTa-financial, or DeBERTa model is trained or benchmarked.
3. **No live platform collectors:** No Reddit (PRAW/API), StockTwits, X/Twitter, YouTube, or RSS financial news collector scripts exist.
4. **No animated GIF / sticker pipeline:** Animated GIFs/WebPs are only processed as static single frames; multi-frame sampling (like `extract_video_frames`) and sticker/meme semantic classification are missing.
5. **No visual chart/meme classifier:** Images without OCR text cannot be classified; chart patterns (candlesticks, green/red trend lines) and meme templates are ignored beyond mean RGB and brightness.
6. **No vocal/acoustic emotion or prosody model:** Audio analysis extracts RMS/peak only for silence detection and performs no MFCC/prosodic/wav2vec2 analysis.
7. **SQLite prototype vs. Supabase schema mismatch:** Local runtime uses SQLite (`backend/app/database.py`, 9 tables) while `database/schema.sql` defines 16 PostgreSQL tables (including `social_media_posts`, `reactions`, `sentiment_results`, `modality_results`, `model_evaluations`) that are not yet wired to the FastAPI backend.
8. **True cross-modality upload endpoint missing:** `/api/analyze/multimodal` accepts JSON `AnalyzeTextIn` (text + reactions + emoji only); there is no unified endpoint accepting text + image + audio + video + reactions together in one request.
9. **Evaluation rigor gaps:** Single 80:20 split with `random_state=42`; no k-fold cross-validation, no hyperparameter tuning, no class-imbalance handling (e.g., `class_weight="balanced"` for 64.9% neutral skew), and minor metric drift between `README.md`/`docs/methodology.md` and `evaluation_results.json` (e.g., RF Twitter F1 0.6626 in docs vs 0.6644 in JSON).

---

## 5. Recommended Improvements

1. **Fix reproducibility out-of-the-box:** Update `scripts/train_models.py` (when ready to modify code) to auto-extract `FinancialPhraseBank-v1.0.zip` if `phrasebank_raw/` is missing, and address class imbalance (`class_weight="balanced"`) plus 5-fold stratified cross-validation.
2. **Expand authentic text datasets:**
   - Integrate additional open research datasets (e.g., FiQA, PhraseBank 50/66/75/AllAgree splits, financial tweets/Reddit datasets with verified licenses).
   - Build compliant, rate-limited primary collectors (Reddit API / RSS / YouTube Data API / StockTwits or permitted exports) feeding into a structured ingestion pipeline with deduplication, ticker tagging, and anonymization.
3. **Add transformer baselines (FinBERT / Twitter-RoBERTa):** Train and benchmark `ProsusAI/finbert` and/or `cardiffnlp/twitter-roberta-base-sentiment` or financial RoBERTa alongside TF-IDF models, preserving honest comparison tables in `evaluation_results.json`.
4. **Upgrade emoji & slang handling:** Replace the 19-emoji hardcoded dictionary with a comprehensive Unicode emoji demojizer + finance-specific emoji/slang lexicon (`💎🙌`, `🐻`, `🐂`, `📉`, `🚀`, `bagholder`, `tendies`, etc.), while still tracking emotion/engagement separately from market stance.
5. **Add dedicated visual & GIF/sticker processing:**
   - Sample frames from animated `.gif` / `.webp` stickers before running `ocr_video_frames()`.
   - Add a zero-shot/fine-tuned vision encoder (e.g., CLIP / ViT) or financial chart/meme classifier so textless memes and green/red financial charts produce visual signals with calibrated confidence.
6. **Add acoustic/audio-emotion model (with explicit domain caveats):** Train or integrate a speech-emotion / prosody pipeline (e.g., RAVDESS/CREMA-D/wav2vec2 for vocal arousal/valence) and report it strictly on the **emotion axis** (`audio_emotion`), separate from transcript-based financial sentiment.
7. **Unified multimodal endpoint & learned fusion:** Add an endpoint accepting text + media files + reactions simultaneously, and once a primary annotated multimodal pilot dataset (using the existing `/collection` dual-annotator workflow) reaches sufficient scale, train a calibrated meta-learner (e.g., stacked logistic regression) over per-modality outputs.
8. **Align backend persistence with PostgreSQL/Supabase schema:** Unify `backend/app/database.py` with the 16-table relational model in `database/schema.sql` (including `modality_results` and `model_training_runs`) when moving beyond the local SQLite prototype.
