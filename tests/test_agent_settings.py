"""Configuration et arbitrage sur des réponses HTTP simulées uniquement."""
from collections import deque
from contextlib import nullcontext
import json
import os
import secrets
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from services.agents import router
from services.main import app
from services.terminal.runtime import lab
from services.terminal.schemas import Settings


def response(label, status="completed"):
    return {
        "status": status,
        "output": [
            {"type": "reasoning"},
            {"type": "message", "content": [{"type": "output_text", "text": label}]},
        ],
        "usage": {"total_tokens": 53},
    }


class AgentSettings(unittest.TestCase):
    def setUp(self):
        key = secrets.token_hex(20)
        self.auth = {"Authorization": "Bearer " + key}
        self.enterContext(patch.dict(
            os.environ, RIHLA_ADMIN_TOKEN=key, RIHLA_USB_KIOSK="", RIHLA_FIDS_URL="",
            RIHLA_LLM_URL="https://provider.invalid/v1/responses", RIHLA_LLM_TOKEN="dummy-secret",
            RIHLA_LLM_MODEL="gpt-5.4-mini", RIHLA_LLM_MODELS="model-2, gpt-5.4-mini",
            RIHLA_LLM_CALLS_PER_MIN="8",
        ))
        self.send = self.enterContext(patch("services.agents.network.httpx.stream"))
        self.enterContext(patch.object(router, "_calls", deque()))
        self.enterContext(patch.object(lab, "settings", Settings()))
        self.enterContext(patch.object(lab, "store", None))
        self.client = self.enterContext(TestClient(app, headers={"X-Rihla": "1"}))
        self.sid = self.post("session", kiosk="B01")["session_id"]

    def post(self, path, expected=200, **data):
        headers = self.auth if path.startswith("admin/") else {}
        r = self.client.post("/v2/" + path, headers=headers, json=data)
        self.assertEqual(r.status_code, expected, r.text)
        return r.json()

    def ask(self, text, lang="fr"):
        return self.post("ask", session_id=self.sid, text=text, lang=lang)

    def overview(self):
        r = self.client.get("/v2/admin/overview", headers=self.auth)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("provider.invalid", r.text)
        self.assertNotIn("dummy-secret", r.text)
        return r.json()

    def provider(self, data):
        self.send.return_value = nullcontext(httpx.Response(200, json=data))

    def test_default_local_and_protected_probe(self):
        before = self.overview()
        self.assertFalse(before["settings"]["llm"])
        self.assertEqual(before["llm"]["status"], "local")
        self.assertTrue(before["llm"]["configured"])
        self.assertEqual(before["llm"]["models"], ["gpt-5.4-mini", "model-2"])
        self.assertEqual(self.ask("Café ou gare ?")["model"], "rules")
        path = "/v2/admin/llm/test"
        self.assertEqual(self.client.post(path).status_code, 401)
        self.assertEqual(self.client.post(path, headers=self.auth).json()["status"], "local")
        self.post("admin/llm/test", 422, text="RX101")
        self.post("admin/config", 422, llm_url="https://other.invalid")
        self.post("admin/config", 422, llm_token="never accepted")
        self.send.assert_not_called()

    def test_server_allowlist_and_bounds(self):
        for change in ({"llm_effort": "unlimited"}, {"llm_calls_per_min": True},
                       {"llm_calls_per_min": 61}, {"llm_max_tokens": 15}, {"llm_max_tokens": 1025},
                       {"agents": {"assistance": False}}, {"agents": {"checkin": 1}}):
            self.post("admin/config", 422, **change)
        for enabled in (False, True):
            rejected = self.post("admin/config", 409, llm=enabled, llm_model="forbidden")
            self.assertEqual(rejected["detail"], "MODEL_NOT_ALLOWED")
        for overrides in (dict(RIHLA_LLM_URL="http://provider.invalid/responses"),
                          dict(RIHLA_LLM_URL="https://api.openai.com/v1/responses", RIHLA_LLM_TOKEN=""),
                          dict(RIHLA_LLM_MODEL="", RIHLA_LLM_MODELS=""),
                          dict(RIHLA_LLM_CALLS_PER_MIN="0")):
            with patch.dict(os.environ, overrides):
                self.assertFalse(self.overview()["llm"]["configured"])
                self.assertEqual(self.post("admin/config", 409, llm=True)["detail"], "NO_LLM")
        self.send.assert_not_called()

    def test_responses_effort_budget_and_no_passenger_data(self):
        self.post("admin/config", llm=True, llm_model="model-2", llm_effort="medium",
                  llm_calls_per_min=60, llm_max_tokens=144)
        cfg = self.overview()["llm"]
        self.assertEqual((cfg["api"], cfg["status"], cfg["calls_per_min"]), ("responses", "ready", 8))
        self.provider(response("rail"))
        msg = self.ask("Amin à Paris, un café et la gare")
        self.assertEqual((msg["intent"], msg["tokens"], msg["model"]), ("rail", 53, "model-2"))
        body = self.send.call_args.kwargs["json"]
        self.assertEqual(json.loads(body["input"]), ["coffee", "rail"])
        self.assertEqual(body["reasoning"], {"effort": "medium"})
        self.assertFalse(body["store"])
        self.assertEqual((body["model"], body["max_output_tokens"]), ("model-2", 144))
        for private in ("Amin", "Paris", "RX101", "provider.invalid", "dummy-secret", self.sid):
            self.assertNotIn(private, json.dumps(body))

    def test_probe_shares_limits_with_kiosk(self):
        self.post("admin/config", llm=True, llm_calls_per_min=1)
        self.provider(response("checkin"))
        result = self.post("admin/llm/test")
        self.assertEqual(result, {"status": "ok", "choice": "checkin", "tokens": 53})
        self.assertEqual(json.loads(self.send.call_args.kwargs["json"]["input"]), ["coffee", "checkin"])
        self.assertEqual(self.post("admin/llm/test")["status"], "limited")
        self.assertEqual(self.ask("Gare et café")["model"], "rules")
        self.send.assert_called_once()

    def test_invalid_or_incomplete_answer_falls_back_locally(self):
        self.post("admin/config", llm=True)
        for data in (response("open Gate A01"), response("rail", "incomplete"),
                     response("transport"), {"output": [None]}, {}):
            self.provider(data)
            answer = self.ask("Café et gare")
            self.assertEqual((answer["model"], answer["intent"]), ("fallback", "coffee"))
            self.assertNotIn("A01", answer["message"])
        self.send.side_effect = httpx.ReadTimeout("provider.invalid")
        self.assertEqual(self.post("admin/llm/test"), {"status": "fallback", "choice": "coffee", "tokens": 0})
        with patch.dict(os.environ, RIHLA_LLM_URL=""):
            self.assertEqual(self.overview()["llm"]["status"], "unavailable")
            self.assertEqual(self.post("admin/llm/test")["status"], "unavailable")
            self.assertEqual(self.ask("Café et gare")["model"], "rules")
        self.assertEqual(self.send.call_count, 6)

    def test_chat_completions_compatibility(self):
        with patch.dict(os.environ, RIHLA_LLM_URL="http://127.0.0.1:8080/v1/chat/completions",
                        RIHLA_LLM_MODEL="local:small", RIHLA_LLM_MODELS="", RIHLA_LLM_TOKEN=""):
            self.post("admin/config", llm=True, llm_max_tokens=32)
            self.assertEqual(self.overview()["llm"]["api"], "chat")
            self.provider({"choices": [{"message": {"content": "rail"}}]})
            self.assertEqual(self.ask("Café ou gare ?")["intent"], "rail")
            body = self.send.call_args.kwargs["json"]
            self.assertEqual(json.loads(body["messages"][1]["content"]), ["coffee", "rail"])
            self.assertEqual((body["model"], body["max_tokens"]), ("local:small", 32))
            self.assertNotIn("reasoning", body)

    def test_selected_agents_and_critical_priorities(self):
        self.post("admin/config", llm=True, agents={
            "transport": False, "baggage": False, "connection": False, "checkin": False,
        })
        for text in ("Où est la gare ?", "Taxi", "Baggage claim", "Correspondance", "Bag drop"):
            msg = self.ask(text)
            self.assertEqual(msg["intent"], "service_disabled", text)
            self.assertIsNone(msg["assist"] or msg["poi"])
        self.assertEqual(self.ask("Gare et toilettes")["intent"], "toilet")
        self.assertEqual(self.ask("J’ai perdu mon enfant à la gare")["assist"], "lost_child")
        self.assertEqual(self.ask("Gare et café avant le vol RX101")["flight_code"], "RX101")
        self.assertTrue(self.ask("Toilettes et café sans escaliers")["accessible"])
        self.assertEqual(self.ask("Zone 1")["intent"], "zone_one")
        self.post("admin/config", llm=True)
        self.assertEqual(self.ask("Correspondance")["intent"], "transfer")
        self.assertEqual(self.ask("Gare")["poi"], "poi.train")
        self.send.assert_not_called()

    def test_offer_switch_removes_shop_even_for_direct_requests(self):
        def route():
            return self.post("route", session_id=self.sid, flight_code="RX101", shop=True)["payload"]
        self.assertEqual(route()["advice"], "SHOP_SELECTED")
        self.post("admin/config", agents={"commercial": False})
        msg = self.ask("La boutique Atlas")
        self.assertEqual(msg["intent"], "service_disabled")
        self.assertFalse(msg.get("shop"))
        direct = route()
        self.assertNotIn("offer", direct)
        self.assertEqual(direct["pause_min"], 0)
        self.assertEqual(self.ask("Un petit café")["intent"], "coffee_flight")
        self.assertEqual(self.ask("Ma porte")["flight_code"], "RX101")

    def test_published_match_only_and_neutral_scores(self):
        event = dict(team="Vert", opponent="Bleu", city="Casa", time="20 h", stadium="Arène")
        self.post("admin/config", events=[event])
        self.assertEqual(self.ask("Match")["intent"], "no_match")
        self.post("admin/config", match=event)
        self.assertIn("À venir", self.ask("Match")["message"])
        self.post("admin/config", match=dict(event, phase="live"))
        self.assertIn("In progress", self.ask("The score?", "en")["message"])
        for phase, lang, marker in (("live", "fr", "En cours"), ("finished", "en", "Final result"),
                                    ("finished", "ar", "انتهت")):
            self.post("admin/config", match=dict(event, phase=phase, team_score=0, opponent_score=2))
            msg = self.ask("Match", lang)
            self.assertEqual(msg["intent"], "match")
            self.assertIn(marker, msg["message"])
            self.assertIn("Vert 0 – 2 Bleu", msg["message"])
        self.send.assert_not_called()
