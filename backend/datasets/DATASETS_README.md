# FinSentinel Multimodal Financial Sentiment Datasets Documentation

**Central Machine-Readable Registry:** [`backend/datasets/dataset_registry.json`](dataset_registry.json)  
**Interactive Web Portal:** `/datasets` ([`frontend/app/datasets/page.tsx`](../../frontend/app/datasets/page.tsx))  
**Repository Root README:** [`README.md`](../../README.md)

---

## 1. Introduction

Financial communication across social platforms, news wires, and multimedia channels does not conform to a single register or modality. A single platform model trained solely on formal news sentences fails on cashtag-rich retail posts (`$NVDA 🚀🔥`), while a social-media sentiment classifier cannot distinguish investor affect (panic, optimism, anxiety) or vocal expression from directional market polarity.

FinSentinel separates sentiment and affect inference into **independently validated analytical axes** powered by specialized public research corpora rather than collapsing heterogeneous signals into a single fabricated multimodal score:

1. **Financial Text Polarity (Phase 3A):** Three-class directional sentiment (`Negative = -1`, `Neutral = 0`, `Positive = 1`) trained across social microblogs, formal news wire sentences, aspect-level financial opinions, and entity-scoped headlines.
2. **Investor Emotion & Unicode Emoji Signals (Phase 3B):** Twelve fine-grained investor emotions (`StockEmotions`) with explicit preservation of Unicode emojis alongside text tokens.
3. **General Vocal Emotion Recognition (Phase 3C):** Six-class acted speech emotion (`angry`, `disgust`, `fear`, `happy`, `neutral`, `sad`) using `RAVDESS` and `CREMA-D`—explicitly tagged as general voice emotion rather than financial sentiment ground truth.
4. **Exploratory Visual, Sticker, GIF, and Video Resources (Phase 3D & Stage 4):** Multimodal audit corpora (`Coin-Meme`, `ReactionGIF`, `Telegram Stickers`, `RAVDESS Actor 01 Video`, plus investigated/reference sources) used strictly for OCR readiness, metadata verification, annotation protocol design, and media-pipeline smoke testing—not supervised visual or video sentiment training.

---

## 2. Dataset Collection Architecture

FinSentinel strictly separates immutable raw source archives, standardized processed corpora, machine-readable provenance metadata, collection scripts, preprocessing pipelines, and isolated training workspaces:

```text
backend/
├── collectors/
│   └── research_downloader.py          # Tiered, license-respecting downloader (core_small, core_media, extended)
├── datasets/
│   ├── dataset_registry.json           # Central machine-readable schema v2.0 registry (19 catalogued resources)
│   ├── DATASETS_README.md              # This comprehensive dataset specification
│   ├── DATASET_QUALITY_REPORT.md       # Independent Phase 1 -> Phase 2 raw quality classification (Class A–E)
│   ├── metadata/
│   │   ├── dataset_registry.json       # Phase 1 collector audit metadata
│   │   ├── source_information.json     # Authors, DOIs, collection dates & URL provenance
│   │   └── dataset_licenses.json       # License & redistribution policy tracking
│   ├── raw/                            # Immutable original downloaded files (gitignored)
│   │   ├── text/                       # twitter_financial_news, financial_phrasebank, fiqa_2018, stockemotions, sentfin_1_0
│   │   ├── emoji/                      # tweet_eval_semeval
│   │   ├── stickers/                   # reaction_gif, telegram_stickers_examples
│   │   ├── images/                     # coin_meme
│   │   ├── audio/                      # ravdess_audio_speech, crema_d_audio, cmu_mosei_text, maec_earnings_calls
│   │   └── video/                      # ravdess_video_actor01
│   └── processed/                      # Standardized splits & Phase 2 audit outputs (data CSVs/WAVs gitignored; docs tracked)
│       ├── text/                       # Standardized sources + unified_financial_text
│       ├── emoji/                      # stockemotions_emoji, tweet_eval_semeval
│       ├── audio/                      # 16 kHz mono WAV splits (ravdess_audio_speech, crema_d_audio)
│       ├── preprocessing_report.md
│       ├── PHASE_2_5_READINESS_REPORT.md
│       ├── dataset_statistics.json
│       ├── label_mapping.json
│       └── preprocessing_config.json
├── preprocessing/
│   ├── common.py                       # Shared text normalization (preserving Phase 1 regex parity), split & hashing helpers
│   ├── text_pipeline.py                # Financial text cleaning, FiQA leak repair, SEntFiN apostrophe parser
│   ├── emoji_pipeline.py               # Unicode emoji extraction keeping raw text-emoji context intact
│   ├── audio_pipeline.py               # 16 kHz mono PCM16 conversion, speaker-disjoint splitting, silence flagging
│   ├── validate_processed.py           # Cross-source leakage, split integrity & artifact checks
│   └── run_all.py                      # Deterministic Phase 2 pipeline entry point
└── training/                           # Leakage-safe Phase 3A–3F training & evaluation scripts/models/reports
```

Git tracking rules in [`.gitignore`](../../.gitignore) keep large raw archives (`backend/datasets/raw/**`) and processed binaries (`backend/datasets/processed/**`) out of GitHub while tracking [`backend/datasets/dataset_registry.json`](dataset_registry.json), documentation (`*.md`), and metadata JSON summaries.

---

## 3. Dataset Inventory

All **19** datasets audited in FinSentinel are classified honestly across four operational states (`14` physically present under `backend/datasets/raw/`, `7` used for supervised Phase 3A–3C training, and `5` investigated upstream resources blocked by manual gates, HTTP 403/404, or absent media):

| ID | Dataset Name | Modality | Raw Records / Files | Processed / Clean Count | Quality Class | Usage Role & Phase | Local Download Policy |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `twitter_financial_news` | Twitter Financial News Sentiment | Text | 11,931 rows (2 CSVs) | 11,733 (`3A` clean) | **A** | **Train & Eval** (Phase 1, 3A) | Local Download (`MIT`) |
| `financial_phrasebank` | Financial PhraseBank v1.0 | Text | 2,264 AllAgree / 4 subsets (9 files) | 2,259 (`AllAgree` clean) | **A** | **Train & Eval** (Phase 1, 3A) | Local Download (`CC BY-NC-SA 3.0`) |
| `fiqa_2018` | FiQA 2018 Financial Sentiment | Text | 1,213 rows (3 CSVs) | 1,105 (`3A` clean, leak-fixed) | **A** | **Train & Eval** (Phase 3A) | Local Download (`CC BY 3.0`) |
| `stockemotions` | StockEmotions (StockTwits) | Text & Emoji | 10,000 labeled + 50,281 processed (5 files) | 9,998 (`3A`), 10,000 (`3B`), 9,983 emoji | **A** | **Train & Eval** (Phase 3A & 3B) | Official Source Only (`StockTwits/Yahoo ToS`) |
| `sentfin_1_0` | SEntFiN 1.0 | Text | 10,753 headlines / 14,321 entity rows (3 files) | 9,459 unambiguous (`3A`) | **A** | **Train & Eval** (Phase 3A) | Local Download (`MIT`) |
| `tweet_eval_semeval` | SemEval / TweetEval | Emoji & Text | 164,951 rows (21 TXTs: 100k emoji, 5,052 emotion, 59,899 sentiment) | 164,362 standardized | **B** | **Reference Benchmark** (Excluded from 3A/3B training) | Official Source Only (`Twitter ToS`) |
| `coin_meme` | Coin-Meme (Web3) | Image & Text | 3,584 readable JPGs, 3,751 tokens, 223,228 comments (14 files) | 300 OCR sample + 120 annotation sheet | **C** | **Exploratory Only** (Phase 3D OCR audit; 0 visual labels) | Local Download (Lightweight MIT Metadata + License) |
| `reaction_gif` | ReactionGIF | Stickers & GIFs / Text | 22,995 JSON text rows + **1 GIF** (`hug.gif`) | Excluded | **E** | **Metadata Reference Only** (Requires X API hydration) | Partial Collection / Official Source |
| `telegram_stickers_examples` | Telegram Stickers Sample | Stickers & GIFs / Emoji | **3 sample PNGs** (672,911 upstream) | Excluded | **C** | **Exploratory Sample Only** (Phase 3D) | Partial Sample / Official Source |
| `ravdess_audio_speech` | RAVDESS Audio Speech | Audio | 1,440 WAVs across 24 actors (1,441 files) | 1,440 16 kHz mono WAVs (1,248 in 6-class) | **B** | **Train & Eval** (Phase 3C General Audio Emotion) | Official Source Only (`CC BY-NC-SA 4.0`, 761 MB) |
| `crema_d_audio` | CREMA-D Audio | Audio | 7,442 WAVs across 91 actors (7,446 files) | 7,441 usable WAVs (1 silent excluded) | **B** | **Train & Eval** (Phase 3C General Audio Emotion) | Official Source Only (`ODbL / DbCL`, 1.03 GB) |
| `cmu_mosei_text` | CMU-MOSEI Aligned Text | Text (CSV Only) | 22,788 utterances (3 CSVs; **0 audio/video**) | Excluded | **E** | **Reference Only** (Text splits only; not audio/video) | Partial Collection / Official SDK |
| `maec_earnings_calls` | MAEC Earnings Calls | Text & Acoustic Features | 3,443 transcripts + 29-col CSVs (**0 WAVs**) | Excluded | **E** | **Reference Only** (Volatility risk target; no raw WAVs) | Partial / Official Source (`CC BY-SA 4.0`) |
| `ravdess_video_actor01` | RAVDESS Video Actor 01 | Video & Audio | 120 MP4s (60 AV + 60 silent video-only) | Excluded | **B** | **Stage 4 Integration Test Fixture Only** (No video model) | Partial Sample (`Actor 01/24`, 1.06 GB) |
| `fmsa_sc` | FMSA-SC | Video, Audio & Text | 0 local (`1,247` upstream cited) | N/A | **D** | **Investigated Only** (16 GB Baidu Netdisk manual download) | Official Source Only |
| `csmsa` | CSMSA | Stickers & Text | 0 local | N/A | **D** | **Investigated Only** (Author copyright email + Google Form) | Official Source Only |
| `sentibank_vso` | SentiBank / VSO | Image | 0 local (`1,200` ANPs cited) | N/A | **D** | **Investigated Only** (Columbia portal HTTP 403 Forbidden) | Official Source Only |
| `memotion_3` | Memotion 3.0 | Image & Text | 0 local | N/A | **D** | **Investigated Only** (De-Factify 2 workshop registration) | Official Source Only |
| `sm_msd` | SM-MSD | Image, Text & Emoji | 0 local | N/A | **D** | **Unavailable** (Reported GitHub URL returned HTTP 404) | Unavailable (HTTP 404) |

---

## 4. Original Sources

Provenance details are tracked across [`backend/datasets/metadata/source_information.json`](metadata/source_information.json), [`backend/datasets/metadata/dataset_licenses.json`](metadata/dataset_licenses.json), and [`backend/datasets/dataset_registry.json`](dataset_registry.json):

- **Twitter Financial News Sentiment:** Compiled by `zeroshot` on Hugging Face (`https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment`), MIT License. Distributed as pre-split CSV files rather than live X/Twitter scrapes.
- **Financial PhraseBank v1.0:** Malo et al. (2014), *JASIST* 65(4), 782–796 (`DOI: 10.1002/asi.23258`). Hosted on Hugging Face (`takala/financial_phrasebank`) under **CC BY-NC-SA 3.0** (strictly non-commercial academic/research use with attribution and share-alike).
- **FiQA 2018 Task 1:** Maia et al. (2018), *WWW'18 Open Challenge*. Downloaded via community mirror `https://huggingface.co/datasets/pauri32/fiqa-2018` under **CC BY 3.0** attribution terms.
- **StockEmotions:** Lee, Youn, Poon & Han (2023), *AAAI 2023 Bridge* (`arXiv:2301.09279`, `https://github.com/adlnlp/StockEmotions`). No standalone SPDX `LICENSE` file in upstream GitHub; governed by StockTwits & Yahoo Finance academic ToS—redistribution disabled locally.
- **SEntFiN 1.0:** Sinha, Kedas, Kumar & Malo (2022), *JASIST* 73(9), 1314–1335 (`DOI: 10.1002/asi.24634`, `https://github.com/pyRis/SEntFiN`), **MIT License**.
- **SemEval / TweetEval:** Barbieri et al. (2020), *Findings of EMNLP 2020* (`https://github.com/cardiffnlp/tweeteval`). Academic benchmark without standalone SPDX file; Twitter/X ToS prohibit third-party tweet redistribution.
- **Coin-Meme:** Long, Wong & Cai (2025), *ACM WWW 2025* (`https://github.com/hwlongCUHK/Coin-Meme`), **MIT License**.
- **ReactionGIF:** Shmueli, Ray & Ku (2021), *ACL-IJCNLP 2021* (`https://huggingface.co/datasets/julien-c/reactiongif` & `bshmueli/ReactionGIF`). No SPDX license; actual reply GIFs require X/Twitter API hydration.
- **Telegram Stickers (`nyuuzyou/stickers`):** Community Hugging Face release (`https://huggingface.co/datasets/nyuuzyou/stickers`) tagged WTFPL in upstream README, while underlying sticker artwork remains subject to original creator copyrights; only 3 sample PNGs were fetched.
- **RAVDESS:** Livingstone & Russo (2018), *PLoS ONE* 13(5), e0196391 (`DOI: 10.1371/journal.pone.0196391`, Zenodo Record `1188976`: `https://zenodo.org/records/1188976`), **CC BY-NC-SA 4.0** (non-commercial research only).
- **CREMA-D:** Cao et al. (2014), *IEEE Trans. Affective Computing* 5(4), 377–390 (`DOI: 10.1109/TAFFC.2014.2336244`, `https://github.com/CheyneyComputerScience/CREMA-D` and HF ODbL mirror `myleslinder/crema-d`), **ODbL v1.0 & DbCL v1.0**.
- **CMU-MOSEI (Text Mirror):** Zadeh et al. (2018), *ACL 2018* (`https://github.com/CMU-MultiComp-Lab/CMU-MultimodalSDK`). Text splits collected from community mirror `vintp/CMU-Mosei-text` (no explicit upstream license verification; official multimodal `.csd` sequences require the CMU SDK).
- **MAEC:** Li, Yang, Smyth & Dong (2020), *ACM CIKM 2020* (`DOI: 10.1145/3340531.3412879`, `https://github.com/Earnings-Call-Dataset/MAEC-A-Multimodal-Aligned-Earnings-Conference-Call-Dataset-for-Financial-Risk-Prediction`), **CC BY-SA 4.0**.
- **Investigated / Non-Downloaded Sources:** `FMSA-SC` (`sunlitsong/FMSA-SC-dataset` — Baidu Netdisk password `fmsa`, 16 GB `.pkl`), `CSMSA` (`Logos23333/CSMSA` — COLING 2022 email copyright release), `SentiBank / VSO` (Columbia DVMM HTTP 403), `Memotion 3.0` (`Shreyashm16/Memotion-3.0` / De-Factify 2 portal), and `SM-MSD` (`MR-YQZ/Social-Media-MultiSent-Dataset-SM-MSD` — HTTP 404). The MIT GIFGIF repo (`McGillAISociety/gif-sentiment-analysis`) was also inspected and found to contain only an empty `.placeholder` file.

---

## 5. Collection Methodology

Inspecting [`backend/collectors/research_downloader.py`](../collectors/research_downloader.py) and [`DATASET_COLLECTION_REPORT.md`](../../DATASET_COLLECTION_REPORT.md) establishes the exact acquisition mechanisms used—and equally important, what was **not** done:

- **No Unauthorized Web Scraping or Credential Bypassing:** Zero live Twitter/X, StockTwits, Telegram, or Columbia VSO scraping was performed. All gated or password-protected sources were skipped and recorded in metadata.
- **Bundled Baseline Copy (`copied_from_backend_data`):** `twitter_financial_news` (`sent_train.csv`, `sent_valid.csv`) and `financial_phrasebank` (`FinancialPhraseBank-v1.0.zip`) originated in `backend/data/` (originally obtained from Hugging Face) and were verified and copied verbatim without modification into `backend/datasets/raw/text/`, with `FinancialPhraseBank-v1.0.zip` verified via `zipfile.ZipFile.testzip() == None` and extracted.
- **Direct Ungated HTTP & Hugging Face `resolve/main` Downloads:** `fiqa_2018`, `stockemotions`, `sentfin_1_0`, `tweet_eval_semeval`, `coin_meme`, `reaction_gif`, `telegram_stickers_examples`, `cmu_mosei_text`, `maec_earnings_calls`, and `crema_d_audio` were fetched over direct HTTPS streams (`urllib`) using browser-standard headers and SHA-256 verification into `backend/datasets/raw/`. Note carefully: **`twitter_financial_news`, `stockemotions`, and `tweet_eval_semeval` came from static Hugging Face / GitHub academic archives—not live X/Twitter or StockTwits API calls.**
- **Zenodo Open-Access REST API:** `ravdess_audio_speech` (`Audio_Speech_Actors_01-24.zip`, 198.81 MB) and `ravdess_video_actor01` (`Video_Speech_Actor_01.zip`, 527.35 MB) were downloaded via Zenodo API record `1188976` and extracted locally.
- **Partial / Metadata-Only Reality:** `ReactionGIF` yielded 22,995 JSON text rows plus only **1** physical GIF (`hug.gif`); `Telegram Stickers` yielded **3** sample PNGs; `CMU-MOSEI` mirror yielded **CSV text splits only** (`0` `.wav`/`.mp4`/`.csd`); `MAEC` yielded transcripts and 29 pre-computed acoustic columns (`0` raw audio waveforms).

---

## 6. Dataset Structure

Raw and processed files obey strict directory isolation:

- **`backend/datasets/raw/text/`**: Original unmodified `.csv`, `.zip`, extracted `.txt` PhraseBank splits, and `stockemotions` files (`train_stockemo.csv`, `val_stockemo.csv`, `test_stockemo.csv`, `processed_stockemo.csv`, `README.md`).
- **`backend/datasets/raw/emoji/tweet_eval_semeval/`**: Line-aligned `{emoji,emotion,sentiment}/{train,val,test}_{text,labels}.txt` + `mapping.txt` (21 files).
- **`backend/datasets/raw/images/coin_meme/`**: `destription+finance.csv`, `comments.csv.zip`, and `image1.zip`..`image10.zip` (containing 3,584 readable JPGs alongside macOS `._*` AppleDouble entries).
- **`backend/datasets/raw/stickers/`**: `reaction_gif/` (6 files including `hug.gif`) and `telegram_stickers_examples/` (`README.md` + `1.png`, `2.png`, `3.png`).
- **`backend/datasets/raw/audio/`**: `ravdess_audio_speech/` (1,440 WAVs + zip), `crema_d_audio/` (7,442 WAVs + CSVs + `tar.gz`), `cmu_mosei_text/` (3 text CSVs), `maec_earnings_calls/MAEC-master.zip`.
- **`backend/datasets/raw/video/`**: `ravdess_video_actor01/` (120 Actor 01 MP4s + zip).
- **`backend/datasets/processed/`**: Standardized schema CSVs (`{train,validation,test}.csv` + `unified_financial_text/`), resampled 16 kHz mono WAVs under `audio/`, and summary manifests (`preprocessing_report.md`, `dataset_statistics.json`, `label_mapping.json`, `preprocessing_config.json`, `PHASE_2_5_READINESS_REPORT.md`).

---

## 7. Preprocessing

Preprocessing in [`backend/preprocessing/run_all.py`](../preprocessing/run_all.py) operates exclusively on datasets classified as **Class A** or **Class B** in [`DATASET_QUALITY_REPORT.md`](DATASET_QUALITY_REPORT.md), followed by leakage-safe Phase 3 training preparation:

- **Text Normalization ([`common.py`](../preprocessing/common.py), [`text_pipeline.py`](../preprocessing/text_pipeline.py)):** Lowercasing, URL stripping (`http(s)://...`, `www...`), mention removal, `$` ticker prefix stripping, whitespace normalization while preserving raw `text_original` alongside `text_clean` for auditability and emoji-aware tasks.
- **Label Verification & Mapping:** Verified integer polarities before mapping (`Negative = -1`, `Neutral = 0`, `Positive = 1`). Explicitly caught and honored FiQA's inverted encoding (`0 -> +0.409` positive, `1 -> neutral`, `2 -> -0.413` negative) and never fabricated neutral labels for binary `StockEmotions` (`bullish = 1`, `bearish = -1`).
- **Missing Value & Malformed Row Recovery:** Parsed all **13** problematic SEntFiN rows containing unescaped apostrophes in `Decisions` dictionaries (`Osian's`, `Moody's`, etc.) via literal/AST recovery, preserving all 10,753 headlines (yielding 9,459 single-sentiment unambiguous headlines after excluding 1,226 multi-entity conflicting headlines and 67 duplicate titles).
- **Duplicate & Leakage Removal:**
  - Removed all 102 leaked rows from upstream FiQA `validation.csv` (87 exact sentence overlaps with train + 15 internal duplicates) and created a clean sentence-grouped 90/10 split.
  - Phase 3A data prep ([`backend/training/prepare_data.py`](../training/prepare_data.py)) additionally removed `7` empty `text_clean` rows, isolated `12` conflicting-label rows (`6` groups across PhraseBank/Twitter), and removed `182` near-duplicate `text_clean` URL/punctuation variants -> **`34,554` clean leakage-free Phase 3A records** (`26,538 train / 3,319 val / 4,697 test`).
- **Emoji Preservation ([`emoji_pipeline.py`](../preprocessing/emoji_pipeline.py)):** Kept literal Unicode emojis intact inside `text_original` (`stockemotions_emoji`: 9,983 emoji-bearing rows out of 9,998 Phase 2 clean rows; 10,000 raw rows used directly in Phase 3B with `emoji` channel extraction via `transform_for_bundle()`). Never mapped emojis alone to sentiment via heuristic lexicons.
- **Audio Standardization ([`audio_pipeline.py`](../preprocessing/audio_pipeline.py)):** Converted all 1,440 RAVDESS WAVs from 48 kHz (including 5 stereo clips) to **16 kHz mono PCM16**; verified 7,442 CREMA-D WAVs at 16 kHz mono PCM16 (repairing 1 filename typo `'X'`); enforced **speaker-disjoint splits**; preserved RAVDESS `calm` without merging into `neutral`; tagged every row with `general_emotion_only=True, financial_sentiment_ground_truth=False`. Phase 3C excluded the 1 silent CREMA-D clip (`1076_MTI_SAD_XX.wav`, `rms=0.0`).
- **Image & Video Handling (Phase 3D & Stage 4):** Ignored 3,596 macOS `._*` AppleDouble entries in Coin-Meme ZIPs; avoided unsupervised visual sentiment assumptions; extracted CPU RapidOCR text strictly as OCR provenance (`ocr_extracted_text`), and extracted Stage 4 video frames with FFmpeg 16 kHz audio + bounded timestamps/FPS caps without training a video classifier.

---

## 8. Dataset Quality Assessment

Independent audits in [`DATASET_QUALITY_REPORT.md`](DATASET_QUALITY_REPORT.md) and [`PHASE_2_5_READINESS_REPORT.md`](processed/PHASE_2_5_READINESS_REPORT.md) documented every verified anomaly rather than hiding it:

- **Upstream Train–Validation Leakage (Repaired):** FiQA upstream `validation.csv` (102 rows) overlapped 100% with `train.csv` + internal duplicates. Replaced with clean sentence-grouped validation before Phase 3A.
- **Inverted Polarity Discovery (Verified):** FiQA integer `label=0` corresponded to positive `sentiment_score` (`+0.409` mean) and `label=2` negative (`-0.413`), whereas `Twitter Financial News` uses `0=Bearish`, `1=Bullish`. Explicitly verified prior to unification.
- **Cross-Source & Intra-Source Overlap:** Phase 2.5 confirmed **0** exact overlaps across the five financial text datasets (`twitter_financial_news`, `financial_phrasebank`, `fiqa_2018`, `stockemotions`, `sentfin_1_0`), and flagged 135 normalized `text_clean` groups + 6 conflicting-label groups, all resolved in Phase 3A before training.
- **Class Imbalance:** `Twitter Financial News` is 64.9% neutral; `Financial PhraseBank AllAgree` is 61.4% neutral; `FiQA` has only 34 neutral rows in train; `StockEmotions` 12 investor emotions range from `belief` (`2,487` total) down to rare classes like `amusement` (`163`) and `disgust` (`191`); `CREMA-D` has 1,271 per emotion vs. 1,087 `neutral`. Balanced class weighting and Macro-F1 validation were used in response.
- **Silent / Corrupted Media:** 1 silent CREMA-D file (`1076_MTI_SAD_XX.wav`) flagged in Phase 2 and excluded in Phase 3C; 60 RAVDESS `02-*` Actor 01 MP4s encode a digital-silence AAC stream (detected reliably as `empty_audio` by Stage 4); 3,596 macOS `._*` metadata files and 2 `.DS_Store` files filtered from Coin-Meme zips; 0 unreadable image/audio assets among verified datasets.
- **Missing Annotations & Missing Modalities:** Coin-Meme (`3,584` images) has **0** human visual sentiment labels and `[reply]` placeholder IDs across `223,228` comments; `ReactionGIF` has only 1 `.gif`; `CMU-MOSEI` mirror has 0 audio/video; `MAEC` has 0 WAVs and targets volatility risk rather than sentiment.

---

## 9. Model Implementation Mapping

| Dataset ID | Phase 3A (Financial Sentiment) | Phase 3B (Investor Emotion) | Phase 3C (General Audio Emotion) | Phase 3D (Image & Meme Analysis) | Phase 3F (Production Integration) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `twitter_financial_news` | **Train / Val / Test** (`11,733` clean) | — | — | — | Powers Stage 1/3/4 text axis (`LinearSVC`) |
| `financial_phrasebank` | **Train / Val / Test** (`2,259` AllAgree) | — | — | — | Powers Stage 1 news-register text axis |
| `fiqa_2018` | **Train / Val / Test** (`1,105` leak-fixed) | — | — | — | Powers Stage 1 microblog/aspect axis |
| `stockemotions` | **Train / Val / Test** (`9,998` binary) | **Train / Val / Test** (`10,000`, 12 emotions + emoji ablation) | — | — | Powers Stage 1 binary + **Stage 1 Emoji/Affect tab (`LogReg`)** |
| `sentfin_1_0` | **Train / Val / Test** (`9,459` single-polarity) | — | — | — | Powers Stage 1 headline text axis |
| `tweet_eval_semeval` | Excluded (out-of-domain) | Excluded (general domain) | — | — | Reference only (never used for live predictions) |
| `coin_meme` | — | — | — | **Exploratory Only** (`300`-img RapidOCR + `120`-img annotation sheet) | None (OCR provenance only in Stage 3; no visual model) |
| `reaction_gif` / `telegram_stickers_examples` | — | — | — | **Audit Only** (metadata / 3-PNG sample) | None |
| `ravdess_audio_speech` | — | — | **Train / Val / Test** (`1,248` 6-class / `1,440` 8-class, speaker-disjoint) | — | Powers **Stage 2 Audio tab & Stage 4 Video audio (`SVM-RBF`)** |
| `crema_d_audio` | — | — | **Train / Val / Test** (`7,441` usable, speaker-disjoint) | — | Powers **Stage 2 Audio tab & Stage 4 Video audio (`SVM-RBF`)** |
| `ravdess_video_actor01` | — | — | — | — | **Stage 4–7 QA Verification Fixture Only** (120 MP4s) |
| `cmu_mosei_text` / `maec_earnings_calls` / `fmsa_sc` / `csmsa` / `sentibank_vso` / `memotion_3` / `sm_msd` | Excluded | Excluded | Excluded | Investigated / Not Obtained | None |

---

## 10. Training and Evaluation

All models were selected exclusively on **validation Macro-F1** with **held-out test sets untouched until final evaluation**, achieving complete split isolation:

| Phase & Task | Dataset Scope (`Train / Val / Test`) | Selected Production Model | Test Accuracy | Test Macro-F1 | Key Leakage & Split Guarantees | Report |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Phase 3A:** Financial Text Sentiment (3-class) | `26,538 / 3,319 / 4,697` (`34,554` unified clean across 5 sources) | TF-IDF (word 1–2 + char_wb 3–5) + `LinearSVC(class_weight="balanced", C=1.0)` | **0.7862** | **0.7715** | Original `sent_valid`, FiQA test, and grouped PhraseBank/SEntFiN/StockEmotions held disjoint; StockEmotions binary-mapped non-abstained Macro-F1 = **0.7185** (99.40% coverage). | [`PHASE_3A_TRAINING_REPORT.md`](../training/reports/PHASE_3A_TRAINING_REPORT.md) |
| **Phase 3B:** Investor Emotion (12-class) | `8,000 / 1,000 / 1,000` (`StockEmotions`, 12 emotions) | Exp C Separate Emoji+Text TF-IDF + `LogisticRegression(class_weight="balanced", C=1.0)` | **0.3910** | **0.3826** | Preserved exact upstream splits (0 author/ID overlap verified); removing emojis dropped Test Macro-F1 to **0.2143** (`-44.0%` relative). | [`PHASE_3B_INVESTOR_EMOTION_REPORT.md`](../training/investor_emotion/reports/PHASE_3B_INVESTOR_EMOTION_REPORT.md) |
| **Phase 3C:** General Audio Emotion (6-class) | `6,681 / 870 / 946` (`8,497` combined across 115 speakers; `8,881` total usable) | 242-feature NumPy/SciPy DSP + StandardScaler + `SVC(kernel="rbf", C=2.0, probability=True)` | **0.5772** | **0.5768** | 100% **speaker-disjoint** splits (`0` actor overlap between train, val, and test); `1076_MTI_SAD_XX.wav` silent file excluded. | [`PHASE_3C_AUDIO_EMOTION_REPORT.md`](../training/audio_emotion/reports/PHASE_3C_AUDIO_EMOTION_REPORT.md) |

---

## 11. Dataset Limitations

FinSentinel documents and enforces five non-negotiable epistemic boundaries in both code and UI:

1. **General Acted Audio Emotion $\neq$ Financial Sentiment Ground Truth:** `RAVDESS` and `CREMA-D` consist of professional actors speaking neutral scripts in general emotion categories. Vocal anger or sadness in an earnings call or clip does not equate to bearish stock direction; Stage 2 & 4 responses always keep `audio_emotion` (`general_emotion_only=true, financial_sentiment_ground_truth=false`) separate from text sentiment.
2. **OCR Extraction $\neq$ Visual Sentiment Classification:** RapidOCR extracts visible text from screenshots, memes, or charts (`ocr_extracted_text`), which is then scored by Phase 3A/3B. No visual chart, candlestick pattern, mascot imagery, or pixel-level meme classifier has been trained because `Coin-Meme` lacks ground-truth sentiment labels and associated comments cannot serve as visual proxies.
3. **Frame Sampling $\neq$ Direct Video Sentiment Classification:** Stage 4 combines bounded FFmpeg audio extraction (`Phase 3C`) with OpenCV keyframe RapidOCR (`Phase 3D -> 3A/3B`) and optional manual transcripts. No end-to-end multimodal video sentiment model is trained (since `FMSA-SC` was not obtained and `RAVDESS Video Actor 01` is a single-speaker smoke fixture).
4. **Text-Only CMU-MOSEI Material Cannot Train Audio Models:** Because `backend/datasets/raw/audio/cmu_mosei_text` contains only CSV text splits and labels (`0` `.wav`, `.mp4`, or `.csd` files), representing it as an audio/video training resource would be scientifically invalid.
5. **Metadata-Only GIF Records Are Not Actual GIF Media:** `ReactionGIF` contains `22,995` eliciting tweet strings and taxonomy mappings, with only **1** physical `.gif` (`hug.gif`) in local storage; training a visual GIF classifier requires licensed X/Twitter media hydration.

---

## 12. Reproducibility

A researcher cloning FinSentinel can reproduce permitted downloads, Phase 2 standardization, and Phase 3A–3C training from scratch (provided Python 3.11+ and `backend/requirements.txt` are installed):

```bash
# 1. Inspect downloadable tiers without modifying existing raw directories
python backend/collectors/research_downloader.py --list

# 2. Download public research corpora (core_small tier: text & metadata)
python backend/collectors/research_downloader.py --tier core_small

#    Download audio + Actor-01 video fixture + Coin-Meme images separately
python backend/collectors/research_downloader.py --tier core_media

# 3. Reproduce Phase 2 deterministic preprocessing & integrity verification
python backend/preprocessing/run_all.py
python backend/preprocessing/validate_processed.py

# 4. Reproduce Phase 3A / 3B / 3C training pipelines (optional)
python backend/training/prepare_data.py
python backend/training/train_baseline.py
python backend/training/investor_emotion/prepare_data.py
python backend/training/investor_emotion/train_model.py
python backend/training/audio_emotion/prepare_data.py
python backend/training/audio_emotion/extract_features.py
python backend/training/audio_emotion/train_model.py
```

---

## 13. Licensing and Ethical Use

- **License-Gated Local Downloads:** FinSentinel's `/api/datasets/download/{dataset_id}` endpoint strictly permits local bundle downloads **only** for the 5 resources whose licenses explicitly authorize redistribution (`twitter_financial_news` [MIT], `financial_phrasebank` [CC BY-NC-SA 3.0], `fiqa_2018` [CC BY 3.0], `sentfin_1_0` [MIT], and lightweight MIT metadata for `coin_meme`).
- **Official Source Redirection:** Platform ToS-restricted datasets (`stockemotions`, `tweet_eval_semeval`, `reaction_gif`), large non-commercial/ODbL media archives (`ravdess_audio_speech`, `crema_d_audio`, `ravdess_video_actor01`, `telegram_stickers_examples`, `maec_earnings_calls`, `cmu_mosei_text`), and gated/unavailable corpora (`fmsa_sc`, `csmsa`, `sentibank_vso`, `memotion_3`, `sm_msd`) return HTTP `403` on the local download endpoint and link users directly to their official upstream repositories.
- **No Exposure of Private Data or Credentials:** User-uploaded analysis files (`backend/uploads/`), authentication databases (`backend/financial_platform.db`), and `.env` secrets are strictly excluded from the dataset registry and download path allowlist (`backend/datasets/raw` and public baseline CSVs in `backend/data` only).

---

## 14. References

1. Malo, P., Sinha, A., Korhonen, P., Wallenius, J., & Takala, P. (2014). *Good debt or bad debt: Detecting semantic orientations in economic texts.* Journal of the Association for Information Science and Technology (JASIST), 65(4), 782–796. DOI: `10.1002/asi.23258`.
2. Maia, M., Handschuh, S., Freitas, A., Davis, B., McDermott, R., Zarrouk, M., & Balahur, A. (2018). *WWW'18 Open Challenge: Financial Opinion Mining and Question Answering (FiQA).* Companion Proceedings of the Web Conference 2018.
3. Sinha, A., Kedas, S., Kumar, R., & Malo, P. (2022). *SEntFiN 1.0: Entity-aware sentiment analysis for financial news.* JASIST, 73(9), 1314–1335. DOI: `10.1002/asi.24634`.
4. Lee, J., Youn, H. L., Poon, J., & Han, S. C. (2023). *StockEmotions: Discover Investor Emotions for Financial Sentiment Analysis and Multivariate Time Series.* AAAI 2023 Bridge (`arXiv:2301.09279`).
5. zeroshot (2022). *Twitter Financial News Sentiment.* Hugging Face Datasets (`https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment`).
6. Barbieri, F., Camacho-Collados, J., Neves, L., & Espinosa-Anke, L. (2020). *TweetEval: Unified Benchmark and Comparative Evaluation for Tweet Classification.* Findings of EMNLP 2020.
7. Long, H.-W., Wong, N.-M., & Cai, W. (2025). *Coin-Meme: Bridging Culture and Finance: A Multimodal Analysis of Memecoins in the Web3 Ecosystem.* ACM Web Conference (WWW 2025).
8. Livingstone, S. R., & Russo, F. A. (2018). *The Ryerson Audio-Visual Database of Emotional Speech and Song (RAVDESS).* PLoS ONE, 13(5), e0196391. DOI: `10.1371/journal.pone.0196391`.
9. Cao, H., Cooper, D. G., Keutmann, M. K., Gur, R. C., Nenkova, A., & Verma, R. (2014). *CREMA-D: Crowd-sourced Emotional Multimodal Actors Dataset.* IEEE Transactions on Affective Computing, 5(4), 377–390. DOI: `10.1109/TAFFC.2014.2336244`.
10. Li, J., Yang, L., Smyth, B., & Dong, R. (2020). *MAEC: A Multimodal Aligned Earnings Conference Call Dataset for Financial Risk Prediction.* ACM CIKM 2020. DOI: `10.1145/3340531.3412879`.
11. Zadeh, A., Liang, P. P., Poria, S., Cambria, E., & Morency, L.-P. (2018). *Multimodal Language Analysis in the Wild: CMU-MOSEI Dataset and Interpretable Dynamic Fusion Graph.* ACL 2018.
12. Shmueli, B., Ray, S., & Ku, L.-W. (2021). *Happy Dance, Slow Clap: Using Reaction GIFs to Predict Induced Affect on Twitter.* ACL-IJCNLP 2021.
13. Borth, D., Ji, R., Chen, T., Breuel, T., & Chang, S.-F. (2013). *Large-scale Visual Sentiment Ontology and Detectors Using Adjective Noun Pairs.* ACM Multimedia 2013. DOI: `10.1145/2502081.2502282`.
14. Mishra, S., et al. (2023). *Memotion 3: Dataset on Sentiment and Emotion Analysis of Codemixed Hindi-English Memes.* (`arXiv:2303.09892`).
