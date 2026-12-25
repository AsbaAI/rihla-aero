"""Console sur un serveur temporaire. Aucun modèle, compte ou capteur externe."""

import os
from pathlib import Path
import secrets
import socket
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.main import app
from services.terminal.config_store import restore
from services.terminal.runtime import lab
from services.terminal.schemas import Source


def history():
    """Minutes fictives antérieures aux deux vidéos qui tournent réellement."""
    kiosk = Source(source="01", role="kiosk", kiosk="B01")
    centre = Source(source="03", role="corridor")
    with lab.lock:
        start = int(time.time() // 60) - 13
        for i, n in enumerate([2, 5, 7, 4, 5, 9, 13, 7, 5, 3, 4, 6]):
            minute = lab.zone_minutes[start + i]
            minute.observe(kiosk, dict(count=3, entries=n, exits=n // 2, busy=False))
            minute.observe(centre, dict(count=4, entries=n // 3, exits=2, busy=True))


def exercise(page, host, key):
    page.set_default_timeout(7000)
    page.goto(host + "/admin/")

    def shot(name):
        if folder := os.getenv("RIHLA_CONSOLE_CAPTURES"):
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(Path(folder) / (name + ".png")), full_page=True)

    def tab(name):
        page.locator('[data-tab="' + name + '"]').click()
        expect(page.locator("#" + name)).to_be_visible()

    def apply():
        with page.expect_response("**/v2/admin/config") as result:
            page.locator("#apply button").first.click()
        assert result.value.ok, result.value.text()
        expect(page.locator("#apply button").first).to_be_enabled()
        expect(page.locator("#saved")).to_contain_text("enregistré")

    shot("entree")
    page.locator("#key").fill(key)
    page.locator("#access button").click()
    expect(page.locator("#emptyFlow")).to_be_visible()
    expect(page.locator("#zoneRows tr")).to_have_count(4)
    shot("accueil")
    tab("journey")
    expect(page.locator("#voice_style")).to_have_value("marin")
    expect(page.locator("#presence_ms")).to_have_value("400")
    expect(page.locator("#gestures")).to_be_checked()
    expect(page.locator("#offer_comfort")).not_to_be_checked()
    page.locator("#comfort").uncheck()
    expect(page.locator("#offer_comfort")).to_be_disabled()
    page.locator("#comfort").check()
    page.locator("#offer_comfort").check()
    page.locator("#gestures").uncheck()
    page.locator("#voice_style").select_option("original")
    page.locator("#orientationB01").select_option("90")
    page.locator("#orientationB02").select_option("270")
    page.locator("#orientationB03").select_option("180")
    expect(page.locator("#previewB03")).to_contain_text("Demi-tour")
    expect(page.locator("#previewB01")).to_contain_text("À gauche")
    expect(page.locator("#previewB02")).to_contain_text("À droite")
    expect(page.locator("#journey a")).to_have_attribute("href", "/v2/merchant")
    expect(page.locator("#arrow_seconds")).to_have_value("3")
    page.locator("#arrow_seconds").select_option("0")
    requested = dict(
        voice_rate=90, presence_ms=660, zellige=3, arrow_size=115,
        priority_minutes=13, coffee_minutes=31, shopping_minutes=46, coupon_minutes=12,
    )
    for field, value in requested.items():
        page.locator("#" + field).fill(str(value))
    shot("parcours")
    page.locator("#voice_rate").fill("121")
    tab("policy")
    page.locator("#apply button").first.click()
    expect(page.locator("#journey")).to_be_visible()
    expect(page.locator("#voice_rate")).to_be_focused()
    assert lab.settings.voice_style == "marin"
    page.locator("#voice_rate").fill("90")
    apply()
    assert lab.store.load() == lab.settings
    for kiosk, orientation in [("B01", 90), ("B02", 270), ("B03", 180)]:
        status = page.request.get(host + "/v2/status?kiosk=" + kiosk).json()
        for name, value in requested.items():
            assert status[name] == value, name
        assert status["arrow_seconds"] == 0
        assert status["orientation"] == orientation and status["voice_style"] == "original"
        assert not status["gestures"] and status["offer_comfort"]
    tab("policy")
    page.locator("#vision").uncheck()
    tab("journey")
    expect(page.locator("#gestures")).to_be_disabled()
    page.locator("#revert").click()
    expect(page.locator("#gestures")).to_be_enabled()
    tab("campaign")
    page.locator("#sampleMatch").click()
    page.locator("#team_kit").select_option("MA")
    page.locator("#opponent_kit").select_option("ES")
    expect(page.locator("#team_accent")).to_be_visible()
    expect(page.locator("#team")).to_have_value("Maroc")
    page.locator("#phase").select_option("finished")
    page.locator("#team_score").fill("2")
    page.locator("#opponent_score").fill("1")
    apply()
    assert lab.settings.match.phase == "finished"
    assert lab.settings.match.team_accent == "#006241"
    assert lab.settings.match.opponent_accent == "#F8C62D"
    expect(page.locator("#ticketCode")).to_have_text("RIHLA:MATCH:MATCH01")
    expect(page.locator("#qr")).to_be_visible()
    page.reload()
    page.locator("#key").fill(key)
    page.locator("#access button").click()
    tab("campaign")
    expect(page.locator("#qr")).to_be_visible()
    page.set_viewport_size({"width": 1440, "height": 1150})
    expect(page.locator("#team_kit")).to_have_value("MA")
    expect(page.locator("#opponent_kit")).to_have_value("ES")
    shot("match")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.locator("#sampleMatch").click()
    page.locator("#team").fill("Rif")
    page.locator("#event").check()
    apply()
    expect(page.locator("#ticketCode")).to_have_text("RIHLA:MATCH:MATCH02")
    assert lab.settings.events[0].event_id == "MATCH01"
    page.locator("#deleteMatch").click()
    page.locator("#revert").click()
    expect(page.locator("#eventCount")).to_contain_text("2 / 12")

    tab("intelligence")
    page.locator("#tryLlm").click()
    expect(page.locator("#llmResult")).to_contain_text("Mode local")
    page.locator("#llm").check()
    page.locator("#llm_effort").select_option("medium")
    page.locator("#llm_model").select_option("gpt-5.4-mini")
    page.locator("#llm_calls_per_min").fill("5")
    page.locator("#agent_commercial").uncheck()
    apply()
    assert lab.settings.llm and lab.settings.llm_effort == "medium"
    assert not lab.settings.agents.commercial
    assert lab.settings.llm_model == "gpt-5.4-mini"
    assert lab.store.load() == lab.settings
    page.reload()
    page.locator("#key").fill(key)
    page.locator("#access button").click()
    tab("intelligence")
    expect(page.locator("#agent_commercial")).not_to_be_checked()
    shot("agents")
    tab("journey")
    expect(page.locator("#voice_style")).to_have_value("original")
    expect(page.locator("#orientationB02")).to_have_value("270")
    expect(page.locator("#offer_comfort")).to_be_checked()
    expect(page.locator("#couponNote")).to_contain_text("suspendus")
    for field, value in requested.items():
        expect(page.locator("#" + field)).to_have_value(str(value))
    tab("policy")
    expect(page.locator("#closed")).to_contain_text("B03 → Galerie A")
    expect(page.locator("#closed")).to_contain_text("B03 → Café")
    page.locator("#zoneB02").fill("Comptoirs")
    apply()
    tab("cameras")
    page.locator("#assignedKiosk").select_option("B02")
    page.locator("#sources article").first.locator("button").first.click()
    expect(page.locator("#kioskLive")).to_contain_text("01")
    page.locator("#sources article").last.locator("button").first.click()
    expect(page.locator("#corridorLive")).to_contain_text("03")
    tab("activity")
    page.locator("#period").select_option("5")
    expect(page.locator("#origin")).to_have_value("clip")
    expect(page.locator("#chart")).to_be_visible(timeout=12000)
    expect(page.locator("#row-B02")).to_contain_text("Comptoirs")
    expect(page.locator("#row-B03")).to_contain_text("Galerie B")
    expect(page.locator("#row-CENTRAL td").nth(5)).to_have_text("4", timeout=20000)
    history()
    page.reload()
    page.locator("#key").fill(key)
    page.locator("#access button").click()
    expect(page.locator("#zoneRows tr")).to_have_count(4)
    page.locator("#origin").select_option("clip")
    page.locator("#period").select_option("15")
    expect(page.locator("#row-B01 td").nth(3)).to_have_text("70")
    expect(page.locator("#scale span").first).to_have_text("20")
    page.locator("#row-B01 button").click()
    expect(page.locator("#flowKpis b").first).to_have_text("70")
    page.locator("#cursor").press("Home")
    expect(page.locator("#bucket")).to_contain_text("Sans mesure")
    page.locator("#cursor").press("End")
    page.locator("#row-B01 button").click()
    shot("flux")
    page.locator("#period").select_option("5")
    page.locator("#row-CENTRAL button").click()
    expect(page.locator("#zone")).to_have_value("CENTRAL")
    with page.expect_download() as download:
        page.locator("#exportFlow").click()
    records = Path(download.value.path()).read_text().splitlines()
    assert len(records) == 6 and all(",CENTRAL,clip," in r for r in records[1:])
    page.locator("#origin").select_option("live")
    expect(page.locator("#emptyFlow")).to_be_visible()
    page.set_viewport_size({"width": 390, "height": 844})
    for section in ("activity", "campaign", "policy", "intelligence", "cameras", "operations", "journey"):
        tab(section)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), section
        if section in ("campaign", "activity", "journey"):
            shot(section + "-mobile")
    page.locator("#out").click()
    expect(page.locator("#access")).to_be_visible()
    expect(page.locator("#content")).to_be_hidden()


if __name__ == "__main__":
    key = secrets.token_hex(20)
    with TemporaryDirectory() as root, socket.socket() as sock, patch.dict(
        os.environ, RIHLA_SETTINGS_PATH=str(Path(root) / "profile.json"),
        RIHLA_USB_KIOSK="", RIHLA_FIDS_URL="", RIHLA_ADMIN_TOKEN=key,
        RIHLA_LLM_URL="http://127.0.0.1:1/v1/responses", RIHLA_LLM_MODEL="gpt-5.4-mini",
        RIHLA_LLM_MODELS="", RIHLA_LLM_TOKEN="", RIHLA_LLM_CALLS_PER_MIN="8",
    ):
        restore(lab, Path(root))
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
                page = browser.new_page(viewport={"width": 1440, "height": 900})
                errors = []
                page.on("pageerror", lambda e: errors.append(e))
                try:
                    exercise(page, f"http://127.0.0.1:{sock.getsockname()[1]}", key)
                finally:
                    browser.close()
                    assert not errors, errors
        finally:
            server.should_exit = True
            thread.join(6)
    print("NourIA • Réglages du parcours, événements, IA, agrégats et filtres vérifiés dans Chromium.")
