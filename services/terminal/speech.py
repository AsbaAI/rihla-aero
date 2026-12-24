"""Transcription optionnelle en mémoire sur le serveur privé de démonstration."""

from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from math import ceil
import os
import re
from pathlib import Path
from threading import Lock

from fastapi import HTTPException
import numpy as np


_lock = Lock()
# Les aperçus n'attendent jamais et cèdent la priorité à la phrase finale.
_final = Lock()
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


def recognize(raw, lang, *, partial=False):
    if partial:
        if _final.locked() or not _lock.acquire(blocking=False):
            return ""
    else:
        if not _final.acquire(blocking=False):
            raise HTTPException(429, "VOICE_BUSY")
        if not _lock.acquire(timeout=1.5):
            _final.release()
            raise HTTPException(429, "VOICE_BUSY")
    try:
        return _decode(raw, lang)
    finally:
        _lock.release()
        if not partial:
            _final.release()


def _clean(text):
    """Écarter les boucles du décodeur et les annotations de fond sonore."""
    if not text or len(text) > 500 or re.search(r"(.{2,22}?)\1{5,}", text, re.IGNORECASE):
        return ""
    # Whisper peut produire « (musique) » en boucle dans un hall vide.
    if not re.search(r"\w", re.sub(r"\([^)]*(?:\)|$)|\[[^\]]*(?:\]|$)", " ", text)):
        return ""
    return text


def _decode(raw, lang):
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    # Pas de requête inventée lors d'une plage de silence.
    if np.max(np.abs(samples)) < 0.01 or np.std(samples) < 0.001:
        return ""
    try:
        if not available():
            raise HTTPException(503, "VOICE_UNAVAILABLE")
        model = _load(os.environ["RIHLA_WHISPER_MODEL"]).result()
        # Réinitialiser les options à chaque tour, pywhispercpp les conserve.
        # Un contexte audio de 256 unités (20 ms chacune) suffit pour une
        # question de quatre secondes. Prévoir une marge pour les autres.
        seconds = len(samples) / 16_000
        short_fr = lang == "fr" and 1.2 <= seconds < 1.8
        brief = short_fr or seconds < 1.6
        if brief:
            # Un seul mot, tel que « non », a besoin de marge pour Tiny.
            samples = np.pad(samples, (0, int((2.1 if short_fr else 1.8) * 16_000) - len(samples)))
        # Arrondir par blocs de 32 unités, puis ajouter un bloc de silence.
        # Conserver plus de contexte pour les consonnes en fin de phrase.
        # Sous 3,6 s, 192 unités suffisent avec une marge d’au moins 320 ms.
        minimum = 192 if seconds <= 3.6 else 256
        context = max(minimum, (ceil(seconds / (32 * 0.020)) + 1) * 32)
        options = dict(
            # Vocabulaire de lieux uniquement. Ne jamais suggérer une décision.
            initial_prompt=("Toilettes, salle de prière, bagages, pharmacie, gare, café, vol, porte, "
                            "billet, escaliers.") if short_fr else "",
            audio_ctx=256 if short_fr else 512 if brief else context,
            no_timestamps=brief,
            max_tokens=17 if brief else 0,
            # Pas de séries de réessais à température croissante sur du bruit.
            temperature_inc=0.0,
        )
        parts = model.transcribe(
            samples, language="ar" if lang == "ma" else lang, extract_probability=True,
            **options,
        )
        text = " ".join(part.text.strip() for part in parts if part.probability >= 0.35)
        return _clean(text)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "VOICE_UNAVAILABLE") from None
