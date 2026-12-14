# PHASE_3D_IMAGE_ANALYSIS_REPORT.md — Financial Image & Meme Analysis (Exploratory Audit)

**Generated:** 2026-12-13T15:56:39.025741+00:00  
**Status:** **Exploratory Analysis Only** (No supervised visual sentiment model trained; **0** fabricated metrics)  
**Scope:** `coin_meme` images/tokens/comments (`backend/datasets/raw/images/coin_meme/`) and `stickers/` (`reaction_gif`, `telegram_stickers_examples`).

---

## 1. CoinMeme & Sticker/GIF Dataset Audit

### CoinMeme Token & Image Integrity

| Metric | Verified Count / Finding |
|---|---:|
| Token metadata rows (`destription+finance.csv`) | 3751 (`3751` unique addresses; `527` missing descriptions) |
| Real `.jpg` image files across `image1..10.zip` | **3584** (`3584` Pillow-verified readable, **0** corrupt) |
| macOS AppleDouble junk sidecars ignored (`__MACOSX/._*`) | **3596** (+ `2` `.DS_Store`, `10` dir entries) |
| `copy_`-prefixed filenames resolved to `token_address` | **832** (`832` tokens have both `copy_` and plain file) |
| Tokens matched to `>=1` image | 2702 / 3751 (**1049** tokens missing images; **67** orphan images) |
| Exact SHA-256 duplicates | **2722** unique hashes (`842` duplicate groups, **862** excess copies; largest identical cluster = `5`) |
| Perceptual dHash near-duplicates | **2710** unique dHashes (`847` groups, `874` excess copies) |
| Image formats & modes | Formats: `{'JPEG': 3584}` \| Modes: `{'RGB': 3582, 'L': 2}` |
| Dimensions (`W` / `H` min–med–max px) | Width `57` / `599` / `2048` \| Height `59` / `600` / `2796` |

- **macOS Resource-Fork Trap:** Every `image1..10.zip` archive contains `__MACOSX/<zip>/._*.jpg` sidecars alongside real JPGs (`3,596` junk files). Naive `.jpg` suffix iteration without excluding `__MACOSX/` triggers `PIL.UnidentifiedImageError` on half of zip entries.
- **`copy_` Prefix Finding:** `832` real JPGs carry a `copy_<token_address>.jpg` prefix; stripping `copy_` resolves them cleanly to `destription+finance.csv`.

### CoinMeme Comment Metadata & Join Reliability

- **Total Comments (`comments.csv.zip`):** **223,228** rows across **3589** `token_address` entries (`3520` overlap `destription+finance.csv`, `69` orphan comment tokens).
- **`comment_id` Integrity:** `comment_id` is identically `'[reply]'` across rows (comments per token: min `1`, median `17.0`, max `1000`).
- **Why Comments Cannot Serve as Image Labels:** Exact `image_id` link is `False`. Moreover, **1971** distinct token threads contain *both* bullish shilling terms (`lfg`, `moon`, `pump`, `gem`) and bearish scam/dump warnings (`rug`, `scam`, `jeet`, `dump`), reflecting token trading chatter rather than the visual meaning of the meme image.

### Sticker & GIF Datasets Audit

- **`reaction_gif`:** Contains only **1** actual `.gif` (`hug.gif`, `306x320`, `34` frames), `22,995` tweet text records, and `6715` missing hydrated IDs (`trainable_visual_dataset=False`).
- **`telegram_stickers_examples`:** Contains only **3** unlabeled PNGs (`1.png 512x288, 2.png 512x512, 3.png 512x499`) (`trainable_visual_dataset=False`).

---

## 2. Visual Content & RapidOCR Exploratory Analysis

- **Corpus Color Stats (`n = 3584`):** Mean RGB `[134.76, 123.82, 114.89]`, mean brightness `124.49`, mean saturation proxy `51.02`.
- **OCR & Structural Sample (`n = 300`, `Deterministic stratified 30 unique-SHA256 images per zip archive (image1..10.zip, seed=42)`):** Ran **RapidOCR (ONNXRuntime CPU)** in `308.49s`:
  - **Any OCR box detected:** 104 / 300 (**34.67%**)
  - **Meaningful alphabetic text (`>=3` letters):** 61 / 300 (**20.33%**, mean OCR conf `91.54%`)
  - **Text-rich images (`>=3` words):** 31 / 300 (**10.33%**)
  - **Observable OCR token cues (strictly non-ground-truth):** Crypto/ticker cues `15`, chart/numeric cues `0`, explicit bullish lexical cues `1`, explicit bearish lexical cues `0`.
  - **Visual geometry/color heuristics:** Chart-like H/V axis lines + vivid green/red signal `100` / 300; vivid green `>=5%` area `44`; vivid red `>=5%` area `150`.

### Representative Real RapidOCR Extractions (Kept Separate from Sentiment)

| Image ID | Token Ticker | OCR Words | OCR Conf (%) | Extracted Text Snippet |
|---|---|---:|---:|---|
| `5bpeLGZAUgDX8z...` | `HTML` | 227 | 96.87 | Lasagna 1 lb.sweetItalian sausage 1 tsp. Italian seasoning 3/ Ib. ground be |
| `5uQHf16vCuwv79...` | `Guido` | 36 | 97.19 | carlo_garofalo·Follow carlo_garofaloEdited·93w “BestFriend”-50Cent#guidoman |
| `8n8gwZkBvWtdsT...` | `PAC` | 24 | 96.72 | Watcher.Guru Subscribe @WatcherGuru JUST IN:ElonMuskdonatestosuper politica |
| `Ab6c1CRrDizcLN...` | `GMC` | 18 | 96.13 | Largo di Torre Argentina Roundel ArtsPhotography Street View-Apr2017 Maria  |
| `B6sRkzZU7eG9Fn...` | `TIM` | 15 | 94.7 | TAMPON TIM 20 SUPER BACKUP ASORBENCY/OEOREDABSORPTIOA/ ABSORHENCA PROTECTIO |
| `9FTX8zmQ5PRwGR...` | `STONKS` | 12 | 90.22 | NLEASHTHEBEA Warning Your computer pUesnlAesey needs to be hit several time |
| `E4cUpoyd3SoEmN...` | `ELIGIUS` | 10 | 98.52 | messages found in block transaction hash/id: c29646db7e...cd9645e3f3 Eligiu |
| `HJDV9yeKDnTcUs...` | `Dreez` | 10 | 97.89 | D dreez online Mute for me View profile Send message |

---

## 3. Pretrained Model Availability & Hardware Check

- **Detected Hardware:** `12` logical CPU cores (`AMD64`), `15.7 GB` RAM, CUDA GPU = **`False`**.
- **Training Status:** `training_occurred=False`, `packages_installed=[]`.

| Model Family | Local Status | Dependency & Hardware Findings | Role |
|---|---|---|---|
| **RapidOCR (ONNX)** | **AVAILABLE_READY** | `rapidocr_onnxruntime` + `onnxruntime 1.32.0` active on CPU | Extracts embedded meme text, ticker overlays, and chart labels cleanly without sentiment guessing. |
| **Tesseract OCR** | `UNAVAILABLE` | Binary & `pytesseract` absent | Redundant while RapidOCR ONNX is operational. |
| **CLIP / SigLIP** | `UNAVAILABLE_MISSING_DEPS` | Missing `torch, torchvision, open_clip, transformers` | Strongest future candidate for template clustering and linear-probe visual + OCR fusion once manual labels exist. |
| **Vision-Language Models (VLM)** | `UNAVAILABLE_MISSING_DEPS_AND_GPU` | Missing `torch`/`transformers` + no CUDA VRAM (`8-24 GB` typical) | Optional offline teacher/assistant only on GPU workstation or cloud runtime — never unattended ground truth. |
| **Supervised CNN/ViT (`timm`)** | `BLOCKED_BY_DEPS_AND_MISSING_LABELS` | Missing `torch`/`timm` + 0 labeled training targets | CoinMeme has 0 image sentiment/emotion labels; supervised fine-tuning cannot proceed prior to human annotation. |

---

## 4. Annotation Strategy & Exploratory Evaluation Plan

- **Exported Annotation Sheet:** [`annotation_sample_120.csv`](file:///c:/Users/Mahashree%20M/Documents/financial-sentiment-platform-new/backend/training/image_analysis/reports/annotation_sample_120.csv) containing **120** unique-SHA256 images balanced across 4 strata (`{'stratum_1_ocr_crypto_text_rich': 8, 'stratum_2_ocr_general_text': 30, 'stratum_3_no_text_chart_or_vivid_color': 30, 'stratum_4_no_text_general_visual': 30, 'stratum_overflow_balanced': 22}`).
- **Schema Columns:** `image_id`, `visual_content_category`, `visible_text`, `financial_relevance`, `visual_sentiment` (only when clearly depicted), `confidence`, `annotation_notes` — plus non-label reference columns (`ocr_reference_text`, `token_ticker_ref`). All human label fields remain blank.
- **Evaluation Protocol (Exploratory -> Gated Benchmark):**
  1. Dual-annotate the `120` images (with `>=30%` overlap) requiring `Cohen's kappa >= 0.75` before any classifier benchmarking.
  2. Split labeled images into `70/15/15` train/validation/test grouped strictly by **SHA-256 and perceptual dHash cluster** so identical meme templates never leak across splits.
  3. Compare: (1) RapidOCR text -> Phase 3A classifier, (2) Frozen CLIP linear probe (if PyTorch/ONNX-CLIP added later), and (3) Visual + OCR late fusion, evaluated via **Macro-F1, Weighted-F1, and per-category confusion matrices**.

---

## 5. Limitations & Recommended Next Steps

1. **No Supervised Ground-Truth Image Labels:** Neither CoinMeme nor the raw sticker/GIF folders carry verifiable visual sentiment labels.
2. **Exact & Template Duplicates:** `862` excess exact SHA-256 duplicates (`874` excess perceptual dHash near-duplicates) exist in CoinMeme and must be grouped prior to any ML split.
3. **No GPU / Vision Backbones Locally:** Deep visual embeddings (`CLIP`/`VLM`) require installing `torch` + `open_clip` (or exporting ONNX CLIP).
4. **Recommended Immediate Next Steps:** Complete dual human annotation on `annotation_sample_120.csv`, use `RapidOCR` right now only as a non-sentiment *text-extraction signal* from uploaded financial images, and do **not** attach an image sentiment classifier to FinSentinel's live backend until the gated annotation benchmark passes IAA & held-out Macro-F1 validation.