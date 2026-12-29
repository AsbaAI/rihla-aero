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
_FR_CONTEXT = (
    "Les toilettes. La salle de prière. Le terminal, l'aéroport, la porte, les escaliers, "
    "la pharmacie, la gare, le café. Mon billet. Ma porte. Éviter les escaliers."
)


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
    # Un aperçu très court en langue inconnue lancerait toute l’identification
    # de langue, non interruptible, juste avant la vraie requête. Laisser
    # passer les commandes courtes finales et tous les aperçus à langue fixée.
    if partial and lang == "auto" and len(raw) < 32_000:
        return ""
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
        return _decode(raw, lang, partial=partial)
    finally:
        _lock.release()
        if not partial:
            _final.release()


class UncertainTranscript(str):
    """Transcription à confirmer explicitement, même sans réponse orale."""


class DetectedTranscript(str):
    """Indice acoustique local à une phrase finale, sans conserver le signal."""

    def __new__(cls, text, speech_language):
        value = super().__new__(cls, text)
        value.speech_language = speech_language
        return value


def _clean(text):
    """Écarter les boucles du décodeur et les annotations de fond sonore."""
    if not text or "�" in text or len(text) > 500 or re.search(r"(.{2,22}?)\1{5,}", text, re.IGNORECASE):
        return ""
    # Ne filtrer que les formules parasites connues. Une demande d’aide
    # répétée trois fois doit toujours pouvoir être traitée.
    if re.fullmatch(r"(je vous remercie|merci beaucoup|thank you|muchas gracias|شكرا جزيلا)"
                    r"(?:[,!.?،؟]+ +\1){2,}[,!.?،؟]*", text.strip(), re.I):
        return ""
    # Whisper peut produire « (musique) » en boucle dans un hall vide.
    if not re.search(r"\w", re.sub(r"\([^)]*(?:\)|$)|\[[^\]]*(?:\]|$)", " ", text)):
        return ""
    return text


def _steady_background(samples):
    # Les questions incluent le pré-roll du micro. Un fond presque uniforme
    # peut faire réciter à Tiny des lieux du contexte sans parole détectable.
    # Sur un mot très bref, garder le seuil de silence classique.
    if len(samples) < 16000:
        return False
    frames = samples[:len(samples) // 320 * 320].reshape(-1, 320)
    power = np.mean(frames * frames, axis=1)
    low, middle, high = np.quantile(power, [.1, .5, .9])
    # Un choc isolé ne doit pas faire passer un fond continu pour une
    # syllabe. Garder le filtre prudent du décodeur local en milieu bruyant.
    return high < 2.5 ** 2 * low and np.count_nonzero(power >= middle * 2.6 ** 2) < 3


def _short_text(text):
    # En fin de décodage court Tiny répète parfois la phrase puis la
    # tronque. N'enlever qu'un doublon exact ou le début identique d'une
    # deuxième phrase. Une correction distincte doit rester intégrale.
    match = re.fullmatch(r"(.{4,80}?[.!?])\s+(.{4,80})", text)
    if match and match[1].casefold().startswith(match[2].casefold()):
        return match[1]
    return text


def _decode(raw, lang, *, partial=False):
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    # Pas de requête inventée lors d'une plage de silence.
    if np.max(np.abs(samples)) < 0.01 or np.std(samples) < 0.001 or _steady_background(samples):
        return ""
    try:
        if not available():
            raise HTTPException(503, "VOICE_UNAVAILABLE")
        model = _load(os.environ["RIHLA_WHISPER_MODEL"]).result()
        # Réinitialiser les options à chaque tour, pywhispercpp les conserve.
        # Un contexte audio de 256 unités (20 ms chacune) suffit pour une
        # question de quatre secondes. Prévoir une marge pour les autres.
        seconds = len(samples) / 16_000
        automatic = lang == "auto"
        language_doubt = False
        speech_language = None
        if automatic:
            # Le mode auto natif peut choisir parmi une centaine de langues.
            # Sélectionner dans le répertoire de la borne avant le décodage,
            # sur le vrai signal, sans le silence ajouté aux commandes courtes.
            # Whisper regroupe l'arabe standard et la darija sous le code ar.
            _, scores = model.auto_detect_language(samples)
            lang = max(("fr", "en", "es", "ar"), key=lambda code: scores.get(code, 0))
            # Choisir le meilleur candidat de la borne ne suffit pas si un
            # autre idiome domine, ou si deux candidats sont presque ex æquo.
            best = scores.get(lang, 0)
            second = max((value for code, value in scores.items() if code != lang), default=0)
            language_doubt = best < .25 or best - second < .07
            # Un indice transmis au dialogue exige davantage de certitude que
            # le simple choix du décodeur. Le texte peut notamment préciser
            # qu'un extrait classé « ar » est en darija.
            if not partial and best >= .65 and best - second >= .20:
                speech_language = lang
            if partial and _final.locked():
                return ""
        short_fr = lang == "fr" and 1.2 <= seconds < 1.8
        brief = short_fr or seconds < 1.6
        if brief:
            # Un seul mot, tel que « non », a besoin de marge pour Tiny.
            samples = np.pad(samples, (0, int((2.1 if short_fr else 1.8) * 16_000) - len(samples)))
        # Arrondir par blocs de 32 unités, puis ajouter un bloc de silence.
        # Conserver plus de contexte pour les consonnes en fin de phrase.
        # Sous 3,6 s, 192 unités suffisent avec une marge d’au moins 320 ms.
        minimum = 192 if seconds <= 3.6 and not automatic else 256
        context = max(minimum, (ceil(seconds / (32 * 0.020)) + 1) * 32)
        options = dict(
            # Vocabulaire de lieux uniquement. Ne jamais suggérer une décision.
            initial_prompt=_FR_CONTEXT if short_fr else "",
            audio_ctx=256 if short_fr else 512 if brief else context,
            no_timestamps=brief,
            max_tokens=14 if short_fr else 17 if brief else 64 if automatic else 0,
            # Pas de séries de réessais à température croissante sur du bruit.
            temperature_inc=0.0,
        )
        # Une phrase complète peut arriver pendant le décodage d'un
        # aperçu. Libérer le modèle dès le prochain bloc de calcul.
        if partial and _final.locked():
            return ""
        parts = model.transcribe(
            samples, abort_callback=_final.locked if partial else None,
            language="ar" if lang == "ma" else lang, translate=False, extract_probability=True,
            **options,
        )
        if partial and _final.locked():
            return ""
        spoken = [part for part in parts if part.text.strip()]
        retained = [part for part in spoken if part.probability >= 0.35]
        text = _clean(" ".join(part.text.strip() for part in retained))
        # Un segment omis peut contenir la négation qui change le sens.
        if len(retained) < len(spoken) and text.strip(" .!?،؟").casefold() not in {"non", "no", "لا", "stop"}:
            return ""
        if short_fr and len(text.split()) >= 6 and text.casefold().strip(" .,") in _FR_CONTEXT.casefold():
            return ""
        text = _short_text(text) if brief else text
        if text and (language_doubt or any(part.probability < 0.55 for part in retained)):
            return "" if partial else UncertainTranscript(text)
        if text and speech_language:
            return DetectedTranscript(text, speech_language)
        return text
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "VOICE_UNAVAILABLE") from None
