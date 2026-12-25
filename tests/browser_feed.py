"""Contrôle dans Chromium d'une même session, avec une source HTTP FIDS locale et mutable."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import sys
from threading import Thread
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.main import app
from services.core.app import DEMO
from services.terminal.api import _cache, _feed_lock


def exercise_feed(page):
    flights = deepcopy(DEMO["flights"])
    start = datetime.now(timezone.utc)
    for f in flights:
        f["boarding_at"] = (start + timedelta(hours=2)).isoformat()

    class Feed(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            data = json.dumps(
                dict(as_of=datetime.now(timezone.utc).isoformat(), flights=flights)
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data.encode())

    def change(**props):
        # Invalide uniquement le cache de ce processus jetable, sans modifier la cadence de la borne.
        with _feed_lock:
            flights[0].update(props)
            _cache.clear()

    with ThreadingHTTPServer(("127.0.0.1", 0), Feed) as feed, socket.socket() as sock:
        url = f"http://127.0.0.1:{feed.server_port}/departures"
        sock.bind(("127.0.0.1", 0))
        host = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(
            uvicorn.Config(app, log_level="error", access_log=False)
        )
        runner = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        Thread(target=feed.serve_forever, daemon=True).start()
        with patch.dict(os.environ, RIHLA_FIDS_URL=url, RIHLA_FIDS_TOKEN=""):
            runner.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(0.05)
                assert server.started
                page.goto(host)
                row = page.locator('[data-flight="RX101"]')
                row.click()
                expect(page.locator("#destination")).to_have_text("Porte A03")
                expect(page.locator("#shop")).to_be_hidden()
                page.locator("#stay").click()
                expect(page.locator("#advice")).to_contain_text("au plus tard")
                change(boarding_at=(start + timedelta(minutes=24)).isoformat())
                expect(page.locator("#advice")).to_have_attribute("data-timing", "LATE", timeout=10000)
                expect(page.locator("#advice")).to_contain_text("vous êtes en retard")
                expect(page.locator("#stay")).to_be_hidden()
                expect(page.locator("#coffee")).to_be_hidden()
                change(boarding_at=(start + timedelta(hours=2)).isoformat())
                expect(page.locator("#advice")).to_have_attribute("data-timing", "EARLY", timeout=10000)
                change(gate_id="gate.B04")
                expect(page.locator("#destination")).to_have_text(
                    "Porte B04", timeout=10000
                )
                if os.getenv("RIHLA_TEST_CLIPS") == "1":
                    expect(page.locator("#film video")).to_have_attribute(
                        "src", "/v2/films/b01-b04-direct.mp4", timeout=13000
                    )
                expect(page.locator("#reply")).to_contain_text("porte a changé")
                change(state="CANCELLED")
                expect(row).to_contain_text("Annulé", timeout=10000)
                expect(row).to_be_disabled()
                expect(page.locator("#guide")).to_be_hidden()
                expect(page.locator("#reply")).to_be_hidden()
                change(state="PLANNED")
                expect(row).to_be_enabled(timeout=10000)
                row.click()
                expect(page.locator("#destination")).to_have_text("Porte B04")
                change(id="autre.depart", gate_id="gate.A01")
                expect(page.locator("#guide")).to_be_hidden(timeout=10000)
                expect(page.locator("#error")).to_contain_text("indisponible")
                expect(row).to_contain_text("A01")
                row.click()
                expect(page.locator("#destination")).to_have_text("Porte A01")
                change(state="DELAYED")
                expect(row).to_contain_text("Retardé", timeout=10000)
                expect(row).to_be_disabled()
                expect(page.locator("#guide")).to_be_hidden()
                page.locator('[data-lang="ar"]').click()
                expect(row).to_contain_text("متأخرة")
                with _feed_lock:
                    flights.append(dict(flights[0]))
                    _cache.clear()
                expect(page.locator("#feedNotice")).to_be_visible(timeout=10000)
                page.locator('[data-lang="fr"]').click()
                expect(page.locator("#feedNotice")).to_contain_text("Vols indisponibles")
                expect(page.locator("#services")).to_be_enabled()
                page.goto("about:blank")
            finally:
                server.should_exit = True
                runner.join(6)
                feed.shutdown()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
        try:
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(error))
            exercise_feed(page)
            assert not errors, errors
            print("NourIA • Changements FIDS vérifiés dans une session Chromium.")
        finally:
            browser.close()
