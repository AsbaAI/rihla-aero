"""Borne de recette locale. Aucun montage du serveur de démonstration ou de l'administration."""
import argparse
from collections import Counter
from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field, ValidationError, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from services.agents import answer, display_flights, live
from services.agents.llm import policy
from services.agents.scope import BRIEF, selector_task
from services.agents.feed import FeedCache
from services.agents.network import SourceError, endpoint
from services.agents.router import confirmed_boarding, has, normalize
from services.terminal.site import Identifier, Language, Site, Strict

APPS = Path(__file__).resolve().parents[1] / "apps"
PUBLIC = {name: APPS / "integration" / name for name in ("index.html", "integration.css", "integration.js")}
PUBLIC.update({name: APPS / "terminal" / name for name in (
    "emblem.svg", "zellige.svg", "portrait.css", "portrait.js", "icons.js", "fonts/manrope.woff2",
    "fonts/noto-kufi-arabic.woff2", *(f"portrait/{i:02d}.webp" for i in (*range(1, 14), *range(17, 21)))
)})
HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class Guidance(Strict):
    lang: Language
    step_free: bool
    service: Identifier | None = None
    text: str | None = Field(default=None, min_length=1, max_length=180)
    flight_id: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9._-]{1,64}$")
    kiosk: str = Field(min_length=2, max_length=12)
    revision: str = Field(min_length=1, max_length=48)

    @model_validator(mode="after")
    def one_request(self):
        if sum(bool(v) for v in (self.text, self.service, self.flight_id)) != 1:
            raise ValueError("Une destination à la fois")
        return self


def unique_keys(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Champ dupliqué")
    return values


def configuration():
    if os.getenv("NOURIA_MODE") != "integration" or any(
        os.getenv(k) not in (None, "", "0") for k in ("RIHLA_WEB_DEMO", "RIHLA_INTERACTIVE", "RENDER", "RENDER_EXTERNAL_HOSTNAME")
    ):
        raise RuntimeError("NOURIA_MODE=integration requis dans un environnement isolé du banc et de Render")
    path = Path(os.getenv("NOURIA_SITE_FILE", ""))
    if not path.is_absolute():
        raise RuntimeError("NOURIA_SITE_FILE doit être un chemin absolu")
    try:
        with path.open("rb") as stream:
            raw = stream.read(1_048_577)
        if len(raw) > 1_048_576:
            raise ValueError
        site = Site.model_validate(json.loads(raw, object_pairs_hook=unique_keys))
        zone = ZoneInfo(site.timezone)
    except ValidationError as error:
        field = ".".join(map(str, error.errors()[0]["loc"])) or "graphe"
        raise RuntimeError(f"Plan refusé ({field})") from None
    except (OSError, ValueError, RecursionError, ZoneInfoNotFoundError):
        raise RuntimeError("Fichier de site ou fuseau horaire invalide") from None
    kiosk_id = os.getenv("NOURIA_KIOSK_ID", "")
    if kiosk_id not in site.kiosks:
        raise RuntimeError("NOURIA_KIOSK_ID absent du plan")
    if site.flights:
        try:
            endpoint("FIDS")
        except SourceError:
            raise RuntimeError("RIHLA_FIDS_URL manquante ou invalide") from None
    elif os.getenv("RIHLA_FIDS_URL") or os.getenv("RIHLA_FIDS_TOKEN"):
        raise RuntimeError("Retirer les variables FIDS du profil services seuls")
    if not all(p.is_file() for p in PUBLIC.values()):
        raise RuntimeError("Fichiers publics de la borne incomplets")
    return site, kiosk_id, zone


class Station:
    def __init__(self):
        self.site, self.kiosk_id, self.zone = configuration()
        self.kiosk = self.site.kiosks[self.kiosk_id]
        self.cache = FeedCache()
        self.selector = policy({"llm": os.getenv("NOURIA_LLM_SELECTOR") == "1"})
        self.routes = {
            (key, step_free): self.site.route(self.kiosk, key, step_free)
            for key in self.site.points if key.startswith(("poi.", "gate."))
            for step_free in (False, True)
        }
        self.services = [key for key in self.site.points if key.startswith("poi.") and self.routes[key, False]]
        self.gates = {key for key in self.site.gates if self.routes[key, False]}

    def snapshot(self):
        return self.cache.read({}) if self.site.flights else ("disabled", {})

    def board(self):
        return {**self.filter_board(*self.snapshot()), "revision": self.site.revision, "kiosk": self.kiosk_id}

    def filter_board(self, source, data):
        if source == "disabled":
            return {"source": "disabled", "departures": []}
        if source != "fids":
            return {"source": "unavailable", "departures": []}
        now = datetime.now(UTC)
        expiry = datetime.fromisoformat(data["feed_as_of"]) + timedelta(seconds=60)
        remaining = int((expiry - now).total_seconds() * 1000)
        if remaining <= 0:
            return {"source": "unavailable", "departures": []}
        flights = display_flights(data)
        counts = Counter(f["code"] for f in flights)
        departures = []
        for flight in flights:
            boarding = confirmed_boarding(flight, now, self.gates)
            if not boarding or counts[flight["code"]] != 1:
                continue
            departures.append({
                **flight, "local_time": boarding.astimezone(self.zone).strftime("%d/%m · %H:%M"),
                "valid_ms": min(remaining, int((boarding - now).total_seconds() * 1000)),
            })
        return {"source": "fids", "departures": sorted(departures, key=lambda f: f["boarding_at"])}

    def readiness(self):
        board = self.board()
        return {"mode": "integration", "simulation": True, "production_ready": False,
                "ready": board["source"] != "unavailable", "source": board["source"],
                "selector_config": self.selector.status,
                "kiosk": self.kiosk_id, "revision": self.site.revision}

    def status(self):
        return {"airport": self.site.airport, "kiosk": self.kiosk_id, "revision": self.site.revision,
                "origin": self.kiosk.origin, "facing": self.kiosk.facing, "flights": self.site.flights,
                "services": self.services, "simulation": True,
                "points": {k: self.site.points[k].model_dump() for k in [self.kiosk.origin, *self.services]}}

    def guidance(self, req: Guidance):
        if req.revision != self.site.revision or req.kiosk != self.kiosk_id:
            return {"decision": "reload"}
        step_free = req.step_free
        target = req.service
        flight = None
        if target and target not in self.services:
            return {"decision": "unavailable"}
        if req.text:
            # Détecter les demandes sensibles sans consulter le réseau.
            context = dict(edges=[], flights=[], clock=datetime.now(UTC).isoformat(),
                           scan=False, language_mode="fixed", conversation=True, site_only=True)
            parsed = answer(req.text, req.lang, context)
            if parsed["assist"]:
                return {"decision": "staff", "delivered": False}
            # Seule une formule sociale sans effet sur l’itinéraire peut être
            # reformulée. Pas de donnée de séance ni de texte libre au fournisseur.
            if parsed["agent"] == "welcome" and self.selector.status == "ready":
                if task := selector_task(parsed, ()):
                    live.select(parsed, self.selector, task, BRIEF)
            unresolved = parsed.get("unrecognized", False)
            if (parsed["agent"] in ("welcome", "faq")
                    or (parsed["agent"] == "guardrails" and (not unresolved or not self.site.flights))
                    or parsed["intent"] in ("checkin", "transfer", "baggage", "baggage_claim", "scan_unavailable")):
                return {"decision": "reply", "message": parsed["message"]}
            if parsed.get("service_label") or parsed.get("choices"):
                return {"decision": "clarify"}
            step_free |= bool(parsed.get("accessible"))
            target = "poi.pharmacy" if parsed["intent"] == "pharmacy" else parsed["poi"]
            if target == "poi.cafe" and parsed["intent"] == "coffee" and not has(
                    normalize(req.text), r"cafes?|coffee|cafeterias?|قهوة|القهوة|مقهى|المقهى"):
                return {"decision": "clarify"}
            if target not in self.services:
                if target or (parsed["agent"] not in ("flight", "guardrails") and parsed["intent"] != "step_free"):
                    return {"decision": "clarify"}
                target = None
        if not target:
            source, data = self.snapshot()
            board = self.filter_board(source, data)
            if board["source"] != "fids":
                return {"decision": "flights_offline"}
            if req.text:
                # Conserver également les vols annulés ou ambigus pour ne pas
                # choisir à tort un autre départ vers la même destination.
                parsed = answer(req.text, req.lang, {**context, **data, "zone": self.site.timezone,
                                                      "edges": [{"destination": g} for g in self.gates]})
                if parsed["agent"] == "guardrails":
                    return {"decision": "reply", "message": parsed["message"]}
                if parsed.get("departures"):
                    return {"decision": "select", "codes": parsed["departures"]}
                if not parsed["flight_code"]:
                    return {"decision": "clarify"}
                matches = [f for f in board["departures"] if f["code"] == parsed["flight_code"]]
            else:
                matches = [f for f in board["departures"] if f["id"] == req.flight_id]
            if len(matches) != 1:
                return {"decision": "unavailable"}
            flight = matches[0]
            target = flight["gate_id"]
        route = self.routes.get((target, step_free))
        if not route:
            return {"decision": "no_path"}
        tight = False
        if flight:
            arrival = datetime.now(UTC) + timedelta(minutes=route["minutes"] + self.site.reserve_min)
            tight = arrival >= datetime.fromisoformat(flight["boarding_at"])
        return {"decision": "guide", "route": route, "flight": flight, "tight": tight,
                "points": {key: self.site.points[key].model_dump() for key in route["nodes"]}}


def create_app():
    station = Station()
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

    @app.middleware("http")
    async def restrict(request: Request, call_next):
        if request.method == "POST":
            length = request.headers.get("content-length", "")
            if (request.headers.get("x-nouria") != "1" or not length.isdecimal()
                    or len(length) > 4 or int(length) > 2048
                    or request.headers.get("content-type", "").split(";")[0] != "application/json"):
                return JSONResponse({"detail": "INVALID_REQUEST"}, 400, headers=HEADERS)
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "INVALID_REQUEST"}, 422)

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "integration", "simulation": True, "production_ready": False}

    @app.get("/ready")
    def ready():
        status = station.readiness()
        return JSONResponse(status, status_code=200 if status["ready"] else 503)

    app.get("/v2/status")(station.status)
    app.get("/v2/departures")(station.board)
    app.post("/v2/guidance")(station.guidance)

    @app.get("/{asset:path}")
    def public(asset: str):
        path = PUBLIC.get(asset or "index.html")
        if not path:
            return JSONResponse({"detail": "NOT_FOUND"}, 404)
        return FileResponse(path)

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Valider la configuration hors ligne")
    mode.add_argument("--probe", action="store_true", help="Tester aussi le flux configuré")
    parser.add_argument("--port", type=int, default=8770)
    args = parser.parse_args()
    try:
        if args.check or args.probe:
            station = Station()
            status = station.readiness() if args.probe else {"configuration": "ok", "kiosk": station.kiosk_id}
            print(json.dumps(status))
            raise SystemExit(0 if status.get("ready", True) else 1)
        import uvicorn

        uvicorn.run(create_app(), host="127.0.0.1", port=args.port, access_log=False, proxy_headers=False)
    except RuntimeError as error:
        parser.error(str(error))
