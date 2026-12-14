"""Visual content & RapidOCR exploratory analysis on CoinMeme (Phase 3D).

Separates raw visual/OCR extraction cleanly from sentiment inference.
Runs corpus-wide color/geometry summary on all 3,584 readable JPGs plus
RapidOCR + OpenCV structural heuristics across a deterministic stratified sample
of unique-SHA256 CoinMeme images (30 per zip = 300 images).
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd
from PIL import Image

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.image_analysis.config import (  # noqa: E402
    COIN_MEME_DIR,
    RANDOM_SEED,
    REPORTS_DIR,
)

OCR_SAMPLE_PER_ZIP_RUN = 30  # 30 * 10 zips = 300 stratified unique-SHA256 images

_WORKER_OCR = None


def _get_worker_ocr():
    global _WORKER_OCR
    if _WORKER_OCR is None:
        from rapidocr_onnxruntime import RapidOCR
        _WORKER_OCR = RapidOCR()
    return _WORKER_OCR


def _analyze_one_record(task: dict[str, Any]) -> dict[str, Any]:
    """Read image bytes from zip, compute OpenCV chart/edge/color cues + RapidOCR."""
    zpath = COIN_MEME_DIR / "Image" / task["zip_archive"]
    with zipfile.ZipFile(zpath) as zf:
        raw = zf.read(task["zip_member"])

    pil_img = Image.open(io.BytesIO(raw)).convert("RGB")
    rgb = np.array(pil_img)

    # Cap OCR input longest side at 1280px only if gigantic (>1280px) to keep CPU bounded
    h, w = rgb.shape[:2]
    scale = 1280.0 / max(h, w) if max(h, w) > 1280 else 1.0
    if scale < 1.0:
        rgb_ocr = cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    else:
        rgb_ocr = rgb

    # OpenCV chart/indicator visual heuristics (factual measurements only, NOT sentiment labels)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    gray_small = cv2.resize(gray, (256, 256), interpolation=cv2.INTER_AREA)
    edges = cv2.Canny(gray_small, 80, 180)
    edge_density = float((edges > 0).mean())

    lines = cv2.HoughLinesP(edges, 1, np.pi / 180.0, threshold=50, minLineLength=40, maxLineGap=6)
    hv_lines = 0
    if lines is not None:
        for line in lines[:, 0, :]:
            x1, y1, x2, y2 = line
            dx, dy = abs(x2 - x1), abs(y2 - y1)
            if dx <= 3 or dy <= 3:
                hv_lines += 1

    # Green vs Red strong-saturation pixel fractions (candlestick / pump / dump visual colors)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    hue, sat_c, val_c = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    vivid = (sat_c >= 90) & (val_c >= 60)
    green_frac = float(((hue >= 35) & (hue <= 85) & vivid).mean())
    red_frac = float((((hue <= 12) | (hue >= 168)) & vivid).mean())

    # Background tone
    dark_bg_frac = float((gray_small < 35).mean())
    light_bg_frac = float((gray_small > 225).mean())

    # RapidOCR execution
    engine = _get_worker_ocr()
    res, _ = engine(rgb_ocr)
    if res:
        texts = [str(r[1]).strip() for r in res if str(r[1]).strip()]
        confs = [float(r[2]) for r in res if len(r) > 2]
        ocr_text = " ".join(texts).strip()
        ocr_conf = round(sum(confs) / len(confs) * 100.0, 2) if confs else None
        ocr_boxes = len(texts)
    else:
        ocr_text = ""
        ocr_conf = None
        ocr_boxes = 0

    alpha_words = re.findall(r"[A-Za-z0-9$%]+", ocr_text)
    return {
        **task,
        "edge_density": round(edge_density, 4),
        "hv_axis_lines": int(hv_lines),
        "green_vivid_frac": round(green_frac, 4),
        "red_vivid_frac": round(red_frac, 4),
        "dark_bg_frac": round(dark_bg_frac, 4),
        "light_bg_frac": round(light_bg_frac, 4),
        "ocr_boxes": int(ocr_boxes),
        "ocr_word_count": int(len(alpha_words)),
        "ocr_confidence": ocr_conf,
        "ocr_text": ocr_text,
    }


def run_visual_analysis() -> dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    catalog = pd.read_csv(REPORTS_DIR / "coinmeme_image_catalog.csv")
    readable = catalog[catalog["readable"]].copy()

    # Deduplicate by SHA-256 deterministically for OCR sampling so duplicates aren't oversampled
    unique_readable = (
        readable.sort_values(["zip_archive", "zip_member"])
        .drop_duplicates(subset=["sha256"], keep="first")
        .reset_index(drop=True)
    )

    rng = np.random.default_rng(RANDOM_SEED)
    sampled_parts = []
    for zname, grp in unique_readable.groupby("zip_archive", sort=True):
        n_take = min(OCR_SAMPLE_PER_ZIP_RUN, len(grp))
        idx = np.sort(rng.choice(len(grp), size=n_take, replace=False))
        sampled_parts.append(grp.iloc[idx])
    sample_df = pd.concat(sampled_parts, ignore_index=True)

    tasks = sample_df[
        [
            "image_id",
            "zip_archive",
            "zip_member",
            "sha256",
            "dhash",
            "width",
            "height",
            "token_ticker",
            "token_name",
            "mCap",
            "comment_count",
        ]
    ].to_dict(orient="records")

    t0 = time.time()
    # 3 workers balances CPU load cleanly within 15.7 GB RAM without ONNX contention
    with ProcessPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(_analyze_one_record, tasks))
    elapsed = round(time.time() - t0, 2)

    ocr_df = pd.DataFrame(results)

    # Objective lexical observation flags on OCR text (NOT ground-truth labels)
    ocr_text_s = ocr_df["ocr_text"].fillna("").astype(str)
    ocr_lower = ocr_text_s.str.lower()

    has_any_text = ocr_df["ocr_word_count"] >= 1
    has_meaningful_text = ocr_text_s.str.count(r"[A-Za-z]") >= 3
    has_text_rich = ocr_df["ocr_word_count"] >= 3

    crypto_kw = r"(?:\$|btc|eth|sol|pepe|doge|wif|pump|meme|coin|token|crypto|shib|trump|ai|elon|bonk)"
    chart_kw = r"(?:\d+\.\d+%|\$\d+|\b(?:mcap|usd|usdt|24h|1h|4h|ath|dex|fdv|liq|vol)\b)"
    bull_visual_kw = r"\b(?:moon|lfg|pump|bull|bullish|gem|100x|10x|wagmi|buy|rich|win)\b"
    bear_visual_kw = r"\b(?:rug|scam|dump|bear|bearish|rip|rekt|dead|crash|sell|loser)\b"

    crypto_hits = int(ocr_lower.str.contains(crypto_kw, regex=True).sum())
    chart_ocr_hits = int(ocr_lower.str.contains(chart_kw, regex=True).sum())
    bull_ocr_hits = int(ocr_lower.str.contains(bull_visual_kw, regex=True).sum())
    bear_ocr_hits = int(ocr_lower.str.contains(bear_visual_kw, regex=True).sum())

    # Heuristic chart-like layout flag (needs human confirmation in annotation sample)
    chart_visual_like = (ocr_df["hv_axis_lines"] >= 4) & ((ocr_df["green_vivid_frac"] + ocr_df["red_vivid_frac"]) >= 0.01)

    ocr_df["has_meaningful_ocr_text"] = has_meaningful_text
    ocr_df["has_crypto_ocr_token"] = ocr_lower.str.contains(crypto_kw, regex=True)
    ocr_df["chart_like_visual_heuristic"] = chart_visual_like

    ocr_df.to_csv(REPORTS_DIR / "ocr_results_sample.csv", index=False, encoding="utf-8")

    top_ocr_examples = (
        ocr_df[has_meaningful_text]
        .sort_values(["ocr_word_count", "ocr_confidence"], ascending=[False, False])
        .head(12)[["image_id", "token_ticker", "ocr_confidence", "ocr_word_count", "ocr_text"]]
        .to_dict(orient="records")
    )

    summary = {
        "corpus_wide_readable_images": int(len(readable)),
        "corpus_unique_sha256_images": int(len(unique_readable)),
        "corpus_color_stats": {
            "mean_brightness_0_255": round(float(readable["brightness"].mean()), 2),
            "mean_saturation_proxy": round(float(readable["saturation_mean"].mean()), 2),
            "mean_rgb": [
                round(float(readable["mean_r"].mean()), 2),
                round(float(readable["mean_g"].mean()), 2),
                round(float(readable["mean_b"].mean()), 2),
            ],
        },
        "ocr_sample": {
            "sample_size": int(len(ocr_df)),
            "sampling_method": f"Deterministic stratified {OCR_SAMPLE_PER_ZIP_RUN} unique-SHA256 images per zip archive (image1..10.zip, seed={RANDOM_SEED})",
            "engine": "RapidOCR (ONNXRuntime CPU)",
            "elapsed_sec": elapsed,
            "any_ocr_token_count": int(has_any_text.sum()),
            "any_ocr_token_pct": round(float(has_any_text.mean() * 100), 2),
            "meaningful_alpha_text_count": int(has_meaningful_text.sum()),
            "meaningful_alpha_text_pct": round(float(has_meaningful_text.mean() * 100), 2),
            "text_rich_3plus_words_count": int(has_text_rich.sum()),
            "text_rich_3plus_words_pct": round(float(has_text_rich.mean() * 100), 2),
            "ocr_confidence_mean": round(float(ocr_df.loc[has_meaningful_text, "ocr_confidence"].mean()), 2) if has_meaningful_text.any() else None,
            "crypto_or_ticker_cue_count": crypto_hits,
            "chart_or_numeric_cue_count": chart_ocr_hits,
            "explicit_bullish_word_cue_count": bull_ocr_hits,
            "explicit_bearish_word_cue_count": bear_ocr_hits,
            "chart_like_visual_heuristic_count": int(chart_visual_like.sum()),
            "vivid_green_dominant_gt5pct": int((ocr_df["green_vivid_frac"] >= 0.05).sum()),
            "vivid_red_dominant_gt5pct": int((ocr_df["red_vivid_frac"] >= 0.05).sum()),
        },
        "sample_ocr_extractions": top_ocr_examples,
        "extracted_visual_info_kept_separate_from_sentiment": True,
    }
    with open(REPORTS_DIR / "visual_analysis_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(
        f"Visual & OCR analysis on {len(ocr_df)} images finished in {elapsed}s: "
        f"meaningful_text={summary['ocr_sample']['meaningful_alpha_text_count']}/{len(ocr_df)} "
        f"({summary['ocr_sample']['meaningful_alpha_text_pct']}%), "
        f"crypto_cues={crypto_hits}, chart_heuristic={summary['ocr_sample']['chart_like_visual_heuristic_count']}"
    )
    return summary


if __name__ == "__main__":
    run_visual_analysis()
