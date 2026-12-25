"""Géométrie et accessibilité simulées. Les arcs v1 restent inchangés."""
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta

from services.core.app import DEMO, RouteRequest, instant, plan, shortest

from .kiosks import ORIGINS

ZONE_ONE = dict(id="node.checkin", fr="Zone 1 · Formalités", en="Zone 1 · Check-in", ar="المنطقة 1 · التسجيل", es="Zona 1 · Facturación", ma="المنطقة 1 · التسجيل")
POIS = [
    dict(id="poi.help", fr="Information", en="Information", ar="الاستقبال", es="Información", ma="الاستعلامات"),
    dict(id="poi.wc", fr="Toilettes", en="Restrooms", ar="المراحيض", es="Aseos", ma="الطواليط"),
    dict(id="poi.prayer", fr="Salle de prière", en="Prayer room", ar="قاعة الصلاة", es="Sala de oración", ma="المصلّى"),
    dict(id="poi.cafe", fr="Café", en="Café", ar="المقهى", es="Cafetería", ma="القهوة"),
    dict(id="poi.train", fr="Gare", en="Train station", ar="محطة القطار", es="Estación de tren", ma="محطة التران"),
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
    for origin in ("node.b01", "node.checkin")
    for dest, (m, turn) in SERVICES.items()
]
EXTRA.append(dict(id="checkin_cafe", origin="node.checkin", destination="poi.cafe",
                  minutes=4, turn="left", step_free=True))
# Services locaux de la galerie d'embarquement. Les mêmes identifiants de
# service désignent les points proches de la borne, de part et d'autre des
# formalités. Aucun passage inverse (p. ex. café → formalités) depuis B03.
GALLERY = [
    dict(id="hallB_" + dest.split(".")[1], origin="node.hallB", destination=dest,
         minutes=minutes, turn=turn, step_free=True)
    for dest, minutes, turn in (
        ("node.hallA", 8, "left"),
        ("poi.help", 2, "left"),
        ("poi.wc", 2, "right"),
        ("poi.prayer", 4, "left"),
        ("poi.cafe", 3, "left"),
    )
]
BASE_EDGES = {e["id"] for e in DEMO["edges"] + EXTRA}
GALLERY_EDGES = {e["id"] for e in GALLERY}
EDGES = BASE_EDGES | GALLERY_EDGES
PRIORITY_MIN = 15
COFFEE_MIN = 30
SHOPPING_MIN = 45
DISCOVERY_MIN = 120
ATLAS = dict(shop="Atlas", discount_percent=10, family=True, simulation=True,
             stop="node.checkin", visit_min=10)


def pois_for(kiosk):
    if kiosk == "B01":
        return [ZONE_ONE, *POIS]
    if kiosk == "B03":
        return [p for p in POIS if p["id"] != "poi.train"]
    return POIS


def priority(margin, priority_minutes):
    return margin <= 0 or margin < priority_minutes


def timing(p, priority_minutes, early_minutes):
    # La marge nette déduit déjà la réserve. Une marge négative seule ne
    # signifie donc pas que le voyageur arrivera après l'embarquement.
    if datetime.fromisoformat(p["arrival_at"]) >= datetime.fromisoformat(p["boarding_at"]):
        return "LATE"
    if priority(p["margin_min"], priority_minutes):
        return "TIGHT"
    return "EARLY" if p["margin_min"] >= early_minutes else "NORMAL"


def flight_route(data, code, busy, coffee, priority_minutes, coffee_minutes):
    """Valider un détour avec le moteur de vol, avant de l'afficher ou de l'accepter."""
    req = RouteRequest(flight_code=code, busy=busy)
    direct = plan(req, data)
    p = direct["payload"]
    if p.get("advice") != "PAUSE_OPTION":
        return direct
    if p["margin_min"] >= coffee_minutes:
        with_pause = plan(req.model_copy(update={"coffee": True}), data)
        pause = with_pause["payload"]
        if (pause.get("advice") == "PAUSE_SELECTED"
                and not priority(pause["margin_min"], priority_minutes)):
            return with_pause if coffee else direct
    p["advice"] = "DIRECT"
    return direct


def advise(p, clock, busy, shop, stay, demo_offer, priority_minutes, coffee_minutes, shopping_minutes):
    early = min(coffee_minutes, shopping_minutes) if demo_offer else coffee_minutes
    p["timing"] = timing(p, priority_minutes, early)
    if p["timing"] in ("LATE", "TIGHT"):
        p["advice"] = "TIGHT"
        return
    if p["timing"] != "EARLY" or busy or p["advice"] == "PAUSE_SELECTED":
        return
    now = datetime.fromisoformat(clock)
    if stay:
        p.update(advice="STAY_SELECTED", leave_by=instant(now + timedelta(minutes=p["margin_min"])))
        return
    # Atlas est aux formalités, sur le trajet. Aucun raccourci ni détour
    # inventé si la zone n'est pas sur le parcours retenu.
    visit = ATLAS["visit_min"]
    if (demo_offer and ATLAS["stop"] in p["node_ids"]
            and p["margin_min"] >= shopping_minutes
            and not priority(p["margin_min"] - visit, priority_minutes)):
        p["offer"] = ATLAS.copy()
    if shop and "offer" in p:
        p["advice"] = "SHOP_SELECTED"
        p["duration_min"] += visit
        p["pause_min"] = visit
        p["arrival_at"] = instant(now + timedelta(minutes=p["duration_min"]))
        p["margin_min"] -= visit
        p["timing"] = timing(p, priority_minutes, early)
    else:
        p["can_wait"] = True


def navigate(data, kiosk, flight_code, poi, busy, coffee, accessible, closed, *,
             shop=False, stay=False, demo_offer=False, priority_minutes=PRIORITY_MIN,
             coffee_minutes=COFFEE_MIN, shopping_minutes=SHOPPING_MIN):
    d = deepcopy(data)
    d["graph_version"] = "terminal-demo-v2"
    d["origin"] = ORIGINS[kiosk]
    for edge in d["edges"]:
        # Depuis B03, on rejoint la galerie A dans son axe, tandis que
        # les voyageurs des formalités y arrivent perpendiculairement.
        if kiosk == "B03" and edge["origin"] == "node.hallA":
            edge["turn"] = "straight"
        else:
            edge["turn"] = TURNS[edge["id"]]
        edge["step_free"] = edge["id"] not in {"central_in", "central_out"}
    d["edges"] += EXTRA + GALLERY
    unavailable = set(closed) | set(d.get("closed_edges", []))
    if kiosk == "B03":
        unavailable.update(BASE_EDGES - {"gate_a01", "gate_a03", "gate_b04"})
    else:
        unavailable.update(GALLERY_EDGES)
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
        result = flight_route(d, flight_code, busy, coffee, priority_minutes, coffee_minutes)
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
            advise(p, d["clock"], busy, shop, stay, demo_offer and not d.get("feed_as_of"),
                   priority_minutes, coffee_minutes, shopping_minutes)
            p["discovery"] = not busy and p["margin_min"] >= DISCOVERY_MIN
    return result
