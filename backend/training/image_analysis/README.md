# Phase 3D — Financial Image & Meme Analysis (`backend/training/image_analysis/`)

Non-destructive, reproducible exploratory audit of **CoinMeme** (`destription+finance.csv`, `comments.csv.zip`, `image1..10.zip`) and **sticker/GIF** raw datasets (`reaction_gif`, `telegram_stickers_examples`), RapidOCR embedded-text inspection, local vision model readiness, and a balanced 120-image manual annotation kit.

## Directory Layout
- `config.py` — Paths, `RANDOM_SEED = 42`, sampling counts, and manual annotation schema.
- `audit_datasets.py` — Audits CoinMeme tokens, 223k comments, 3,584 real JPGs (separating `__MACOSX` resource forks and resolving `copy_` prefixes), exact/dHash duplicates, and sticker/GIF files.
- `analyze_visuals.py` — Corpus-wide RGB/brightness stats plus `RapidOCR` + OpenCV chart/color heuristics over a stratified `300`-image unique-SHA256 sample (`30` per zip archive).
- `check_models.py` — Hardware and package readiness probe for OCR, CLIP/SigLIP, VLMs, and supervised vision classifiers (no packages installed, no model training performed).
- `prepare_annotation_sample.py` — Generates `reports/annotation_sample_120.csv` (with human ground-truth columns blank), `reports/annotation_plan.json`, and `reports/PHASE_3D_IMAGE_ANALYSIS_REPORT.md`.

## Run Order
```powershell
python -u backend\training\image_analysis\audit_datasets.py
python -u backend\training\image_analysis\analyze_visuals.py
python -u backend\training\image_analysis\check_models.py
python -u backend\training\image_analysis\prepare_annotation_sample.py
```
