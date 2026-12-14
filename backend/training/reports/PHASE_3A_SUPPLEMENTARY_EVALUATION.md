# PHASE_3A_SUPPLEMENTARY_EVALUATION.md — StockEmotions, Error & Generalization Analysis

**Generated:** 2026-12-13T15:23:48.327683+00:00  
**Model Audited:** `linsvm_balanced_c1` (with `logreg_balanced_c2` binary reference)  
**Immutability Note:** Read-only supplementary analysis on existing `test.csv` (`n=4,697`) and frozen `best_model.joblib`. No models were retrained and original Phase 3A metrics/reports remain unchanged.

---

## 1. StockEmotions Binary-Compatible Evaluation (n = 1,000)

### Why the Original 3-Class Macro-F1 Was 0.4775
- In the original 3-class evaluation, `linsvm_balanced_c1` scored **Accuracy = 0.7180**, **Weighted-F1 = 0.7200**, and **Macro-F1 = 0.4775**.
- Because `stockemotions` contains **only two ground-truth classes** (`bullish=1`, `bearish=-1`) and **zero `neutral (0)` samples**, macro-averaging over all 3 labels (`[-1, 0, 1]`) includes a `neutral` F1 of **0.0000** (`support = 0`), mathematically capping 3-class Macro-F1 at ≤ 0.6667 and penalizing every `neutral` prediction as an error.

### Neutral Abstention & Breakdown (`linsvm_balanced_c1`)
- **True Bullish (`n=555`):** predicted Positive = `417`, predicted Neutral (abstained) = **`2` (0.36%)**, predicted Negative = `136`
- **True Bearish (`n=445`):** predicted Negative = `301`, predicted Neutral (abstained) = **`4` (0.90%)**, predicted Positive = `140`
- **Total Abstained (`neutral`):** `6` / `1,000` (**Abstention Rate = 0.60%**, **Coverage = 99.40%**)

### Binary Performance Among Non-Abstained Predictions (`Positive → Bullish`, `Negative → Bearish`)

| Model | Coverage | Abstention Rate | Non-Abstained n | Binary Accuracy | Binary Macro-F1 | Bullish F1 | Bearish F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `linsvm_balanced_c1` | 99.40% | 0.60% | 994 | **0.7223** | **0.7185** | 0.7514 | 0.6856 |
| `logreg_balanced_c2` | 99.80% | 0.20% | 998 | 0.7244 | 0.7219 | 0.7484 | 0.6955 |

**Non-Abstained 2×2 Confusion Matrix (`linsvm_balanced_c1`, rows=true `[bearish, bullish]`, cols=pred `[bearish, bullish]`):** `[[301, 140], [136, 417]]`

---

## 2. Targeted Error Analysis (`linsvm_balanced_c1`)

Overall test errors: **1004** out of **4,697** (21.38%). Pairwise counts (`true -> pred`): `{'positive->neutral': 180, 'neutral->negative': 125, 'neutral->positive': 180, 'negative->positive': 202, 'positive->negative': 179, 'negative->neutral': 138}`.

### 2.1 Negative Sentiment Misclassifications (`true = negative`, total errors = 340)

- **[stockemotions]** True=`negative`, Pred=`positive` (conf=0.911) — *"$AAPL Congrats, Bears. Celebrating this weekend. 🥳"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).
- **[stockemotions]** True=`negative`, Pred=`positive` (conf=0.894) — *"$TSLA 📣 ALL ABOARD 🔔
$1000 tomorrow just to squeeze the bears out 😈🥳 🚀🚀🚀"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).
- **[twitter_financial_news]** True=`negative`, Pred=`neutral` (conf=0.883) — *"Jerome Powell comes close to acknowledging that the Federal Reserve may not have the firepower to fight the next re… https://t.co/UD2rqlD6SD"*  
  *Explanation:* Negation, contrast, or inverse financial relationship (e.g., falling yields/costs) missed by bag-of-ngrams.
- **[sentfin_1_0]** True=`negative`, Pred=`neutral` (conf=0.873) — *"Assocham urges government to probe price manipulation at NCDEX"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).
- **[twitter_financial_news]** True=`negative`, Pred=`neutral` (conf=0.849) — *"JUST IN: Slack shares halted for pending news.

https://t.co/jn8limUSe7"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).

### 2.2 FiQA Misclassifications (`fiqa_2018`, total errors = 56 / 150)

- **[fiqa_2018]** True=`neutral`, Pred=`positive` (conf=0.839) — *"$PAY 2nd time test of the 21.20-30 b/o zone.  Still not breaking out.  Moved my stop up to 20.80."*  
  *Explanation:* Aspect-specific headline/microblog where sentiment depends on target company or financial nuance (e.g., mixed action vs neutral phrasing) not modeled by sentence-level TF-IDF.
- **[fiqa_2018]** True=`positive`, Pred=`neutral` (conf=0.788) — *"Companies Thetrainline.com announces arrival of London IPO"*  
  *Explanation:* Aspect-specific headline/microblog where sentiment depends on target company or financial nuance (e.g., mixed action vs neutral phrasing) not modeled by sentence-level TF-IDF.
- **[fiqa_2018]** True=`neutral`, Pred=`positive` (conf=0.787) — *"volatility squeeze in $AAPL. I hope it gets resolved to the upside"*  
  *Explanation:* Aspect-specific headline/microblog where sentiment depends on target company or financial nuance (e.g., mixed action vs neutral phrasing) not modeled by sentence-level TF-IDF.
- **[fiqa_2018]** True=`neutral`, Pred=`negative` (conf=0.765) — *"Sold some $TSLA Puts this morning Closed them at the close. Helps pay for monthly expenses"*  
  *Explanation:* Aspect-specific headline/microblog where sentiment depends on target company or financial nuance (e.g., mixed action vs neutral phrasing) not modeled by sentence-level TF-IDF.
- **[fiqa_2018]** True=`neutral`, Pred=`positive` (conf=0.716) — *"$GILD Sandbagged the guidance so the can use that last 3 billion up.  CC was cautiously optimistic, wait til Next ER for confirmation"*  
  *Explanation:* Aspect-specific headline/microblog where sentiment depends on target company or financial nuance (e.g., mixed action vs neutral phrasing) not modeled by sentence-level TF-IDF.

### 2.3 StockEmotions Polarity Flips (`bullish <-> bearish`, total flips = 276; neutral abstentions = 6)

- **[stockemotions]** True=`positive`, Pred=`negative` (conf=0.950) — *"$TSLA I sold my puts earlier sucks😎"*  
  *Explanation:* Options/trading terminology ('puts', 'calls', 'bears', 'bulls') flips lexical polarity depending on whether the speaker owns, sold, or mocks that position.
- **[stockemotions]** True=`negative`, Pred=`positive` (conf=0.911) — *"$AAPL Congrats, Bears. Celebrating this weekend. 🥳"*  
  *Explanation:* Options/trading terminology ('puts', 'calls', 'bears', 'bulls') flips lexical polarity depending on whether the speaker owns, sold, or mocks that position.
- **[stockemotions]** True=`positive`, Pred=`negative` (conf=0.898) — *"$DIS Wendy Wu is truly a homecoming warrior 🤷🏻‍♂️"*  
  *Explanation:* Sarcasm, emoji-carried tone (emojis stripped from text_clean), or colloquial trader slang reverses literal word polarity.
- **[stockemotions]** True=`positive`, Pred=`negative` (conf=0.895) — *"$AAPL see a morning red candle and everybody turns bearish 🤣🤣🤣"*  
  *Explanation:* Options/trading terminology ('puts', 'calls', 'bears', 'bulls') flips lexical polarity depending on whether the speaker owns, sold, or mocks that position.
- **[stockemotions]** True=`negative`, Pred=`positive` (conf=0.894) — *"$TSLA 📣 ALL ABOARD 🔔
$1000 tomorrow just to squeeze the bears out 😈🥳 🚀🚀🚀"*  
  *Explanation:* Options/trading terminology ('puts', 'calls', 'bears', 'bulls') flips lexical polarity depending on whether the speaker owns, sold, or mocks that position.

### 2.4 StockEmotions Neutral Abstentions (`bullish/bearish -> neutral`)

- **[stockemotions]** True=`negative`, Pred=`neutral` (conf=0.569) — *"$TSLA  how does that China factory  look right about now let's  ask trump his opinion 😂"*  
  *Explanation:* Post uses conversational StockTwits phrasing, emoji, or ticker chatter lacking strong TF-IDF directional n-grams, so the 3-class classifier defaults to neutral.
- **[stockemotions]** True=`negative`, Pred=`neutral` (conf=0.416) — *"$TSLA tesla cooking books? stay tuned to find out, on the next episode of dragon ball z ☄️"*  
  *Explanation:* Post uses conversational StockTwits phrasing, emoji, or ticker chatter lacking strong TF-IDF directional n-grams, so the 3-class classifier defaults to neutral.
- **[stockemotions]** True=`positive`, Pred=`neutral` (conf=0.392) — *"$TSLA Can’t believe everything you read.  Question is who paid of consumer reports🤔"*  
  *Explanation:* Post uses conversational StockTwits phrasing, emoji, or ticker chatter lacking strong TF-IDF directional n-grams, so the 3-class classifier defaults to neutral.
- **[stockemotions]** True=`positive`, Pred=`neutral` (conf=0.382) — *"$CCL  coronavirus vaccine will begin to become available in the United States "probably by the end of the second week in December," Centers for Disease Control "*  
  *Explanation:* Post uses conversational StockTwits phrasing, emoji, or ticker chatter lacking strong TF-IDF directional n-grams, so the 3-class classifier defaults to neutral.

### 2.5 Positive ↔ Neutral Confusion (`pos->neu` = 180, `neu->pos` = 180)

- **[twitter_financial_news]** True=`neutral`, Pred=`positive` (conf=0.920) — *"Can $MSFT head higher?  https://t.co/V5l6NINYrr"*  
  *Explanation:* Short/compact headline with few discriminative n-grams, leading to neutral fallback or lexical overlap with opposite class.
- **[financial_phrasebank_all_agree]** True=`positive`, Pred=`neutral` (conf=0.873) — *"These financing arrangements will enable the company to ensure , in line with its treasury policy , that it has sufficient financial instruments at its disposal"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).
- **[twitter_financial_news]** True=`positive`, Pred=`neutral` (conf=0.868) — *"Zimbabwe to the IMF: “Our fundamentals are now sound” https://t.co/HSSo4iqk7M"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).
- **[sentfin_1_0]** True=`positive`, Pred=`neutral` (conf=0.866) — *"RBI, Sebi better than peers in China, US, reveals study"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).
- **[sentfin_1_0]** True=`positive`, Pred=`neutral` (conf=0.847) — *"Automotive Stampings to raise Rs 29 cr via rights issue"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).

### 2.6 Negative ↔ Neutral Confusion (`neg->neu` = 138, `neu->neg` = 125)

- **[twitter_financial_news]** True=`negative`, Pred=`neutral` (conf=0.883) — *"Jerome Powell comes close to acknowledging that the Federal Reserve may not have the firepower to fight the next re… https://t.co/UD2rqlD6SD"*  
  *Explanation:* Negation, contrast, or inverse financial relationship (e.g., falling yields/costs) missed by bag-of-ngrams.
- **[sentfin_1_0]** True=`negative`, Pred=`neutral` (conf=0.873) — *"Assocham urges government to probe price manipulation at NCDEX"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).
- **[twitter_financial_news]** True=`negative`, Pred=`neutral` (conf=0.849) — *"JUST IN: Slack shares halted for pending news.

https://t.co/jn8limUSe7"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).
- **[sentfin_1_0]** True=`negative`, Pred=`neutral` (conf=0.832) — *"Avoid bank stocks: Prateek Agarwal, ASK Investment Managers"*  
  *Explanation:* Subtle factual vs evaluative phrasing boundary (e.g., reporting a figure or strategic event whose directional implication depends on context).
- **[fiqa_2018]** True=`neutral`, Pred=`negative` (conf=0.765) — *"Sold some $TSLA Puts this morning Closed them at the close. Helps pay for monthly expenses"*  
  *Explanation:* Aspect-specific headline/microblog where sentiment depends on target company or financial nuance (e.g., mixed action vs neutral phrasing) not modeled by sentence-level TF-IDF.

---

## 3. Cross-Source Generalization Analysis

| Source Dataset | Domain | Train n | Test n | Test Class Dist (`-1 / 0 / 1`) | Accuracy | Macro-F1 | Weighted-F1 | Neutral Pred % |
|---|---|---:|---:|---|---:|---:|---:|---:|
| `financial_phrasebank_all_agree` | financial_news | 1,807 | 226 | `31/138/57` | 0.9071 | **0.8937** | 0.9070 | 61.5% |
| `sentfin_1_0` | financial_news | 7,566 | 946 | `270/341/335` | 0.7960 | **0.7971** | 0.7964 | 38.8% |
| `twitter_financial_news` | financial_social_media | 8,309 | 2,375 | `345/1556/474` | 0.8097 | **0.7500** | 0.8097 | 65.3% |
| `fiqa_2018` | financial_social_media | 858 | 150 | `50/50/50` | 0.6267 | **0.6217** | 0.6217 | 22.7% |
| `stockemotions` | financial_social_media | 7,998 | 1,000 | `445/0/555` | 0.7180 | **0.4775** | 0.7200 | 0.6% |

### Key Generalization Findings
- **Strongest-performing source:** `financial_phrasebank_all_agree` (Macro-F1 = **0.8937**, Accuracy = **0.9071**). Clean, formulaic financial wire sentences with 100% annotator agreement (*"operating profit rose to..."*) map reliably to linear TF-IDF n-grams.
- **Weakest-performing source (strict 3-class):** `stockemotions` (Macro-F1 = **0.4775**) due to missing `neutral` ground-truth labels; on true 3-class sources, **`fiqa_2018`** is weakest (Macro-F1 = **0.6217**, Accuracy = **0.6267**) due to small sample size (`858` train / `150` test), balanced 50/50/50 test split vs imbalanced train (`34` neutral rows), and aspect-target dependency.
- **Domain-specific language differences:** Formal corporate news (`PhraseBank`, `SEntFiN`) uses standardized accounting verbs (`rose`, `declined`, `appointed`), whereas retail social feeds (`StockEmotions`, `FiQA posts`) rely on cashtags, options jargon (`puts`, `calls`), sarcasm, and Unicode emojis (which are stripped in `text_clean`).
- **Dataset annotation differences:** `PhraseBank AllAgree` reflects 100% consensus among 16 finance-trained annotators; `SEntFiN` reflects entity-scoped headline sentiment; `FiQA` converts continuous aspect scores (`[-1, 1]`) into discrete classes; `StockEmotions` uses author-self-tagged StockTwits bullish/bearish badges with no neutral option.

---

## 4. Limitations & Recommendations

1. **StockEmotions binary vs 3-class evaluation:** Always report **both** 3-class metrics and binary-compatible coverage/abstention metrics when evaluating 3-class models on binary `bullish/bearish` corpora.
2. **Emoji signal integration:** `linsvm_balanced_c1` abstained (`neutral`) on only **0.60%** (6/1,000) of StockEmotions posts, while **276** posts suffered direct bullish↔bearish flips partly because Unicode emojis (present in 99.6% of StockEmotions) and options/sarcasm context are stripped in `text_clean`. Integrating extracted emoji features or contextual transformers (FinBERT / Twitter-RoBERTa) in a future phase should reduce these flips.
3. **Aspect-aware modeling for FiQA & SEntFiN:** Multi-entity or target-specific sentences (`FiQA`, `SEntFiN` mixed headlines) require target-conditioned modeling rather than sentence-only bag-of-words.