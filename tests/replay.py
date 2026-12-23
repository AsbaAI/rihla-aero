"""Lecture des pixels par Node puis appel HTTP en mémoire au service FastAPI.
Les choix simulés de l'usager sont distincts des signaux physiques."""
from pathlib import Path
import json
import subprocess
import sys
import unittest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from services.main import app

class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clips = json.loads(subprocess.check_output(["node",str(ROOT/"tests/analyse.cjs")]))
        print("Images analysées",sum(x["frames"] for x in cls.clips),"sur 240")

    def test_clips(self):
        expected = [["presence.stable","zone.clear"],["presence.stable","ticket.read","zone.clear"],["corridor.busy","zone.clear"]]
        for clip,want in zip(self.clips,expected,strict=True):
            self.assertEqual([e["type"] for e in clip["events"]],want)

    def test_ticket_confirmed_in_fixture(self):
        ticket = next(e for e in self.clips[1]["events"] if e["type"]=="ticket.read")
        self.assertEqual(ticket["code"],"RX102")
        # Choix positif fourni par le test uniquement. Aucun envoi des images.
        confirmed_by_test = True
        with TestClient(app) as client:
            if confirmed_by_test:
                res=client.post("/v1/route",json={"flight_code":ticket["code"]})
                self.assertEqual(res.status_code,200)
                p=res.json()["payload"]
                self.assertEqual((p["gate_id"],p["duration_min"],p["margin_min"]),("gate.A01",29,-13))

    def test_zone_does_not_determine_flight(self):
        with TestClient(app) as client:
            changes=[]
            selected="RX101"  # Sélection manuelle d'exercice
            for e in self.clips[2]["events"]:
                self.assertNotIn("code",e)
                response=client.post("/v1/route",json={"flight_code":selected,"busy":e["type"]=="corridor.busy"})
                changes.append(response.json()["payload"]["duration_min"])
            self.assertEqual(changes,[36,30])

if __name__=="__main__":
    unittest.main()
