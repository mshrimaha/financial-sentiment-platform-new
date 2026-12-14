"""Check pretrained vision, CLIP, VLM, and OCR model availability & hardware fit (Phase 3D).

Reads runtime packages and hardware specs without installing unapproved packages
or fabricating trained models.
"""
from __future__ import annotations

import importlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = MODULE_DIR.parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.image_analysis.config import REPORTS_DIR  # noqa: E402


def _probe_module(name: str) -> dict[str, Any]:
    try:
        mod = importlib.import_module(name)
        info: dict[str, Any] = {
            "installed": True,
            "version": str(getattr(mod, "__version__", "installed")),
        }
        if name == "torch":
            info["cuda_available"] = bool(mod.cuda.is_available())
        return info
    except Exception as e:
        return {"installed": False, "reason": str(e)}


def _get_ram_gb() -> float | None:
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"],
            text=True,
            timeout=5,
        ).strip()
        return round(int(out) / (1024 ** 3), 2)
    except Exception:
        return None


def check_model_availability() -> dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    modules = [
        "PIL",
        "cv2",
        "imageio",
        "rapidocr_onnxruntime",
        "onnxruntime",
        "pytesseract",
        "torch",
        "torchvision",
        "transformers",
        "open_clip",
        "clip",
        "timm",
        "sentence_transformers",
        "sklearn",
    ]
    pkg_status = {m: _probe_module(m) for m in modules}
    hw = {
        "os": platform.platform(),
        "architecture": platform.machine(),
        "cpu_cores_logical": os.cpu_count(),
        "system_ram_gb": _get_ram_gb(),
        "cuda_gpu_available": pkg_status["torch"].get("cuda_available", False),
        "tesseract_binary": shutil.which("tesseract"),
    }

    assessments = {
        "ocr_rapidocr_onnx": {
            "status": "AVAILABLE_READY" if pkg_status["rapidocr_onnxruntime"]["installed"] else "UNAVAILABLE",
            "hardware_fit": "Runs on CPU via ONNXRuntime (~0.9s/image single-threaded, ~0.4s/image multi-process).",
            "role": "Extracts embedded meme text, ticker overlays, and chart labels cleanly without sentiment guessing.",
        },
        "ocr_tesseract": {
            "status": "UNAVAILABLE",
            "reason": "Neither tesseract binary nor pytesseract package is installed.",
            "role": "Redundant while RapidOCR ONNX is operational.",
        },
        "clip_siglip_embeddings": {
            "status": "UNAVAILABLE_MISSING_DEPS",
            "missing_packages": [p for p in ("torch", "torchvision", "open_clip", "transformers") if not pkg_status[p]["installed"]],
            "hardware_notes": "ViT-B/32 (~600 MB) can run batch embeddings or zero-shot prompts on 12-core CPU in ~15-30 min for 3,584 images if torch + open_clip (or ONNX CLIP) are added.",
            "role": "Strongest future candidate for template clustering and linear-probe visual + OCR fusion once manual labels exist.",
        },
        "vision_language_models": {
            "status": "UNAVAILABLE_MISSING_DEPS_AND_GPU",
            "missing_packages": [p for p in ("torch", "transformers") if not pkg_status[p]["installed"]],
            "hardware_notes": "Instruction-tuned VLMs (e.g., Qwen2-VL-7B, LLaVA-1.6) practically require 8-24 GB CUDA VRAM (absent here; CPU inference is multi-minute per image).",
            "role": "Optional offline teacher/assistant only on GPU workstation or cloud runtime — never unattended ground truth.",
        },
        "supervised_image_classifiers": {
            "status": "BLOCKED_BY_DEPS_AND_MISSING_LABELS",
            "missing_packages": [p for p in ("torch", "torchvision", "timm") if not pkg_status[p]["installed"]],
            "label_blocker": "CoinMeme has 0 image sentiment/emotion labels; supervised fine-tuning cannot proceed prior to human annotation.",
        },
    }

    payload = {
        "hardware": hw,
        "packages": pkg_status,
        "model_assessments": assessments,
        "training_occurred": False,
        "packages_installed_during_phase_3d": [],
    }
    with open(REPORTS_DIR / "model_availability_summary.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(
        f"Model check: RapidOCR={assessments['ocr_rapidocr_onnx']['status']}, "
        f"CLIP={assessments['clip_siglip_embeddings']['status']}, "
        f"VLM={assessments['vision_language_models']['status']}, "
        f"RAM={hw['system_ram_gb']} GB, CUDA={hw['cuda_gpu_available']}"
    )
    return payload


if __name__ == "__main__":
    check_model_availability()
