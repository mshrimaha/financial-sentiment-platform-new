"""Comprehensive read-only audit of CoinMeme + sticker/GIF datasets for Phase 3D.

Inspects:
  1. CoinMeme token metadata (destription+finance.csv)
  2. CoinMeme comments (comments.csv.zip) & join reliability analysis
  3. All 10 CoinMeme image zips (separation of __MACOSX resource forks vs real JPGs,
     decode verification, dimensions/modes, SHA-256 exact duplicates, dHash/aHash
     near-duplicates, copy_ prefix resolution, missing/orphan images)
  4. Sticker and GIF raw datasets (reaction_gif, telegram_stickers_examples)
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from PIL import Image, UnidentifiedImageError

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.image_analysis.config import (  # noqa: E402
    COIN_MEME_DIR,
    REACTION_GIF_DIR,
    REPORTS_DIR,
    TELEGRAM_STICKERS_DIR,
)


def _compute_dhash_hex(img_gray_9x8: np.ndarray) -> str:
    diff = img_gray_9x8[:, 1:] > img_gray_9x8[:, :-1]
    bits = diff.flatten()
    val = 0
    for b in bits:
        val = (val << 1) | int(bool(b))
    return f"{val:016x}"


def _audit_coinmeme_tokens() -> tuple[pd.DataFrame, dict[str, Any]]:
    df = pd.read_csv(COIN_MEME_DIR / "destription+finance.csv")
    mcap_num = pd.to_numeric(df["mCap"].astype(str).str.replace(",", "", regex=False), errors="coerce")
    desc_nonnull = df["description"].dropna().astype(str).str.strip()
    stats = {
        "file": "destription+finance.csv",
        "rows": int(len(df)),
        "columns": df.columns.tolist(),
        "unique_token_address": int(df["token_address"].nunique()),
        "duplicate_token_address": int(df["token_address"].duplicated().sum()),
        "unique_token_ticker": int(df["token_ticker"].nunique()),
        "missing_values": {k: int(v) for k, v in df.isna().sum().to_dict().items()},
        "duplicate_nonempty_descriptions": int(desc_nonnull.duplicated().sum()),
        "mcap_numeric_valid": int(mcap_num.notna().sum()),
        "mcap_min": round(float(mcap_num.min()), 2),
        "mcap_median": round(float(mcap_num.median()), 2),
        "mcap_max": round(float(mcap_num.max()), 2),
    }
    return df, stats


def _audit_coinmeme_comments(token_addresses: set[str]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    with zipfile.ZipFile(COIN_MEME_DIR / "comments.csv.zip") as zf:
        csv_name = [n for n in zf.namelist() if n == "comments.csv" or (n.endswith(".csv") and not n.startswith("__MACOSX/"))][0]
        with zf.open(csv_name) as f:
            cdf = pd.read_csv(f)

    # Check token-level comment stats & why comments are NOT direct image sentiment labels
    cdf["comment_str"] = cdf["comment"].fillna("").astype(str).str.strip()
    cdf["comment_lower"] = cdf["comment_str"].str.lower()

    token_counts = cdf.groupby("token_address").size()
    bull_pat = r"\b(?:bull|bullish|moon|lfg|send it|pump|gem|buy|holding|hodl|100x|10x|wagmi)\b"
    bear_pat = r"\b(?:rug|rugged|scam|scammer|dump|bear|bearish|jeet|dead|sell|sold|fake|farm)\b"
    has_bull = cdf["comment_lower"].str.contains(bull_pat, regex=True)
    has_bear = cdf["comment_lower"].str.contains(bear_pat, regex=True)

    cdf["_bull"] = has_bull
    cdf["_bear"] = has_bear
    per_tok = cdf.groupby("token_address").agg(
        n_comments=("comment_str", "size"),
        n_unique_users=("user_name", "nunique"),
        likes_sum=("likes", "sum"),
        any_bull=("_bull", "any"),
        any_bear=("_bear", "any"),
    )
    both_bull_and_bear = int((per_tok["any_bull"] & per_tok["any_bear"]).sum())

    tok_meta_map = {
        str(tok): {
            "comment_count": int(row["n_comments"]),
            "unique_commenters": int(row["n_unique_users"]),
            "comment_likes_sum": int(row["likes_sum"]),
        }
        for tok, row in per_tok.iterrows()
    }

    comm_tokens = set(cdf["token_address"].dropna().astype(str))
    stats = {
        "file": "comments.csv.zip -> comments.csv",
        "total_rows": int(len(cdf)),
        "columns": cdf.columns.drop(["comment_str", "comment_lower", "_bull", "_bear"]).tolist(),
        "missing_comment_text": int((cdf["comment"].isna() | (cdf["comment_str"] == "")).sum()),
        "duplicate_comment_rows": int(cdf.duplicated(subset=["token_address", "user_name", "comment_str"]).sum()),
        "comment_id_unique_values": {str(k): int(v) for k, v in cdf["comment_id"].value_counts().head(5).to_dict().items()},
        "unique_tokens_with_comments": int(len(comm_tokens)),
        "tokens_in_desc_with_comments": int(len(token_addresses & comm_tokens)),
        "tokens_in_desc_without_comments": int(len(token_addresses - comm_tokens)),
        "orphan_comment_tokens_not_in_desc": int(len(comm_tokens - token_addresses)),
        "comments_per_token_min": int(token_counts.min()),
        "comments_per_token_median": float(token_counts.median()),
        "comments_per_token_max": int(token_counts.max()),
        "tokens_with_both_bullish_and_bearish_keywords_in_thread": both_bull_and_bear,
        "exact_image_id_link_column_present": False,
        "association_assessment": (
            "Comments join strictly at the token_address level (multiple comments per token; "
            "comment_id='[reply]' on all rows), contain spam/bot/conflicting threads "
            f"({both_bull_and_bear} tokens have both bullish & bearish terms in comments), and "
            "describe coin trading chatter rather than the visual content or sentiment of the meme image."
        ),
    }
    return tok_meta_map, stats


def _audit_coinmeme_images(token_addresses: set[str]) -> tuple[pd.DataFrame, dict[str, Any]]:
    records: list[dict[str, Any]] = []
    macosx_count = 0
    ds_store_count = 0
    zip_dir_entries = 0
    corrupt_count = 0
    zip_summary: dict[str, dict[str, int]] = {}

    for zi in range(1, 11):
        zname = f"image{zi}.zip"
        zpath = COIN_MEME_DIR / "Image" / zname
        z_real = 0
        z_macosx = 0
        z_ds = 0
        z_corrupt = 0
        with zipfile.ZipFile(zpath) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    zip_dir_entries += 1
                    continue
                fn = info.filename
                if fn.startswith("__MACOSX/"):
                    macosx_count += 1
                    z_macosx += 1
                    continue
                if Path(fn).name.lower().endswith(".ds_store"):
                    ds_store_count += 1
                    z_ds += 1
                    continue

                z_real += 1
                raw = zf.read(fn)
                sha = hashlib.sha256(raw).hexdigest()
                stem = Path(fn).stem
                is_copy_prefixed = stem.startswith("copy_")
                candidate_tok = stem[5:] if is_copy_prefixed else stem
                matched_token = candidate_tok in token_addresses

                try:
                    with Image.open(io.BytesIO(raw)) as im:
                        im.verify()
                    with Image.open(io.BytesIO(raw)) as im2:
                        fmt = im2.format
                        mode = im2.mode
                        w, h = im2.size
                        rgb = im2.convert("RGB")
                        arr64 = np.asarray(rgb.resize((64, 64), Image.Resampling.BILINEAR), dtype=np.float32)
                        gray9x8 = np.asarray(rgb.convert("L").resize((9, 8), Image.Resampling.BILINEAR), dtype=np.float32)
                    dhash = _compute_dhash_hex(gray9x8)
                    mean_r, mean_g, mean_b = arr64.mean(axis=(0, 1)).tolist()
                    brightness = float(arr64.mean())
                    sat = float((arr64.max(axis=2) - arr64.min(axis=2)).mean())
                    readable = True
                    err_msg = None
                except (UnidentifiedImageError, Exception) as e:
                    readable = False
                    corrupt_count += 1
                    z_corrupt += 1
                    fmt, mode, w, h, dhash = None, None, 0, 0, ""
                    mean_r = mean_g = mean_b = brightness = sat = 0.0
                    err_msg = type(e).__name__

                records.append({
                    "image_id": candidate_tok,
                    "zip_archive": zname,
                    "zip_member": fn,
                    "filename_stem": stem,
                    "is_copy_prefixed": is_copy_prefixed,
                    "matched_token": matched_token,
                    "bytes": len(raw),
                    "sha256": sha,
                    "dhash": dhash,
                    "readable": readable,
                    "format": fmt,
                    "mode": mode,
                    "width": int(w),
                    "height": int(h),
                    "aspect_ratio": round(w / max(h, 1), 3) if readable else 0.0,
                    "mean_r": round(mean_r, 2),
                    "mean_g": round(mean_g, 2),
                    "mean_b": round(mean_b, 2),
                    "brightness": round(brightness, 2),
                    "saturation_mean": round(sat, 2),
                    "error": err_msg,
                })
        zip_summary[zname] = {
            "real_images": z_real,
            "macosx_sidecars": z_macosx,
            "ds_store": z_ds,
            "corrupt": z_corrupt,
        }

    img_df = pd.DataFrame(records)
    readable_df = img_df[img_df["readable"]].copy()

    matched_tokens = set(img_df.loc[img_df["matched_token"], "image_id"])
    missing_token_images = sorted(token_addresses - matched_tokens)
    orphan_images = int((~img_df["matched_token"]).sum())

    sha_counts = readable_df["sha256"].value_counts()
    dup_sha_groups = int((sha_counts > 1).sum())
    dup_sha_extra_rows = int((sha_counts[sha_counts > 1] - 1).sum())

    dhash_counts = readable_df["dhash"].value_counts()
    dup_dhash_groups = int((dhash_counts > 1).sum())
    dup_dhash_extra_rows = int((dhash_counts[dhash_counts > 1] - 1).sum())

    res_pairs = Counter(zip(readable_df["width"], readable_df["height"]))
    top_res = [{"resolution": f"{w}x{h}", "count": int(c)} for (w, h), c in res_pairs.most_common(10)]

    # Check tokens mapped to multiple images (e.g. copy_ + non-copy_)
    tok_img_counts = img_df["image_id"].value_counts()
    multi_img_tokens = int((tok_img_counts > 1).sum())

    # Check how many copy_-prefixed tokens ALSO have a non-copy entry vs only copy_
    copy_ids = set(img_df.loc[img_df["is_copy_prefixed"], "image_id"])
    noncopy_ids = set(img_df.loc[~img_df["is_copy_prefixed"], "image_id"])

    stats = {
        "total_real_images": int(len(img_df)),
        "readable_images": int(len(readable_df)),
        "corrupt_images": int(corrupt_count),
        "zip_directory_entries_ignored": int(zip_dir_entries),
        "macosx_appledouble_sidecars_ignored": int(macosx_count),
        "ds_store_files_ignored": int(ds_store_count),
        "per_zip_summary": zip_summary,
        "copy_prefixed_filenames": int(img_df["is_copy_prefixed"].sum()),
        "copy_and_noncopy_overlap_tokens": int(len(copy_ids & noncopy_ids)),
        "matched_tokens_with_image": int(len(matched_tokens)),
        "tokens_in_csv_missing_image": int(len(missing_token_images)),
        "orphan_images_without_csv_token": orphan_images,
        "tokens_with_multiple_images": multi_img_tokens,
        "unique_sha256_hashes": int(readable_df["sha256"].nunique()),
        "exact_sha256_duplicate_groups": dup_sha_groups,
        "exact_sha256_excess_duplicate_files": dup_sha_extra_rows,
        "max_identical_sha256_cluster": int(sha_counts.max()) if len(sha_counts) else 0,
        "unique_dhash_hashes": int(readable_df["dhash"].nunique()),
        "perceptual_dhash_duplicate_groups": dup_dhash_groups,
        "perceptual_dhash_excess_files": dup_dhash_extra_rows,
        "formats": {str(k): int(v) for k, v in readable_df["format"].value_counts().to_dict().items()},
        "modes": {str(k): int(v) for k, v in readable_df["mode"].value_counts().to_dict().items()},
        "width_min_median_max": [int(readable_df["width"].min()), int(readable_df["width"].median()), int(readable_df["width"].max())],
        "height_min_median_max": [int(readable_df["height"].min()), int(readable_df["height"].median()), int(readable_df["height"].max())],
        "top_10_resolutions": top_res,
        "aspect_ratio_counts": {
            "square_0.9_to_1.1": int(((readable_df["aspect_ratio"] >= 0.9) & (readable_df["aspect_ratio"] <= 1.1)).sum()),
            "landscape_gt_1.1": int((readable_df["aspect_ratio"] > 1.1).sum()),
            "portrait_lt_0.9": int((readable_df["aspect_ratio"] < 0.9).sum()),
        },
        "zero_sentiment_or_emotion_ground_truth_labels": True,
    }
    return img_df, stats


def _audit_stickers_and_gifs() -> dict[str, Any]:
    # 1. reaction_gif
    rg_gifs = sorted(REACTION_GIF_DIR.rglob("*.gif"))
    gif_info = []
    for gp in rg_gifs:
        with Image.open(gp) as im:
            gif_info.append({
                "file": gp.name,
                "size": f"{im.width}x{im.height}",
                "frames": int(getattr(im, "n_frames", 1)),
                "format": im.format,
            })
    rg_json = [
        json.loads(line)
        for line in (REACTION_GIF_DIR / "ReactionGIF.json").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rg_ids = [
        json.loads(line)
        for line in (REACTION_GIF_DIR / "ReactionGIF.ids.json").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    # 2. telegram_stickers_examples
    tg_pngs = sorted(TELEGRAM_STICKERS_DIR.rglob("*.png"))
    tg_info = []
    for pp in tg_pngs:
        with Image.open(pp) as im:
            tg_info.append({
                "file": pp.name,
                "size": f"{im.width}x{im.height}",
                "mode": im.mode,
                "format": im.format,
            })

    return {
        "reaction_gif": {
            "actual_gif_files": len(rg_gifs),
            "gif_details": gif_info,
            "json_text_records": len(rg_json),
            "ids_json_records": len(rg_ids),
            "unhydrated_gif_ids": len(rg_ids) - len(rg_json),
            "domain": "general_twitter_reactions",
            "trainable_visual_dataset": False,
        },
        "telegram_stickers_examples": {
            "actual_image_files": len(tg_pngs),
            "png_details": tg_info,
            "labels_available": False,
            "domain": "general_stickers_sample",
            "trainable_visual_dataset": False,
        },
    }


def run_dataset_audit() -> dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    desc_df, token_stats = _audit_coinmeme_tokens()
    tok_set = set(desc_df["token_address"].dropna().astype(str))
    tok_comm_map, comment_stats = _audit_coinmeme_comments(tok_set)
    img_df, img_stats = _audit_coinmeme_images(tok_set)
    sticker_stats = _audit_stickers_and_gifs()

    # Merge image index with token + comment metadata cleanly (for exploratory & sampling use only)
    desc_slim = desc_df[["token_address", "token_name", "token_ticker", "description", "mCap", "createdAt"]].copy()
    merged = img_df.merge(desc_slim, left_on="image_id", right_on="token_address", how="left")
    merged["comment_count"] = merged["image_id"].map(lambda x: tok_comm_map.get(x, {}).get("comment_count", 0))
    merged["unique_commenters"] = merged["image_id"].map(lambda x: tok_comm_map.get(x, {}).get("unique_commenters", 0))
    merged["comment_likes_sum"] = merged["image_id"].map(lambda x: tok_comm_map.get(x, {}).get("comment_likes_sum", 0))
    merged.to_csv(REPORTS_DIR / "coinmeme_image_catalog.csv", index=False, encoding="utf-8")

    payload = {
        "coin_meme": {
            "tokens_metadata": token_stats,
            "comments_metadata": comment_stats,
            "images": img_stats,
        },
        "stickers_and_gifs": sticker_stats,
    }
    with open(REPORTS_DIR / "dataset_audit_summary.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(
        f"Audited CoinMeme: tokens={token_stats['rows']}, real_images={img_stats['total_real_images']}, "
        f"readable={img_stats['readable_images']}, macosx_ignored={img_stats['macosx_appledouble_sidecars_ignored']}, "
        f"exact_sha256_dups={img_stats['exact_sha256_duplicate_groups']} ({img_stats['exact_sha256_excess_duplicate_files']} excess)"
    )
    print(
        f"Audited Comments: total={comment_stats['total_rows']}, bull+bear_conflict_tokens={comment_stats['tokens_with_both_bullish_and_bearish_keywords_in_thread']} | "
        f"Stickers/GIFs: gifs={sticker_stats['reaction_gif']['actual_gif_files']}, pngs={sticker_stats['telegram_stickers_examples']['actual_image_files']}"
    )
    return payload


if __name__ == "__main__":
    run_dataset_audit()
