# FinSentinel — Multimodal Financial Sentiment Analysis Platform

## 1. Introduction

**FinSentinel** is a full-stack academic and applied ML platform for analyzing financial social-media posts, news headlines, emojis, images/memes, spoken audio, and video clips. Moving beyond single-modality text prototypes, FinSentinel implements **independent, domain-honest analytical pipelines** across five modalities without fabricating unified multimodal sentiment scores where validated multimodal ground truth does not exist.

> **Research Disclaimer:** Sentiment and emotion outputs represent expressed linguistic, emoji-mediated, or acoustic signals in the analyzed content. They are **not** stock-price forecasts, automated trading signals, or financial advice.

---

## 2. Project Overview

FinSentinel integrates:
- **Leakage-Safe Multi-Corpus Financial NLP Models:** A 3-class Financial Text Sentiment model (**Phase 3A**) trained across 5 audited financial corpora (`34,554` clean records) and a dedicated 12-class Investor Emotion classifier (**Phase 3B**) trained on Unicode emoji-preserving StockTwits data (`10,000` labeled records).
- **Acoustic Speech Emotion Recognition:** A speaker-disjoint 6-class General Audio Emotion model (**Phase 3C**) built with NumPy/SciPy acoustic feature extraction (`242` features) across `8,497` combined utterances from `RAVDESS` and `CREMA-D`.
- **OCR-Derived Image & Video Pipelines:** CPU-efficient **RapidOCR** text extraction (**Phase 3D / Stage 3**) feeding downstream text/emoji models with explicit `ocr_extracted_text` provenance, plus bounded **FFmpeg + OpenCV** video audio extraction and timestamped frame OCR (**Stage 4**).
- **Interactive Web Application & Dataset Explorer:** A Next.js 14 dashboard featuring the 5-tab Multimodal Analyzer (`/analyze`), interactive Dataset Explorer (`/datasets`), Model Benchmarks (`/models`), Ticker Analytics (`/stocks`), Analysis History (`/history`), and CSV/PDF Reporting (`/reports`).

---

## 3. Main Features

- **5-Tab Multimodal Analyzer (`/analyze`):** Dedicated workflows for **Text**, **Emoji / Affect**, **Image (OCR)**, **Audio**, and **Video** with independent prediction cards and strict axis separation (`financial_sentiment`, `investor_emotion`, `audio_emotion`).
- **Dataset Explorer Portal (`/datasets`):** Searchable, category-filtered catalog of all **19** audited research datasets powered dynamically by [`backend/datasets/dataset_registry.json`](backend/datasets/dataset_registry.json), featuring license-verified local downloads, official source redirects, metadata inspection, and custom CSV/JSON evaluation.
- **Persistent SQLite History & Analytics (`/history`, `/dashboard`):** Authenticated JWT user accounts, persisted analyses with JSON detail views, ticker aggregation (`/stocks`), primary collection Cohen's $\kappa$ tracker (`/collection`), and live ReportLab PDF + CSV exports (`/reports`).
- **Automated Safety & Bounds Enforcement:** File validation, decompression-bomb protection (`MAX_IMAGE_DIMENSION`, `MAX_IMAGE_PIXELS`), audio silence checks, video frame caps, threadpool offloading for CPU-heavy ML/FFmpeg/OCR steps, and zero local exposure of restricted datasets or `.env` secrets.

---

## 4. Five Supported Modalities

| Modality | Active Pipeline in FinSentinel | Model / Engine | Output Axis & Grounding | Honest Boundary |
| :--- | :--- | :--- | :--- | :--- |
| **1. Text** | Raw text $\rightarrow$ financial text cleaner $\rightarrow$ TF-IDF | `LinearSVC` (`C=1.0, balanced`) | **Financial Sentiment** (`Negative`, `Neutral`, `Positive`; Phase 3A) | Uncalibrated decision margins (`confidence: null` for `LinearSVC`). |
| **2. Emoji / Affect** | Raw Unicode text preserved $\rightarrow$ separate text + literal emoji TF-IDF channels (`transform_for_bundle`) | `LogisticRegression` (`C=1.0, balanced`) | **12 Investor Emotions** (`optimism`, `excitement`, `anxiety`, `panic`, etc.; Phase 3B) | Investor emotion $\neq$ deterministic market direction. |
| **3. Audio** | Validation $\rightarrow$ 16 kHz mono WAV $\rightarrow$ silence check $\rightarrow$ 242 DSP features (+ optional manual transcript) | `SVC` (`kernel='rbf', C=2.0`) | **General Voice Emotion** (`angry`, `disgust`, `fear`, `happy`, `neutral`, `sad`; Phase 3C) | Tagged `general_emotion_only=true`; vocal emotion is never converted to bullish/bearish financial sentiment. |
| **4. Image** | Pillow verification $\rightarrow$ **RapidOCR** (`onnxruntime`) $\rightarrow$ Phase 3A/3B on extracted text | `RapidOCR` + Phase 3A/3B | **OCR-Derived** Financial Sentiment & Investor Emotion (`ocr_extracted_text`) | `visual_sentiment_available: false`; images without readable text return `no_text_detected`. |
| **5. Video** | FFmpeg 16 kHz audio extraction (`Phase 3C`) + bounded OpenCV keyframes $\rightarrow$ RapidOCR (`Phase 3A/3B`) + optional transcript | Bundled `imageio-ffmpeg` + OpenCV + RapidOCR + Phase 3A–3C | Timestamped **frame OCR analyses**, **audio emotion**, optional **transcript sentiment** | No end-to-end video sentiment score is fabricated across modalities. |

---

## 5. Technology Stack

- **Backend API & ML:** Python 3.11+, FastAPI `0.115.0`, Uvicorn `0.30.6`, Pydantic `2.9.2`, SQLite (`backend/financial_platform.db`), `python-jose` JWT + `bcrypt`.
- **Machine Learning & Signal Processing:** `scikit-learn` `1.5.2`, `pandas` `2.2.3`, `numpy` `1.26.4`, `scipy` `1.14.1`, `joblib`.
- **Media, OCR & Documents:** `Pillow` `10.4.0`, `opencv-python` `4.10.0.84`, `rapidocr-onnxruntime` `1.3.24`, `imageio-ffmpeg` `0.8.2`, `faster-whisper` `1.2.1` *(listed in requirements; STT auto-disabled if local weights/model unavailable)*, `reportlab` `4.2.2`.
- **Frontend:** Next.js `14.2.15` (App Router), React `18.3.1`, TypeScript `5.6.2`, Tailwind CSS `3.4.13`, `lucide-react` `0.451.0`, `recharts` `2.12.7`, `framer-motion` `14.x`.
- **Optional Production Database Schema:** PostgreSQL / Supabase schema with Row-Level Security & Prisma definitions under [`database/`](database/schema.sql).

---

## 6. System Architecture

```text
Next.js 14 Frontend (/analyze, /datasets, /history, /dashboard, /models, /reports)
        │   Same-origin proxy rewrite (/be/* -> FastAPI) + JWT Auth
        ▼
FastAPI Backend (backend/app/main.py)
   ├── Dataset Catalog & Safe Downloads (/api/datasets/registry, /api/datasets/download/{id})
   │       └── Reads backend/datasets/dataset_registry.json (allowlists public MIT/CC raw bundles only)
   ├── Modality Router (/api/analyze/{text,image,audio,video,multimodal})
   │       ├── Text/Emoji Branch   ──▶ Phase 3A LinearSVC + Phase 3B LogReg (ml_service.py)
   │       ├── Image OCR Branch    ──▶ RapidOCR ──▶ Phase 3A/3B (media_service.py + ml_service.py)
   │       ├── Audio Branch        ──▶ 16 kHz Mono DSP (242 features) ──▶ Phase 3C SVM-RBF
   │       └── Video Branch        ──▶ FFmpeg Audio + OpenCV Frames + RapidOCR (Phase 3A–3C)
   └── Persistence & Exports (/api/analyses, /api/dashboard/stats, /api/reports/*)
```

---

## 7. Dataset Overview

FinSentinel tracks **19** public research datasets across financial text, investor emotion/emoji, visual memes/stickers/GIFs, acted emotional audio, and video resources (`14` stored locally under gitignored `backend/datasets/raw/`, `7` used for supervised Phase 3A–3C model training, and `5` documented upstream/restricted sources).

| Dataset | Modality | Clean / Raw Scale | Phase Usage | License | Repository Download Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Twitter Financial News** | Financial Text | `11,931` raw / `11,733` Phase 3A | **Phase 1 & 3A Train/Eval** | MIT | Local Download Allowed |
| **Financial PhraseBank v1.0** | Financial Text | `2,264` AllAgree (`4` subsets) / `2,259` clean | **Phase 1 & 3A Train/Eval** | CC BY-NC-SA 3.0 | Local Download Allowed |
| **FiQA 2018 (Task 1)** | Financial Text | `1,213` raw / `1,105` leak-fixed | **Phase 3A Train/Eval** | CC BY 3.0 | Local Download Allowed |
| **StockEmotions** | Text & Emoji | `10,000` labeled + `50,281` processed | **Phase 3A & 3B Train/Eval** | StockTwits/Yahoo ToS | Official Source Redirect |
| **SEntFiN 1.0** | Financial Text | `10,753` headlines / `9,459` clean | **Phase 3A Train/Eval** | MIT | Local Download Allowed |
| **TweetEval / SemEval** | Emoji & Text | `164,951` rows (`100k` emoji) | **Reference Benchmark** | Twitter ToS | Official Source Redirect |
| **Coin-Meme** | Image & Text | `3,584` JPGs / `3,751` tokens | **Phase 3D Exploratory OCR** | MIT | Metadata Local Download |
| **ReactionGIF** | GIF / Text | `22,995` JSON rows (**1 GIF** only) | **Audit Reference** | Research / Twitter ToS | Partial (Metadata Only) |
| **Telegram Stickers** | Stickers | **3 sample PNGs** (`672k` upstream) | **Phase 3D Sample** | WTFPL / Creator Rights | Partial (Sample Only) |
| **RAVDESS Audio** | Audio | `1,440` WAVs (`24` actors) | **Phase 3C Train/Eval** | CC BY-NC-SA 4.0 | Official Source (Zenodo) |
| **CREMA-D Audio** | Audio | `7,442` WAVs (`7,441` usable) | **Phase 3C Train/Eval** | ODbL v1.0 / DbCL v1.0 | Official Source |
| **RAVDESS Video (Actor 01)** | Video & Audio | `120` MP4s (`60` AV + `60` silent) | **Stage 4–7 QA Fixture** | CC BY-NC-SA 4.0 | Partial (Actor 01 Only) |
| **CMU-MOSEI (Text)** & **MAEC** | Text / Features | `22,788` / `3,443` (**0 raw A/V**) | **Reference Only** | CC BY-SA 4.0 / Research | Partial (No Raw Media) |
| **FMSA-SC, CSMSA, SentiBank, Memotion 3, SM-MSD** | Video / Sticker / Meme | Investigated upstream | **Not Downloaded** | Gated / HTTP 403 / 404 | Official Source / Unavailable |

---

## 8. Dataset Explorer Web Portal

Navigate to **`/datasets`** inside the running FinSentinel frontend (implemented in [`frontend/app/datasets/page.tsx`](frontend/app/datasets/page.tsx) with [`DatasetCard.tsx`](frontend/components/DatasetCard.tsx) and [`DatasetDetailModal.tsx`](frontend/components/DatasetDetailModal.tsx)) to:
- View live summary counts computed from [`backend/datasets/dataset_registry.json`](backend/datasets/dataset_registry.json).
- Filter across 8 categories (`All`, `Financial Text`, `Investor Emotion`, `Images & Memes`, `Stickers & GIFs`, `Audio`, `Video`, `Supporting / Reference Datasets`) and search by keyword, source, or license.
- Open the 13-section metadata detail modal and download license-permitted datasets or access official repository instructions.
- Inspect standardized rows and upload custom CSV/JSON datasets for instant schema and quality profiling.

---

## 9. Comprehensive Dataset Documentation

Complete dataset provenance, collection scripts, Phase 2 preprocessing rules, quality audit findings (leakage & polarity repairs), model mappings, licensing, and academic references are documented in:

- **[Comprehensive Dataset Documentation (`backend/datasets/DATASETS_README.md`)](backend/datasets/DATASETS_README.md)**
- **[Machine-Readable Dataset Registry (`backend/datasets/dataset_registry.json`)](backend/datasets/dataset_registry.json)**
- **[Raw Dataset Quality Report (`backend/datasets/DATASET_QUALITY_REPORT.md`)](backend/datasets/DATASET_QUALITY_REPORT.md)**
- **[Phase 2 Preprocessing Report (`backend/datasets/processed/preprocessing_report.md`)](backend/datasets/processed/preprocessing_report.md)**
- **[Phase 2.5 Leakage & Readiness Audit (`backend/datasets/processed/PHASE_2_5_READINESS_REPORT.md`)](backend/datasets/processed/PHASE_2_5_READINESS_REPORT.md)**

---

## 10. Dataset Sources and Download Instructions

Because raw archives total several gigabytes and several corpora restrict third-party redistribution, [`backend/datasets/raw/`](backend/datasets/raw) and [`backend/datasets/processed/`](backend/datasets/processed) are excluded from Git tracking. Reproduce permitted downloads using the tiered downloader CLI ([`backend/collectors/research_downloader.py`](backend/collectors/research_downloader.py)):

```bash
python backend/collectors/research_downloader.py --list
python backend/collectors/research_downloader.py --tier core_small
python backend/collectors/research_downloader.py --tier core_media
```

Gated or non-redistributable datasets (`FMSA-SC`, `CSMSA`, `SentiBank`, `Memotion 3`, `StockEmotions`, `TweetEval`) provide explicit official URLs and manual access instructions inside the Dataset Explorer and `DATASETS_README.md`.

---

## 11. Model Training and Evaluation Summary

| Phase & Model | Training / Validation / Test | Test Accuracy | Test Macro-F1 | Artifacts Directory | Report |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Phase 1 Baselines** (Twitter / PhraseBank Linear SVM) | 80/20 split | `82.95%` / `93.82%` | `75.82%` / `91.94%` | `backend/data/models/` | [`DATASET_AUDIT.md`](DATASET_AUDIT.md) |
| **Phase 3A** Financial Text Sentiment (`LinearSVC`) | `26,538 / 3,319 / 4,697` | **78.62%** | **77.15%** | [`backend/training/models/`](backend/training/models) | [`PHASE_3A_TRAINING_REPORT.md`](backend/training/reports/PHASE_3A_TRAINING_REPORT.md) |
| **Phase 3B** Investor Emotion (`LogReg`, 12-class) | `8,000 / 1,000 / 1,000` | **39.10%** | **38.26%** *(vs 21.43% w/o emojis)* | [`backend/training/investor_emotion/models/`](backend/training/investor_emotion/models) | [`PHASE_3B_INVESTOR_EMOTION_REPORT.md`](backend/training/investor_emotion/reports/PHASE_3B_INVESTOR_EMOTION_REPORT.md) |
| **Phase 3C** General Audio Emotion (`SVM-RBF`, 6-class) | `6,681 / 870 / 946` *(115 speakers)* | **57.72%** | **57.68%** *(CREMA-D 58.69%)* | [`backend/training/audio_emotion/models/`](backend/training/audio_emotion/models) | [`PHASE_3C_AUDIO_EMOTION_REPORT.md`](backend/training/audio_emotion/reports/PHASE_3C_AUDIO_EMOTION_REPORT.md) |
| **Phase 3D** Financial Image & Meme Audit (`RapidOCR`) | `300`-image sample + `120`-img sheet | *Exploratory only* | *Exploratory only* | [`backend/training/image_analysis/`](backend/training/image_analysis) | [`PHASE_3D_IMAGE_ANALYSIS_REPORT.md`](backend/training/image_analysis/reports/PHASE_3D_IMAGE_ANALYSIS_REPORT.md) |

---

## 12. Installation Instructions

1. **Prerequisites:** Python **3.11+** and Node.js **18+** (`npm`).
2. **Clone Repository & Create Python Virtual Environment:**
   ```bash
   git clone https://github.com/mshrimaha/financial-sentiment-platform-new.git
   cd financial-sentiment-platform-new
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # Linux/macOS:        source .venv/bin/activate
   pip install -r backend/requirements.txt
   ```
3. **Install Frontend Dependencies:**
   ```bash
   cd frontend
   npm ci
   cd ..
   ```

---

## 13. Backend Startup Instructions

```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Interactive OpenAPI documentation is served at `http://127.0.0.1:8000/docs`.

---

## 14. Frontend Startup Instructions

```bash
cd frontend
npm run dev
# Or production build + start:
# npm run build && npm run start
```
The frontend listens on `http://127.0.0.1:3000` and proxies `/be/*` requests to the backend.

---

## 15. Environment Configuration

Configured via [`backend/app/config.py`](backend/app/config.py) (`backend/.env`, gitignored):

| Variable | Default / Purpose |
| :--- | :--- |
| `SECRET_KEY` | JWT signing secret (`dev-secret-change-in-production` locally; rotate in production) |
| `DATABASE_URL` | `sqlite:///./financial_platform.db` (or PostgreSQL connection URI) |
| `UPLOAD_DIR` | `./uploads` temporary/user media directory (max `50` MB via `max_upload_mb`) |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY` | Optional Supabase production integration credentials |
| `BACKEND_URL` *(Frontend)* | Backend origin used by Next.js rewrites (`http://127.0.0.1:8000` default locally) |

---

## 16. API Endpoints

- **Health & Meta:** `GET /api/health`, `GET /api/info`
- **Authentication:** `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `PUT /api/auth/profile`, `POST /api/auth/change-password`
- **Multimodal Inference:** `POST /api/analyze/text`, `POST /api/analyze/image`, `POST /api/analyze/audio`, `POST /api/analyze/video`, `POST /api/analyze/multimodal`
- **History & Dashboard:** `GET /api/analyses`, `GET/DELETE /api/analyses/{id}`, `GET /api/dashboard/stats`, `GET /api/stocks`, `GET /api/stocks/{ticker}`
- **Dataset Explorer & Registry:** `GET /api/datasets/registry`, `GET /api/datasets/registry/{dataset_id}`, `GET /api/datasets/download/{dataset_id}`, `GET /api/datasets/builtin`, `GET /api/datasets/preview`, `POST /api/datasets/upload`, `GET /api/datasets/user`, `GET /api/datasets/download-processed`
- **Models, Research, Collection & Reports:** `GET /api/models/results`, `GET /api/models/info`, `GET/POST /api/collection/{records,methodology,agreement}`, `GET /api/research/articles`, `GET /api/reports`, `GET /api/reports/export-csv`, `POST /api/reports/generate-pdf`, `GET /api/reports/{report_id}/download`

---

## 17. Project Folder Structure

```text
financial-sentiment-platform-new/
├── backend/
│   ├── app/
│   │   ├── main.py                     # FastAPI server, API routes & dataset registry/download endpoints
│   │   ├── config.py                   # Pydantic environment settings
│   │   ├── database.py                 # SQLite persistence layer
│   │   └── services/
│   │       ├── ml_service.py           # Phase 3A–3C cached model loading & inference
│   │       └── media_service.py        # Pillow validation, RapidOCR, FFmpeg audio & OpenCV frame extraction
│   ├── collectors/
│   │   └── research_downloader.py      # Public dataset downloader
│   ├── preprocessing/                  # Phase 2 reproducible text, emoji & audio standardization scripts
│   ├── datasets/
│   │   ├── dataset_registry.json       # Central 19-dataset machine-readable registry
│   │   ├── DATASETS_README.md          # Complete 14-section dataset documentation
│   │   ├── DATASET_QUALITY_REPORT.md   # Class A–E raw quality audit
│   │   ├── metadata/                   # Source, license & collection metadata JSONs
│   │   ├── raw/                        # Gitignored raw corpora
│   │   └── processed/                  # Standardized datasets & Phase 2/2.5 reports
│   └── training/
│       ├── models/ & reports/          # Phase 3A financial text sentiment
│       ├── investor_emotion/           # Phase 3B 12-class StockEmotions + emoji ablation
│       ├── audio_emotion/              # Phase 3C RAVDESS + CREMA-D 242-feature acoustic model
│       ├── image_analysis/             # Phase 3D Coin-Meme RapidOCR audit & annotation plan
│       └── multimodal_integration/     # Phase 3E audit & Phase 3F Stage 1–7 validation reports
├── frontend/
│   ├── app/
│   │   ├── analyze/page.tsx            # 5-tab Multimodal Analyzer
│   │   ├── datasets/page.tsx           # Interactive Dataset Explorer + custom CSV/JSON inspector
│   │   ├── dashboard/, history/, models/, reports/, stocks/, collection/, research/
│   └── components/
│       ├── DatasetCard.tsx             # Reusable dataset summary card
│       └── DatasetDetailModal.tsx      # 13-section dataset metadata & download dialog
├── database/                           # Supabase Postgres schema.sql & Prisma configuration
├── docs/                               # System methodology (docs/methodology.md)
├── scripts/                            # Baseline Phase 1 model training (scripts/train_models.py)
├── DATASET_AUDIT.md                    # Initial workspace dataset audit
├── DATASET_COLLECTION_REPORT.md        # Phase 1 dataset acquisition log
└── README.md                           # This repository overview
```

---

## 18. Testing and Validation

FinSentinel passed end-to-end backend validation, TypeScript strict checks, Next.js production builds, isolated headless Chrome interactive browser QA, and Dataset Portal verification across **Phase 3F Stages 5–7** and the **Dataset Portal Validation**:
- **Stage 5 Backend & Integrity (`PHASE_3F_STAGE_5_REPORT.md`):** End-to-end validation across all 5 modalities, concurrency checks (`5/5` mixed concurrent requests), SQLite persistence (`25/25` analyses), and SHA-256 verification of all `23` Phase 3A–3D datasets/models.
- **Stage 6–7 Build & Live Browser QA ([`PHASE_3F_STAGE_7_REPORT.md`](backend/training/multimodal_integration/PHASE_3F_STAGE_7_REPORT.md)):** `tsc --noEmit` (`0` errors), `next build` (`21/21` pages), live interactive 5-tab `/analyze`, `/history`, `/dashboard`, and `/reports` verification across `1440x900` desktop and `390x844` mobile viewports with zero console errors.
- **Dataset Portal Validation:** Detailed in [`backend/datasets/DATASET_PORTAL_IMPLEMENTATION_REPORT.md`](backend/datasets/DATASET_PORTAL_IMPLEMENTATION_REPORT.md) (registry parity, local download bundles, `403` enforcement on restricted corpora, live `/datasets` UI checks, and zero regression across existing FinSentinel features).

---

## 19. Known Limitations

- **No Trained Visual or Video Sentiment Classifiers:** Images return OCR-derived text sentiment only (`visual_sentiment_available: false`); videos combine independent frame OCR with general speech emotion rather than a unified multimodal video model.
- **Audio Emotion Scope:** Phase 3C classifies general acted human speech emotion (`RAVDESS` + `CREMA-D`), never direct financial bullish/bearish tone.
- **Partial & Gated Media Collections:** `ReactionGIF` (`1` physical GIF), `Telegram Stickers` (`3` PNGs), `CMU-MOSEI` (`text-only`), `MAEC` (`features-only`), and gated corpora (`FMSA-SC`, `CSMSA`, `SentiBank`, `Memotion 3`, `SM-MSD`) cannot train visual/video classifiers locally.
- **No Live Platform Scraping:** FinSentinel does not harvest live X/Twitter, StockTwits, or Telegram feeds via automated scraping.
- **Prototypical Auth/Storage Defaults:** Uses SQLite + local JWT by default; Supabase Postgres/Storage deployment requires environment configuration.

---

## 20. Research References

1. Malo, P., et al. (2014). *Good debt or bad debt: Detecting semantic orientations in economic texts.* JASIST, 65(4), 782–796.
2. Maia, M., et al. (2018). *WWW'18 Open Challenge: Financial Opinion Mining and Question Answering (FiQA).*
3. Sinha, A., et al. (2022). *SEntFiN 1.0: Entity-aware sentiment analysis for financial news.* JASIST, 73(9), 1314–1335.
4. Lee, J., Youn, H. L., Poon, J., & Han, S. C. (2023). *StockEmotions: Discover Investor Emotions for Financial Sentiment Analysis and Multivariate Time Series.* AAAI 2023 Bridge.
5. Barbieri, F., et al. (2020). *TweetEval: Unified Benchmark and Comparative Evaluation for Tweet Classification.* EMNLP 2020 Findings.
6. Long, H.-W., Wong, N.-M., & Cai, W. (2025). *Coin-Meme: A Multimodal Analysis of Memecoins in the Web3 Ecosystem.* ACM WWW 2025.
7. Livingstone, S. R., & Russo, F. A. (2018). *RAVDESS.* PLoS ONE, 13(5), e0196391.
8. Cao, H., et al. (2014). *CREMA-D.* IEEE Trans. Affective Computing, 5(4), 377–390.
9. Li, J., et al. (2020). *MAEC.* ACM CIKM 2020.

---

## 21. License and Dataset Attribution

- **Application Code:** Academic research prototype (`financial-sentiment-platform-new`).
- **Datasets:** All integrated corpora remain governed strictly by their upstream licenses (including `MIT`, `CC BY 3.0`, `CC BY-SA 4.0`, `CC BY-NC-SA 3.0/4.0` [Non-Commercial Only], `ODbL v1.0 / DbCL v1.0`, and platform ToS for StockTwits/Twitter benchmarks). See [`backend/datasets/DATASETS_README.md`](backend/datasets/DATASETS_README.md) for complete attribution details.

---

## 22. Contributors

- **Mahashree M** ([@mshrimaha](https://github.com/mshrimaha)) — Repository maintainer, Google Arena prototype author, dataset curation, multimodal platform architecture, and FinSentinel engineering.
