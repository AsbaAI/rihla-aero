"""Réveil local de la borne à partir de la source de présence de la console."""

import asyncio
import logging
import os
import time
import weakref

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.sse import EventSourceResponse

from .kiosks import Kiosk, ORIGINS, check_kiosk
from .runtime import lab
from .schemas import Source

router = APIRouter(prefix="/v2")
logger = logging.getLogger(__name__)


def start_usb():
    """Démarrage explicite du capteur dédié. Le scanner appartient au navigateur."""
    kiosk = os.getenv("RIHLA_USB_KIOSK")
    if not kiosk:
        return
    if kiosk not in ORIGINS:
        logger.warning("RIHLA_USB_KIOSK invalide. Utiliser B01, B02 ou B03.")
        return
    try:
        lab.start(Source(source="usb", role="kiosk", kiosk=kiosk))
    except HTTPException as error:
        logger.warning("Capteur USB indisponible sur %s (%s).", kiosk, error.detail)


class Presence:
    """Même détection pour tous les écrans abonnés à la source opérateur."""

    def __init__(self):
        self.source = None
        self.state = "unavailable"
        self.candidate = None
        self.since = 0.0
        self.last = 0.0

    def read(self, kiosk: Kiosk) -> str:
        with lab.lock:
            enabled = lab.settings.vision and lab.settings.alert == "off"
            source = lab.captures.get("kiosk")
            sample = lab.background("kiosk")
            if (not enabled or not source or not sample
                    or source[0].status()["status"] != "running"):
                self.source = None
                self.state = "unavailable"
                return self.state if enabled else "disabled"
            if sample["kiosk"] != kiosk:
                return "unavailable"

            # Une reconnexion tardive ou une autre caméra exigent une nouvelle
            # mesure stable. Ne pas retenir le modèle d'un capteur arrêté.
            if (not self.source or self.source() is not source[0]
                    or sample["at"] - self.last > 2.5):
                self.source = weakref.ref(source[0])
                self.state = "unavailable"
                self.candidate = None
            self.last = sample["at"]

            # L'âge de la mesure vient du capteur. Relire la même image,
            # y compris depuis un autre onglet, ne valide jamais une arrivée.
            candidate = "present" if sample["present"] else "absent"
            if candidate != self.candidate:
                self.candidate = candidate
                self.since = sample["at"]
            hold = lab.settings.presence_ms / 1000 if candidate == "present" else 0.8
            if sample["at"] >= self.since + hold:
                self.state = candidate
            return self.state


def presence_event(monitor: Presence, kiosk: Kiosk):
    with lab.lock:
        state = monitor.read(kiosk)
        event = {"kiosk": kiosk, "state": state}
        if state == "present":
            sensor, source = lab.captures["kiosk"]
            if source.kiosk == kiosk and source.source in ("usb", "rtsp"):
                if lab.settings.comfort and getattr(sensor, "comfort_hint", False) is True:
                    event["comfort_hint"] = True
                match = lab.settings.match
                if match and match.jersey:
                    hint = sensor.jersey_hint(match)
                    if hint:
                        event["jersey_hint"] = hint
        return event


@router.get("/presence", response_class=EventSourceResponse, dependencies=[Depends(check_kiosk)])
async def presence(request: Request, kiosk: Kiosk = "B01"):
    """Diffuser uniquement l'état stabilisé de la borne, sans créer de session."""
    previous = None
    heartbeat = 0.0
    while True:
        event = presence_event(request.app.state.presence, kiosk)
        now = time.monotonic()
        if event != previous or now >= heartbeat:
            yield event
            previous = event
            heartbeat = now + 5
        await asyncio.sleep(0.1)
