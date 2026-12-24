"""Transcription optionnelle en mémoire sur le serveur privé de démonstration."""

from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from math import ceil
import os
from pathlib import Path
from threading import Lock

from fastapi import HTTPException
import numpy as np


_lock = Lock()
_loading = Lock()
_loader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="whisper-load")
_pending = None


def available():
    path = Path(os.getenv("RIHLA_WHISPER_MODEL", ""))
    return (path.is_absolute() and path.suffix == ".bin" and path.is_file()
            and find_spec("pywhispercpp") is not None)


def _model(path):
    from pywhispercpp.model import Model
    return Model(
        path, n_threads=1 if os.getenv("RIHLA_RENDER_PRIVATE") == "1" else 4,
        no_context=True, print_progress=False,
        print_timestamps=False, print_realtime=False, redirect_whispercpp_logs_to=None,
    )


def _load(path):
    # La préparation et la première question partagent le même chargement.
    # Le cache ne reçoit ni son ni identifiant de session.
    global _pending
    with _loading:
        if (_pending is None or _pending[0] != path or
                (_pending[1].done() and _pending[1].exception() is not None)):
            _pending = path, _loader.submit(_model, path)
        return _pending[1]


def prewarm():
    """Lancer le chargement du modèle local sans retarder la session."""
    if available() and (path := os.getenv("RIHLA_WHISPER_MODEL")):
        _load(path)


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
        model = _load(os.environ["RIHLA_WHISPER_MODEL"]).result()
        # Réinitialiser les options à chaque tour, pywhispercpp les conserve.
        # Un contexte audio de 256 unités (20 ms chacune) suffit pour une
        # question de quatre secondes. Prévoir une marge pour les autres.
        seconds = len(samples) / 16_000
        brief = seconds < 1.6
        if brief:
            # Un seul mot, tel que « non », a besoin de marge pour Tiny.
            samples = np.pad(samples, (0, int(1.8 * 16_000) - len(samples)))
        # Arrondir par blocs de 32 unités, puis ajouter un bloc de silence.
        context = max(256, (ceil(seconds / (32 * 0.020)) + 1) * 32)
        options = dict(
            audio_ctx=512 if brief else context,
            no_timestamps=brief,
            max_tokens=16 if brief else 0,
            # Pas de séries de réessais à température croissante sur du bruit.
            temperature_inc=0.0,
        )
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
