"""Lecture d'un instantané FIDS normalisé. L'application conserve son graphe local."""
from datetime import datetime, timezone
import os
import threading
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .network import SourceError, request_json


class FeedError(Exception):
    """La source configurée ne permet pas de donner un itinéraire."""


class Flight(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^[a-zA-Z0-9._-]{1,64}$")
    code: str = Field(pattern=r"^[A-Z0-9]{2,3}[0-9]{1,4}$")
    city: str = Field(pattern=r"^[\p{L}\p{M} .’'()-]{1,64}$")
    gate_id: str | None = Field(default=None, pattern=r"^gate\.[A-Z0-9]{1,8}$")
    boarding_at: str = Field(max_length=40)
    state: Literal["PLANNED", "CANCELLED", "STALE", "DELAYED", "UNKNOWN"]


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    as_of: str = Field(max_length=40)
    flights: list[Flight] = Field(max_length=1000)
    revision: int | None = Field(default=None, ge=1, le=2**53 - 1)


def _utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise FeedError
    return dt.astimezone(timezone.utc)


def display_flights(data: dict) -> list[dict]:
    """Aligner les départs affichés par la borne et MCP sur la limite du guidage."""
    now = datetime.fromisoformat(data["clock"])
    return [
        {**f, "state": "UNKNOWN", "gate_id": None}
        if f["state"] == "PLANNED" and datetime.fromisoformat(f["boarding_at"]) <= now else f
        for f in data["flights"]
    ]


def load_dataset(base: dict) -> dict:
    """Une erreur du flux externe ne réactive jamais le programme de démonstration."""
    if not os.environ.get("RIHLA_FIDS_URL"):
        return base
    try:
        obj = Snapshot.model_validate(request_json("FIDS"))
        now = datetime.now(timezone.utc)
        stamp = _utc(obj.as_of)
        if not -5 <= (now - stamp).total_seconds() <= 60:
            raise FeedError
        unique = set()
        flights = []
        for flight in obj.flights:
            if flight.id in unique or not any(c.isalpha() for c in flight.city):
                raise FeedError
            unique.add(flight.id)
            info = flight.model_dump()
            info["boarding_at"] = _utc(flight.boarding_at).isoformat()
            # Une porte non confirmée n'est jamais présentée comme exploitable.
            if info["state"] != "PLANNED":
                info["gate_id"] = None
            flights.append(info)
        return {**base, "flights": flights, "clock": now.isoformat(),
                "revision": obj.revision or int(stamp.timestamp() * 1000),
                "feed_as_of": stamp.isoformat(), "feed_revision": obj.revision, "simulation": True}
    except (SourceError, ValidationError, ValueError, OverflowError):
        raise FeedError from None


def _older_or_conflicting(data, previous):
    stamp = datetime.fromisoformat(data["feed_as_of"])
    last_stamp = datetime.fromisoformat(previous["feed_as_of"])
    if stamp < last_stamp:
        return True
    # Une révision explicite et une révision déduite de l'heure ne se
    # comparent pas. Un flux versionné doit continuer à fournir sa révision.
    revision = data["feed_revision"]
    last_revision = previous["feed_revision"]
    if last_revision is not None:
        if revision is None or revision < last_revision:
            return True
        same_version = revision == last_revision
    else:
        same_version = stamp == last_stamp
    if not same_version or data["flights"] == previous["flights"]:
        return False
    # Le tri du tableau n'affecte pas le contenu des départs.
    return {f["id"]: f for f in data["flights"]} != {f["id"]: f for f in previous["flights"]}


class FeedCache:
    """Une instance par application. Le banc et l'intégration ne partagent aucun vol."""

    def __init__(self):
        self.lock = threading.Lock()
        self.cache = {}

    @staticmethod
    def unavailable(base):
        return "unavailable", {**base, "flights": [], "clock": datetime.now(timezone.utc).isoformat()}

    def read(self, base, loader=load_dataset):
        url = os.environ.get("RIHLA_FIDS_URL")
        if not url:
            return self.unavailable(base)
        with self.lock:
            if self.cache.get("url", url) != url:
                self.cache.clear()
            now = datetime.now(timezone.utc)
            if self.cache.get("until", 0) > time.monotonic():
                data = self.cache.get("data")
                if not data:
                    return self.unavailable(base)
                if (
                    -5
                    <= (now - datetime.fromisoformat(data["feed_as_of"])).total_seconds()
                    <= 60
                ):
                    return "fids", {**data, "clock": now.isoformat()}
            try:
                data = loader(base)
                previous = self.cache.get("accepted")
                if previous and _older_or_conflicting(data, previous):
                    raise FeedError
            except FeedError:
                # Conserver le dernier repère valide, même après une panne.
                self.cache.update(url=url, until=time.monotonic() + 3, data=None)
                return self.unavailable(base)
            self.cache.update(url=url, until=time.monotonic() + 5, data=data, accepted=data)
            return "fids", data
