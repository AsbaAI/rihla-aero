"""Serveur MCP stdio de simulation, autonome et sans outil de modification."""
from datetime import datetime, timezone
import os
from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.server import Settings
from mcp.types import ToolAnnotations

from services.core.app import DEMO
from services.terminal.navigation import POIS, navigate, pois_for
from services.terminal.schemas import Code, Kiosk
from .feed import FeedError, display_flights, load_dataset

# Avec mcp 1.29, l'annotation de lifespan dépend de FastMCP, défini après
# Settings. Terminer la résolution avant le premier chargement de configuration.
Settings.model_rebuild()
server = FastMCP(
    "NourIA Aéro",
    instructions=("Simulation de laboratoire indépendante. Les trajets utilisent un plan fictif. "
                  "Les alertes et les fermetures de la console locale ne sont pas synchronisées. "
                  "Ne pas utiliser pour diriger des voyageurs réels."),
    log_level="WARNING",
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)
OFFLINE = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
ServiceId = Literal["poi.help", "poi.wc", "poi.prayer", "poi.cafe", "poi.train"]


def unavailable():
    return {"mode": "simulation", "decision": "BLOCK", "payload": {"reason": "SOURCE_UNAVAILABLE"}}


@server.tool(annotations=READ_ONLY)
def departures(flight_code: Code | None = None, offset: int = 0) -> dict:
    """Lister les départs simulés, par pages de 25. Un code facultatif limite la recherche."""
    try:
        data = load_dataset(DEMO)
    except FeedError:
        return unavailable()
    if offset < 0:
        return {"mode": "simulation", "error": "INVALID_OFFSET"}
    flights = [f for f in display_flights(data) if not flight_code or f["code"] == flight_code]
    # Ne diffuser aucune porte tant que le calcul métier n'a pas vérifié ce vol.
    rows = [{k: f[k] for k in ("code", "city", "state", "boarding_at")} for f in flights[offset:offset + 25]]
    return {"mode": "simulation", "as_of": data.get("feed_as_of", data["clock"]), "flights": rows,
            "next_offset": offset + 25 if offset + 25 < len(flights) else None}


@server.tool(annotations=READ_ONLY)
def flight_route(flight_code: Code, kiosk: Kiosk = "B01", busy: bool = False,
                 coffee: bool = False, accessible: bool = False) -> dict:
    """Simuler un trajet vers un vol. Seule la décision GUIDE contient un plan."""
    try:
        data = load_dataset(DEMO)
    except FeedError:
        return unavailable()
    return navigate(data, kiosk, flight_code, None, busy, coffee, accessible, [])


@server.tool(annotations=OFFLINE)
def service_directory(kiosk: Kiosk | None = None) -> dict:
    """Lister les services du terminal fictif, éventuellement filtrés par borne de départ."""
    places = POIS if kiosk is None else [p for p in pois_for(kiosk) if p["id"].startswith("poi.")]
    return {"mode": "simulation", "places": places}


@server.tool(annotations=OFFLINE)
def service_route(poi: ServiceId, kiosk: Kiosk = "B01", accessible: bool = False) -> dict:
    """Simuler un trajet depuis B01, B02 ou B03 vers un service connu du plan local."""
    # En mode FIDS, garder l'heure du terminal sans appeler le réseau pour un service local.
    data = {**DEMO, "clock": datetime.now(timezone.utc).isoformat()} if os.getenv("RIHLA_FIDS_URL") else DEMO
    return navigate(data, kiosk, None, poi, False, False, accessible, [])


if __name__ == "__main__":
    server.run(transport="stdio")
