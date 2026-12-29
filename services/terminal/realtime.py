"""Private WebRTC signalling. Only microphone audio goes over the peer connection."""
from datetime import date
import json
import os
from threading import Lock

import httpx
from fastapi import HTTPException

from services.agents import dialogue, router


# Rester en détection automatique tant que le passager n'a choisi aucune
# langue. Une énumération de services peut être récitée pendant un silence.
TRANSCRIPTION_PROMPT = (
    "Transcris fidèlement la voix au premier plan, dans la langue parlée "
    "(français, darija, arabe, English ou español), sans traduire ni répondre. "
    "Ignore les annonces de fond et les conversations éloignées. "
    "Garde les négations, corrections, réponses brèves, lettres et chiffres. "
    "Préserve les passages entre darija et français. Si aucune parole n'est "
    "intelligible, laisse la transcription vide. Contexte : borne d'aéroport au Maroc."
)
# Aide orthographique limitée aux noms propres. Les destinations et les
# intentions doivent venir du voyageur, jamais d'un catalogue de réponses.
TRANSCRIPTION_KEYWORDS = ["NourIA", "Mohammed V", "Royal Air Maroc", "ONCF"]


def enabled(request):
    return (request.app.state.interactive and request.app.state.protected
            and os.getenv("RIHLA_REALTIME", "1") == "1" and dialogue.enabled())


VOICES = ("marin", "coral", "shimmer")
_budget = {"day": None, "used": 0}
_budget_lock = Lock()


def within_daily_budget() -> bool:
    """Plafond journalier de sessions vocales facturées, 400 par défaut."""
    try:
        limit = max(0, int(os.getenv("RIHLA_REALTIME_DAILY", "400")))
    except ValueError:
        return False
    with _budget_lock:
        today = date.today()
        if _budget["day"] != today:
            _budget.update(day=today, used=0)
        if _budget["used"] >= limit:
            return False
        _budget["used"] += 1
        return True


async def connect(offer, style="marin"):
    voice = style if style in VOICES else ("cedar" if style == "male" else "marin")
    if not offer.startswith(b"v=0") or b"m=audio " not in offer or b"m=video " in offer:
        raise HTTPException(400, "SDP")
    if not router.reserve_call():
        raise HTTPException(429, "VOICE_BUSY")
    if not within_daily_budget():
        # Le terminal repasse sur la voix locale, comme pour VOICE_BUSY.
        raise HTTPException(429, "VOICE_BUDGET")
    # Distance physique du micro. Un téléphone tenu à la main et un micro
    # d’ambiance de borne ne demandent pas le même traitement de bruit.
    distant = os.getenv("RIHLA_MIC_PROFILE") == "far_field"
    config = {
        "type": "realtime", "model": dialogue.REALTIME_MODEL, "output_modalities": ["audio"],
        "reasoning": {"effort": "minimal"},
        "instructions": (
            "Tu es NourIA, hôtesse virtuelle au Maroc. Garde le même timbre, chaleureux et souriant. "
            "Parle comme à une seule personne, avec des pauses brèves. En cas de stress, reste calme. "
            "Ta seule tâche de sortie est de lire mot pour mot la citation fournie par la borne. "
            "Ne réponds jamais directement à la conversation. N’ajoute aucune "
            "direction, horaire, porte, offre ou information opérationnelle. Ne prétends jamais "
            "avoir contacté quelqu’un. Ne demande aucune donnée personnelle."
        ),
        "audio": {
            "input": {
                "noise_reduction": {"type": "far_field" if distant else "near_field"},
                "transcription": {"model": "gpt-live-transcribe", "prompt": TRANSCRIPTION_PROMPT,
                                  "languages": ["fr", "en", "ar", "es"],
                                  "keywords": TRANSCRIPTION_KEYWORDS},
                # Le terminal détecte les tours sur la même piste filtrée que
                # celle envoyée. Aucune réponse ni interruption automatique.
                "turn_detection": None,
            },
            "output": {"voice": voice},
        },
    }
    reason = "VOICE_NETWORK"
    try:
        # Réutiliser le pool HTTPS préchauffé au démarrage. Chaque SDP et
        # chaque session WebRTC restent propres à la borne qui les demande.
        reply = await dialogue.client().post(
            "https://api.openai.com/v1/realtime/calls", timeout=8,
            headers={"Authorization": "Bearer " + dialogue.api_key()},
            files={"sdp": (None, offer), "session": (None, json.dumps(config))},
        )
        if reply.is_success and reply.text.startswith("v=0"):
            dialogue.LOGGER.info("RIHLA OpenAI Realtime SDP accepted")
            return {"sdp": reply.text}
        reason = dialogue.failure_code(reply.status_code, reply)
    except (httpx.HTTPError, UnicodeError, ValueError):
        pass
    # Le corps des erreurs fournisseur et l'offre SDP ne doivent jamais être exposés.
    dialogue.LOGGER.warning("RIHLA OpenAI Realtime unavailable reason=%s", reason)
    raise HTTPException(503, reason)
