# PHASE_3B_INVESTOR_EMOTION_REPORT.md — 12-Class Investor Emotion Classification

**Generated:** 2026-12-13T15:29:54.705829+00:00  
**Dataset:** StockEmotions (`train`: 8,000 | `validation`: 1,000 | `test`: 1,000; 12 original emotion categories)  
**Selection Criterion:** `validation_macro_f1` (validation split only; `test.csv` held out until final evaluation)  
**Axis Disclaimer:** Investor emotion outputs measure **expressed psychological/affective state** on social media. They are **not** deterministic predictors of stock price movements.

---

## 1. Dataset Statistics & Emotion Distribution

- **Total annotated records:** 10,000 (`0` missing values, `0` removed duplicates)
- **Emoji-bearing posts:** 9,983 / 10,000 (**99.83%**)
- **Author identifiers:** Not available (`author_identifiers_available=False` — anonymized upstream by StockEmotions authors)
- **Cross-split leakage checks:** `{'cross_split_post_id_overlap': 0, 'cross_split_text_original_overlap': 0, 'cross_split_text_url_norm_overlap': 0, 'cross_split_text_no_emoji_clean_overlap': 0}`
- **Class imbalance ratio (max / min):** **7.92x** (`optimism` 1,624 vs `depression` 205)

| Emotion Category | Train | Validation | Test | Total | Share |
|---|---:|---:|---:|---:|---:|
| `ambiguous` | 698 | 86 | 87 | 871 | 8.71% |
| `amusement` | 652 | 83 | 83 | 818 | 8.18% |
| `anger` | 309 | 39 | 38 | 386 | 3.86% |
| `anxiety` | 1099 | 133 | 134 | 1366 | 13.66% |
| `belief` | 728 | 91 | 89 | 908 | 9.08% |
| `confusion` | 489 | 60 | 60 | 609 | 6.09% |
| `depression` | 166 | 20 | 19 | 205 | 2.05% |
| `disgust` | 1037 | 121 | 121 | 1279 | 12.79% |
| `excitement` | 1092 | 148 | 146 | 1386 | 13.86% |
| `optimism` | 1299 | 162 | 163 | 1624 | 16.24% |
| `panic` | 240 | 33 | 31 | 304 | 3.04% |
| `surprise` | 191 | 24 | 29 | 244 | 2.44% |

---

## 2. Preprocessing & Transformer Compatibility

- **Experiment A (`text_with_emoji_clean`):** Preserves Unicode emojis by mapping each emoji sequence into deterministic `emojitok_<unicode_name>` tokens inline with `ml_service.clean_text` (`$TICKER -> ticker_xxx`).
- **Experiment B (`text_no_emoji_clean`):** Strips all Unicode emojis prior to `ml_service.clean_text` (isolates text-only signal).
- **Experiment C (`separate_text_and_emoji`):** Combines `TfidfVectorizer(text_no_emoji_clean)` + `TfidfVectorizer(emoji_tokens_str)` + `MaxAbsScaler(log1p(emoji_count))`.
- **Pretrained Emotion Transformer (`j-hartmann/emotion-english-distilroberta-base`, `cardiffnlp/twitter-roberta-base-emotion`):** `skipped_unavailable_in_environment` — torch: No module named 'torch'; transformers: No module named 'transformers'. *(Not simulated or fabricated.)*

---

## 3. Validation Model Comparison (n = 1,000)

| Experiment | Candidate ID | Family | Class Weight | C | Accuracy | Macro-F1 | Weighted-F1 | Train (s) |
|---|---|---|---|---:|---:|---:|---:|---:|
| `exp_a_with_emoji` | `logreg_unweighted_c1` | Logistic Regression | `None` | 1.0 | 0.3910 | **0.3550** | 0.3762 | 4.486 |
| `exp_a_with_emoji` | `logreg_balanced_c1` | Logistic Regression | `balanced` | 1.0 | 0.3720 | **0.3666** | 0.3669 | 3.802 |
| `exp_a_with_emoji` | `logreg_balanced_c2` | Logistic Regression | `balanced` | 2.0 | 0.3680 | **0.3672** | 0.3637 | 3.174 |
| `exp_a_with_emoji` | `linsvm_unweighted_c1` | Linear SVM | `None` | 1.0 | 0.3420 | **0.3310** | 0.3371 | 0.396 |
| `exp_a_with_emoji` | `linsvm_balanced_c05` | Linear SVM | `balanced` | 0.5 | 0.3530 | **0.3488** | 0.3485 | 0.334 |
| `exp_a_with_emoji` | `linsvm_balanced_c1` | Linear SVM | `balanced` | 1.0 | 0.3250 | **0.3196** | 0.3226 | 0.446 |
| `exp_b_no_emoji` | `logreg_unweighted_c1` | Logistic Regression | `None` | 1.0 | 0.2530 | **0.1584** | 0.2226 | 3.001 |
| `exp_b_no_emoji` | `logreg_balanced_c1` | Logistic Regression | `balanced` | 1.0 | 0.2160 | **0.1805** | 0.2192 | 1.667 |
| `exp_b_no_emoji` | `logreg_balanced_c2` | Logistic Regression | `balanced` | 2.0 | 0.2270 | **0.1890** | 0.2269 | 2.257 |
| `exp_b_no_emoji` | `linsvm_unweighted_c1` | Linear SVM | `None` | 1.0 | 0.2180 | **0.1594** | 0.2072 | 0.285 |
| `exp_b_no_emoji` | `linsvm_balanced_c05` | Linear SVM | `balanced` | 0.5 | 0.2010 | **0.1641** | 0.2036 | 0.257 |
| `exp_b_no_emoji` | `linsvm_balanced_c1` | Linear SVM | `balanced` | 1.0 | 0.2000 | **0.1619** | 0.2012 | 0.332 |
| `exp_c_separate_emoji` | `logreg_unweighted_c1` | Logistic Regression | `None` | 1.0 | 0.3990 | **0.3655** | 0.3854 | 4.977 |
| `exp_c_separate_emoji` | `logreg_balanced_c1` | Logistic Regression | `balanced` | 1.0 | 0.3830 | **0.3729** | 0.3790 | 3.605 |
| `exp_c_separate_emoji` | `logreg_balanced_c2` | Logistic Regression | `balanced` | 2.0 | 0.3760 | **0.3638** | 0.3727 | 5.029 |
| `exp_c_separate_emoji` | `linsvm_unweighted_c1` | Linear SVM | `None` | 1.0 | 0.3620 | **0.3418** | 0.3559 | 0.319 |
| `exp_c_separate_emoji` | `linsvm_balanced_c05` | Linear SVM | `balanced` | 0.5 | 0.3610 | **0.3488** | 0.3571 | 0.335 |
| `exp_c_separate_emoji` | `linsvm_balanced_c1` | Linear SVM | `balanced` | 1.0 | 0.3470 | **0.3360** | 0.3432 | 0.327 |

**Selected on Validation Macro-F1:** Overall Winner = **`exp_c_separate_emoji__logreg_balanced_c1`** | Best LogReg = `exp_c_separate_emoji__logreg_balanced_c1` | Best Linear SVM = `exp_a_with_emoji__linsvm_balanced_c05`.

---

## 4. Controlled Emoji Ablation Results (Held-Out Test Set, n = 1,000)

| Experiment Setup | Selected Candidate | Test Accuracy | Test Macro-P | Test Macro-R | Test Macro-F1 | Test Weighted-F1 | Macro-F1 Δ vs No-Emoji (B) |
|---|---|---:|---:|---:|---:|---:|---:|
| Experiment A: Original text with emojis | `logreg_balanced_c2` | 0.3980 | 0.3779 | 0.3957 | **0.3821** | 0.3981 | +0.1678 |
| Experiment B: Text with emojis removed | `logreg_balanced_c2` | 0.2420 | 0.2179 | 0.2163 | **0.2143** | 0.2443 | 0.0000 (ref) |
| Experiment C: Text + separate emoji channel | `logreg_balanced_c1` | 0.3940 | 0.3762 | 0.3981 | **0.3826** | 0.3934 | +0.1683 |

### Per-Emotion F1 Ablation (Exp A vs Exp B vs Exp C on Test Set)

| Emotion | Support | Exp B (No Emoji) F1 | Exp A (Inline Emoji) F1 | Exp C (Separate Emoji) F1 | Δ (A - B) | Δ (C - B) |
|---|---:|---:|---:|---:|---:|---:|
| `ambiguous` | 87 | 0.2264 | 0.2436 | 0.2484 | +0.0172 | +0.0220 |
| `amusement` | 83 | 0.2125 | 0.3874 | 0.3889 | +0.1749 | +0.1764 |
| `anger` | 38 | 0.1333 | 0.4545 | 0.4944 | +0.3212 | +0.3610 |
| `anxiety` | 134 | 0.2609 | 0.3755 | 0.3071 | +0.1146 | +0.0462 |
| `belief` | 89 | 0.2234 | 0.2951 | 0.3000 | +0.0717 | +0.0766 |
| `confusion` | 60 | 0.1972 | 0.6612 | 0.5950 | +0.4640 | +0.3979 |
| `depression` | 19 | 0.0833 | 0.2692 | 0.3200 | +0.1859 | +0.2367 |
| `disgust` | 121 | 0.2887 | 0.4453 | 0.4586 | +0.1566 | +0.1699 |
| `excitement` | 146 | 0.2814 | 0.4469 | 0.4542 | +0.1655 | +0.1728 |
| `optimism` | 163 | 0.2847 | 0.4276 | 0.4407 | +0.1428 | +0.1559 |
| `panic` | 31 | 0.1111 | 0.2388 | 0.2500 | +0.1277 | +0.1389 |
| `surprise` | 29 | 0.2692 | 0.3396 | 0.3333 | +0.0704 | +0.0641 |

---

## 5. Final Held-Out Test Evaluation — `exp_c_separate_emoji__logreg_balanced_c1`

- **Accuracy:** 0.3940
- **Macro Precision:** 0.3762
- **Macro Recall:** 0.3981
- **Macro F1:** **0.3826**
- **Weighted F1:** 0.3934

### Per-Class Test Metrics

| Emotion | Precision | Recall | F1-Score | Support |
|---|---:|---:|---:|---:|
| `ambiguous` | 0.2879 | 0.2184 | 0.2484 | 87 |
| `amusement` | 0.3608 | 0.4217 | 0.3889 | 83 |
| `anger` | 0.4314 | 0.5789 | 0.4944 | 38 |
| `anxiety` | 0.3083 | 0.3060 | 0.3071 | 134 |
| `belief` | 0.2967 | 0.3034 | 0.3000 | 89 |
| `confusion` | 0.5902 | 0.6000 | 0.5950 | 60 |
| `depression` | 0.2581 | 0.4211 | 0.3200 | 19 |
| `disgust` | 0.4207 | 0.5041 | 0.4586 | 121 |
| `excitement` | 0.4882 | 0.4247 | 0.4542 | 146 |
| `optimism` | 0.4924 | 0.3988 | 0.4407 | 163 |
| `panic` | 0.2195 | 0.2903 | 0.2500 | 31 |
| `surprise` | 0.3600 | 0.3103 | 0.3333 | 29 |

### Best Logistic Regression vs Best Linear SVM (Held-Out Test Set, n = 1,000)

| Role | Run ID | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 |
|---|---|---:|---:|---:|---:|---:|
| Best Logistic Regression | `exp_c_separate_emoji__logreg_balanced_c1` | 0.3940 | 0.3762 | 0.3981 | **0.3826** | 0.3934 |
| Best Linear SVM | `exp_a_with_emoji__linsvm_balanced_c05` | 0.3740 | 0.3500 | 0.3644 | **0.3518** | 0.3731 |

### 12×12 Confusion Matrix (rows = true, cols = predicted)

| True \ Pred | ambi | amus | ange | anxi | beli | conf | depr | disg | exci | opti | pani | surp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `ambiguous` | 19 | 13 | 0 | 6 | 3 | 4 | 0 | 25 | 4 | 10 | 2 | 1 |
| `amusement` | 6 | 35 | 0 | 3 | 5 | 0 | 5 | 13 | 7 | 7 | 1 | 1 |
| `anger` | 0 | 2 | 22 | 6 | 2 | 1 | 1 | 1 | 0 | 0 | 3 | 0 |
| `anxiety` | 5 | 3 | 10 | 41 | 15 | 15 | 8 | 11 | 3 | 9 | 11 | 3 |
| `belief` | 3 | 5 | 0 | 16 | 27 | 0 | 0 | 5 | 17 | 9 | 3 | 4 |
| `confusion` | 4 | 1 | 2 | 6 | 2 | 36 | 0 | 6 | 1 | 1 | 1 | 0 |
| `depression` | 0 | 1 | 3 | 3 | 0 | 0 | 8 | 0 | 0 | 1 | 2 | 1 |
| `disgust` | 10 | 12 | 6 | 11 | 1 | 2 | 2 | 61 | 4 | 8 | 3 | 1 |
| `excitement` | 9 | 9 | 1 | 18 | 10 | 1 | 0 | 15 | 62 | 19 | 1 | 1 |
| `optimism` | 8 | 15 | 4 | 19 | 21 | 0 | 2 | 5 | 19 | 65 | 4 | 1 |
| `panic` | 1 | 0 | 3 | 4 | 0 | 1 | 5 | 1 | 2 | 2 | 9 | 3 |
| `surprise` | 1 | 1 | 0 | 0 | 5 | 1 | 0 | 2 | 8 | 1 | 1 | 9 |

### Top Features per Emotion (Statistical Association Only)

- **`ambiguous`:** `txt:bulls` (+2.04), `emo:emojitok_rolling_on_the_floor_laughing` (+1.72), `txt:buy the` (+1.60), `emo:emojitok_smiling_face_with_open_mouth` (+1.56), `txt:puts` (+1.53), `emo:emojitok_nerd_face` (+1.53)
- **`amusement`:** `emo:emojitok_face_with_party_horn_and_party_hat` (+2.87), `emo:emojitok_smiling_face_with_sunglasses` (+2.65), `txt:bears` (+2.38), `emo:emojitok_rolling_on_the_floor_laughing` (+2.19), `emo:emojitok_face_with_stuck_out_tongue_and_winking_eye` (+2.06), `emo:emojitok_smiling_face_with_smiling_eyes_and_three_hearts` (+2.02)
- **`anger`:** `emo:emojitok_serious_face_with_symbols_covering_mouth` (+4.08), `emo:emojitok_pile_of_poo` (+3.28), `emo:emojitok_face_with_look_of_triumph` (+3.04), `emo:emojitok_pouting_face` (+2.70), `emo:emojitok_angry_face` (+2.04), `emo:emojitok_pig` (+2.01)
- **`anxiety`:** `emo:emojitok_white_heavy_check_mark` (+1.60), `emo:emojitok_face_with_rolling_eyes` (+1.48), `txt:down` (+1.46), `emo:emojitok_skull_and_crossbones` (+1.30), `emo:emojitok_drop_of_blood` (+1.29), `txt:ticker aapl` (+1.18)
- **`belief`:** `emo:emojitok_rocket` (+2.12), `emo:emojitok_flexed_biceps` (+2.07), `emo:emojitok_banknote_with_dollar_sign` (+1.93), `txt:nflx` (+1.79), `emo:emojitok_white_heavy_check_mark` (+1.78), `txt:ticker nflx` (+1.72)
- **`confusion`:** `emo:emojitok_thinking_face` (+5.06), `emo:emojitok_face_with_monocle` (+2.67), `emo:emojitok_face_with_finger_covering_closed_lips` (+2.56), `emo:emojitok_shrug_emoji_modifier_fitzpatrick_type_1_2_male_sign` (+2.33), `emo:emojitok_shrug_male_sign` (+2.30), `emo:emojitok_face_with_one_eyebrow_raised` (+2.17)
- **`depression`:** `emo:emojitok_loudly_crying_face` (+3.86), `emo:emojitok_disappointed_face` (+3.32), `emo:emojitok_crying_face` (+3.19), `emo:emojitok_weary_face` (+2.38), `emo:emojitok_tired_face` (+2.05), `emo:emojitok_overheated_face` (+2.05)
- **`disgust`:** `txt:tsla` (+3.02), `txt:ticker tsla` (+2.98), `emo:emojitok_rolling_on_the_floor_laughing` (+2.06), `emo:emojitok_upside_down_face` (+1.93), `txt:bulls` (+1.71), `emo:emojitok_face_with_tears_of_joy` (+1.63)
- **`excitement`:** `emo:emojitok_rocket` (+2.89), `meta:log1p_emoji_count` (+2.83), `emo:emojitok_face_with_tears_of_joy emojitok_rolling_on_the_floor_laughing` (+2.23), `emo:emojitok_heavy_black_heart` (+1.86), `txt:ticker tsla` (+1.77), `txt:tsla` (+1.65)
- **`optimism`:** `emo:emojitok_flexed_biceps` (+1.86), `txt:tomorrow` (+1.50), `emo:emojitok_person_with_folded_hands` (+1.49), `txt:today` (+1.32), `emo:emojitok_person_raising_both_hands_in_celebration` (+1.27), `emo:emojitok_banknote_with_dollar_sign` (+1.27)
- **`panic`:** `emo:emojitok_face_screaming_in_fear` (+3.71), `emo:emojitok_chart_with_downwards_trend` (+3.16), `emo:emojitok_flushed_face` (+2.99), `emo:emojitok_white_down_pointing_backhand_index` (+2.76), `txt:down` (+2.18), `emo:emojitok_firecracker emojitok_firecracker` (+1.74)
- **`surprise`:** `txt:boom` (+4.16), `txt:wow` (+3.58), `txt:believe` (+3.31), `txt:omg` (+3.21), `txt:crazy` (+3.00), `emo:emojitok_flushed_face` (+2.92)

### Representative Misclassified Examples

- True=`anxiety`, Pred=`confusion` (conf=0.906) — *"$DIS to easy for this one. Do people not know that after this Saturday Disneyland will be closed for 2 weeks. 🤔🤔"*  
  *Reason:* Lexical/emoji overlap between 'anxiety' and 'confusion' in short StockTwits post without deep contextual sarcasm modeling.
- True=`disgust`, Pred=`confusion` (conf=0.838) — *"$TSLA if you don’t sell you don’t have to pay taxes 🤔🤔🤔"*  
  *Reason:* Lexical/emoji overlap between 'disgust' and 'confusion' in short StockTwits post without deep contextual sarcasm modeling.
- True=`anxiety`, Pred=`panic` (conf=0.791) — *"$AMZN 

Going lower , diamond pattern is the most bearish , will drop down to 2500 📉📉📉 then it will rise to 4000"*  
  *Reason:* Adjacent fear-spectrum emotions differing in intensity (anxiety vs acute panic).
- True=`depression`, Pred=`panic` (conf=0.778) — *"$DIS. When Woody contradicts Coronavirus, you gotta close the parks. 📉  Get well soon, Tom Hanks."*  
  *Reason:* Lexical/emoji overlap between 'depression' and 'panic' in short StockTwits post without deep contextual sarcasm modeling.
- True=`panic`, Pred=`depression` (conf=0.771) — *"$TSLA volume was low today. MM’s are going to have a fun two weeks coming up trying to hold this down. 😭😭"*  
  *Reason:* Lexical/emoji overlap between 'panic' and 'depression' in short StockTwits post without deep contextual sarcasm modeling.
- True=`optimism`, Pred=`panic` (conf=0.767) — *"$FB 

Going lower , diamond pattern is the most bearish , plus lawsuits and higher taxes , this company will drop down to 225 . 📉📉📉 this is a great ti"*  
  *Reason:* Lexical/emoji overlap between 'optimism' and 'panic' in short StockTwits post without deep contextual sarcasm modeling.
- True=`surprise`, Pred=`excitement` (conf=0.743) — *"$TSLA  wow shorts are about to lose another 40 billions usd. Remember when tesla was 2200 per share a couple of months ago????  
that‘s right!  
IT IS"*  
  *Reason:* Lexical/emoji overlap between 'surprise' and 'excitement' in short StockTwits post without deep contextual sarcasm modeling.
- True=`anxiety`, Pred=`depression` (conf=0.735) — *"$NVDA beat all top to bottom, but down cause Biden shutdown and lock down.  Get it,  you vote then what you get.  No cried 😢 😭.  Buy dips and Trump tr"*  
  *Reason:* Adjacent negative-valence states where bearish distress cues overlap.
- True=`optimism`, Pred=`excitement` (conf=0.700) — *"$TSLA scanners goin off! Get ready here we go 🚀"*  
  *Reason:* Semantically adjacent positive arousal emotions (optimism vs excitement); surface rally words overlap.
- True=`panic`, Pred=`surprise` (conf=0.663) — *"$TSLA Volvo got electric trucks coming out this year 😳😳😳"*  
  *Reason:* Lexical/emoji overlap between 'panic' and 'surprise' in short StockTwits post without deep contextual sarcasm modeling.

---

## 6. Limitations & Recommended Model

1. **Fine-grained 12-class overlap & class imbalance:** Rare emotions (`depression` 19 test rows, `surprise` 29 test rows, `panic` 31 test rows, `anger` 38 test rows) overlap lexically with higher-support neighbors (`anxiety`, `disgust`, `optimism`), capping classical bag-of-words Macro-F1.
2. **No pretrained emotion transformer locally:** `torch` and `transformers` are absent in this CPU environment.
3. **No author metadata:** Upstream StockEmotions anonymized authors, so author-level split grouping cannot be verified beyond post-ID and text disjointness.
4. **Recommended Model for Separate Emotion Axis:** **`exp_c_separate_emoji__logreg_balanced_c1`** (`Logistic Regression`), saved in `backend/training/investor_emotion/models/best_model_bundle.joblib`, explicitly kept separate from Phase 3A financial sentiment.