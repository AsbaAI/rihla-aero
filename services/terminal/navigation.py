"""Géométrie et accessibilité simulées. Les arcs v1 restent inchangés."""
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta

from services.core.app import DEMO, RouteRequest, instant, plan, shortest

ORIGINS = {"B01": "node.b01", "B02": "node.checkin"}
ZONE_ONE = dict(id="node.checkin", fr="Zone 1 · Formalités", en="Zone 1 · Check-in", ar="المنطقة 1 · التسجيل")
POIS = [
    dict(id="poi.help", fr="Information", en="Information", ar="الاستقبال"),
    dict(id="poi.wc", fr="Toilettes", en="Restrooms", ar="المراحيض"),
    dict(id="poi.prayer", fr="Salle de prière", en="Prayer room", ar="قاعة الصلاة"),
    dict(id="poi.cafe", fr="Café", en="Café", ar="المقهى"),
    dict(id="poi.train", fr="Gare", en="Train station", ar="محطة القطار"),
]
# Le raccourci central est un escalier dans cette variante de démonstration.
TURNS = dict(central_in="straight", central_out="straight", east_in="right",
             east_out="left", cafe_in="left", cafe_out="right", hall_a="left",
             hall_b="right", gate_a01="left", gate_a03="left", gate_b04="right")
SERVICES = {"poi.help": (2, "straight"), "poi.wc": (3, "right"),
            "poi.prayer": (5, "left"), "poi.train": (9, "right")}
EXTRA = [
    dict(id=origin.removeprefix("node.") + "_" + dest[4:], origin=origin, destination=dest,
         minutes=m, turn=turn, step_free=True)
    for origin in ORIGINS.values()
    for dest, (m, turn) in SERVICES.items()
]
EXTRA.append(dict(id="checkin_cafe", origin="node.checkin", destination="poi.cafe",
                  minutes=4, turn="left", step_free=True))
EDGES = {e["id"] for e in DEMO["edges"] + EXTRA}
EARLY_MARGIN_MIN = 30
ATLAS = dict(shop="Atlas", discount_percent=10, family=True, simulation=True,
             stop="node.checkin", visit_min=10)


def timing(p):
    # La marge nette déduit déjà la réserve. Une marge négative seule ne
    # signifie donc pas que le voyageur arrivera après l'embarquement.
    if datetime.fromisoformat(p["arrival_at"]) >= datetime.fromisoformat(p["boarding_at"]):
        return "LATE"
    if p["margin_min"] <= 0:
        return "TIGHT"
    return "EARLY" if p["margin_min"] >= EARLY_MARGIN_MIN else "NORMAL"


def advise(p, clock, busy, shop, stay, demo_offer):
    p["timing"] = timing(p)
    if p["timing"] != "EARLY" or busy or p["advice"] == "PAUSE_SELECTED":
        return
    now = datetime.fromisoformat(clock)
    if stay:
        p.update(advice="STAY_SELECTED", leave_by=instant(now + timedelta(minutes=p["margin_min"])))
        return
    # Atlas est aux formalités, sur le trajet. Aucun raccourci ni détour
    # inventé si la zone n'est pas sur le parcours retenu.
    visit = ATLAS["visit_min"]
    if demo_offer and ATLAS["stop"] in p["node_ids"] and p["margin_min"] > visit:
        p["offer"] = ATLAS.copy()
    if shop and "offer" in p:
        p["advice"] = "SHOP_SELECTED"
        p["duration_min"] += visit
        p["pause_min"] = visit
        p["arrival_at"] = instant(now + timedelta(minutes=p["duration_min"]))
        p["margin_min"] -= visit
        p["timing"] = timing(p)
    else:
        p["can_wait"] = True


def navigate(data, kiosk, flight_code, poi, busy, coffee, accessible, closed, *,
             shop=False, stay=False, demo_offer=False):
    d = deepcopy(data)
    d["graph_version"] = "terminal-demo-v2"
    d["origin"] = ORIGINS[kiosk]
    for edge in d["edges"]:
        edge["turn"] = TURNS[edge["id"]]
        edge["step_free"] = edge["id"] not in {"central_in", "central_out"}
    d["edges"] += EXTRA
    unavailable = set(closed) | set(d.get("closed_edges", []))
    if accessible:
        unavailable.update(e["id"] for e in d["edges"] if not e["step_free"])
    d["closed_edges"] = sorted(unavailable)
    # Dans le graphe v2, seul B01 peut emprunter les deux arcs du passage central.
    # Une file derrière B02 ou sur un escalier exclu ne change pas la pause.
    busy = busy and kiosk == "B01" and unavailable.isdisjoint({"central_in", "central_out"})
    durations = {e["id"]: e["minutes"] + (d["delay_busy_min"] if busy and
                 e["id"] == d["busy_edge"] else 0) for e in d["edges"]}
    if poi:
        graph = defaultdict(list)
        for e in d["edges"]:
            if e["id"] not in unavailable:
                graph[e["origin"]].append((e["destination"], durations[e["id"]], e["id"]))
        path = shortest(graph, d["origin"], poi)
        result = {"version": 2, "mode": "simulation", "graph_version": d["graph_version"],
                  "as_of": d["clock"], "revision": d["revision"]}
        if poi == d["origin"]:
            return {**result, "decision": "BLOCK", "payload": {"reason": "ALREADY_THERE"}}
        if not path:
            return {**result, "decision": "BLOCK", "payload": {"reason": "NO_PATH"}}
        duration, nodes, edges = path
        arrival = datetime.fromisoformat(d["clock"]) + timedelta(minutes=duration)
        result.update(decision="GUIDE", payload=dict(gate_id=poi, node_ids=nodes,
                      edge_ids=edges, duration_min=duration, advice="SERVICE",
                      arrival_at=instant(arrival)))
    else:
        # Réutiliser exactement le moteur de vol, y compris ses refus et sa réserve.
        result = plan(RouteRequest(flight_code=flight_code, busy=busy, coffee=coffee), d)
        result["version"] = 2
        if d.get("feed_as_of"):
            limit = datetime.fromisoformat(d["feed_as_of"]) + timedelta(seconds=60)
            result["valid_until"] = instant(min(datetime.fromisoformat(result["valid_until"]), limit))
    if result["decision"] == "GUIDE":
        p = result["payload"]
        registry = {e["id"]: e for e in d["edges"]}
        p["steps"] = []
        for edge_id in p["edge_ids"]:
            edge = registry[edge_id]
            p["steps"].append({"from": edge["origin"], "to": edge["destination"],
                               "turn": edge["turn"], "minutes": durations[edge_id],
                               "step_free": edge["step_free"]})
        p["accessible"] = accessible
        p["pause_min"] = d["pause_min"] if p["advice"] == "PAUSE_SELECTED" else 0
        if flight_code:
            advise(p, d["clock"], busy, shop, stay, demo_offer and not d.get("feed_as_of"))
    return result
