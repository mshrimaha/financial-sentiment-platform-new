# PHASE_3A_TRAINING_REPORT.md — Financial Text Sentiment Baseline

**Generated:** 2026-12-13T15:19:21.526604+00:00  
**Random Seed:** `42`  
**Model Selection Criterion:** `validation_macro_f1` (strictly on `validation.csv`; `test.csv` held out until final evaluation)

---

## 1. Dataset Counts Before & After Cleaning (Leakage-Safe Splits)

- **Combined standardized rows before cleaning:** 34,751
- **Excluded empty `text_clean`:** 7 (`twitter_financial_news`)
- **Excluded `mixed` SEntFiN multi-entity headlines:** 1,226 (`sentfin_1_0` headline_level)
- **Isolated conflicting-label duplicate rows:** 12 (6 conflicting `text_clean` groups saved to `excluded_conflicting_duplicates.csv`)
- **Removed non-conflicting near-duplicates (`text_clean` + URL-stripped):** 185
- **Final leakage-safe total:** **34,554** (`train`: 26,538 | `validation`: 3,319 | `test`: 4,697)
- **Overall label distribution:** `{'neutral': 12476, 'positive': 12447, 'negative': 9631}`

| Source Dataset | Raw Standardized | Excluded Mixed/Empty | Excluded Conflicts | Excluded Near-Dups | Final Total | Train / Val / Test |
|---|---:|---:|---:|---:|---:|---|
| `twitter_financial_news` | 11,928 | 7 | 12 | 176 | 11,733 | 8,309 / 1,049 / 2,375 |
| `financial_phrasebank_all_agree` | 2,259 | 0 | 0 | 0 | 2,259 | 1,807 / 226 / 226 |
| `fiqa_2018` | 1,111 | 0 | 0 | 6 | 1,105 | 858 / 97 / 150 |
| `stockemotions` | 10,000 | 0 | 0 | 2 | 9,998 | 7,998 / 1,000 / 1,000 |
| `sentfin_1_0` | 10,686 | 1,226 | 0 | 1 | 9,459 | 7,566 / 947 / 946 |

**Leakage Checks:** `cross_split_record_id_overlap=0`, `cross_split_text_original_overlap=0`, `cross_split_text_clean_overlap=0`, `cross_split_text_url_norm_overlap=0`, `stockemotions_fabricated_neutral_count=0`.

---

## 2. Training Configuration & Transformer Check

- **Vectorizer:** `TfidfVectorizer` — `ngram_range=[1, 2]`, `min_df=2`, `max_features=40000`, `sublinear_tf=True`, fitted **only** on `train.csv` (`vocab_size=40,000`).
- **Pretrained Financial Transformer (`ProsusAI/finbert`):** `skipped_unavailable_in_environment` — torch: No module named 'torch'; transformers: No module named 'transformers'. *(Not simulated or fabricated.)*

---

## 3. Validation Model Comparison (Model Selection Split, n=3,319)

| Candidate ID | Family | Class Weight | C | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 | Train (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `logreg_unweighted_c1` | Logistic Regression | `None` | 1.0 | 0.7716 | 0.7716 | 0.7623 | **0.7636** | 0.7683 | 2.604 |
| `logreg_balanced_c1` | Logistic Regression | `balanced` | 1.0 | 0.7764 | 0.7724 | 0.7714 | **0.7713** | 0.7750 | 2.493 |
| `logreg_balanced_c2` | Logistic Regression | `balanced` | 2.0 | 0.7767 | 0.7722 | 0.7714 | **0.7714** | 0.7754 | 3.147 |
| `linsvm_unweighted_c1` | Linear SVM | `None` | 1.0 | 0.7773 | 0.7751 | 0.7709 | **0.7721** | 0.7761 | 0.646 |
| `linsvm_balanced_c05` | Linear SVM | `balanced` | 0.5 | 0.7795 | 0.7761 | 0.7731 | **0.7738** | 0.7779 | 0.390 |
| `linsvm_balanced_c1` | Linear SVM | `balanced` | 1.0 | 0.7792 | 0.7760 | 0.7736 | **0.7744** | 0.7782 | 0.604 |

**Selected on Validation Macro-F1:** Best Logistic Regression = `logreg_balanced_c2`, Best Linear SVM = `linsvm_balanced_c1`, **Overall Winner = `linsvm_balanced_c1`**.

---

## 4. Final Held-Out Test Evaluation (n=4,697)

| Model ID | Family | Class Weight | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 | Test Infer (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `linsvm_balanced_c1` **(Selected)** | Linear SVM | `balanced` | 0.7862 | 0.7725 | 0.7706 | **0.7715** | 0.7860 | 0.0004 |
| `logreg_balanced_c2` | Logistic Regression | `balanced` | 0.7852 | 0.7716 | 0.7680 | **0.7696** | 0.7844 | 0.0037 |
| `logreg_unweighted_c1` | Logistic Regression | `None` | 0.7816 | 0.7736 | 0.7578 | **0.7633** | 0.7792 | 0.0016 |
| `linsvm_unweighted_c1` | Linear SVM | `None` | 0.7865 | 0.7735 | 0.7696 | **0.7712** | 0.7860 | 0.0053 |

### Per-Class Performance on Test Set — `linsvm_balanced_c1`

| Class | Precision | Recall | F1-Score | Support |
|---|---:|---:|---:|---:|
| negative | 0.7249 | 0.7020 | 0.7133 | 1,141 |
| neutral | 0.8484 | 0.8537 | 0.8511 | 2,085 |
| positive | 0.7443 | 0.7559 | 0.7501 | 1,471 |

### Confusion Matrix (`linsvm_balanced_c1`, rows=true, cols=pred; order: `negative, neutral, positive`)

| True \ Pred | negative | neutral | positive |
|---|---:|---:|---:|
| **negative** | 801 | 138 | 202 |
| **neutral** | 125 | 1780 | 180 |
| **positive** | 179 | 180 | 1112 |

---

## 5. Per-Source Test Performance (`linsvm_balanced_c1`)

| Source Dataset | Test n | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 | Note |
|---|---:|---:|---:|---:|---:|---:|---|
| `financial_phrasebank_all_agree` | 226 | 0.9071 | 0.8977 | 0.8899 | 0.8937 | 0.9070 | 3-class |
| `fiqa_2018` | 150 | 0.6267 | 0.6370 | 0.6267 | 0.6217 | 0.6217 | 3-class |
| `sentfin_1_0` | 946 | 0.7960 | 0.8013 | 0.7945 | 0.7971 | 0.7964 | 3-class |
| `stockemotions` | 1,000 | 0.7180 | 0.4791 | 0.4759 | 0.4775 | 0.7200 | Binary bullish/bearish ground truth (neutral predictions count as errors) |
| `twitter_financial_news` | 2,375 | 0.8097 | 0.7499 | 0.7501 | 0.7500 | 0.8097 | 3-class |

---

## 6. Explainability & Error Analysis

> **Statistical Association Caveat:** High TF-IDF linear coefficients reflect lexical correlation within the training corpora and do **not** prove causal financial or market relationships.

### Top TF-IDF Indicators (`linsvm_balanced_c1`)

- **Positive:** `bears` (+4.13), `surges` (+3.92), `rises` (+3.91), `up` (+3.77), `jumps` (+3.57), `net up` (+3.46), `positive` (+3.21), `rallies` (+3.14), `higher` (+3.07), `grew` (+2.74), `gain` (+2.71), `raises` (+2.69)
- **Neutral:** `sebi` (+2.57), `profit at` (+2.43), `declares` (+2.17), `mixed` (+2.14), `flat` (+2.06), `good stock` (+1.77), `appoints` (+1.76), `net at` (+1.76), `sideways` (+1.73), `620` (+1.72), `better buy` (+1.65), `highlight` (+1.57)
- **Negative:** `down` (+4.43), `puts` (+4.24), `bulls` (+3.90), `lower` (+3.81), `slips` (+3.66), `fall` (+3.64), `falls` (+3.61), `dump` (+3.11), `decreased` (+3.08), `plunges` (+3.07), `fell` (+2.99), `drop` (+2.93)

### Sample Correct Predictions

- **[stockemotions]** True=`negative`, Pred=`negative` (conf=0.984) — *"$AAPL  going below 359$ this week 😍😍🥰🥰 making profit on my puts :):)"*
- **[stockemotions]** True=`negative`, Pred=`negative` (conf=0.983) — *"$TSLA Bulls cheering that this only went down 7% when the s and p dropped 3.5%. What happens when the s and p drops 40%? 😂😂"*
- **[twitter_financial_news]** True=`neutral`, Pred=`neutral` (conf=0.975) — *"Vishay Intertechnology declares $0.095 dividend"*
- **[twitter_financial_news]** True=`neutral`, Pred=`neutral` (conf=0.970) — *"CNOOC appoints CEO"*
- **[twitter_financial_news]** True=`positive`, Pred=`positive` (conf=0.993) — *"S&P rises 5% https://t.co/YKsHWgtNcP https://t.co/CqiMPLAknF"*
- **[twitter_financial_news]** True=`positive`, Pred=`positive` (conf=0.986) — *"$MTH - Meritage Homes 1Q20 orders rise 23% Y/Y; shares up ~20% https://t.co/wByVa9hi30"*

### Sample Misclassified Examples & Analysis

- **[stockemotions]** True=`positive`, Pred=`negative` (conf=0.950) — *"$TSLA I sold my puts earlier sucks😎"*  
  *Reason:* Social-media cashtags/slang/sarcasm where surface tokens carry ambiguous polarity.
- **[twitter_financial_news]** True=`neutral`, Pred=`positive` (conf=0.920) — *"Can $MSFT head higher?  https://t.co/V5l6NINYrr"*  
  *Reason:* Very short headline/tweet with sparse unigram/bigram overlap.
- **[stockemotions]** True=`negative`, Pred=`positive` (conf=0.911) — *"$AAPL Congrats, Bears. Celebrating this weekend. 🥳"*  
  *Reason:* Social-media cashtags/slang/sarcasm where surface tokens carry ambiguous polarity.
- **[twitter_financial_news]** True=`negative`, Pred=`neutral` (conf=0.883) — *"Jerome Powell comes close to acknowledging that the Federal Reserve may not have the firepower to fight the next re… https://t.co/UD2rqlD6SD"*  
  *Reason:* Negation, contrast, or conditional phrasing not captured cleanly by bag-of-ngrams TF-IDF.
- **[sentfin_1_0]** True=`positive`, Pred=`negative` (conf=0.874) — *"Yield of Dollar bonds plunges to a 9-year low"*  
  *Reason:* Lexical ambiguity between positive and negative financial phrasing.
- **[financial_phrasebank_all_agree]** True=`positive`, Pred=`neutral` (conf=0.873) — *"These financing arrangements will enable the company to ensure , in line with its treasury policy , that it has sufficient financial instruments at it"*  
  *Reason:* Lexical ambiguity between positive and neutral financial phrasing.
- **[sentfin_1_0]** True=`negative`, Pred=`neutral` (conf=0.873) — *"Assocham urges government to probe price manipulation at NCDEX"*  
  *Reason:* Lexical ambiguity between negative and neutral financial phrasing.
- **[twitter_financial_news]** True=`positive`, Pred=`neutral` (conf=0.868) — *"Zimbabwe to the IMF: “Our fundamentals are now sound” https://t.co/HSSo4iqk7M"*  
  *Reason:* Lexical ambiguity between positive and neutral financial phrasing.

---

## 7. Limitations & Recommended Model for Future Integration

1. **No Transformer Comparison Yet:** `torch` and `transformers` are not installed in this environment, so FinBERT (`ProsusAI/finbert`) could not be benchmarked locally.
2. **Bag-of-Ngrams Limitations:** TF-IDF linear models miss long-range negation, sarcasm, and emojis (emojis are stripped in `text_clean` and require separate fusion or transformer tokenization).
3. **Domain & Label-Set Differences:** `stockemotions` has binary bullish/bearish labels (`0` neutral examples), so a 3-class classifier incurs false-neutral errors on `stockemotions` test tweets; `sentfin_1_0` multi-entity mixed headlines (`1,226`) require entity-targeted modeling.
4. **Recommended Candidate for Future Integration:** **`linsvm_balanced_c1`** (`Linear SVM`), saved separately in `backend/training/models/best_model.joblib`, achieved the strongest validation and held-out Macro-F1 while remaining sub-millisecond at inference. Kept unintegrated until explicit Phase 3B/4 integration approval.