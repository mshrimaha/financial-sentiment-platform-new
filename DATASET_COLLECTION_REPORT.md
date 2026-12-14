# DATASET_COLLECTION_REPORT.md — Phase 1 Research Dataset Integration

**Project:** FinSentinel — Multimodal Financial Social Media Analytics Platform  
**Collection Date:** 2026-12-13  
**Downloader Script:** [`backend/collectors/research_downloader.py`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/collectors/research_downloader.py)  
**Registry & Metadata:**
- [`backend/datasets/metadata/dataset_registry.json`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/datasets/metadata/dataset_registry.json)
- [`backend/datasets/metadata/source_information.json`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/datasets/metadata/source_information.json)
- [`backend/datasets/metadata/dataset_licenses.json`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/datasets/metadata/dataset_licenses.json)

All existing files in [`backend/data/`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/data), [`backend/app/`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/app), and [`frontend/`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/frontend) were left untouched. [`.gitignore`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/.gitignore) was updated to exclude `backend/datasets/raw/**`, `backend/datasets/processed/**`, and collector credential files while keeping `.gitkeep` and `backend/datasets/metadata/*.json` tracked.

---

## 1. Summary of Integrated & Downloaded Datasets (14 Verified on Disk)

| Modality | Dataset ID | Dataset Name | Format | Verified Samples | Raw Disk Size | License | Local Path |
|---|---|---|---|---:|---:|---|---|
| **Text** | `twitter_financial_news` | Twitter Financial News Sentiment | CSV | 11,931 (`9,543` train / `2,388` val) | 1.04 MB | MIT | `backend/datasets/raw/text/twitter_financial_news` |
| **Text** | `financial_phrasebank` | Financial PhraseBank v1.0 | `@`-delimited TXT + ZIP | `2,264` (AllAgree) / `4,846` (50Agree) | 2.58 MB | CC BY-NC-SA 3.0 | `backend/datasets/raw/text/financial_phrasebank` |
| **Text** | `fiqa_2018` | FiQA 2018 Financial Sentiment (Task 1) | CSV | 1,213 (`961` train / `102` val / `150` test) | 0.19 MB | CC BY 3.0 | `backend/datasets/raw/text/fiqa_2018` |
| **Text (+Emoji)** | `stockemotions` | StockEmotions (StockTwits) | CSV | 10,000 annotated + 50,281 processed | 15.45 MB | Academic / StockTwits & Yahoo ToS | `backend/datasets/raw/text/stockemotions` |
| **Text** | `sentfin_1_0` | SEntFiN 1.0 (Entity-Level News) | CSV | 10,753 headlines + 1,010 entities | 1.15 MB | MIT | `backend/datasets/raw/text/sentfin_1_0` |
| **Emoji (+Text)** | `tweet_eval_semeval` | SemEval / TweetEval (`emoji`, `emotion`, `sentiment`) | TXT + `mapping.txt` | 164,951 (`100k` emoji + `5,052` emotion + `59,899` sentiment) | 13.90 MB | Academic (no SPDX in repo) | `backend/datasets/raw/emoji/tweet_eval_semeval` |
| **Stickers / GIFs** | `reaction_gif` | ReactionGIF (ACL 2021) | JSONL + CSV + GIF | 22,995 text records, 29,710 ID pairs, 43 labels, 1 sample GIF | 8.32 MB | Academic (no SPDX in repo) | `backend/datasets/raw/stickers/reaction_gif` |
| **Stickers / GIFs** | `telegram_stickers_examples` | Telegram Stickers (`nyuuzyou/stickers`) | PNG + README | 3 local sample PNGs (`672,911` upstream) | 0.74 MB | WTFPL | `backend/datasets/raw/stickers/telegram_stickers_examples` |
| **Images (+Text)** | `coin_meme` | Coin-Meme (Web3 Financial Memes, WWW'25) | CSV + ZIP (images/comments) | 3,751 memecoins, 223,228 comments, 3,586 images | 225.22 MB | MIT | `backend/datasets/raw/images/coin_meme` |
| **Audio** | `ravdess_audio_speech` | RAVDESS Audio Speech (Actors 01–24) | ZIP + extracted WAV | 1,440 WAV files (24 actors) | 761.81 MB | CC BY-NC-SA 4.0 | `backend/datasets/raw/audio/ravdess_audio_speech` |
| **Audio** | `crema_d_audio` | CREMA-D Audio Speech + Metadata | TAR.GZ + extracted WAV + CSV | 7,442 WAV files (91 actors) | 1,026.95 MB | ODbL v1.0 | `backend/datasets/raw/audio/crema_d_audio` |
| **Audio (+Text)** | `cmu_mosei_text` | CMU-MOSEI Aligned Text Splits (`vintp/CMU-Mosei-text`) | CSV | 22,788 (`16,274` train / `1,861` val / `4,653` test) | 6.25 MB | CC BY-SA 4.0 / CMU Research | `backend/datasets/raw/audio/cmu_mosei_text` |
| **Audio (+Text)** | `maec_earnings_calls` | MAEC Aligned Earnings Calls (CIKM 2020) | ZIP (TXT + CSV) | 3,443 transcripts + 3,443 acoustic feature CSVs | 76.69 MB | CC BY-SA 4.0 | `backend/datasets/raw/audio/maec_earnings_calls` |
| **Video (+Audio)** | `ravdess_video_actor01` | RAVDESS Video Speech Sample (Actor 01) | ZIP + extracted MP4 | 120 MP4 files (Actor 01 of 24) | 1,063.51 MB | CC BY-NC-SA 4.0 | `backend/datasets/raw/video/ravdess_video_actor01` |

---

## 2. Detailed Modality Breakdown & Source Verification

### 2.1 Text
1. **Twitter Financial News Sentiment** — Copied verbatim from existing `backend/data/` (`sent_train.csv`, `sent_valid.csv`). Source verified on Hugging Face (`zeroshot/twitter-financial-news-sentiment`, MIT, `gated=False`). Labels: `0` (Bearish), `1` (Bullish), `2` (Neutral).
2. **Financial PhraseBank v1.0** — Copied & extracted from existing `backend/data/FinancialPhraseBank-v1.0.zip`. Source verified on Hugging Face (`takala/financial_phrasebank`, CC BY-NC-SA 3.0, non-commercial research only). All four agreement splits extracted (`AllAgree`: 2,264; `75Agree`: 3,453; `66Agree`: 4,217; `50Agree`: 4,846).
3. **FiQA 2018 Task 1** — Downloaded from `https://huggingface.co/datasets/pauri32/fiqa-2018` (`CC-BY-3.0`, `gated=False`). Contains `train.csv` (961), `validation.csv` (102), `test.csv` (150) with `sentence`, `snippets`, `target`, `sentiment_score` (continuous), `aspects`, `format` (`post`/`headline`), and `label` (`0`/`1`/`2`). *(Note: `TheFinAI/en-fiqa-absa` on HF is `gated=auto` and requires logging in and accepting dataset terms.)*
4. **StockEmotions** — Downloaded from `https://github.com/adlnlp/StockEmotions` (arXiv:2301.09279, AAAI 2023 Bridge). Contains `train_stockemo.csv` (8,000), `val_stockemo.csv` (1,000), `test_stockemo.csv` (1,000) with `senti_label` (`bullish`/`bearish`) + `emo_label` (12 behavioral finance emotions), plus `processed_stockemo.csv` (50,281 StockTwits posts preserving emojis and cashtags). No SPDX license file in repo; README states compliance with StockTwits/Yahoo Finance terms for academic research.
5. **SEntFiN 1.0** — Downloaded from `https://github.com/pyRis/SEntFiN` (`MIT`). Contains `SEntFiN.csv` (10,753 headlines with entity-sentiment JSON decisions) and `entity_list_comprehensive.csv` (1,010 entities).

### 2.2 Emoji
1. **SemEval / TweetEval (`cardiffnlp/tweeteval`)** — Downloaded raw `.txt` splits from `https://github.com/cardiffnlp/tweeteval` (avoiding parquet dependencies):
   - `emoji` (SemEval-2018 Task 2): 100,000 tweets across 20 emoji classes (`mapping.txt`).
   - `emotion` (SemEval-2018 Task 1): 5,052 tweets (`anger`, `joy`, `optimism`, `sadness`).
   - `sentiment` (SemEval-2017 Task 4A): 59,899 tweets (`negative`, `neutral`, `positive`).
2. **StockEmotions** — Also serves financial emoji research because `original` and `processed` fields retain StockTwits emojis alongside investor emotion & sentiment labels.
3. **Identified Gap:** No standalone open academic dataset exists specifically for *financial-only emoji prediction*.

### 2.3 Stickers and GIFs
1. **ReactionGIF (`julien-c/reactiongif` / `bshmueli/ReactionGIF`)** — Downloaded `ReactionGIF.json` (22,995 text records + 43 GIF reaction labels), `ReactionGIF.ids.json` (29,710 tweet ID pairs), `labels.txt`, `Reactions2GoEmotions.csv`, `hug.gif`, and `fetch-tweets.py`. **Access limitation:** Reply GIF binaries are not redistributed due to X/Twitter Developer Terms; hydrating reply media requires valid X API credentials in `fetch-tweets.py`.
2. **Telegram Stickers (`nyuuzyou/stickers`)** — Downloaded `README.md` + 3 example PNGs (`WTFPL`). Full dataset has 672,911 static sticker PNGs mapped to 1,276 Unicode emojis (>120 GB raw; `dataset_resized/val.zip` is 706.6 MB, scripted under `--tier extended`).
3. **CSMSA (`Logos23333/CSMSA`, COLING 2022)** — **Manual access required (not downloaded):** Requires signing a copyright announcement, emailing `logosg@foxmail.com`, and submitting the Google Form (`https://forms.gle/UaU7DG25DmZBSjBH6`) to receive Google Drive access.
4. **MIT GIFGIF (`McGillAISociety/gif-sentiment-analysis`)** — GitHub repository contains training code only (`rick/data/.placeholder` is empty; raw MIT GIFGIF files are not hosted in the repo).
5. **Identified Gap:** No financial-specific labelled sticker/GIF benchmark currently exists in open academic repositories.

### 2.4 Images and Financial Memes
1. **Coin-Meme (`hwlongCUHK/Coin-Meme`, ACM WWW'25)** — Downloaded (`MIT`). Contains 3,751 Web3 memecoins (`destription+finance.csv`), 223,228 community comments (`comments.csv.zip`), and 3,586 meme/logo RGB images (`Image/image1..10.zip`).
2. **SentiBank / Visual Sentiment Ontology (`ee.columbia.edu/ln/dvmm/vso/download.html`)** — **Manual browser access required (not downloaded):** Columbia DVMM portal returned `HTTP 403 Forbidden` to automated clients. Visit `http://www.ee.columbia.edu/ln/dvmm/vso/download.html` or `http://mvso.cs.columbia.edu/` in a browser to download VSO/SentiBank/MVSO manually into `backend/datasets/raw/images/sentibank_vso/`.
3. **SM-MSD (`MR-YQZ/Social-Media-MultiSent-Dataset-SM-MSD`)** — **Unavailable (`HTTP 404 Not Found`):** The reported GitHub repository does not exist publicly at that URL; requires contacting the paper's authors for dataset access.
4. **Memotion 3.0 (`Shreyashm16/Memotion-3.0`)** — **Manual workshop access required (not downloaded):** GitHub hosts the baseline notebook (`Apache-2.0`) only; labeled Hinglish/English meme archives were distributed through the De-Factify 2 workshop (`https://aiisc.ai/defactify2/`).

### 2.5 Audio
1. **RAVDESS Audio Speech (`zenodo/1188976`)** — Downloaded & extracted `Audio_Speech_Actors_01-24.zip` (**1,440** WAV files across 24 actors, 8 emotions; `CC BY-NC-SA 4.0`, non-commercial only).
2. **CREMA-D (`CheyneyComputerScience/CREMA-D` + `myleslinder/crema-d`)** — Downloaded metadata CSVs (`SentenceFilenames.csv`, `VideoDemographics.csv`) + extracted **7,442** WAV files (`crema_d.tar.gz`, `ODbL v1.0`). *(Note: Upstream CREMA-D authors request filling out their community tracking Google Form at `https://docs.google.com/forms/d/e/1FAIpQLSdvOR994_Hsx7OkBU3oCzluXcmxw2P1nr-zBxcPgVBNLdD9Eg/viewform`.)*
3. **CMU-MOSEI (`CMU-MultiComp-Lab/CMU-MultimodalSDK` + `vintp/CMU-Mosei-text`)** — Downloaded aligned text sentiment & 6-emotion splits (**22,788** utterances with `text` and `ASR` transcripts). Full acoustic/visual `.csd` sequences require installing `CMU-MultimodalSDK` (`mmsdk`) or downloading MultiBench aligned HDF5/pickle files (multi-GB).
4. **MAEC (`Earnings-Call-Dataset/MAEC...`, CIKM 2020)** — Downloaded `MAEC-master.zip` (`CC BY-SA 4.0`), containing **3,443** aligned S&P 1500 earnings conference call transcripts and **3,443** acoustic `features.csv` files.

### 2.6 Video
1. **RAVDESS Video Speech Sample (`zenodo/1188976`)** — Downloaded & extracted `Video_Speech_Actor_01.zip` (**120** `.mp4` files for Actor 01; `CC BY-NC-SA 4.0`). Actors 02–24 (~23.5 GB total) can be downloaded individually from Zenodo Record 1188976 if needed.
2. **FMSA-SC (`sunlitsong/FMSA-SC-dataset`)** — **Manual download required (not downloaded):** GitHub hosts training code and `.pth` checkpoints only; the 16 GB `feature.pkl` dataset (1,247 stock comment videos) is hosted exclusively on Baidu Cloud (`https://pan.baidu.com/s/1psQAiTEMPIlUX-ywW-YwAA?pwd=fmsa`, password `fmsa`), which requires manual download via Baidu Netdisk into `backend/datasets/raw/video/fmsa_sc/`.
3. **CMU-MOSEI Video / Full Multimodal** — Multi-GB raw/aligned sequences available via `CMU-MultimodalSDK` (`https://github.com/CMU-MultiComp-Lab/CMU-MultimodalSDK`) or MultiBench (`https://github.com/pliang279/MultiBench`).

---

## 3. Reproducing or Extending Downloads

```bash
# List all configured datasets and tiers
python backend/collectors/research_downloader.py --list

# Re-verify / download small text, emoji, sticker, and MOSEI-text datasets
python backend/collectors/research_downloader.py --tier core_small

# Download optional extended Telegram Stickers resized validation split (706.6 MB)
python backend/collectors/research_downloader.py --datasets telegram_stickers_resized_val
```
