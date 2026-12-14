"""Dataset inspection and registry synchronization utilities for FinSentinel.

Scans backend/datasets/raw/ and metadata JSONs to build an accurate,
verified dataset_registry.json without fabricating sample counts or labels.
"""
from __future__ import annotations

import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BACKEND_DIR / "datasets" / "raw"
PROCESSED_DIR = BACKEND_DIR / "datasets" / "processed"
META_DIR = BACKEND_DIR / "datasets" / "metadata"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
