# DATASET_QUALITY_REPORT.md — Phase 1 Dataset Quality & Suitability Audit

**Project:** FinSentinel — Multimodal Financial Social Media Analytics Platform  
**Audit Date:** 2026-12-13  
**Scope:** Read-only inspection of all files inside [`backend/datasets/raw/`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/datasets/raw) and gated/unavailable entries in [`backend/datasets/metadata/dataset_registry.json`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/datasets/metadata/dataset_registry.json). No datasets were downloaded, modified, or deleted, and no models were trained.

---

## 1. Classification Key

- **A. Ready for preprocessing** — Financial-domain relevant, files verified readable/complete, usable labels present (with documented cleaning rules where needed).
- **B. Suitable only for general emotion recognition** — Valid media/text, but general-domain (not finance); usable **only** on FinSentinel's separate **emotion axis**, never as bullish/bearish financial sentiment.
- **C. Needs additional annotation** — Financial-domain data present, but lacks sentiment/emotion ground-truth labels.
- **D. Requires manual download or authorisation** — Not present on disk due to registration, copyright forms, HTTP 403 portals, API hydration, or third-party cloud hosting.
- **E. Not suitable for the intended modality** — Claimed modality media is missing or insufficient on disk (e.g., text-only CSVs in audio directory, 1 GIF / 3 PNGs only, or pre-extracted features instead of raw audio).

---

## 2. Executive Classification Matrix

| Dataset ID | Target Modality | Actual Media on Disk | Domain | Class | Key Finding |
|---|---|---|---|---|---|
| `twitter_financial_news` | Text | 11,931 CSV tweets | Financial | **A** | Clean, 0 duplicates; 64.9% neutral skew |
| `financial_phrasebank` | Text | 4 splits (`2,264`–`4,846` lines) | Financial (News) | **A** | Clean ZIP/TXT; 5–8 duplicate sentences; non-commercial |
| `fiqa_2018` | Text | 1,213 CSV rows | Financial | **A** | **87 train/val sentence overlaps**; integer `label` inverted (`0`=pos, `2`=neg) |
| `stockemotions` | Text + Emoji | 10,000 labeled + 50,281 processed CSV | Financial | **A** | **9,960/10,000** rows have emojis; 2-class sentiment (no neutral) + 12 emotions; no SPDX file |
| `sentfin_1_0` | Text | 10,753 headlines CSV | Financial (India) | **A** | 67 duplicate titles; **13 rows** fail `ast.literal_eval` (unescaped apostrophes) |
| `tweet_eval_semeval` | Emoji (+Text) | 164,951 TXT tweets | General | **B** | Emojis stripped from input text (used as target labels); no SPDX file |
| `reaction_gif` | Stickers/GIFs | **1 GIF** + 22,995 text JSON | General | **E** | Only 1 `.gif` file on disk; 6,715 IDs unhydrated; 6,245 duplicate texts |
| `telegram_stickers_examples` | Stickers/GIFs | **3 PNGs** + README | General | **E** | Sample-only (3 unlabeled PNGs); full dataset requires `--tier extended` / multi-GB |
| `coin_meme` | Images (+Text) | **3,584 JPGs** + 3,751 CSV + 223k comments | Financial (Web3) | **C** | **Zero sentiment/emotion labels**; 2 `.DS_Store` files; `comment_id` is `'[reply]'` everywhere |
| `ravdess_audio_speech` | Audio | **1,440 WAVs** (24 actors) | General | **B** | 0 corrupt WAVs; acted neutral sentences (8 emotions); non-commercial |
| `crema_d_audio` | Audio | **7,442 WAVs** (91 actors) | General | **B** | 0 corrupt WAVs; 1 filename intensity typo (`X`); crowd vote CSVs absent |
| `cmu_mosei_text` | Audio (stored) | **0 audio/video**, 22,788 CSV rows | General | **E** | Text/ASR CSVs only — no audio/video/.csd files on disk |
| `maec_earnings_calls` | Audio (stored) | **0 raw audio**, 3,443 transcripts + `features.csv` | Financial | **E / C** | Pre-extracted acoustic features + transcripts (no WAV/MP3); volatility targets, not sentiment |
| `ravdess_video_actor01` | Video | **120 MP4s** (Actor 01 only) | General | **B** | 0 corrupt MP4s (`60` AV + `60` video-only); single speaker only; non-commercial |
| `csmsa` | Stickers/GIFs | 0 files | General | **D** | Copyright form + email + Google Form approval required |
| `sentibank_vso` | Images | 0 files | General | **D** | HTTP 403 to automated HTTP clients; manual browser download |
| `memotion_3` | Images | 0 files | General | **D** | Workshop registration via De-Factify 2 required |
| `fmsa_sc` | Video | 0 files | Financial | **D** | 16 GB `feature.pkl` on Baidu Cloud (`pwd=fmsa`) |
| `sm_msd` | Images | 0 files | General | **D** | Upstream GitHub repo returned HTTP 404 Not Found |

---

## 3. Detailed Per-Dataset Audit

### 3.1 Text Datasets

#### 1. Twitter Financial News Sentiment (`twitter_financial_news`)
- **Modality:** Text (`backend/datasets/raw/text/twitter_financial_news/`)
- **Actual Sample Count:** **11,931** (`sent_train.csv`: 9,543; `sent_valid.csv`: 2,388) — matches registry.
- **File Formats:** CSV (`text`, `label`). Readable, 0 nulls, 0 exact duplicate texts. 50 rows contain Unicode emojis.
- **Labels Available:** `0` = Bearish (`1,789`), `1` = Bullish (`2,398`), `2` = Neutral (`7,744`).
- **Original Source & License:** `https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment`, **MIT** (documented in registry/repo; HF `README.md` not copied locally).
- **Financial-Domain Relevance:** **High** — financial tweets/news with `$TICKER` cashtags.
- **Missing Files / Quality Issues:** No missing data files; strong class imbalance (64.9% neutral).
- **Recommended Use & Class:** **A — Ready for preprocessing** (primary financial text benchmark).

#### 2. Financial PhraseBank v1.0 (`financial_phrasebank`)
- **Modality:** Text (`backend/datasets/raw/text/financial_phrasebank/`)
- **Actual Sample Count:** `Sentences_AllAgree.txt`: **2,264** (`neutral: 1,391`, `positive: 570`, `negative: 303`); `Sentences_75Agree.txt`: **3,453**; `Sentences_66Agree.txt`: **4,217**; `Sentences_50Agree.txt`: **4,846**. Matches ZIP contents (`testzip() == None`, 0 malformed lines).
- **File Formats:** ZIP + `@`-delimited UTF-8 TXT (`sentence@label`).
- **Labels Available:** `positive`, `negative`, `neutral`.
- **Original Source & License:** `https://huggingface.co/datasets/takala/financial_phrasebank` (Malo et al., 2014), **CC BY-NC-SA 3.0** (`License.txt` and `README.txt` verified on disk; non-commercial only).
- **Financial-Domain Relevance:** **High** — formal financial news wire sentences (not social media).
- **Missing Files / Quality Issues:** `5`, `5`, `6`, and `8` exact duplicate sentences across the 4 splits respectively.
- **Recommended Use & Class:** **A — Ready for preprocessing** (use `50Agree`–`AllAgree` for formal news evaluation and domain-transfer experiments).

#### 3. FiQA 2018 Task 1 (`fiqa_2018`)
- **Modality:** Text (`backend/datasets/raw/text/fiqa_2018/`)
- **Actual Sample Count:** **1,213** (`train.csv`: 961; `validation.csv`: 102; `test.csv`: 150) — matches registry.
- **File Formats:** CSV (`sentence`, `snippets`, `target`, `sentiment_score`, `aspects`, `format`, `label`). 0 nulls. Mix of social `post` and news `headline`.
- **Labels Available:** Continuous `sentiment_score` (`-0.938` to `+0.975`), aspect taxonomy, and discrete `label` (`0`, `1`, `2`).
- **Original Source & License:** `https://huggingface.co/datasets/pauri32/fiqa-2018` (from WWW'18 FiQA Challenge), **CC BY 3.0** (license not bundled as a file inside the HF repo).
- **Financial-Domain Relevance:** **High** — financial microblogs and news headlines.
- **Data Quality Issues (Critical):**
  1. **Train/Validation Leakage:** **87 of 102** `validation.csv` sentences also exist in `train.csv`, and `validation.csv` contains **15 internal duplicates** (`102` duplicate `(sentence, target)` pairs in combined splits; `test.csv` has 0 overlap).
  2. **Inverted Label Mapping:** Discrete `label=0` maps to **positive** `sentiment_score` (mean `+0.409`), `label=1` maps to **neutral** (mean `-0.0006`), and `label=2` maps to **negative** (mean `-0.413`) — opposite to Twitter Financial News (`0=Bearish`, `1=Bullish`).
- **Recommended Use & Class:** **A — Ready for preprocessing** (must deduplicate train/val overlap and remap labels using `sentiment_score` or explicit mapping before use).

#### 4. StockEmotions (`stockemotions`)
- **Modality:** Text + Embedded Emojis (`backend/datasets/raw/text/stockemotions/`)
- **Actual Sample Count:** **10,000** annotated (`train`: 8,000; `val`: 1,000; `test`: 1,000) + **50,281** processed StockTwits utterances (`processed_stockemo.csv`). Matches registry. 0 nulls, 0 duplicate IDs.
- **Emoji Verification:** **9,960 / 10,000 (99.6%)** annotated records contain literal Unicode emojis in `original`.
- **File Formats:** CSV (`id`, `date`, `ticker`, `emo_label`, `senti_label`, `original`, `processed`).
- **Labels Available:** Binary financial sentiment (`bullish`: 5,474; `bearish`: 4,526 — **no `neutral` class**; `processed_stockemo.csv` uses capitalized `Bullish`/`Bearish`) + 12 investor emotions (`optimism`, `excitement`, `anxiety`, `disgust`, `belief`, `ambiguous`, `amusement`, `confusion`, `anger`, `panic`, `surprise`, `depression`).
- **Original Source & License:** `https://github.com/adlnlp/StockEmotions` (Lee et al., arXiv:2301.09279). **No `LICENSE` file in repo**; README specifies StockTwits & Yahoo Finance ToS academic compliance.
- **Missing Files / Quality Issues:** `price/*.csv` (38 ticker price series) were not downloaded; `processed_stockemo.csv` has 2 duplicate `original` texts and `Bullish`/`Bearish` casing mismatch vs `bullish`/`bearish`.
- **Recommended Use & Class:** **A — Ready for preprocessing** (highest-value financial social + emoji + investor-emotion corpus; handle missing `neutral` class carefully when merging with 3-class datasets).

#### 5. SEntFiN 1.0 (`sentfin_1_0`)
- **Modality:** Text (`backend/datasets/raw/text/sentfin_1_0/`)
- **Actual Sample Count:** **10,753** headlines (`SEntFiN.csv`) + **1,010** entity rows (`entity_list_comprehensive.csv`). Matches registry. 0 nulls.
- **File Formats:** CSV (`S No.`, `Title`, `Decisions`, `Words`).
- **Labels Available:** Entity-level `positive` (`5,060`), `neutral` (`5,507`), `negative` (`3,804`) across `2,834` multi-entity rows.
- **Original Source & License:** `https://github.com/pyRis/SEntFiN` (Sinha et al., 2022), **MIT** (`LICENSE` verified on disk).
- **Data Quality Issues:** `67` duplicate `Title` strings; **13 rows** in `Decisions` fail `ast.literal_eval()` due to unescaped apostrophes inside single-quoted keys (e.g., `'Osian's Art Fund'`, `'Moody's'`, `'Dr Reddy's Labs'`). Primarily Indian equity news (NSE500).
- **Recommended Use & Class:** **A — Ready for preprocessing** (add regex/quoted-apostrophe parser during normalization).

---

### 3.2 Emoji Datasets

#### 6. SemEval / TweetEval (`tweet_eval_semeval`)
- **Modality:** Emoji + Text (`backend/datasets/raw/emoji/tweet_eval_semeval/`)
- **Actual Sample Count:** `emoji`: **100,000** (`45k`/`5k`/`50k`); `emotion`: **5,052** (`3,257`/`374`/`1,421`); `sentiment`: **59,899** (`45,615`/`2,000`/`12,284`) → **164,951** total. 0 line mismatches, 0 empty texts.
- **File Formats:** Plain-text line-aligned splits (`*_text.txt`, `*_labels.txt`, `mapping.txt`).
- **Labels Available:** 20 emoji classes (`emoji`), 4 emotions (`anger`, `joy`, `optimism`, `sadness`), 3 sentiments (`negative`, `neutral`, `positive`).
- **Original Source & License:** `https://github.com/cardiffnlp/tweeteval` (SemEval-2017/2018 tasks). **No `LICENSE` file in repo** (academic benchmark subject to Twitter ToS).
- **Financial-Domain Relevance:** **Low (General Twitter only)**. Also note that in the `emoji` task, literal Unicode emojis were stripped from input text (only `84/100,000` remain) because the emoji itself is the target label. Duplicate texts exist (`493` in `emoji/train`, `25` in `emotion/train`, `28` in `sentiment/train`).
- **Recommended Use & Class:** **B — Suitable only for general emotion recognition** / emoji-context pretraining (not financial sentiment).

---

### 3.3 Stickers and GIFs

#### 7. ReactionGIF (`reaction_gif`)
- **Modality Claimed vs Actual:** Placed in `stickers/`, but **only 1 actual `.gif` file (`hug.gif`, 306×320, 34 frames)** exists on disk. The remaining records are JSON text + reaction labels.
- **Actual Sample Count:** `ReactionGIF.json`: **22,995** tweet texts + 43 labels; `ReactionGIF.ids.json`: **29,710** ID pairs (`6,715` missing from `ReactionGIF.json`); `Reactions2GoEmotions.csv`: 43→27 emotion map.
- **Original Source & License:** `https://huggingface.co/datasets/julien-c/reactiongif` & `https://github.com/bshmueli/ReactionGIF` (ACL 2021). **No explicit SPDX license** in repo.
- **Data Quality Issues:** `6,245` duplicate eliciting tweet texts; no reply GIF binaries due to X/Twitter ToS (`fetch-tweets.py` requires X API credentials); general domain (not financial).
- **Recommended Use & Class:** **E — Not suitable for the intended modality** (cannot train a visual GIF/sticker model from 1 GIF; text+label subset is **B** general affect, and GIF media requires **D** X API hydration).

#### 8. Telegram Stickers Examples (`telegram_stickers_examples`)
- **Modality Claimed vs Actual:** **Only 3 unlabeled sample PNG files** (`1.png` 512×288, `2.png` 512×512, `3.png` 512×499) + `README.md` exist on disk.
- **Original Source & License:** `https://huggingface.co/datasets/nyuuzyou/stickers`, **WTFPL** (declared in README; sticker pack art copyright belongs to creators).
- **Missing Files / Quality Issues:** Static PNGs only (animated stickers excluded upstream); general domain (not financial); actual 672,911 stickers (`val.zip` 706.6 MB, `test.zip` 744 MB, `train.zip` ~120 GB) are not downloaded.
- **Recommended Use & Class:** **E — Not suitable for the intended modality** in current 3-image sample state (if `val.zip` is downloaded via `--tier extended`, it is **B** general emoji-sticker mapping only).

---

### 3.4 Images and Financial Memes

#### 9. Coin-Meme (`coin_meme`)
- **Modality:** Images + Text + Market Metrics (`backend/datasets/raw/images/coin_meme/`)
- **Actual Sample Count:** `destription+finance.csv`: **3,751** memecoins; `comments.csv`: **223,228** comments; `Image/image1..10.zip`: **3,584 valid `.jpg` images** (+ 2 macOS `.DS_Store` entries = 3,586 zip entries; **167 memecoins lack images**).
- **File Formats:** CSV + ZIP of `.jpg` images (varied resolutions such as `500×500`, `400×400`, `1000×1000` — not resized to 224×224 as README code snippet describes).
- **Labels Available:** **ZERO sentiment or emotion labels.** Only financial/market metrics (`mCap`, `createdAt`, `bonding_completeTime`) and comment `likes` (`0`–`704`).
- **Original Source & License:** `https://github.com/hwlongCUHK/Coin-Meme` (Long et al., ACM WWW'25), **MIT** (`LICENSE` verified on disk).
- **Financial-Domain Relevance:** **High (Web3/crypto memecoin domain)**.
- **Data Quality Issues:** **No sentiment/emotion ground truth**; `527` missing `description`s and `543` duplicate descriptions in `destription+finance.csv`; `comment_id` in `comments.csv` is identically `'[reply]'` across all 223,228 rows; 2 `.DS_Store` files inside `image2.zip` and `image4.zip`.
- **Recommended Use & Class:** **C — Needs additional annotation** (excellent raw financial meme + comment corpus, but requires human/dual-annotator sentiment labeling before supervised sentiment training).

---

### 3.5 Audio Datasets

#### 10. RAVDESS Audio Speech (`ravdess_audio_speech`)
- **Modality:** Audio (`backend/datasets/raw/audio/ravdess_audio_speech/`)
- **Actual Sample Count:** **1,440** `.wav` files across **24** actors (`0` corrupt WAVs; durations `2.94s–5.27s`, mean `3.70s`). Matches registry.
- **File Formats:** ZIP (`testzip() == None`) + extracted PCM `.wav`.
- **Labels Available:** 8 acted emotions (`neutral`: 96; `calm`, `happy`, `sad`, `angry`, `fearful`, `disgust`, `surprised`: 192 each) + intensity (`normal`, `strong`), encoded in filenames.
- **Original Source & License:** `https://zenodo.org/records/1188976` (Livingstone & Russo, 2018), **CC BY-NC-SA 4.0** (non-commercial only; no `LICENSE` file inside zip).
- **Financial-Domain Relevance:** **None (General acted emotion only)** — actors speak two neutral non-financial sentences. Must remain strictly separated from financial bullish/bearish sentiment.
- **Recommended Use & Class:** **B — Suitable only for general emotion recognition** (Axis 2 vocal emotion classifier).

#### 11. CREMA-D Audio (`crema_d_audio`)
- **Modality:** Audio (`backend/datasets/raw/audio/crema_d_audio/`)
- **Actual Sample Count:** **7,442** `.wav` files across **91** actors (`0` corrupt WAVs; durations `1.27s–5.00s`, mean `2.54s`), `SentenceFilenames.csv` (**7,442** rows), `VideoDemographics.csv` (**91** actors, 0 nulls).
- **File Formats:** TAR.GZ + extracted `.wav` + CSV.
- **Labels Available:** 6 actor-intended emotions (`ANG`: 1,271; `DIS`: 1,271; `FEA`: 1,271; `HAP`: 1,271; `SAD`: 1,271; `NEU`: 1,087) + intensity (`XX`: 6,076; `HI`: 455; `LO`: 455; `MD`: 455; **`X`: 1 filename anomaly**).
- **Original Source & License:** `https://github.com/CheyneyComputerScience/CREMA-D` + `https://huggingface.co/datasets/myleslinder/crema-d`, **ODbL v1.0** (`LICENSE.txt` verified on disk; upstream authors request filling out their community Google Form).
- **Missing Files / Quality Issues:** Crowd-sourced human listener rating files (`finishedEmoResponses.csv`, `finishedResponses.csv`) were not downloaded; 1 filename has intensity code `X` instead of `XX`; non-financial acted speech.
- **Recommended Use & Class:** **B — Suitable only for general emotion recognition** (Axis 2 vocal emotion classifier).

#### 12. CMU-MOSEI Aligned Text Splits (`cmu_mosei_text`)
- **Modality Claimed vs Actual:** Placed under `audio/`, but **0 audio, 0 video, and 0 `.csd` files exist on disk**. Contains CSV text/ASR transcripts and labels only.
- **Actual Sample Count:** **22,788** utterances (`train`: 16,274; `val`: 1,861; `test`: 4,653) across **3,217** YouTube video IDs; 0 nulls, 0 full-row duplicates, `129` duplicate `text` strings across splits.
- **Labels Available:** Continuous sentiment (`-3.0` to `+3.0`) + 6 continuous emotion intensities (`happy`, `sad`, `anger`, `surprise`, `disgust`, `fear`).
- **Original Source & License:** `https://huggingface.co/datasets/vintp/CMU-Mosei-text` (derived from `CMU-MultiComp-Lab/CMU-MultimodalSDK`, Zadeh et al., 2018). **No license file bundled**.
- **Financial-Domain Relevance:** **None (General YouTube opinion monologues)**.
- **Recommended Use & Class:** **E — Not suitable for the intended modality** (cannot train audio/video models without downloading multi-GB `.csd`/media via `CMU-MultimodalSDK` or `MultiBench`; text column alone is **B** general emotion/sentiment).

#### 13. MAEC Earnings Calls (`maec_earnings_calls`)
- **Modality Claimed vs Actual:** Placed under `audio/`, but `MAEC-master.zip` (`testzip() == None`) contains **0 raw audio (`.wav`/`.mp3`) or video recordings**. Contains **3,443** `text.txt` transcripts, **3,443** pre-extracted 29-column numeric acoustic `features.csv` files (`Mean pitch`, `Mean intensity`, etc.), and **2,388** other CSVs.
- **Original Source & License:** `https://github.com/Earnings-Call-Dataset/MAEC-A-Multimodal-Aligned-Earnings-Conference-Call-Dataset-for-Financial-Risk-Prediction` (CIKM 2020), **CC BY-SA 4.0** (`LICENSE` verified inside zip).
- **Labels Available & Domain:** **Financial-specific** (S&P 1500 earnings calls), but targets **post-call financial risk / stock volatility**, NOT bullish/bearish sentiment or emotion.
- **Recommended Use & Class:** **E — Not suitable for the intended modality** as raw audio/STT training (0 audio recordings), and **C — Needs additional annotation** if used for sentiment rather than volatility/risk. *(Can be used in future work as aligned transcript + pre-extracted prosody features.)*

---

### 3.6 Video Datasets

#### 14. RAVDESS Video Speech Sample (`ravdess_video_actor01`)
- **Modality:** Video (+Audio) (`backend/datasets/raw/video/ravdess_video_actor01/`)
- **Actual Sample Count:** **120** `.mp4` files (`0` corrupt via OpenCV; durations `3.17s–5.00s`, mean `3.75s`) for **Actor 01 only**: `60` full audio-visual (`01-*`) + `60` video-only (`02-*`).
- **Labels Available:** Same 8 general acted emotions as `ravdess_audio_speech`.
- **Original Source & License:** `https://zenodo.org/records/1188976`, **CC BY-NC-SA 4.0** (non-commercial).
- **Data Quality Issues:** Single actor only (no speaker generalization); general acted emotion only, not financial social-media video.
- **Recommended Use & Class:** **B — Suitable only for general emotion recognition** (currently suitable only as a smoke-test/demo fixture unless more actors are downloaded).

---

### 3.7 Manual-Access & Unavailable Datasets (Not Downloaded)

| Dataset ID | Status | Classification | Reason & Verified Access Path |
|---|---|---|---|
| `csmsa` | Not downloaded | **D** | Signed copyright form emailed to `logosg@foxmail.com` + Google Form approval required. |
| `sentibank_vso` | Not downloaded | **D** | Columbia DVMM portal returned `HTTP 403`; requires manual browser download (`http://www.ee.columbia.edu/ln/dvmm/vso/download.html`). |
| `memotion_3` | Not downloaded | **D** | GitHub repo holds notebook only; meme data requires De-Factify 2 workshop registration (`https://aiisc.ai/defactify2/`). |
| `fmsa_sc` | Not downloaded | **D** | 16 GB `feature.pkl` (1,247 stock comment videos) hosted on Baidu Cloud (`pwd=fmsa`); requires manual Baidu Netdisk download. |
| `sm_msd` | Unavailable | **D** | Reported GitHub URL (`MR-YQZ/Social-Media-MultiSent-Dataset-SM-MSD`) returned `HTTP 404 Not Found`. |

---

## 4. Critical Gaps Before Model Training & Next-Phase Recommendation

1. **Modality Coverage Reality Check:**
   - **Text:** Strong financial coverage (`twitter_financial_news`, `financial_phrasebank`, `fiqa_2018`, `stockemotions`, `sentfin_1_0` = **36,161+ annotated financial records** after cleaning/deduplication).
   - **Emoji:** Strong financial emotion/emoji data via `stockemotions` (**9,960** emoji-rich financial tweets) + general Twitter emoji/emotion via `tweet_eval_semeval`.
   - **Audio (General Emotion Only):** Strong coverage (`1,440` RAVDESS + `7,442` CREMA-D = **8,882 verified `.wav` clips**) strictly for **Axis 2 (vocal emotion)**, NOT financial sentiment.
   - **Images (Financial Memes):** `coin_meme` provides **3,584** valid Web3 meme images + **223,228** comments, but has **0 sentiment labels**.
   - **Stickers/GIFs & Financial Video:** **No usable visual sticker/GIF training corpus or labeled financial video corpus is currently on disk.**
2. **Recommended Next Phase — Phase 2 (Preprocessing, Deduplication & Targeted Pilot Annotation):**
   1. **Build `backend/preprocessing/` pipelines for Class A & Class B datasets first:**
      - Normalize and deduplicate the 5 Class A financial text/emoji datasets (fixing `fiqa_2018` train/val leakage and inverted integer labels, and fixing `sentfin_1_0`'s 13 unescaped apostrophes) into standardized CSV/JSONL under `backend/datasets/processed/{text,emoji}/`.
      - Normalize RAVDESS + CREMA-D audio metadata and emotion label taxonomies under `backend/datasets/processed/audio/` strictly tagged as `axis=emotion` (`general_emotion_only=true`).
   2. **Close the visual/sticker/video gaps before training non-text sentiment models:**
      - Either annotate a subset of `coin_meme` images/comments via FinSentinel's dual-annotator `/collection` workflow (converting Class C → Class A), or manually obtain `CSMSA` / `FMSA-SC` (Class D) and/or collect permitted primary financial social media data (Reddit/YouTube/StockTwits).
   3. **Do NOT train image, sticker/GIF, or video financial sentiment models** until labeled visual/video financial data exists — keep FinSentinel's honest per-modality boundaries intact.
