"""Private WebRTC signalling. Only microphone audio goes over the peer connection."""
import json
import os

import httpx
from fastapi import HTTPException

from services.agents import dialogue, router


def enabled(request):
    return (request.app.state.interactive and request.app.state.protected
            and os.getenv("RIHLA_REALTIME", "1") == "1" and dialogue.enabled())


async def connect(offer):
    if not offer.startswith(b"v=0") or b"m=audio " not in offer or b"m=video " in offer:
        raise HTTPException(400, "SDP")
    if not router.reserve_call():
        raise HTTPException(429, "VOICE_BUSY")
    config = {
        "type": "realtime", "model": "gpt-realtime", "output_modalities": ["audio"],
        "instructions": (
            "Tu es Rihla, hôtesse virtuelle au Maroc. Voix féminine chaleureuse et naturelle. "
            "Réponds dans la langue du voyageur, français par défaut, darija, anglais ou espagnol. "
            "Une ou deux phrases, sans salutation répétée. Si le son est ambigu, demande de préciser. "
            "Pour tout service, oriente vers le menu de la borne. Ne donne jamais toi-même de "
            "direction, horaire, porte, offre ou information opérationnelle. Ne prétends jamais "
            "avoir contacté quelqu’un. Ne demande aucune donnée personnelle."
        ),
        "audio": {
            "input": {
                "noise_reduction": {"type": "near_field"},
                "transcription": {"model": "gpt-4o-mini-transcribe",
                                  "prompt": "Aéroport au Maroc. Toilettes, WC, pharmacie, salle de prière, porte, vol."},
                "turn_detection": {"type": "server_vad", "threshold": 0.48, "prefix_padding_ms": 300,
                                   "silence_duration_ms": 460, "create_response": False,
                                   "interrupt_response": True},
            },
            "output": {"voice": "coral"},
        },
    }
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
            reply = await client.post(
                "https://api.openai.com/v1/realtime/calls",
                headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"].strip()},
                files={"sdp": (None, offer), "session": (None, json.dumps(config))},
            )
            if reply.is_success and reply.text.startswith("v=0"):
                return {"sdp": reply.text}
    except httpx.HTTPError:
        pass
    raise HTTPException(503, "VOICE_UNAVAILABLE")
