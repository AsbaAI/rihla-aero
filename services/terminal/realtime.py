"""Private WebRTC signalling. Only microphone audio goes over the peer connection."""
import json
import os

import httpx
from fastapi import HTTPException

from services.agents import dialogue, router


# Rester en détection automatique tant que le passager n'a choisi aucune
# langue. Le contexte guide l'orthographe sans suggérer d'horaire ni de vol.
TRANSCRIPTION_PROMPT = (
    "Transcris fidèlement la voix au premier plan, dans la langue parlée "
    "(français, darija, arabe, English ou español), sans traduire ni répondre. "
    "Ignore les annonces de fond et les conversations éloignées. "
    "Garde les négations, corrections, réponses brèves, lettres et chiffres. "
    "Ne complète pas les mots inaudibles. Aéroport au Maroc. "
    "Vocabulaire possible : NourIA, toilettes, WC, salle de prière, pharmacie, "
    "bagages, porte, vol, billet, café, ascenseur, escaliers, correspondance, "
    "restrooms, prayer room, boarding pass, equipaje, baños, puerta, "
    "فين، عافاك، الطواليط، الصيدلية، المصلى. Ne récite pas la liste."
)


def enabled(request):
    return (request.app.state.interactive and request.app.state.protected
            and os.getenv("RIHLA_REALTIME", "1") == "1" and dialogue.enabled())


VOICES = ("marin", "coral", "shimmer")


async def connect(offer, style="marin"):
    voice = style if style in VOICES else ("cedar" if style == "male" else "marin")
    if not offer.startswith(b"v=0") or b"m=audio " not in offer or b"m=video " in offer:
        raise HTTPException(400, "SDP")
    if not router.reserve_call():
        raise HTTPException(429, "VOICE_BUSY")
    # Distance physique du micro. Un téléphone tenu à la main et un micro
    # d’ambiance de borne ne demandent pas le même traitement de bruit.
    distant = os.getenv("RIHLA_MIC_PROFILE") == "far_field"
    config = {
        "type": "realtime", "model": "gpt-realtime", "output_modalities": ["audio"],
        "instructions": (
            "Tu es NourIA, hôtesse virtuelle au Maroc. Garde le même timbre, chaleureux et souriant. "
            "Parle comme à une seule personne, avec des pauses brèves. En cas de stress, reste calme. "
            "Reprends le contexte sans répéter sa demande. Évite les formules automatiques. "
            "Réponds dans la langue du voyageur, français par défaut, darija, arabe standard, anglais ou espagnol. "
            "Une ou deux phrases, sans salutation répétée. Si le son est ambigu, demande de préciser. "
            "Pour tout service, oriente vers le menu de la borne. Ne donne jamais toi-même de "
            "direction, horaire, porte, offre ou information opérationnelle. Ne prétends jamais "
            "avoir contacté quelqu’un. Ne demande aucune donnée personnelle."
        ),
        "audio": {
            "input": {
                "noise_reduction": {"type": "far_field" if distant else "near_field"},
                "transcription": {"model": "gpt-4o-transcribe", "prompt": TRANSCRIPTION_PROMPT},
                "turn_detection": {"type": "server_vad", "threshold": 0.52 if distant else 0.45, "prefix_padding_ms": 420,
                                   "silence_duration_ms": 410, "create_response": False,
                                   "interrupt_response": False},
            },
            "output": {"voice": voice},
        },
    }
    reason = "VOICE_NETWORK"
    try:
        async with httpx.AsyncClient(timeout=8, trust_env=False, follow_redirects=False) as client:
            reply = await client.post(
                "https://api.openai.com/v1/realtime/calls",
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
