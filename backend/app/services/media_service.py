"""Media service: image OCR, audio extraction, audio preprocessing, speech-to-text, video processing.
All functions degrade gracefully with honest status when optional deps/binaries are missing.
Never fabricates results.
"""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import math
import os
import re
import shutil
import subprocess
import wave
from functools import lru_cache

import numpy as np


# ---------- OCR ----------

@lru_cache(maxsize=1)
def check_ocr_available():
    if shutil.which("tesseract"):
        return True, "tesseract binary found"
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True, "RapidOCR (ONNX) available"
    except ImportError:
        pass
    try:
        import pytesseract  # noqa: F401
        return False, "pytesseract installed but tesseract binary missing"
    except ImportError:
        return False, "No OCR engine. Install: pip install rapidocr-onnxruntime  (or apt install tesseract-ocr && pip install pytesseract)"


_rapid_ocr = None


def _get_rapid_ocr():
    global _rapid_ocr
    if _rapid_ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _rapid_ocr = RapidOCR()
    return _rapid_ocr


def ocr_image(image_path: str) -> dict:
    available, reason = check_ocr_available()
    if not available:
        return {
            "status": "ocr_unavailable",
            "extracted_text": "",
            "confidence": None,
            "reason": reason,
            "fallback": "Install an OCR engine (pip install rapidocr-onnxruntime) or provide the text manually. "
                        "Image metadata analysis is still performed.",
        }
    if not shutil.which("tesseract"):
        try:
            engine = _get_rapid_ocr()
            result, _ = engine(image_path)
            if not result:
                return {
                    "status": "completed",
                    "extracted_text": "",
                    "confidence": None,
                    "engine": "rapidocr-onnx",
                    "note": "No text detected in this image. Visual category cannot be inferred reliably.",
                }
            texts = [r[1] for r in result]
            confs = [float(r[2]) for r in result if len(r) > 2]
            return {
                "status": "completed",
                "extracted_text": " ".join(texts).strip(),
                "confidence": round(sum(confs) / len(confs) * 100, 2) if confs else None,
                "engine": "rapidocr-onnx",
            }
        except Exception as e:
            return {"status": "failed", "extracted_text": "", "confidence": None, "reason": f"RapidOCR failed: {e}"}
    try:
        import pytesseract
        from PIL import Image
        text = pytesseract.image_to_string(Image.open(image_path))
        data = pytesseract.image_to_data(Image.open(image_path), output_type=pytesseract.Output.DICT)
        confs = [int(c) for c in data.get("conf", []) if int(c) >= 0]
        avg_conf = sum(confs) / len(confs) if confs else None
        return {
            "status": "completed",
            "extracted_text": text.strip(),
            "confidence": round(float(avg_conf), 2) if avg_conf is not None else None,
            "engine": "tesseract",
        }
    except Exception as e:
        return {"status": "failed", "extracted_text": "", "confidence": None, "reason": str(e)}


def ocr_video_frames(frames: list[str], max_scan: int | None = None) -> dict:
    """Run OCR independently across all representative frames and deduplicate extracted text."""
    if not frames:
        return {"status": "no_frames", "extracted_text": "", "confidence": None, "frames_scanned": 0}
    available, reason = check_ocr_available()
    if not available:
        return {"status": "ocr_unavailable", "extracted_text": "", "confidence": None, "reason": reason, "frames_scanned": 0}

    if max_scan is None or len(frames) <= max_scan:
        selected = frames
    else:
        idxs = sorted({round(i * (len(frames) - 1) / (max_scan - 1)) for i in range(max_scan)})
        selected = [frames[i] for i in idxs]

    seen_norms = set()
    collected_texts = []
    confs = []
    engine_used = None
    last_error = None
    frame_snippets = []

    for fp in selected:
        try:
            res = ocr_image(fp)
            engine_used = engine_used or res.get("engine")
            if res.get("status") == "failed":
                last_error = res.get("reason")
                continue
            txt = (res.get("extracted_text") or "").strip()
            if txt:
                norm = re.sub(r"\s+", " ", txt.lower())
                if norm not in seen_norms:
                    seen_norms.add(norm)
                    collected_texts.append(txt)
                    frame_snippets.append({"frame": os.path.basename(fp), "text": txt, "confidence": res.get("confidence")})
                if res.get("confidence") is not None:
                    confs.append(float(res["confidence"]))
        except Exception as e:
            last_error = str(e)

    if not collected_texts and last_error:
        return {
            "status": "failed",
            "extracted_text": "",
            "confidence": None,
            "engine": engine_used,
            "frames_scanned": len(selected),
            "reason": last_error,
        }

    combined = " ".join(collected_texts).strip()
    alpha_chars = len(re.findall(r"[A-Za-z]", combined))
    if not combined or alpha_chars < 3:
        return {
            "status": "no_text_detected",
            "extracted_text": combined,
            "confidence": round(sum(confs) / len(confs), 2) if confs else None,
            "engine": engine_used,
            "frames_scanned": len(selected),
            "note": "No meaningful readable text detected across sampled frames.",
        }

    return {
        "status": "completed",
        "extracted_text": combined,
        "confidence": round(sum(confs) / len(confs), 2) if confs else None,
        "engine": engine_used,
        "frames_scanned": len(selected),
        "frame_snippets": frame_snippets,
    }


def analyze_image_basic(image_path: str) -> dict:
    """Metadata + dominant colors via Pillow/OpenCV (always available)."""
    result = {"status": "completed"}
    try:
        from PIL import Image
        img = Image.open(image_path).convert("RGB")
        result["width"], result["height"] = img.size
        result["format"] = img.format
        arr = np.array(img.resize((64, 64)))
        result["mean_rgb"] = [round(float(x), 1) for x in arr.mean(axis=(0, 1))]
        result["brightness"] = round(float(arr.mean()), 2)
    except Exception as e:
        result["status"] = "failed"
        result["reason"] = str(e)
    return result


# ---------- FFmpeg & Video Validation ----------

def _get_ffmpeg_exe() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        if ff and os.path.exists(ff):
            return ff
    except Exception:
        pass
    return None


def get_ffmpeg_info() -> dict:
    sys_exe = shutil.which("ffmpeg")
    if sys_exe:
        return {"available": True, "path": sys_exe, "source": "system_path"}
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        if ff and os.path.exists(ff):
            return {"available": True, "path": ff, "source": "imageio-ffmpeg"}
    except Exception:
        pass
    return {"available": False, "path": None, "source": None}


def check_ffmpeg_available() -> bool:
    return _get_ffmpeg_exe() is not None


def _parse_ffmpeg_duration(stderr_text: str) -> float | None:
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr_text)
    if not m:
        return None
    h, mins, secs = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return round(h * 3600 + mins * 60 + secs, 2)


def probe_video(video_path: str) -> dict:
    """Validate video container and detect video/audio tracks + duration."""
    if not video_path or not os.path.exists(video_path):
        return {
            "valid": False,
            "status": "corrupted_video",
            "has_video_track": False,
            "has_audio_track": False,
            "duration_sec": None,
            "reason": "Video file does not exist.",
        }
    if os.path.getsize(video_path) == 0:
        return {
            "valid": False,
            "status": "corrupted_video",
            "has_video_track": False,
            "has_audio_track": False,
            "duration_sec": None,
            "reason": "Video file is empty (0 bytes).",
        }

    ffmpeg_exe = _get_ffmpeg_exe()
    if ffmpeg_exe:
        try:
            proc = subprocess.run(
                [ffmpeg_exe, "-hide_banner", "-i", video_path],
                capture_output=True,
                timeout=20,
                check=False,
            )
            err = (proc.stderr or b"").decode("utf-8", errors="ignore")
            has_video = bool(re.search(r"Stream #\d+:\d+.*:\s*Video:", err))
            has_audio = bool(re.search(r"Stream #\d+:\d+.*:\s*Audio:", err))
            duration = _parse_ffmpeg_duration(err)

            corruption_markers = (
                "Invalid data found",
                "moov atom not found",
                "Error opening input",
                "could not find codec parameters",
                "Invalid NAL unit",
                "No such file or directory",
            )
            if not has_video and not has_audio:
                reason = "Video file appears corrupted or has an unsupported container format."
                for marker in corruption_markers:
                    if marker.lower() in err.lower():
                        reason = f"Corrupted or unreadable video ({marker})."
                        break
                return {
                    "valid": False,
                    "status": "corrupted_video",
                    "has_video_track": False,
                    "has_audio_track": False,
                    "duration_sec": duration,
                    "reason": reason,
                }
            return {
                "valid": True,
                "status": "valid",
                "has_video_track": has_video,
                "has_audio_track": has_audio,
                "duration_sec": duration,
                "reason": None,
            }
        except subprocess.TimeoutExpired:
            return {
                "valid": False,
                "status": "corrupted_video",
                "has_video_track": False,
                "has_audio_track": False,
                "duration_sec": None,
                "reason": "Timed out while inspecting video container.",
            }
        except Exception as e:
            return {
                "valid": False,
                "status": "corrupted_video",
                "has_video_track": False,
                "has_audio_track": False,
                "duration_sec": None,
                "reason": f"Failed to probe video: {e}",
            }

    # Fallback probe via PyAV if FFmpeg binary is absent
    try:
        import av
        with av.open(video_path) as container:
            has_video = len(container.streams.video) > 0
            has_audio = len(container.streams.audio) > 0
            dur = round(float(container.duration) / 1_000_000.0, 2) if container.duration else None
            if not has_video and not has_audio:
                return {
                    "valid": False,
                    "status": "corrupted_video",
                    "has_video_track": False,
                    "has_audio_track": False,
                    "duration_sec": dur,
                    "reason": "Video file contains no valid video or audio streams.",
                }
            return {
                "valid": True,
                "status": "ffmpeg_not_installed",
                "has_video_track": has_video,
                "has_audio_track": has_audio,
                "duration_sec": dur,
                "reason": None,
            }
    except ImportError:
        return {
            "valid": False,
            "status": "ffmpeg_not_installed",
            "has_video_track": None,
            "has_audio_track": None,
            "duration_sec": None,
            "reason": "FFmpeg is not installed.",
        }
    except Exception as e:
        return {
            "valid": False,
            "status": "corrupted_video",
            "has_video_track": False,
            "has_audio_track": False,
            "duration_sec": None,
            "reason": f"Corrupted or unreadable video: {e}",
        }


# ---------- Audio Inspection & Extraction ----------

def _load_wav_float32(wav_path: str) -> tuple[np.ndarray, int, int, float]:
    """Read a WAV file into normalized mono float32 samples in [-1, 1]."""
    with wave.open(wav_path, "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if nframes == 0 or framerate <= 0 or not raw:
        return np.zeros(0, dtype=np.float32), framerate, channels, 0.0

    if sampwidth == 1:
        arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 4:
        arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        # Handle 24-bit PCM or unusual sample widths cleanly
        arr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, sampwidth)
        padded = np.zeros((arr.shape[0], 4), dtype=np.uint8)
        padded[:, :sampwidth] = arr
        ints = padded.view(np.int32).reshape(-1)
        shift = (4 - sampwidth) * 8
        arr = ((ints << shift) >> shift).astype(np.float32) / float(1 << (sampwidth * 8 - 1))

    if channels > 1:
        arr = arr.reshape(-1, channels).mean(axis=1)

    duration_sec = round(len(arr) / float(framerate), 2)
    return arr, framerate, channels, duration_sec


def inspect_wav_audio(wav_path: str) -> dict:
    """Inspect extracted WAV duration and signal energy to detect empty/silent audio."""
    if not wav_path or not os.path.exists(wav_path) or os.path.getsize(wav_path) <= 44:
        return {
            "valid": False,
            "is_empty": True,
            "duration_sec": 0.0,
            "sample_rate": 0,
            "channels": 0,
            "rms": 0.0,
            "peak": 0.0,
            "reason": "WAV file is empty.",
        }
    try:
        samples, sr, ch, duration_sec = _load_wav_float32(wav_path)
        if len(samples) == 0 or duration_sec < 0.1:
            return {
                "valid": True,
                "is_empty": True,
                "duration_sec": duration_sec,
                "sample_rate": sr,
                "channels": ch,
                "rms": 0.0,
                "peak": 0.0,
                "reason": "Audio duration is too short or empty.",
            }
        rms = float(np.sqrt(np.mean(samples ** 2)))
        peak = float(np.max(np.abs(samples)))
        is_empty = peak < 1e-4 or rms < 5e-5
        return {
            "valid": True,
            "is_empty": is_empty,
            "duration_sec": duration_sec,
            "sample_rate": sr,
            "channels": ch,
            "rms": round(rms, 6),
            "peak": round(peak, 6),
            "reason": "Audio track contains only digital silence." if is_empty else None,
        }
    except Exception as e:
        return {
            "valid": False,
            "is_empty": True,
            "duration_sec": None,
            "sample_rate": None,
            "channels": None,
            "rms": None,
            "peak": None,
            "reason": f"Could not read WAV audio: {e}",
        }


def extract_video_audio(video_path: str, output_path: str) -> dict:
    """Validate video, detect audio track, and extract 16 kHz mono PCM WAV."""
    ffmpeg_exe = _get_ffmpeg_exe()
    if not ffmpeg_exe:
        return {
            "status": "ffmpeg_not_installed",
            "has_audio_track": None,
            "duration_sec": None,
            "reason": "FFmpeg is not installed. Install imageio-ffmpeg or add FFmpeg to your system PATH.",
            "fallback": "Provide a manual transcript or install FFmpeg (pip install imageio-ffmpeg / winget install Gyan.FFmpeg).",
        }

    probe = probe_video(video_path)
    if not probe["valid"]:
        return {
            "status": probe["status"],
            "has_audio_track": False,
            "duration_sec": probe.get("duration_sec"),
            "reason": probe.get("reason") or "Video file is corrupted or unreadable.",
        }

    if not probe["has_audio_track"]:
        return {
            "status": "no_audio_track",
            "has_audio_track": False,
            "duration_sec": probe.get("duration_sec"),
            "reason": "Video file does not contain an audio track.",
        }

    try:
        out_dir = os.path.dirname(os.path.abspath(output_path))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        subprocess.run(
            [
                ffmpeg_exe,
                "-y",
                "-i",
                video_path,
                "-vn",
                "-acodec",
                "pcm_s16le",
                "-ar",
                "16000",
                "-ac",
                "1",
                output_path,
            ],
            capture_output=True,
            timeout=120,
            check=True,
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "failed",
            "has_audio_track": True,
            "duration_sec": probe.get("duration_sec"),
            "reason": "Audio extraction timed out after 120 seconds.",
        }
    except subprocess.CalledProcessError as e:
        err = (e.stderr or b"").decode("utf-8", errors="ignore").strip()
        if "does not contain any stream" in err or "Output file does not contain any stream" in err:
            return {
                "status": "no_audio_track",
                "has_audio_track": False,
                "duration_sec": probe.get("duration_sec"),
                "reason": "Video file does not contain an audio stream.",
            }
        if "Invalid data found" in err or "moov atom not found" in err:
            return {
                "status": "corrupted_video",
                "has_audio_track": False,
                "duration_sec": probe.get("duration_sec"),
                "reason": "Video stream is corrupted and audio could not be decoded.",
            }
        return {
            "status": "failed",
            "has_audio_track": True,
            "duration_sec": probe.get("duration_sec"),
            "reason": err[:300] or str(e),
        }
    except Exception as e:
        return {
            "status": "failed",
            "has_audio_track": True,
            "duration_sec": probe.get("duration_sec"),
            "reason": str(e),
        }

    wav_info = inspect_wav_audio(output_path)
    duration = wav_info.get("duration_sec") or probe.get("duration_sec")
    if wav_info.get("is_empty"):
        return {
            "status": "empty_audio",
            "audio_path": output_path,
            "has_audio_track": True,
            "duration_sec": duration,
            "sample_rate": wav_info.get("sample_rate"),
            "channels": wav_info.get("channels"),
            "rms": wav_info.get("rms"),
            "peak": wav_info.get("peak"),
            "reason": wav_info.get("reason") or "Extracted audio is empty or silent.",
        }

    return {
        "status": "completed",
        "audio_path": output_path,
        "has_audio_track": True,
        "duration_sec": duration,
        "sample_rate": wav_info.get("sample_rate"),
        "channels": wav_info.get("channels"),
        "rms": wav_info.get("rms"),
        "peak": wav_info.get("peak"),
    }


def preprocess_audio_to_wav(input_path: str, output_wav_path: str) -> dict:
    """Normalize uploaded audio (.mp3/.m4a/.wav/etc.) to 16 kHz mono WAV when FFmpeg is available."""
    if not input_path or not os.path.exists(input_path) or os.path.getsize(input_path) == 0:
        return {"status": "empty_audio", "duration_sec": 0.0, "reason": "Audio file is empty (0 bytes)."}

    ffmpeg_exe = _get_ffmpeg_exe()
    if ffmpeg_exe:
        try:
            out_dir = os.path.dirname(os.path.abspath(output_wav_path))
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)
            subprocess.run(
                [
                    ffmpeg_exe,
                    "-y",
                    "-i",
                    input_path,
                    "-vn",
                    "-acodec",
                    "pcm_s16le",
                    "-ar",
                    "16000",
                    "-ac",
                    "1",
                    output_wav_path,
                ],
                capture_output=True,
                timeout=120,
                check=True,
            )
            wav_info = inspect_wav_audio(output_wav_path)
            if wav_info.get("is_empty"):
                return {
                    "status": "empty_audio",
                    "audio_path": output_wav_path,
                    "duration_sec": wav_info.get("duration_sec"),
                    "sample_rate": wav_info.get("sample_rate"),
                    "channels": wav_info.get("channels"),
                    "rms": wav_info.get("rms"),
                    "reason": wav_info.get("reason") or "Audio file is empty or completely silent.",
                }
            return {
                "status": "completed",
                "audio_path": output_wav_path,
                "duration_sec": wav_info.get("duration_sec"),
                "sample_rate": wav_info.get("sample_rate"),
                "channels": wav_info.get("channels"),
                "rms": wav_info.get("rms"),
            }
        except subprocess.CalledProcessError as e:
            err = (e.stderr or b"").decode("utf-8", errors="ignore").strip()
            return {"status": "failed", "duration_sec": None, "reason": f"Audio decoding failed: {err[:250] or e}"}
        except Exception as e:
            return {"status": "failed", "duration_sec": None, "reason": str(e)}

    if input_path.lower().endswith(".wav"):
        wav_info = inspect_wav_audio(input_path)
        if not wav_info.get("valid"):
            return {"status": "failed", "duration_sec": None, "reason": wav_info.get("reason")}
        if wav_info.get("is_empty"):
            return {
                "status": "empty_audio",
                "audio_path": input_path,
                "duration_sec": wav_info.get("duration_sec"),
                "reason": wav_info.get("reason"),
            }
        return {
            "status": "completed",
            "audio_path": input_path,
            "duration_sec": wav_info.get("duration_sec"),
            "sample_rate": wav_info.get("sample_rate"),
            "channels": wav_info.get("channels"),
            "rms": wav_info.get("rms"),
        }

    return {"status": "completed", "audio_path": input_path, "duration_sec": None}


# ---------- Speech-to-Text ----------

_openai_whisper_models: dict[str, object] = {}
_faster_whisper_models: dict[str, object] = {}


def get_stt_engine_info() -> dict:
    """Detect available local offline STT engines: openai-whisper first, then faster-whisper."""
    try:
        import whisper  # noqa: F401
        return {
            "available": True,
            "engine": "openai-whisper",
            "detail": "openai-whisper installed (local)",
        }
    except ImportError:
        pass
    try:
        import faster_whisper  # noqa: F401
        return {
            "available": True,
            "engine": "faster-whisper",
            "detail": "faster-whisper installed (offline Whisper engine)",
        }
    except ImportError:
        pass
    return {
        "available": False,
        "engine": None,
        "detail": (
            "No local Whisper speech-to-text package installed. "
            "Install faster-whisper (pip install faster-whisper) or openai-whisper (pip install openai-whisper)."
        ),
    }


def check_whisper_available():
    info = get_stt_engine_info()
    return info["available"], info["detail"]


def _get_openai_whisper_model(model_size: str):
    if model_size not in _openai_whisper_models:
        import whisper
        _openai_whisper_models[model_size] = whisper.load_model(model_size)
    return _openai_whisper_models[model_size]


def _get_faster_whisper_model(model_size: str):
    if model_size not in _faster_whisper_models:
        from faster_whisper import WhisperModel
        try:
            # Prefer cached local model first so offline runs never stall on HF Hub checks
            _faster_whisper_models[model_size] = WhisperModel(
                model_size,
                device="cpu",
                compute_type="int8",
                local_files_only=True,
            )
        except Exception:
            _faster_whisper_models[model_size] = WhisperModel(
                model_size,
                device="cpu",
                compute_type="int8",
            )
    return _faster_whisper_models[model_size]


def _prepare_audio_input_for_whisper(audio_path: str) -> tuple[object, dict | None]:
    """Load WAV directly as 16 kHz mono float32 numpy array so Whisper never requires system ffmpeg PATH."""
    if audio_path.lower().endswith(".wav"):
        wav_info = inspect_wav_audio(audio_path)
        if not wav_info.get("valid"):
            return None, wav_info
        samples, sr, _, _ = _load_wav_float32(audio_path)
        if sr != 16000 and len(samples) > 0 and sr > 0:
            n_out = max(1, int(len(samples) * 16000 / sr))
            samples = np.interp(
                np.linspace(0, len(samples) - 1, n_out),
                np.arange(len(samples)),
                samples,
            ).astype(np.float32)
        return samples.astype(np.float32), wav_info
    return audio_path, None


def _run_openai_whisper(audio_input, model_size: str, language: str) -> dict:
    try:
        model = _get_openai_whisper_model(model_size)
    except Exception as e:
        return {
            "status": "model_load_failed",
            "transcript": "",
            "reason": f"Failed to load openai-whisper model '{model_size}': {e}",
            "engine": f"openai-whisper-{model_size}",
        }

    res = model.transcribe(audio_input, language=language, fp16=False)
    segments = res.get("segments") or []
    kept_texts = []
    logprobs = []
    for seg in segments:
        txt = (seg.get("text") or "").strip()
        no_speech = float(seg.get("no_speech_prob") or 0.0)
        avg_lp = float(seg.get("avg_logprob") or 0.0)
        if not txt or (no_speech > 0.85 and avg_lp < -1.2):
            continue
        kept_texts.append(txt)
        logprobs.append(avg_lp)

    transcript = " ".join(kept_texts).strip() if kept_texts else (res.get("text") or "").strip()
    if not transcript or not re.search(r"[A-Za-z0-9]", transcript):
        return {
            "status": "speech_not_detected",
            "transcript": "",
            "language": res.get("language") or language,
            "engine": f"openai-whisper-{model_size}",
            "background_noise_detected": True,
            "reason": "Audio signal detected (background noise or non-speech sound), but no readable speech was detected.",
        }

    speech_conf = None
    if logprobs:
        mean_lp = sum(logprobs) / len(logprobs)
        speech_conf = round(max(0.0, min(1.0, math.exp(mean_lp))), 4)

    return {
        "status": "completed",
        "transcript": transcript,
        "language": res.get("language") or language,
        "speech_confidence": speech_conf,
        "engine": f"openai-whisper-{model_size}",
    }


def _run_faster_whisper(audio_input, model_size: str, language: str) -> dict:
    try:
        model = _get_faster_whisper_model(model_size)
    except Exception as e:
        return {
            "status": "model_load_failed",
            "transcript": "",
            "reason": f"Failed to load faster-whisper model '{model_size}': {e}",
            "engine": f"faster-whisper-{model_size}",
        }

    segments_gen, info = model.transcribe(
        audio_input,
        language=language,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 400, "speech_pad_ms": 200},
    )
    segments = list(segments_gen)

    kept_texts = []
    logprobs = []
    for seg in segments:
        txt = (seg.text or "").strip()
        no_speech = float(getattr(seg, "no_speech_prob", 0.0) or 0.0)
        avg_lp = float(getattr(seg, "avg_logprob", 0.0) or 0.0)
        if not txt or (no_speech > 0.85 and avg_lp < -1.2):
            continue
        kept_texts.append(txt)
        logprobs.append(avg_lp)

    transcript = " ".join(kept_texts).strip()
    detected_lang = getattr(info, "language", None) or language
    lang_prob = getattr(info, "language_probability", None)
    duration_sec = getattr(info, "duration", None)

    if not transcript or not re.search(r"[A-Za-z0-9]", transcript):
        return {
            "status": "speech_not_detected",
            "transcript": "",
            "language": detected_lang,
            "duration_sec": round(float(duration_sec), 2) if duration_sec else None,
            "engine": f"faster-whisper-{model_size}",
            "background_noise_detected": True,
            "reason": "Audio contains background noise or non-speech sound, but no readable speech was detected.",
        }

    speech_conf = None
    if logprobs:
        mean_lp = sum(logprobs) / len(logprobs)
        speech_conf = round(max(0.0, min(1.0, math.exp(mean_lp))), 4)

    return {
        "status": "completed",
        "transcript": transcript,
        "language": detected_lang,
        "language_probability": round(float(lang_prob), 4) if lang_prob is not None else None,
        "duration_sec": round(float(duration_sec), 2) if duration_sec else None,
        "speech_confidence": speech_conf,
        "engine": f"faster-whisper-{model_size}",
    }


def transcribe_audio(
    audio_path: str,
    model_size: str = "base",
    language: str = "en",
    timeout_sec: int = 120,
) -> dict:
    """Transcribe speech from audio using openai-whisper first, or faster-whisper automatically."""
    stt_info = get_stt_engine_info()
    if not stt_info["available"]:
        return {
            "status": "transcription_unavailable",
            "transcript": "",
            "confidence": None,
            "reason": stt_info["detail"],
            "fallback": "Provide a manual transcript or install faster-whisper (pip install faster-whisper).",
        }

    if not audio_path or not os.path.exists(audio_path) or os.path.getsize(audio_path) == 0:
        return {
            "status": "empty_audio",
            "transcript": "",
            "duration_sec": 0.0,
            "reason": "Audio file is empty or missing.",
        }

    audio_input, wav_info = _prepare_audio_input_for_whisper(audio_path)
    if wav_info is not None:
        if not wav_info.get("valid"):
            return {
                "status": "failed",
                "transcript": "",
                "duration_sec": wav_info.get("duration_sec"),
                "reason": wav_info.get("reason") or "Invalid WAV audio.",
            }
        if wav_info.get("is_empty"):
            return {
                "status": "empty_audio",
                "transcript": "",
                "duration_sec": wav_info.get("duration_sec"),
                "reason": wav_info.get("reason") or "Audio is empty or completely silent.",
            }

    runner = _run_openai_whisper if stt_info["engine"] == "openai-whisper" else _run_faster_whisper
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(runner, audio_input, model_size, language)
    try:
        res = future.result(timeout=timeout_sec)
        if wav_info and res.get("duration_sec") is None:
            res["duration_sec"] = wav_info.get("duration_sec")
        return res
    except FuturesTimeoutError:
        return {
            "status": "transcription_timeout",
            "transcript": "",
            "duration_sec": wav_info.get("duration_sec") if wav_info else None,
            "engine": f"{stt_info['engine']}-{model_size}",
            "reason": f"Speech transcription timed out after {timeout_sec} seconds.",
        }
    except Exception as e:
        return {
            "status": "failed",
            "transcript": "",
            "duration_sec": wav_info.get("duration_sec") if wav_info else None,
            "engine": f"{stt_info['engine']}-{model_size}",
            "reason": f"Transcription failed: {e}",
        }
    finally:
        executor.shutdown(wait=False)


# ---------- Video Frames ----------

def extract_video_frames(video_path: str, output_dir: str, interval_sec: float = 1.0, max_frames: int = 12) -> dict:
    """Sample representative frames across the video while skipping near-duplicate frames."""
    try:
        import cv2
        os.makedirs(output_dir, exist_ok=True)
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {"status": "corrupted_video", "reason": "OpenCV could not open video.", "frames": []}
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration = total / fps if fps else 0.0

        # Adaptive sampling: sample ~1 frame/sec for short clips, or spread across up to 48 checkpoints for longer clips
        base_step = max(1, int(round(fps * interval_sec)))
        if total > 0 and (total / base_step) > 48:
            step = max(base_step, total // 48)
        else:
            step = base_step

        frames: list[str] = []
        prev_thumb = None
        candidates_checked = 0
        duplicates_skipped = 0
        idx = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if idx % step == 0 and len(frames) < max_frames:
                candidates_checked += 1
                gray = cv2.cvtColor(cv2.resize(frame, (48, 48)), cv2.COLOR_BGR2GRAY).astype(np.float32)
                is_duplicate = prev_thumb is not None and float(np.mean(np.abs(gray - prev_thumb))) < 2.5
                if is_duplicate:
                    duplicates_skipped += 1
                else:
                    fp = os.path.join(output_dir, f"frame_{len(frames):02d}.jpg")
                    cv2.imwrite(fp, frame)
                    frames.append(fp)
                    prev_thumb = gray
            idx += 1
        cap.release()

        if idx == 0 and not frames:
            return {"status": "corrupted_video", "reason": "No video frames could be decoded.", "frames": []}
        return {
            "status": "completed",
            "frames": frames,
            "duration_sec": round(float(duration), 2),
            "fps": round(float(fps), 2),
            "total_frames": total,
            "candidates_checked": candidates_checked,
            "duplicates_skipped": duplicates_skipped,
        }
    except Exception as e:
        return {"status": "failed", "reason": str(e), "frames": []}
