"""Transcription optionnelle en mémoire sur le serveur privé de démonstration."""

from functools import lru_cache
from importlib.util import find_spec
import os
from pathlib import Path
from threading import Lock

from fastapi import HTTPException
import numpy as np


_lock = Lock()


def available():
    path = Path(os.getenv("RIHLA_WHISPER_MODEL", ""))
    return (path.is_absolute() and path.suffix == ".bin" and path.is_file()
            and find_spec("pywhispercpp") is not None)


@lru_cache(maxsize=1)
def _model(path):
    from pywhispercpp.model import Model
    return Model(
        path, n_threads=1 if os.getenv("RIHLA_RENDER_PRIVATE") == "1" else 4,
        no_context=True, print_progress=False,
        print_timestamps=False, print_realtime=False, redirect_whispercpp_logs_to=None,
    )


def recognize(raw, lang):
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    # Pas de requête inventée lors d'une plage de silence.
    if np.max(np.abs(samples)) < 0.01 or np.std(samples) < 0.001:
        return ""
    if not _lock.acquire(blocking=False):
        raise HTTPException(429, "VOICE_BUSY")
    try:
        if not available():
            raise HTTPException(503, "VOICE_UNAVAILABLE")
        model = _model(os.environ["RIHLA_WHISPER_MODEL"])
        # Sur Render Free, éviter de traiter 30 s pour chaque question courte.
        # Une unité de contexte représente 20 ms. Garder de la marge à la fin.
        options = {}
        if os.getenv("RIHLA_RENDER_PRIVATE") == "1":
            options["audio_ctx"] = 512 if len(samples) <= 8 * 16000 else 800
        parts = model.transcribe(
            samples, language="ar" if lang == "ma" else lang, extract_probability=True,
            **options,
        )
        text = " ".join(part.text.strip() for part in parts if part.probability >= 0.35)
        return text if len(text) <= 500 else ""
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "VOICE_UNAVAILABLE") from None
    finally:
        _lock.release()
