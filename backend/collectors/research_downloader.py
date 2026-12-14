"""Reproducible Phase-1 research dataset downloader for FinSentinel.

Downloads only publicly accessible, permission-verified datasets into
backend/datasets/raw/<modality>/<dataset_id>/ without disturbing backend/data/.
Never overwrites existing raw datasets unless --force is passed.
Documents restricted / manual-access datasets cleanly without bypassing auth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tarfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BACKEND_DIR / "datasets" / "raw"
META_DIR = BACKEND_DIR / "datasets" / "metadata"
LEGACY_DATA_DIR = BACKEND_DIR / "data"

USER_AGENT = "FinSentinel-ResearchDownloader/1.0 (+https://github.com/mshrimaha/financial-sentiment-platform-new)"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_url(url: str, dest: Path, force: bool = False) -> tuple[bool, int, str]:
    """Stream download a URL to dest without overwriting unless force=True."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return False, dest.stat().st_size, sha256_file(dest)

    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=180) as resp, open(tmp, "wb") as out:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    os.replace(tmp, dest)
    return True, dest.stat().st_size, sha256_file(dest)


def copy_local_if_missing(src: Path, dest: Path, force: bool = False) -> tuple[bool, int, str]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return False, dest.stat().st_size, sha256_file(dest)
    shutil.copy2(src, dest)
    return True, dest.stat().st_size, sha256_file(dest)


# ---------------------------------------------------------------------------
# Dataset specifications (all URLs verified against live APIs on 2026-12-13)
# ---------------------------------------------------------------------------
DATASETS: dict[str, dict[str, Any]] = {
    "twitter_financial_news": {
        "tier": "core_small",
        "name": "Twitter Financial News Sentiment",
        "modality": "text",
        "format": "csv",
        "source_id": "src_twitter_financial_news",
        "license_id": "MIT",
        "files": [
            ("sent_train.csv", "https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment/resolve/main/sent_train.csv", LEGACY_DATA_DIR / "sent_train.csv"),
            ("sent_valid.csv", "https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment/resolve/main/sent_valid.csv", LEGACY_DATA_DIR / "sent_valid.csv"),
        ],
    },
    "financial_phrasebank": {
        "tier": "core_small",
        "name": "Financial PhraseBank v1.0",
        "modality": "text",
        "format": "txt_at_delimited",
        "source_id": "src_financial_phrasebank",
        "license_id": "CC-BY-NC-SA-3.0",
        "files": [
            ("FinancialPhraseBank-v1.0.zip", "https://huggingface.co/datasets/takala/financial_phrasebank/resolve/main/data/FinancialPhraseBank-v1.0.zip", LEGACY_DATA_DIR / "FinancialPhraseBank-v1.0.zip"),
        ],
        "extract_zip": "FinancialPhraseBank-v1.0.zip",
    },
    "fiqa_2018": {
        "tier": "core_small",
        "name": "FiQA 2018 Financial Sentiment (Task 1)",
        "modality": "text",
        "format": "csv",
        "source_id": "src_fiqa_2018",
        "license_id": "CC-BY-3.0",
        "files": [
            ("train.csv", "https://huggingface.co/datasets/pauri32/fiqa-2018/resolve/main/train.csv", None),
            ("validation.csv", "https://huggingface.co/datasets/pauri32/fiqa-2018/resolve/main/validation.csv", None),
            ("test.csv", "https://huggingface.co/datasets/pauri32/fiqa-2018/resolve/main/test.csv", None),
        ],
    },
    "stockemotions": {
        "tier": "core_small",
        "name": "StockEmotions (StockTwits Investor Emotions & Sentiment)",
        "modality": "text",
        "secondary_modalities": ["emoji"],
        "format": "csv",
        "source_id": "src_stockemotions",
        "license_id": "Academic-StockTwits-Yahoo-ToS",
        "files": [
            ("README.md", "https://raw.githubusercontent.com/adlnlp/StockEmotions/main/README.md", None),
            ("train_stockemo.csv", "https://raw.githubusercontent.com/adlnlp/StockEmotions/main/tweet/train_stockemo.csv", None),
            ("val_stockemo.csv", "https://raw.githubusercontent.com/adlnlp/StockEmotions/main/tweet/val_stockemo.csv", None),
            ("test_stockemo.csv", "https://raw.githubusercontent.com/adlnlp/StockEmotions/main/tweet/test_stockemo.csv", None),
            ("processed_stockemo.csv", "https://raw.githubusercontent.com/adlnlp/StockEmotions/main/tweet/processed_stockemo.csv", None),
        ],
    },
    "sentfin_1_0": {
        "tier": "core_small",
        "name": "SEntFiN 1.0 (Entity-Level Financial News Sentiment)",
        "modality": "text",
        "format": "csv",
        "source_id": "src_sentfin",
        "license_id": "MIT",
        "files": [
            ("LICENSE", "https://raw.githubusercontent.com/pyRis/SEntFiN/main/LICENSE", None),
            ("SEntFiN.csv", "https://raw.githubusercontent.com/pyRis/SEntFiN/main/SEntFiN.csv", None),
            ("entity_list_comprehensive.csv", "https://raw.githubusercontent.com/pyRis/SEntFiN/main/entity_list_comprehensive.csv", None),
        ],
    },
    "tweet_eval_semeval": {
        "tier": "core_small",
        "name": "SemEval / TweetEval (Emoji, Emotion, Sentiment)",
        "modality": "emoji",
        "secondary_modalities": ["text"],
        "format": "txt_split",
        "source_id": "src_tweeteval",
        "license_id": "Academic-SemEval-Unknown",
        "files": [
            ("emoji/mapping.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emoji/mapping.txt", None),
            ("emoji/train_text.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emoji/train_text.txt", None),
            ("emoji/train_labels.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emoji/train_labels.txt", None),
            ("emoji/val_text.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emoji/val_text.txt", None),
            ("emoji/val_labels.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emoji/val_labels.txt", None),
            ("emoji/test_text.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emoji/test_text.txt", None),
            ("emoji/test_labels.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emoji/test_labels.txt", None),
            ("emotion/mapping.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emotion/mapping.txt", None),
            ("emotion/train_text.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emotion/train_text.txt", None),
            ("emotion/train_labels.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emotion/train_labels.txt", None),
            ("emotion/val_text.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emotion/val_text.txt", None),
            ("emotion/val_labels.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emotion/val_labels.txt", None),
            ("emotion/test_text.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emotion/test_text.txt", None),
            ("emotion/test_labels.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/emotion/test_labels.txt", None),
            ("sentiment/mapping.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/sentiment/mapping.txt", None),
            ("sentiment/train_text.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/sentiment/train_text.txt", None),
            ("sentiment/train_labels.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/sentiment/train_labels.txt", None),
            ("sentiment/val_text.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/sentiment/val_text.txt", None),
            ("sentiment/val_labels.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/sentiment/val_labels.txt", None),
            ("sentiment/test_text.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/sentiment/test_text.txt", None),
            ("sentiment/test_labels.txt", "https://raw.githubusercontent.com/cardiffnlp/tweeteval/main/datasets/sentiment/test_labels.txt", None),
        ],
    },
    "reaction_gif": {
        "tier": "core_small",
        "name": "ReactionGIF (Induced Affect & 43 Reaction Categories)",
        "modality": "stickers",
        "format": "jsonl_and_gif",
        "source_id": "src_reaction_gif",
        "license_id": "Academic-Research-Unknown",
        "files": [
            ("ReactionGIF.json", "https://huggingface.co/datasets/julien-c/reactiongif/resolve/main/ReactionGIF.json", None),
            ("ReactionGIF.ids.json", "https://huggingface.co/datasets/julien-c/reactiongif/resolve/main/ReactionGIF.ids.json", None),
            ("labels.txt", "https://huggingface.co/datasets/julien-c/reactiongif/resolve/main/labels.txt", None),
            ("hug.gif", "https://huggingface.co/datasets/julien-c/reactiongif/resolve/main/hug.gif", None),
            ("Reactions2GoEmotions.csv", "https://raw.githubusercontent.com/bshmueli/ReactionGIF/main/code/Reactions2GoEmotions.csv", None),
            ("fetch-tweets.py", "https://raw.githubusercontent.com/bshmueli/ReactionGIF/main/fetch-tweets.py", None),
        ],
    },
    "telegram_stickers_examples": {
        "tier": "core_small",
        "name": "Telegram Stickers Emoji-Mapped Dataset (Docs & Sample Images)",
        "modality": "stickers",
        "format": "png_and_docs",
        "source_id": "src_telegram_stickers",
        "license_id": "WTFPL",
        "files": [
            ("README.md", "https://huggingface.co/datasets/nyuuzyou/stickers/raw/main/README.md", None),
            ("examples/1.png", "https://huggingface.co/datasets/nyuuzyou/stickers/resolve/main/examples/1.png", None),
            ("examples/2.png", "https://huggingface.co/datasets/nyuuzyou/stickers/resolve/main/examples/2.png", None),
            ("examples/3.png", "https://huggingface.co/datasets/nyuuzyou/stickers/resolve/main/examples/3.png", None),
        ],
    },
    "telegram_stickers_resized_val": {
        "tier": "extended",
        "name": "Telegram Stickers Resized 128x128 Validation Split (33,035 PNGs)",
        "modality": "stickers",
        "format": "zip_png",
        "source_id": "src_telegram_stickers",
        "license_id": "WTFPL",
        "files": [
            ("val.zip", "https://huggingface.co/datasets/nyuuzyou/stickers/resolve/main/dataset_resized/val.zip", None),
        ],
    },
    "coin_meme": {
        "tier": "core_media",
        "name": "Coin-Meme (Web3 Financial Memes, Descriptions, Comments & Market Metrics)",
        "modality": "images",
        "secondary_modalities": ["text"],
        "format": "csv_and_zip_images",
        "source_id": "src_coin_meme",
        "license_id": "MIT",
        "files": [
            ("LICENSE", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/LICENSE", None),
            ("README.md", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/README.md", None),
            ("destription+finance.csv", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/destription+finance.csv", None),
            ("comments.csv.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/comments.csv.zip", None),
            ("Image/image1.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image1.zip", None),
            ("Image/image2.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image2.zip", None),
            ("Image/image3.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image3.zip", None),
            ("Image/image4.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image4.zip", None),
            ("Image/image5.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image5.zip", None),
            ("Image/image6.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image6.zip", None),
            ("Image/image7.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image7.zip", None),
            ("Image/image8.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image8.zip", None),
            ("Image/image9.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image9.zip", None),
            ("Image/image10.zip", "https://raw.githubusercontent.com/hwlongCUHK/Coin-Meme/main/data/Image/image10.zip", None),
        ],
    },
    "ravdess_audio_speech": {
        "tier": "core_media",
        "name": "RAVDESS Audio-Only Speech (Actors 01-24, 1,440 WAVs)",
        "modality": "audio",
        "format": "zip_wav",
        "source_id": "src_ravdess",
        "license_id": "CC-BY-NC-SA-4.0",
        "files": [
            ("Audio_Speech_Actors_01-24.zip", "https://zenodo.org/api/records/1188976/files/Audio_Speech_Actors_01-24.zip/content", None),
        ],
        "extract_zip": "Audio_Speech_Actors_01-24.zip",
    },
    "crema_d_audio": {
        "tier": "core_media",
        "name": "CREMA-D Audio Speech Clips & Metadata (7,442 WAVs)",
        "modality": "audio",
        "format": "tar_gz_wav_and_csv",
        "source_id": "src_crema_d",
        "license_id": "ODbL-1.0",
        "files": [
            ("LICENSE.txt", "https://raw.githubusercontent.com/CheyneyComputerScience/CREMA-D/master/LICENSE.txt", None),
            ("SentenceFilenames.csv", "https://raw.githubusercontent.com/CheyneyComputerScience/CREMA-D/master/SentenceFilenames.csv", None),
            ("VideoDemographics.csv", "https://raw.githubusercontent.com/CheyneyComputerScience/CREMA-D/master/VideoDemographics.csv", None),
            ("crema_d.tar.gz", "https://huggingface.co/datasets/myleslinder/crema-d/resolve/main/data/crema_d.tar.gz", None),
        ],
        "extract_tar": "crema_d.tar.gz",
    },
    "cmu_mosei_text": {
        "tier": "core_small",
        "name": "CMU-MOSEI Aligned Text Sentiment & Emotion Splits",
        "modality": "audio",
        "secondary_modalities": ["text", "video"],
        "format": "csv",
        "source_id": "src_cmu_mosei",
        "license_id": "CC-BY-SA-4.0-CMU-Research",
        "files": [
            ("train.csv", "https://huggingface.co/datasets/vintp/CMU-Mosei-text/resolve/main/train.csv", None),
            ("validation.csv", "https://huggingface.co/datasets/vintp/CMU-Mosei-text/resolve/main/validation.csv", None),
            ("test.csv", "https://huggingface.co/datasets/vintp/CMU-Mosei-text/resolve/main/test.csv", None),
        ],
    },
    "maec_earnings_calls": {
        "tier": "core_media",
        "name": "MAEC Multimodal Aligned Earnings Conference Calls (Transcripts + Acoustic Features)",
        "modality": "audio",
        "secondary_modalities": ["text"],
        "format": "zip_repo_csv_txt",
        "source_id": "src_maec",
        "license_id": "CC-BY-SA-4.0",
        "files": [
            ("MAEC-master.zip", "https://github.com/Earnings-Call-Dataset/MAEC-A-Multimodal-Aligned-Earnings-Conference-Call-Dataset-for-Financial-Risk-Prediction/archive/refs/heads/master.zip", None),
        ],
    },
    "ravdess_video_actor01": {
        "tier": "core_media",
        "name": "RAVDESS Video Speech Sample (Actor 01, 60 MP4 Clips)",
        "modality": "video",
        "format": "zip_mp4",
        "source_id": "src_ravdess",
        "license_id": "CC-BY-NC-SA-4.0",
        "files": [
            ("Video_Speech_Actor_01.zip", "https://zenodo.org/api/records/1188976/files/Video_Speech_Actor_01.zip/content", None),
        ],
        "extract_zip": "Video_Speech_Actor_01.zip",
    },
}


def process_dataset(ds_id: str, spec: dict[str, Any], force: bool = False) -> dict[str, Any]:
    dest_dir = RAW_DIR / spec["modality"] / ds_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    file_records = []
    total_bytes = 0

    for rel_name, url, local_fallback in spec["files"]:
        target = dest_dir / rel_name
        if local_fallback is not None and local_fallback.exists():
            changed, sz, digest = copy_local_if_missing(local_fallback, target, force=force)
            method = "copied_from_backend_data"
        else:
            changed, sz, digest = download_url(url, target, force=force)
            method = "downloaded_http" if changed else "cached_existing"
        total_bytes += sz
        file_records.append({
            "file": rel_name,
            "size_bytes": sz,
            "sha256": digest,
            "source_url": url,
            "status": method,
        })
        print(f"  [{method}] {ds_id}/{rel_name} ({sz:,} bytes)")

    if spec.get("extract_zip"):
        zp = dest_dir / spec["extract_zip"]
        extract_dir = dest_dir / "extracted"
        if zp.exists() and (not extract_dir.exists() or force):
            extract_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zp, "r") as zf:
                zf.extractall(extract_dir)
            print(f"  [extracted] {zp.name} -> {extract_dir.relative_to(BACKEND_DIR)}")

    if spec.get("extract_tar"):
        tp = dest_dir / spec["extract_tar"]
        extract_dir = dest_dir / "extracted"
        if tp.exists() and (not extract_dir.exists() or force):
            extract_dir.mkdir(parents=True, exist_ok=True)
            with tarfile.open(tp, "r:gz") as tf:
                tf.extractall(extract_dir)
            print(f"  [extracted] {tp.name} -> {extract_dir.relative_to(BACKEND_DIR)}")

    return {
        "dataset_id": ds_id,
        "raw_dir": str(dest_dir.relative_to(BACKEND_DIR)).replace("\\", "/"),
        "total_bytes": total_bytes,
        "files": file_records,
        "downloaded_at": now_iso(),
    }


def main():
    parser = argparse.ArgumentParser(description="FinSentinel Phase-1 Research Dataset Downloader")
    parser.add_argument(
        "--tier",
        choices=["core_small", "core_media", "core", "extended", "all"],
        default="core",
        help="core_small (<50MB datasets), core_media (audio/image/video archives), core (both), extended, or all",
    )
    parser.add_argument("--datasets", nargs="*", help="Specific dataset_ids to download")
    parser.add_argument("--force", action="store_true", help="Overwrite existing downloaded files")
    parser.add_argument("--list", action="store_true", help="List available dataset_ids and exit")
    args = parser.parse_args()

    if args.list:
        for k, v in DATASETS.items():
            print(f"{k:32s} | tier={v['tier']:10s} | modality={v['modality']:8s} | {v['name']}")
        return

    selected = []
    for k, v in DATASETS.items():
        if args.datasets:
            if k in args.datasets:
                selected.append(k)
        elif args.tier == "all":
            selected.append(k)
        elif args.tier == "core" and v["tier"] in ("core_small", "core_media"):
            selected.append(k)
        elif v["tier"] == args.tier:
            selected.append(k)

    print(f"Running FinSentinel downloader for {len(selected)} dataset(s): {', '.join(selected)}")
    results = {}
    for ds_id in selected:
        print(f"\n==> {ds_id}: {DATASETS[ds_id]['name']}")
        try:
            results[ds_id] = process_dataset(ds_id, DATASETS[ds_id], force=args.force)
        except Exception as e:
            print(f"  [ERROR] {ds_id}: {e}")
            results[ds_id] = {"dataset_id": ds_id, "error": str(e)}

    summary_path = META_DIR / "last_download_run.json"
    META_DIR.mkdir(parents=True, exist_ok=True)
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump({"run_at": now_iso(), "results": results}, f, indent=2)
    print(f"\nSaved download run summary to {summary_path}")


if __name__ == "__main__":
    main()
