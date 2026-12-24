"""RIHLA Aéro • Banc sans session persistante, sans caméra et sans appel distant."""
from collections import defaultdict
from datetime import datetime, timedelta
from heapq import heappop, heappush
import json
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, Response
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[2]
DEMO = json.loads((ROOT / "fixtures/aero-demo-v1.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((ROOT / "contracts/decision.schema.json").read_text(encoding="utf-8"))
if DEMO["simulation"] is not True:
    raise RuntimeError("Seul le jeu de simulation est accepté.")

app = FastAPI(title="RIHLA Aéro • Simulation", version="0.1.0")


class RouteRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    flight_code: str = Field(min_length=2, max_length=8, pattern=r"^[A-Z0-9]+$")
    busy: bool = False
    coffee: bool = False


async def dataset() -> dict:
    """Instantané du banc chargé au démarrage, substituable pour les tests."""
    return DEMO


def shortest(graph, start, end):
    """Dijkstra orienté. Chaque élément contient la durée, les nœuds et les arcs."""
    queue = [(0, [start], [])]
    visited = set()
    while queue:
        cost, nodes, edges = heappop(queue)
        current = nodes[-1]
        if current in visited:
            continue
        if current == end:
            return cost, nodes, edges
        visited.add(current)
        for dest, minutes, edge_id in graph[current]:
            if dest not in visited:
                heappush(queue, (cost + minutes, nodes + [dest], edges + [edge_id]))
    return None


def instant(t):
    return t.isoformat().replace("+00:00", "Z")


def plan(req: RouteRequest, data: dict):
    now = datetime.fromisoformat(data["clock"])
    result = {
        "version": 1, "mode": "simulation", "session_id": uuid4().hex,
        "request_id": uuid4().hex, "dataset": data["dataset"],
        "graph_version": data["graph_version"], "revision": data["revision"],
        "as_of": instant(now), "valid_until": instant(now + timedelta(minutes=1)),
    }

    def stop(reason, decision="BLOCK"):
        return {**result, "decision": decision, "payload": {"reason": reason}}

    matches = [f for f in data["flights"] if f["code"] == req.flight_code]
    if len(matches) != 1:
        return stop("AMBIGUOUS" if matches else "UNKNOWN", "SELECT")
    flight = matches[0]
    if flight["state"] in ("STALE", "CANCELLED"):
        return stop(flight["state"])
    boarding = datetime.fromisoformat(flight["boarding_at"])
    if flight["state"] != "PLANNED" or boarding <= now:
        return stop("STATUS_UNCERTAIN")
    result["valid_until"] = instant(min(now + timedelta(minutes=1), boarding))
    origin, gate = data["origin"], flight["gate_id"]
    if not isinstance(gate, str) or not gate.startswith("gate.") or not any(e["destination"] == gate for e in data["edges"]):
        return stop("UNKNOWN_GATE")

    graph = defaultdict(list)
    closed = set(data.get("closed_edges", []))
    if not closed.issubset({e["id"] for e in data["edges"]}):
        return stop("SOURCE_UNAVAILABLE")
    for edge in data["edges"]:
        if edge["id"] in closed:
            continue
        minutes = edge["minutes"]
        if req.busy and edge["id"] == data["busy_edge"]:
            minutes += data["delay_busy_min"]
        if type(minutes) is not int or minutes <= 0:
            return stop("SOURCE_UNAVAILABLE")
        graph[edge["origin"]].append((edge["destination"], minutes, edge["id"]))

    direct = shortest(graph, origin, gate)
    if direct is None:
        return stop("NO_PATH")
    reserve = data["reserve_min"]
    available = int((boarding - now).total_seconds() // 60) - reserve
    duration, nodes, edges = direct
    advice = "DIRECT"
    if duration >= available:
        advice = "TIGHT"
    elif req.busy and data["busy_edge"] not in edges:
        advice = "DETOUR"
    elif not req.busy:
        first = shortest(graph, origin, "poi.cafe")
        last = shortest(graph, "poi.cafe", gate)
        if first and last:
            with_pause = first[0] + data["pause_min"] + last[0]
            if with_pause < available:
                advice = "PAUSE_OPTION"
                if req.coffee:
                    duration = with_pause
                    nodes, edges = first[1] + last[1][1:], first[2] + last[2]
                    advice = "PAUSE_SELECTED"

    return {**result, "decision": "GUIDE", "payload": {
        "flight_id": flight["id"], "gate_id": gate, "node_ids": nodes,
        "edge_ids": edges, "duration_min": duration, "reserve_min": reserve,
        "arrival_at": instant(now + timedelta(minutes=duration)), "boarding_at": instant(boarding),
        "margin_min": available - duration, "advice": advice, "maneuver_ids": [],
    }}


@app.get("/health")
async def health(data: dict = Depends(dataset)):
    return {"status": "ok", "mode": "simulation", "dataset": data["dataset"],
            "revision": data["revision"]}


@app.get("/v1/flights")
async def flights(response: Response, data: dict = Depends(dataset)):
    response.headers["Cache-Control"] = "no-store"
    return {"mode": "simulation", "dataset": data["dataset"], "revision": data["revision"],
            "as_of": data["clock"], "flights": data["flights"]}


@app.post("/v1/route", responses={200: {"content": {"application/json": {"schema": SCHEMA}}}})
async def route(req: RouteRequest, response: Response, data: dict = Depends(dataset)):
    """Calcul de laboratoire. Le client simule l’occupation et le choix de pause."""
    response.headers["Cache-Control"] = "no-store"
    return plan(req, data)
