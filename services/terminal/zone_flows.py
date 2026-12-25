"""Mesures anonymes de la console, alimentées sous le verrou du laboratoire."""

import time
from collections import Counter
from dataclasses import dataclass, field

from .kiosks import ORIGINS

ZONES = (*ORIGINS, "CENTRAL")


def _zone(role, kiosk):
    return "CENTRAL" if role == "corridor" else kiosk


def _kind(source):
    return "live" if source in ("usb", "rtsp") else "clip"


@dataclass
class ZoneMinute:
    """Une minute peut contenir plusieurs affectations successives de caméra."""

    sessions: Counter = field(default_factory=Counter)
    samples: dict = field(default_factory=dict)

    def observe(self, req, sample):
        key = (_zone(req.role, req.kiosk), _kind(req.source))
        row = self.samples.setdefault(key, Counter())
        row["frames"] += 1
        row["entries"] += int(sample["entries"])
        row["exits"] += int(sample["exits"])
        row["peak"] = max(row["peak"], int(sample["count"]))
        row["busy_frames"] += int(sample["busy"])

    def read(self, zone, minute):
        # Une minute sans image ne fournit aucune mesure, même de valeur nulle.
        row = {"minute": minute, "sessions": self.sessions[zone]}
        for kind in ("live", "clip"):
            values = self.samples.get((zone, kind))
            row[kind] = dict(values) if values is not None else None
        return row


def snapshot(minutes, current, states, latest, *, enabled):
    empty = ZoneMinute()
    zones = {
        zone: {
            "status": "off" if enabled else "disabled",
            "source": None,
            "kind": None,
            "model": None,
            "age_s": None,
            "count": None,
            "busy": None,
            "series": [
                minutes.get(k, empty).read(zone, k) for k in range(current - 59, current + 1)
            ],
        }
        for zone in ZONES
    }
    if not enabled:
        return zones

    now = time.monotonic()
    for role, state in states.items():
        zone = zones[_zone(role, state["kiosk"])]
        at = latest.get(role, {}).get("at")
        zone.update(
            status=state["status"],
            source=state["source"],
            kind=_kind(state["source"]),
            model=state["model"],
            age_s=round(now - at, 2) if at is not None else None,
        )
        if state["status"] == "running":
            # Le pilote peut encore se déclarer actif pendant une perte de signal.
            if last := state["last"]:
                zone.update(count=last["count"], busy=last["busy"])
            else:
                zone["status"] = "stale"
    return zones
