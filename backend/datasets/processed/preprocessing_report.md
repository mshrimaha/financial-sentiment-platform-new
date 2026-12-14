# Preprocessing Report — Phase 2 Standardization (FinSentinel)

**Generated:** 2026-12-13T15:10:04.632747+00:00  
**Scope:** Class A (Ready for preprocessing) & Class B (General emotion recognition only) datasets from `DATASET_QUALITY_REPORT.md`.
**Excluded:** Stickers/GIFs, Images (`coin_meme`), and Video (`ravdess_video_actor01`, `fmsa_sc`) were intentionally **not** processed pending annotation or manual acquisition.

---

## 1. Summary Table

| Modality | Dataset | Raw Samples | Processed Samples | Removed Dupes / Leaked | Domain & Axis |
|---|---|---:|---:|---:|---|
| Text | `twitter_financial_news` | 11,931 | 11,928 | 3 | Financial Sentiment (`1`/`0`/`-1`) |
| Text | `financial_phrasebank` | 2,264 | 2,259 | 5 | Financial Sentiment (`1`/`0`/`-1`) |
| Text | `fiqa_2018` | 1,213 | 1,111 | 102 | Financial Sentiment (`1`/`0`/`-1`) |
| Text | `stockemotions` | 10,000 | 10,000 | 0 | Financial Sentiment (`1`/`0`/`-1`) |
| Text | `sentfin_1_0` | 10,753 | 14,321 | 67 | Financial Sentiment (`1`/`0`/`-1`) |
| Text (Merged) | `unified_financial_text` | — | 34,758 | — | Unified Financial (`1`/`0`/`-1`) |
| Emoji (Financial) | `stockemotions_emoji` | 10,000 | 9,983 | 17 (no emoji) | Financial Social + Emoji + 12 Emotions |
| Emoji/Affect (General) | `tweet_eval_semeval/emoji` | 100,000 | 99,462 | 538 | General Twitter (`general_emotion_only=true`) |
| Emoji/Affect (General) | `tweet_eval_semeval/emotion` | 5,052 | 5,027 | 25 | General Twitter (`general_emotion_only=true`) |
| Emoji/Affect (General) | `tweet_eval_semeval/sentiment` | 59,899 | 59,873 | 26 | General Twitter (`general_emotion_only=true`) |
| Audio (General) | `ravdess_audio_speech` | 1,440 | 1,440 | 0 (unreadable=0) | General Vocal Emotion (`general_emotion_only=true`) |
| Audio (General) | `crema_d_audio` | 7,442 | 7,442 | 0 (unreadable=0) | General Vocal Emotion (`general_emotion_only=true`) |

---

## 2. Dataset-by-Dataset Transformation, Splits & Provenance Details

### Part 1: Financial Text Datasets (`backend/datasets/processed/text/`)

#### `twitter_financial_news`
- **Provenance:** Twitter Financial News Sentiment — zeroshot (Hugging Face) (https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment)
- **Counts:** raw=11,931, processed=11,928, removed_duplicates=3
- **Splits:** `{'train': 8480, 'test': 2388, 'validation': 1060}`
- **Label Distribution (`1/0/-1`):** `{'0': 7742, '1': 2397, '-1': 1789}` (`{'neutral': 7742, 'positive': 2397, 'negative': 1789}`)
- **Transformations:** Preserved original text with emojis/cashtags in text_original; computed ml_service.clean_text in text_clean.; Mapped 0->Bearish (-1), 1->Bullish (1), 2->Neutral (0).; Kept original validation split as leak-free 'test'; split original train 88.9/11.1 stratified into 'train'/'validation'.
- **Unresolved Issues:** 7 records become empty in text_clean after URL/mention/punctuation stripping (retained with text_original).; Class imbalance: ~64.9% neutral.

#### `financial_phrasebank`
- **Provenance:** Financial PhraseBank v1.0 — Pekka Malo, Ankur Sinha, Pekka Korhonen, Jyrki Wallenius, Pyry Takala (https://huggingface.co/datasets/takala/financial_phrasebank/resolve/main/data/FinancialPhraseBank-v1.0.zip)
- **Counts:** raw=2,264, processed=2,259, removed_duplicates=5
- **Splits:** `{'train': 1807, 'validation': 226, 'test': 226}`
- **Label Distribution (`1/0/-1`):** `{'0': 1386, '1': 570, '-1': 303}` (`{'neutral': 1386, 'positive': 570, 'negative': 303}`)
- **Transformations:** Parsed sentence@label across AllAgree (2,264) and 50Agree (4,846), tagging highest agreement tier.; Removed exact duplicate sentences prior to stratified 80/10/10 splitting (random_state=42).; Mapped positive->1, neutral->0, negative->-1.
- **Unresolved Issues:** Formal financial news wire sentences (not social media); non-commercial CC BY-NC-SA 3.0 license.

#### `fiqa_2018`
- **Provenance:** FiQA 2018 Task 1: Aspect-Based Financial Sentiment Analysis — Macedo Maia, Siegfried Handschuh, Andre Freitas, Brian Davis, Ross McDermott, Manel Zarrouk, Alexandra Balahur (https://huggingface.co/datasets/pauri32/fiqa-2018)
- **Counts:** raw=1,213, processed=1,111, removed_duplicates=102
- **Splits:** `{'train': 864, 'test': 150, 'validation': 97}`
- **Label Distribution (`1/0/-1`):** `{'1': 682, '-1': 345, '0': 84}` (`{'positive': 682, 'negative': 345, 'neutral': 84}`)
- **Leakage Audit:** `{'raw_validation_rows': 102, 'raw_validation_rows_in_train': 102, 'raw_validation_internal_duplicates': 15, 'raw_validation_rows_retained_after_leak_removal': 0, 'train_test_sentence_overlap': 0, 'resolution': 'Removed all 102 leaked raw validation.csv rows; regenerated sentence-grouped 90/10 train/validation split from raw train.csv while preserving held-out test.csv (150 rows).'}`
- **Polarity Verification:** `{'0': 'positive (mapped=1, verified sentiment_score min > +0.10 across all splits)', '1': 'neutral (mapped=0, verified sentiment_score in [-0.10, +0.10] across all splits)', '2': 'negative (mapped=-1, verified sentiment_score max < -0.10 across all splits)'}`
- **Transformations:** Verified label polarity via continuous sentiment_score (0=positive, 1=neutral, 2=negative).; Removed 102 leaked rows from raw validation.csv (100% present in raw train.csv) and created sentence-grouped validation split from train.csv.; Preserved aspects, target entity, snippets, sentiment_score, and format ('post'|'headline').
- **Unresolved Issues:** Small sample size (1,111 unique (sentence, target) records after removing leaked validation.csv); neutral class is rare in train (34 rows).

#### `stockemotions`
- **Provenance:** StockEmotions: Discover Investor Emotions for Financial Sentiment Analysis and Multivariate Time Series — Jean Lee, Hoyoul Luis Youn, Josiah Poon, Soyeon Caren Han (https://github.com/adlnlp/StockEmotions)
- **Counts:** raw=10,000, processed=10,000, removed_duplicates=0
- **Splits:** `{'train': 8000, 'validation': 1000, 'test': 1000}`
- **Label Distribution (`1/0/-1`):** `{'1': 5474, '-1': 4526}` (`{'positive': 5474, 'negative': 4526}`)
- **12 Investor Emotions:** `{'optimism': 1624, 'excitement': 1386, 'anxiety': 1366, 'disgust': 1279, 'belief': 908, 'ambiguous': 871, 'amusement': 818, 'confusion': 609, 'anger': 386, 'panic': 304, 'surprise': 244, 'depression': 205}`
- **50k Processed Corpus:** `50,279` rows saved separately to `processed_50k.csv/.jsonl`
- **Transformations:** Preserved original StockTwits text and Unicode emojis in text_original; extracted emoji sequences separately.; Kept all 12 investor emotion classes strictly in emotion_label, separate from bullish(1)/bearish(-1) sentiment.; Preserved original train/validation/test splits; normalized 50k topic corpus separately in processed_50k.
- **Unresolved Issues:** No neutral class in StockEmotions (binary bullish/bearish sentiment only).; No SPDX LICENSE file in upstream repository (StockTwits & Yahoo ToS academic use).

#### `sentfin_1_0`
- **Provenance:** SEntFiN 1.0: Entity-aware Financial Sentiment Analysis — Ankur Sinha, Satishwar Kedas, Rishu Kumar, Pekka Malo (https://github.com/pyRis/SEntFiN)
- **Counts:** raw=10,753, processed=14,321, removed_duplicates=67
- **Splits:** `{'train': 11468, 'test': 1446, 'validation': 1407}`
- **Label Distribution (`1/0/-1`):** `{'0': 5469, '1': 5054, '-1': 3798}` (`{'neutral': 5469, 'positive': 5054, 'negative': 3798}`)
- **Headline-Level Records:** `10,686` unique headlines (`1,226` mixed multi-entity), `13` apostrophe rows repaired with 0 dropped records.
- **Transformations:** Safely parsed all 10753 rows including 13 rows with unescaped apostrophes in entity names.; Removed 67 duplicate headlines and assigned headline-grouped 80/10/10 splits.; Exported entity-level records (data.csv/jsonl, Positive=1/Neutral=0/Negative=-1) and headline-level records (conflicting multi-entity headlines marked 'mixed').
- **Unresolved Issues:** 1,233 headlines contain multiple entities with conflicting sentiments (preserved as entity-level rows and labeled 'mixed' at headline level).

### Part 2: Emoji Datasets (`backend/datasets/processed/emoji/`)

#### `stockemotions_emoji` (Financial Social Media)
- **Counts:** 9,983 emoji-bearing posts out of 10,000 annotated rows (804 unique Unicode emojis).
- **Splits:** `{'train': 7987, 'validation': 998, 'test': 998}` | **Sentiment (`1/-1`):** `{'1': 5464, '-1': 4519}`
- **Top Emojis:** `[{'emoji': '😂', 'count': 2939}, {'emoji': '🚀', 'count': 2568}, {'emoji': '🤣', 'count': 1589}, {'emoji': '💰', 'count': 867}, {'emoji': '🤑', 'count': 796}, {'emoji': '🔥', 'count': 591}, {'emoji': '🐻', 'count': 445}, {'emoji': '🤔', 'count': 370}]`

#### `tweet_eval_semeval` (General Social Media — `general_emotion_only=true`, `financial_sentiment_ground_truth=false`)
- **`emoji`:** raw=100,000, processed=99,462, removed_dups=538, splits=`{'test': 49977, 'train': 44663, 'validation': 4822}`
- **`emotion`:** raw=5,052, processed=5,027, removed_dups=25, splits=`{'train': 3232, 'test': 1421, 'validation': 374}`
- **`sentiment`:** raw=59,899, processed=59,873, removed_dups=26, splits=`{'train': 45589, 'test': 12284, 'validation': 2000}`

### Part 3: Audio Datasets (`backend/datasets/processed/audio/`)

Both audio datasets are strictly tagged `general_emotion_only=true` and `financial_sentiment_ground_truth=false`.

#### `ravdess_audio_speech`
- **Counts:** raw=1,440, processed=1,440, unreadable=0, silent=0, actors=24
- **Split Strategy:** speaker-disjoint (Actors 01-18 train, 19-21 validation, 22-24 test) -> `{'train': 1080, 'validation': 180, 'test': 180}`
- **Emotion Distribution:** `{'calm': 192, 'happy': 192, 'sad': 192, 'angry': 192, 'fearful': 192, 'disgust': 192, 'surprised': 192, 'neutral': 96}`
- **Transformations:** Verified readability and resampled 1440 WAVs (48 kHz -> 16 kHz) and downmixed 5 stereo files to mono PCM16.; Assigned speaker-disjoint train/validation/test splits across 24 actors.; Tagged general_emotion_only=True, financial_sentiment_ground_truth=False, sentiment_mapped=None.

#### `crema_d_audio`
- **Counts:** raw=7,442, processed=7,442, unreadable=0, silent=1, actors=91
- **Split Strategy:** speaker-disjoint stratified by actor sex (72 train / 9 val / 10 test actors) -> `{'train': 5890, 'test': 814, 'validation': 738}`
- **Emotion Distribution:** `{'angry': 1271, 'disgust': 1271, 'fearful': 1271, 'happy': 1271, 'sad': 1271, 'neutral': 1087}`
- **Transformations:** Verified all 7,442 WAVs via media_service.inspect_wav_audio (all 16 kHz mono 16-bit PCM).; Joined VideoDemographics.csv speaker metadata (91 actors) and assigned speaker-disjoint train/val/test splits.; Normalized 1 filename intensity typo ('X' -> 'unspecified_filename_typo').; Tagged general_emotion_only=True, financial_sentiment_ground_truth=False, sentiment_mapped=None.
