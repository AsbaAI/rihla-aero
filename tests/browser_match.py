"""Borne dans Chromium, serveur local isolé, accueil SSE simulé et vrai QR de démonstration."""

from base64 import b64encode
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
from services.terminal.api import _demo_ticket
from services.terminal.runtime import lab
from services.terminal.schemas import Match, Settings


def configure(*, vision=True, voice=True, alert="off", **updates):
    data = dict(team="Atlas", opponent="Rif", stadium="Stade démo", city="Casa", time="19 h",
                jersey=True)
    event = Match(**{**data, **updates})
    lab.configure(Settings(match=event, vision=vision, voice=voice, alert=alert))


def exercise(page, url):
    frames = []
    page.on("request", lambda req: frames.append(req.url) if "/vision/frame" in req.url else None)
    page.add_init_script("""
        window.calls = [];
        window.spoken = [];
        window.EventSource = class {
          constructor() { window.presence = this; }
          close() { this.onmessage = null; }
        };
        window.sendPresence = data => presence.onmessage({data: JSON.stringify(data)});
        speechSynthesis.speak = (s) => {
          spoken.push([s.lang, s.text]);
          queueMicrotask(() => s.onend?.());
        };
        navigator.mediaDevices.getUserMedia = async (options) => {
          calls.push(options);
          if (!window.qr) throw new Error("Unexpected camera access");
          const canvas = document.createElement("canvas");
          canvas.width = 640;
          canvas.height = 360;
          const ctx = canvas.getContext("2d");
          ctx.fillStyle = "#fff";
          ctx.fillRect(0, 0, 640, 360);
          const image = new Image();
          image.src = window.qr;
          await image.decode();
          ctx.drawImage(image, 160, 20, 320, 320);
          const stream = canvas.captureStream(8);
          const track = window.track = stream.getVideoTracks()[0];
          const pixels = ctx.getImageData(0,0,640,360);
          const repaint = setInterval(() => {
            if (track.readyState === "ended") return clearInterval(repaint);
            ctx.putImageData(pixels,0,0);
          },120);
          return stream;
        };
    """)
    page.goto(url + "/?reader=usb")
    dialog = page.locator("#modal")
    close = page.locator("#close")
    welcome = page.locator("#fanWelcome")
    message = page.locator(".matchMessage")
    team = page.locator('[data-side="team"]')
    opponent = page.locator('[data-side="opponent"]')
    sport = page.locator("#sport")

    def usb(code):
        page.locator("#scan").click()
        reader = page.locator('#content input[type="password"]')
        reader.fill(code)
        reader.press("Enter")

    def readout(locale, part):
        lang, text = page.evaluate("spoken.at(-1)")
        assert lang == locale and part in text, (lang, text)

    def presence(side, *, event="MATCH01", kiosk="B01"):
        page.wait_for_function("() => typeof window.presence?.onmessage === 'function'")
        page.evaluate("data => sendPresence(data)", {
            "kiosk": kiosk, "state": "present", "jersey_hint": {"event_id": event, "side": side},
        })

    def no_shirt_camera():
        expect(page.locator(".matchPanel video, .jerseyPrompt, .jerseyPreview")).to_have_count(0)
        expect(dialog).not_to_contain_text("maillot")
        expect(dialog).not_to_contain_text("Qui soutenez-vous")
        assert not page.evaluate("spoken.some(([,text]) => /maillot|Qui soutenez-vous/i.test(text))")
        assert not page.evaluate("calls") and not frames

    # Un ticket suffit. Aucun choix, aucune caméra et aucune question sur les couleurs.
    page.locator("#question").fill("Je veux scanner mon ticket de match")
    page.locator("#send").click()
    expect(page.locator("#title")).to_contain_text("Présentez votre ticket")
    close.click()
    usb("RIHLA:MATCH:MATCH01")
    expect(dialog).to_contain_text("Ce code ne valide pas")
    expect(page.locator("#guide")).to_be_hidden()
    readout("fr-FR", "Bienvenue aux supporters")
    expect(page.locator('[data-side][aria-pressed="true"]')).to_have_count(0)
    no_shirt_camera()
    close.click()
    usb("RIHLA:MATCH:RX101")
    expect(page.locator("#modalNotice")).to_contain_text("Ce ticket")
    close.click()
    usb("RX101")
    expect(page.locator("#content h2")).to_contain_text("RX101")
    close.click()
    page.locator("#question").fill("Où se joue le match ?")
    page.locator("#send").click()
    expect(dialog).to_contain_text("Stade démo")
    no_shirt_camera()

    # La caméra d’accueil émet un indice pour la bonne borne et le bon match.
    page.reload()
    presence("opponent", kiosk="B02")
    expect(welcome).to_be_hidden()
    presence("team")
    expect(welcome).to_contain_text("couleurs de l’équipe Atlas", timeout=11000)
    expect(welcome).to_be_visible()
    expect(dialog).to_be_hidden()
    presence("team")
    usb("RIHLA:MATCH:MATCH01")
    expect(message).to_contain_text("couleurs de l’équipe Atlas")
    expect(message).to_contain_text("Bonne chance")
    readout("fr-FR", "couleurs de l’équipe Atlas")
    expect(team).to_have_attribute("aria-pressed", "true")
    no_shirt_camera()
    opponent.click()
    expect(message).to_contain_text("Allez Rif")
    readout("fr-FR", "Bonne chance")
    presence("team")
    configure(phase="live", team_score=2, opponent_score=0)
    expect(message).to_contain_text("Tous derrière Rif", timeout=8000)
    expect(opponent).to_have_attribute("aria-pressed", "true")
    readout("fr-FR", "Atlas 2. Rif 0")
    configure(phase="finished", team_score=2, opponent_score=0)
    expect(message).to_contain_text("Bon courage", timeout=8000)
    readout("fr-FR", "prochaine fois, Rif")
    team.click()
    expect(message).to_contain_text("Félicitations")
    readout("fr-FR", "Félicitations")
    page.locator('[data-side="neutral"]').click()
    expect(message).to_contain_text("aux deux équipes")
    no_shirt_camera()
    close.click()
    presence("team")
    sport.click()
    expect(page.locator('[data-side="neutral"]')).to_have_attribute("aria-pressed", "true")
    close.click()
    page.locator("#end").click()
    expect(welcome).to_be_hidden()
    sport.click()
    expect(page.locator('[data-side][aria-pressed="true"]')).to_have_count(0)
    close.click()

    page.set_viewport_size({"width": 390, "height": 844})
    page.reload()
    page.locator('[data-lang="en"]').click()
    presence("opponent")
    expect(welcome).to_contain_text("colours of Rif", timeout=11000)
    sport.click()
    expect(message).to_contain_text("colours of Rif")
    expect(opponent).to_have_attribute("aria-pressed", "true")
    expect(message).to_contain_text("tough loss")
    readout("en-US", "tough loss")
    configure(phase="finished", team_score=1, opponent_score=1)
    expect(message).to_contain_text("draw", timeout=8000)
    configure(jersey=False, phase="finished", team_score=1, opponent_score=1)
    expect(opponent).to_have_attribute("aria-pressed", "false", timeout=8000)
    expect(message).not_to_contain_text("colours")
    no_shirt_camera()
    close.click()
    page.locator('[data-lang="ar"]').click()
    sport.click()
    team.click()
    expect(message).to_contain_text("بالتعادل")
    readout("ar-MA", "بالتعادل")
    assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
    configure(event_id="NEXT01")
    expect(dialog).to_be_hidden(timeout=8000)
    no_shirt_camera()

    # Le scanner de billets peut toujours ouvrir sa propre caméra sur demande.
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(url)
    expect(sport).to_be_visible()
    png = b64encode(_demo_ticket("RIHLA:MATCH:NEXT01")).decode("ascii")
    page.evaluate("uri => window.qr = uri", "data:image/png;base64," + png)
    page.locator("#scan").click()
    page.locator("#content .major").click()
    expect(dialog).to_contain_text("Ce code ne valide pas", timeout=8000)
    assert frames and page.evaluate("track.readyState === 'ended' && calls.length === 1")
    count = len(frames)
    team.click()
    expect(message).to_contain_text("Allez Atlas")
    configure(event_id="NEXT01", alert="staff")
    expect(page.locator("#alert")).to_be_visible(timeout=8000)
    expect(dialog).to_be_hidden()
    assert page.evaluate("track.readyState === 'ended' && calls.length === 1") and len(frames) == count
    configure(event_id="NEXT01", vision=False, voice=False)
    expect(sport).to_be_visible(timeout=8000)
    spoken = page.evaluate("spoken.length")
    sport.click()
    team.click()
    expect(message).to_contain_text("Allez Atlas")
    assert page.evaluate("spoken.length") == spoken
    assert page.evaluate("calls.length") == 1 and len(frames) == count
    lab.configure(Settings())
    expect(dialog).to_be_hidden(timeout=8000)
    expect(sport).to_be_hidden()


if __name__ == "__main__":
    with patch.dict(os.environ, RIHLA_SETTINGS_PATH=":memory:", RIHLA_USB_KIOSK="",
                    RIHLA_LLM_URL="", RIHLA_FIDS_URL=""), socket.socket() as sock:
        configure()
        sock.bind(("127.0.0.1", 0))
        host = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        runner = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        runner.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
                try:
                    page = browser.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(error))
                    exercise(page, host)
                    assert not errors, errors
                    print("NourIA • Match, maillot, voix simulées et billets vérifiés dans Chromium.")
                finally:
                    browser.close()
        finally:
            server.should_exit = True
            runner.join(6)
