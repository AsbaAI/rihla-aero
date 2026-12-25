"""Invariants du plan v2 comparés à une énumération indépendante des chemins simples."""

from datetime import datetime, timedelta
from itertools import combinations, product
import unittest

from services.core.app import DEMO
from services.terminal.navigation import EDGES, EXTRA, GALLERY, ORIGINS, POIS, navigate

GRAPH = {e["id"]: e for e in DEMO["edges"] + EXTRA + GALLERY}
CLOSURES = [edges for n in range(3) for edges in combinations(sorted(EDGES), n)]
FLAGS = (False, True)


def candidates(start, end, closed, busy, accessible):
    """Graphe assez petit pour éviter de réemployer Dijkstra dans l'oracle."""

    def walk(node, visited, elapsed):
        if node == end:
            yield elapsed
            return
        for key, edge in GRAPH.items():
            if (
                key in closed
                or (key.startswith("hallB_") and start != "node.hallB")
                or (start == "node.hallB" and node not in {"node.hallB", "node.hallA"})
                or edge["origin"] != node
                or edge["destination"] in visited
            ):
                continue
            if accessible and key in {"central_in", "central_out"}:
                continue
            penalty = 12 if busy and key == "central_in" else 0
            dest = edge["destination"]
            yield from walk(dest, visited | {dest}, elapsed + edge["minutes"] + penalty)

    return min(walk(start, {start}, 0), default=None)


class Coherence(unittest.TestCase):
    def compare(self, kiosk, flight, poi, busy, accessible, closed, coffee=False):
        result = navigate(
            DEMO,
            kiosk,
            flight and flight["code"],
            poi,
            busy,
            coffee,
            accessible,
            closed,
        )
        start, end = ORIGINS[kiosk], poi or flight["gate_id"]
        best = candidates(start, end, closed, busy, accessible)
        if best is None:
            self.assertEqual(result["decision"], "BLOCK")
            self.assertEqual(result["payload"]["reason"], "NO_PATH")
            return
        self.assertEqual(result["decision"], "GUIDE")
        p = result["payload"]
        self.assertEqual((p["node_ids"][0], p["node_ids"][-1]), (start, end))
        self.assertEqual(len(p["steps"]), len(p["node_ids"]) - 1)
        self.assertEqual(len(p["steps"]), len(p["edge_ids"]))
        elapsed = 0
        for n, (step, key) in enumerate(zip(p["steps"], p["edge_ids"])):
            edge = GRAPH[key]
            self.assertNotIn(key, closed)
            self.assertEqual(
                [edge["origin"], edge["destination"]], p["node_ids"][n : n + 2]
            )
            self.assertEqual(
                (step["from"], step["to"]), (edge["origin"], edge["destination"])
            )
            self.assertIn(step["turn"], ("left", "straight", "right"))
            if accessible:
                self.assertTrue(step["step_free"])
                self.assertNotIn(key, ("central_in", "central_out"))
            self.assertEqual(
                step["minutes"],
                edge["minutes"] + (12 if busy and key == "central_in" else 0),
            )
            elapsed += step["minutes"]
        if p["advice"] == "PAUSE_SELECTED":
            self.assertTrue(coffee)
            self.assertIn("poi.cafe", p["node_ids"])
            self.assertEqual(p["pause_min"], 10)
            self.assertGreater(p["margin_min"], 0)
        else:
            self.assertEqual(p["pause_min"], 0)
            self.assertEqual(elapsed, best)
        elapsed += p["pause_min"]
        self.assertEqual(p["duration_min"], elapsed)
        arrival = datetime.fromisoformat(DEMO["clock"]) + timedelta(minutes=elapsed)
        self.assertEqual(datetime.fromisoformat(p["arrival_at"]), arrival)
        if flight:
            self.assertEqual(p["flight_id"], flight["id"])
            left = datetime.fromisoformat(flight["boarding_at"]) - arrival
            self.assertEqual(p["margin_min"], left.total_seconds() // 60 - 20)
            self.assertEqual(p["advice"] == "TIGHT", p["margin_min"] < 15)
        else:
            self.assertNotIn("margin_min", p)
            self.assertEqual(p["advice"], "SERVICE")

    def test_flight_matrix(self):
        for k, f, b, a, c, pause in product(
            ORIGINS, DEMO["flights"], FLAGS, FLAGS, CLOSURES, FLAGS
        ):
            with self.subTest(
                kiosk=k, code=f["code"], busy=b, accessible=a, closed=c, coffee=pause
            ):
                self.compare(k, f, None, b, a, c, pause)

    def test_place_matrix(self):
        places = [p["id"] for p in POIS] + [f["gate_id"] for f in DEMO["flights"]]
        for k, p, b, a, c in product(ORIGINS, places, FLAGS, FLAGS, CLOSURES):
            with self.subTest(kiosk=k, poi=p, busy=b, accessible=a, closed=c):
                self.compare(k, None, p, b, a, c)
