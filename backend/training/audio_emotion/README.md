# Phase 3C — General Audio Emotion Classification (`backend/training/audio_emotion/`)

Isolated acoustic emotion pipeline trained strictly on verified `16 kHz` mono WAV recordings from **RAVDESS** (`1,440` clips, `24` actors) and **CREMA-D** (`7,441` usable clips + `1` silent exclusion, `91` actors).

> **Domain Boundary:** Tagged `general_emotion_only=True` and `financial_sentiment_ground_truth=False`. Acoustic vocal emotion outputs are separate from FinSentinel's financial sentiment model (Phase 3A) and investor text emotion model (Phase 3B) and must never be interpreted as bullish/bearish sentiment.

## Directory Layout
- `config.py` — Seeds, common 6-class & RAVDESS 8-class taxonomies, DSP feature config, and candidate grids (SVM, Random Forest, Logistic Regression).
- `prepare_data.py` — Speaker-disjoint manifest preparation, silent WAV exclusion (`crema_d_787015cb0917aa90` / `1076_MTI_SAD_XX.wav`), and explicit preservation of RAVDESS `calm` & `surprised`.
- `extract_features.py` — Pure NumPy/SciPy 242-dim DSP feature extractor (MFCC + ΔMFCC, 40-band Log-Mel, 12-bin Chroma, Spectral Centroid/Bandwidth/Rolloff/Flatness, ZCR, RMS/dB-RMS).
- `train_model.py` — Validation Macro-F1 selection across Combined-6, RAVDESS-8, RAVDESS-6, and CREMA-D-6 tracks.
- `evaluate.py` — Final held-out test, slice, cross-dataset transfer, and `calm` diagnostic reporting (`reports/PHASE_3C_AUDIO_EMOTION_REPORT.md`).

## Run Order
```powershell
python -u backend\training\audio_emotion\prepare_data.py
python -u backend\training\audio_emotion\extract_features.py
python -u backend\training\audio_emotion\train_model.py
python -u backend\training\audio_emotion\evaluate.py
```
