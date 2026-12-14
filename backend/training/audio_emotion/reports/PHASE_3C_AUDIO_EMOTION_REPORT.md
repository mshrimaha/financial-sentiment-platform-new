# PHASE_3C_AUDIO_EMOTION_REPORT.md — General Audio Emotion Classification

**Generated:** 2026-12-13T15:41:58.408814+00:00  
**Datasets:** RAVDESS (`1,440` usable clips, `24` actors) & CREMA-D (`7,441` usable clips + `1` excluded silent clip, `91` actors)  
**Selection Criterion:** `validation_macro_f1` (speaker-disjoint validation only; held-out test speakers untouched until final evaluation)  
**Domain Boundary:** Strictly **general voice-emotion recognition** (`general_emotion_only=True`, `financial_sentiment_ground_truth=False`). Vocal emotions must **never** be interpreted as financial sentiment or market predictions.

---

## 1. Dataset Statistics & Acoustic Quality Audit

| Dataset | Raw WAVs | Actors (Train/Val/Test) | Sample Rate | Channels | Duration Min / Med / Max (s) | Silent Excluded | Usable Clips |
|---|---:|---|---:|---:|---|---:|---:|
| `ravdess_audio_speech` | 1440 | 24 (18/3/3) | 16,000 Hz | 1 | 2.94 / 3.67 / 5.27 | 0 | 1440 |
| `crema_d_audio` | 7442 | 91 (72/9/10) | 16,000 Hz | 1 | 1.27 / 2.5 / 5.0 | 1 | 7441 |

- **Cross-split speaker overlap:** `0` across RAVDESS, `0` across CREMA-D, and `0` in `combined_6class` (`115` actors).
- **Silent recording excluded:** `crema_d_787015cb0917aa90` (`datasets/raw/audio/crema_d_audio/extracted/data/AudioWAV/1076_MTI_SAD_XX.wav`, `rms=0.0`, `duration=2.57s`, `split=train`, `emotion=sad`).
- **Combined 6-class splits:** `train=6681` (RAVDESS `792` + CREMA-D `5,889`), `validation=870` (`132` + `738`), `test=946` (`132` + `814`). Corpus ratio CREMA-D : RAVDESS = **7.44 : 1** in training.

---

## 2. Emotion Label Mapping & Exclusions

| Common 6-Class Label | RAVDESS Original Label (Count) | CREMA-D Usable Label (Count) | Combined Total |
|---|---|---|---:|
| `angry` | `angry` (192) | `angry` (1271) | 1463 |
| `disgust` | `disgust` (192) | `disgust` (1271) | 1463 |
| `fear` | `fearful` (192) | `fearful` (1271) | 1463 |
| `happy` | `happy` (192) | `happy` (1271) | 1463 |
| `neutral` | `neutral` (96) | `neutral` (1087) | 1183 |
| `sad` | `sad` (192) | `sad (excl. 1 silent)` (1270) | 1462 |

- **Preservation of RAVDESS-specific classes:** RAVDESS `calm` (`192` clips) and `surprised` (`192` clips) are **preserved separately in the `ravdess_8class` track** and explicitly excluded from `combined_6class`. `calm` is **never** merged into `neutral`.

---

## 3. Acoustic Feature Extraction (`extract_features.py`)

- **Implementation:** Pure NumPy/SciPy DSP (since `librosa` and `soundfile` are absent in this environment), reusing `media_service._load_wav_float32` on `16 kHz` mono PCM WAVs.
- **Extracted Feature Vector Dimensions:** **242** features across **8881** non-silent WAVs (`NaN=0`, `Inf=0`, runtime `65.214s`):
  - **MFCC (`20` coefs):** mean, std, median, IQR (`80`) + **Delta-MFCC** mean, std (`40`) = `120`
  - **Log-Mel Spectrogram (`40` bands, `50–8000 Hz`):** mean, std = `80`
  - **Chroma STFT (`12` pitch classes):** mean, std = `24`
  - **Spectral Descriptors:** Centroid mean/std/median/IQR (`4`), Bandwidth mean/std (`2`), 85% Rolloff mean/std (`2`), Spectral Flatness mean/std (`2`) = `10`
  - **Time-Domain Dynamics:** Zero-Crossing Rate mean/std (`2`), RMS & dB-RMS energy (`6`) = `8`
  - *Note:* Raw `duration_sec` is tracked in metadata only and **excluded** from feature vectors so classifiers cannot exploit corpus-length shortcuts.

---

## 4. Model Comparison on Combined 6-Class Track

### Validation Comparison (`n = 870`, Speaker-Disjoint)

| Candidate ID | Family | Val Accuracy | Val Macro-P | Val Macro-R | Val Macro-F1 | Val Weighted-F1 | Train (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| `svm_rbf_balanced_c2` | SVM (RBF) | 0.5828 | 0.5972 | 0.5906 | **0.5752** | 0.5728 | 30.28 |
| `svm_rbf_balanced_c5` | SVM (RBF) | 0.5770 | 0.5913 | 0.5822 | **0.5715** | 0.5694 | 30.53 |
| `svm_linear_balanced_c05` | SVM (Linear) | 0.5264 | 0.5339 | 0.5336 | **0.5146** | 0.5126 | 13.12 |
| `rf_balanced_300` | Random Forest | 0.5184 | 0.5543 | 0.5281 | **0.4984** | 0.4958 | 5.83 |
| `rf_balanced_depth20` | Random Forest | 0.5126 | 0.5373 | 0.5222 | **0.4909** | 0.4883 | 4.88 |
| `logreg_unweighted_c1` | Logistic Regression | 0.5253 | 0.5302 | 0.5292 | **0.5191** | 0.5176 | 3.69 |
| `logreg_balanced_c1` | Logistic Regression | 0.5264 | 0.5325 | 0.5322 | **0.5198** | 0.5181 | 2.86 |
| `logreg_balanced_c01` | Logistic Regression | 0.5092 | 0.5137 | 0.5156 | **0.4996** | 0.4980 | 1.66 |

### Best Per Model Family on Held-Out Combined Test Set (`n = 946`, Untouched Until Final Eval)

| Role | Candidate ID | Family | Test Accuracy | Test Macro-P | Test Macro-R | Test Macro-F1 | Test Weighted-F1 |
|---|---|---|---:|---:|---:|---:|---:|
| Best SVM (Selected Overall) | `svm_rbf_balanced_c2` | SVM | 0.5772 | 0.5872 | 0.5768 | **0.5768** | 0.5791 |
| Best Logistic Regression | `logreg_balanced_c1` | Logistic Regression | 0.5412 | 0.5448 | 0.5425 | **0.5414** | 0.5416 |
| Best Random Forest | `rf_balanced_300` | Random Forest | 0.5106 | 0.5346 | 0.5094 | **0.5012** | 0.5029 |

---

## 5. Held-Out Test Evaluation — Combined, RAVDESS & CREMA-D

### Summary Across Tracks & Corpus Slices

| Evaluation Scope | Model Used | Test Samples | Accuracy | Macro-P | Macro-R | Macro-F1 | Weighted-F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| **Combined 6-Class (Overall)** | `svm_rbf_balanced_c2` | 946 | 0.5772 | 0.5872 | 0.5768 | **0.5768** | 0.5791 |
| **Combined-6 -> CREMA-D Test Slice** | `svm_rbf_balanced_c2` | 814 | 0.5799 | 0.5919 | 0.5803 | **0.5797** | 0.5808 |
| **Combined-6 -> RAVDESS-6 Test Slice** | `svm_rbf_balanced_c2` | 132 | 0.5606 | 0.5499 | 0.5347 | **0.5405** | 0.5678 |
| **CREMA-D-Only 6-Class (In-Domain)** | `svm_rbf_balanced_c2` | 814 | 0.5885 | 0.6004 | 0.5872 | **0.5869** | 0.5885 |
| **RAVDESS-Only 6-Class (In-Domain)** | `svm_linear_balanced_c05` | 132 | 0.5682 | 0.5443 | 0.5417 | **0.5407** | 0.5662 |
| **RAVDESS Native 8-Class (`calm`+`surprised`)** | `svm_linear_balanced_c05` | 180 | 0.5000 | 0.5100 | 0.4896 | **0.4832** | 0.4976 |

### Per-Emotion Test Metrics — Combined 6-Class (`n = 946`)

| Emotion | Precision | Recall | F1-Score | Support |
|---|---:|---:|---:|---:|
| `angry` | 0.8311 | 0.7546 | 0.7910 | 163 |
| `disgust` | 0.4670 | 0.5215 | 0.4928 | 163 |
| `fear` | 0.6549 | 0.4540 | 0.5362 | 163 |
| `happy` | 0.5526 | 0.5153 | 0.5333 | 163 |
| `neutral` | 0.4625 | 0.5649 | 0.5086 | 131 |
| `sad` | 0.5550 | 0.6503 | 0.5989 | 163 |

### Confusion Matrix — Combined 6-Class Test Set (`n = 946`)

| True \ Pred | angry | disgu | fear | happy | neutr | sad |
|---|---:|---:|---:|---:|---:|---:|
| `angry` | 123 | 13 | 1 | 21 | 5 | 0 |
| `disgust` | 8 | 85 | 12 | 17 | 15 | 26 |
| `fear` | 1 | 14 | 74 | 20 | 18 | 36 |
| `happy` | 12 | 21 | 18 | 84 | 20 | 8 |
| `neutral` | 4 | 25 | 4 | 9 | 74 | 15 |
| `sad` | 0 | 24 | 4 | 1 | 28 | 106 |

### RAVDESS Native 8-Class Held-Out Test Performance (`n = 180`, `calm` Kept Distinct)

| Emotion | Precision | Recall | F1-Score | Support |
|---|---:|---:|---:|---:|
| `neutral` | 0.2222 | 0.3333 | 0.2667 | 12 |
| `calm` | 0.7000 | 0.2917 | 0.4118 | 24 |
| `happy` | 0.3750 | 0.3750 | 0.3750 | 24 |
| `sad` | 0.4615 | 0.5000 | 0.4800 | 24 |
| `angry` | 0.5882 | 0.4167 | 0.4878 | 24 |
| `fearful` | 0.7391 | 0.7083 | 0.7234 | 24 |
| `disgust` | 0.4643 | 0.5417 | 0.5000 | 24 |
| `surprised` | 0.5294 | 0.7500 | 0.6207 | 24 |

### Confusion Matrix — RAVDESS Native 8-Class Test Set (`n = 180`)

| True \ Pred | neutr | calm | happy | sad | angry | fearf | disgu | surpr |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `neutral` | 4 | 0 | 3 | 3 | 0 | 0 | 1 | 1 |
| `calm` | 9 | 7 | 1 | 6 | 0 | 1 | 0 | 0 |
| `happy` | 2 | 0 | 9 | 1 | 1 | 3 | 3 | 5 |
| `sad` | 1 | 1 | 3 | 12 | 0 | 1 | 4 | 2 |
| `angry` | 1 | 0 | 1 | 0 | 10 | 0 | 4 | 8 |
| `fearful` | 1 | 1 | 1 | 3 | 1 | 17 | 0 | 0 |
| `disgust` | 0 | 1 | 3 | 1 | 5 | 1 | 13 | 0 |
| `surprised` | 0 | 0 | 3 | 0 | 0 | 0 | 3 | 18 |

---

## 6. Cross-Dataset Generalization & `calm` Boundary Diagnostic

| Train Source -> Target Evaluation | Train/Sel Model | Target Scope | Samples | Accuracy | Macro-F1 | Weighted-F1 |
|---|---|---|---:|---:|---:|---:|
| **CREMA-D -> RAVDESS-6 (Test Split)** | `crema_d_6class/svm_rbf_balanced_c2` | Zero-shot Cross-Corpus | 132 | 0.1818 | **0.0513** | 0.0559 |
| **CREMA-D -> RAVDESS-6 (All Non-Excluded)** | `crema_d_6class/svm_rbf_balanced_c2` | Zero-shot Cross-Corpus | 1056 | 0.1818 | **0.0513** | 0.0559 |
| **RAVDESS-6 -> CREMA-D (Test Split)** | `ravdess_6class/svm_linear_balanced_c05` | Zero-shot Cross-Corpus | 814 | 0.1769 | **0.0679** | 0.0689 |
| **RAVDESS-6 -> CREMA-D (All Usable)** | `ravdess_6class/svm_linear_balanced_c05` | Zero-shot Cross-Corpus | 7441 | 0.1748 | **0.0748** | 0.0751 |

- **Acoustic Domain Shift Observation:** Single-corpus accuracy collapses near chance under zero-shot transfer (`RAVDESS->CREMA-D` Macro-F1=0.0679, `CREMA-D->RAVDESS` Macro-F1=0.0513) because recording gain, mic spectral response, and 48 kHz->16 kHz studio vs. CREMA-D channel characteristics shift raw log-Mel/MFCC `c0`/RMS distributions far outside single-corpus feature support. Training `combined_6class` on both corpora recovers performance across **both** slices (`CREMA-D` slice Macro-F1=0.5797, `RAVDESS-6` slice Macro-F1=0.5405, matching in-domain `RAVDESS-6` 0.5407).
- **`calm` Boundary Diagnostic (In-Domain RAVDESS-8 & Cross-Corpus OOD):** In `ravdess_8class`, true `calm` (`n=24`) distributes predictions across `{'neutral': 9, 'calm': 7, 'happy': 1, 'sad': 6, 'fearful': 1}` (`calm` precision=`0.7000`), demonstrating it is partly separable yet shares low-arousal cues with both `neutral` and `sad` and should never be blindly collapsed into `neutral`. Under zero-shot `crema_d_6class` (RBF SVM), all out-of-distribution `calm` (`{'fear': 192}`) and `surprised` (`{'fear': 192}`) clips collapse onto the majority-region class due to uncompensated corpus channel shift.

---

## 7. Top Acoustic Features (Statistical Association Only)

| Rank | Top Random Forest Feature (Gini Importance) | Importance |
|---:|---|---:|
| 1 | `rms_p90` | 0.01579 |
| 2 | `rms_std` | 0.01413 |
| 3 | `delta_mfcc_00_std` | 0.01125 |
| 4 | `logmel_25_std` | 0.01015 |
| 5 | `rms_mean` | 0.00962 |
| 6 | `logmel_24_std` | 0.00949 |
| 7 | `logmel_26_std` | 0.00919 |
| 8 | `db_rms_std` | 0.00870 |
| 9 | `logmel_25_mean` | 0.00840 |
| 10 | `logmel_24_mean` | 0.00741 |
| 11 | `logmel_29_mean` | 0.00734 |
| 12 | `logmel_22_std` | 0.00726 |
| 13 | `mfcc_02_std` | 0.00696 |
| 14 | `logmel_23_std` | 0.00691 |
| 15 | `mfcc_00_iqr` | 0.00689 |

---

## 8. Limitations & Recommended Model

1. **Corpus Imbalance (7.44 : 1):** CREMA-D (`5,889` train) vastly outweighs RAVDESS (`792` train), pulling combined features toward CREMA-D recording acoustics.
2. **Zero-Shot Cross-Corpus Domain Gap:** Acted studio acoustic profiles and utterance scripts differ substantially between RAVDESS (`48 kHz` downsampled) and CREMA-D (`16 kHz` native).
3. **Hand-Crafted Utterance Aggregates vs Temporal Deep Speech Embeddings:** Mean/std/quantile DSP descriptors cannot capture word-level prosodic contours or pretrained self-supervised representations (e.g., Wav2Vec2 / HuBERT, unavailable in this CPU-only `torch`-free environment).
4. **Non-Financial Domain Constraint:** RAVDESS and CREMA-D contain acted English neutral-text sentences; acoustic emotion outputs represent **general paralinguistic affect only** and must never be treated as bullish/bearish market signals.
5. **Recommended Baseline Models:** **`combined_6class/svm_rbf_balanced_c2`** for general 6-class voice emotion across speakers (Test Macro-F1 **0.5768**), paired with **`ravdess_8class/svm_linear_balanced_c05`** when RAVDESS's `calm` and `surprised` classes are needed.