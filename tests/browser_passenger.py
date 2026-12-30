"""Parcours de bout en bout et captures facultatives en laboratoire, sans capteur réel."""

import os
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from browser_directions import demo
from browser_match import configure
from services.core.app import DEMO
from services.terminal import api
from services.terminal.runtime import lab
from services.terminal.schemas import Settings


def exercise(page, url):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(11000)
    page.add_init_script("""
        window.EventSource = class {
          constructor() { window.source = this; }
          close() { this.onmessage = null; }
        };
        window.signal = data => source.onmessage({data:JSON.stringify(data)});
    """)
    loc = page.locator
    output = os.getenv("RIHLA_AUDIT_DIR")

    def shot(name):
        if not output:
            return
        page.mouse.move(8, 8)
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(220)
        page.screenshot(path=Path(output) / (name + ".png"))
        print(name, flush=True)

    def ask(text):
        loc("#question").fill(text)
        with page.expect_response("**/v2/ask") as req:
            loc("#send").click()
        assert req.value.ok
        return req.value.json()

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if loc("#modal").is_visible():
            assert loc("#modal").evaluate("d => d.scrollWidth <= d.clientWidth")

    configure()
    page.goto(url)
    expect(loc("#services")).to_be_enabled()
    expect(loc("#stage")).to_have_attribute("data-portrait", "ready")
    assert not page.evaluate("performance.getEntriesByType('resource').some(r => r.name.endsWith('three.js'))")
    expect(loc(".flight").first).to_have_attribute("data-flight", "RX102")
    fits()
    shot("01-accueil")
    page.wait_for_function("() => typeof window.source?.onmessage === 'function'")
    page.evaluate("signal({kiosk:'B01',state:'present'})")
    expect(loc("#salute")).to_be_visible()
    shot("02-salut")
    # Signal du capteur simulé. La détection des couleurs est testée en Python.
    page.evaluate("signal({kiosk:'B01',state:'present', jersey_hint:{event_id:'MATCH01',side:'team'}})")
    expect(loc("#fanWelcome")).to_contain_text("Atlas", timeout=12500)
    shot("03-couleurs")
    loc("#sport").click()
    expect(loc(".matchMessage")).to_contain_text("Atlas")
    expect(loc("#content video")).to_have_count(0)
    shot("04-match")
    loc("#close").click()
    loc("#end").click()
    expect(loc("#fanWelcome")).to_be_hidden()
    page.emulate_media(reduced_motion="reduce")
    ask("Je cherche la pharmacie")
    expect(loc("#guide")).to_be_hidden()
    expect(loc("#content")).to_contain_text("Voulez-vous aller au comptoir")
    loc("#content .minor").click()
    expect(loc("#guide")).to_be_hidden()
    ask("Je cherche la pharmacie")
    loc("#content .major").click()
    expect(loc("#destination")).to_contain_text("Information")
    loc("#end").click()
    ask("Où sont les toilettes et la salle de prière ?")
    expect(loc("[data-service]")).to_have_count(2)
    expect(loc("[data-service]").first).to_have_attribute("data-service", "poi.wc")
    expect(loc("#guide")).to_be_hidden()
    fits()
    shot("05-services")
    loc('[data-service="poi.prayer"]').click()
    expect(loc("#destination")).to_contain_text("prière")
    expect(loc("#firstStep")).to_contain_text("gauche")
    shot("06-priere")
    loc("#repeatTurn").click()
    expect(loc("#turnCue")).to_have_attribute("data-turn", "left")
    shot("07-gauche")
    loc("#turnCue .turnSkip").click()
    ask("Je cherche les toilettes pour mon enfant")
    expect(loc("#destination")).to_have_text("Toilettes")
    expect(loc("#firstStep")).to_contain_text("droite")
    shot("08-toilettes")
    ask("Mon enfant a disparu près des toilettes")
    expect(loc("#title")).to_have_text("Enfant perdu")
    expect(loc("#content")).to_contain_text("B01")
    expect(loc("#guide")).to_be_hidden()
    expect(loc("#reply")).to_be_hidden()
    shot("09-enfant")
    with page.expect_response("**/v2/assist") as response:
        loc("#content button").click()
    assert response.value.json()["delivered"] is False
    expect(loc("#content")).to_contain_text("Aucun secours réel")
    loc("#close").click()
    expect(loc("#reply")).to_be_hidden()
    loc("#end").click()
    ask("Quel est le prochain vol ?")
    expect(loc("#guide")).to_be_hidden()
    expect(loc("[data-boarding]")).to_have_count(3)
    expect(loc("[data-boarding]").first).to_contain_text("15:36")
    expect(loc("#content")).to_contain_text("Paris")
    shot("10-embarquement")
    loc('[data-boarding="RX102"]').click()
    expect(loc("#destination")).to_contain_text("A01")
    expect(loc("#shop")).to_be_hidden()
    shot("11-prioritaire")
    ask("Prochain vol pour Paris")
    expect(loc("#guide")).to_be_hidden()
    expect(loc("[data-boarding]")).to_have_count(1)
    # Un changement d'identité, même à numéro et heure identiques, retire le choix.
    flights = [{**f, "id": f["id"] + "bis"} for f in DEMO["flights"]]
    with patch.object(api, "feed", return_value=("simulation", {**DEMO, "flights": flights})):
        expect(loc("#modal")).to_be_hidden(timeout=9000)
        expect(loc("#reply")).to_contain_text("changé")
        expect(loc("#guide")).to_be_hidden()
    page.reload()
    loc('[data-flight="RX101"]').click()
    expect(loc("#advice")).to_contain_text("très en avance")
    shot("12-avance")
    loc("#help").click()
    expect(loc("#content")).to_contain_text("Enfant perdu")
    expect(loc("#content")).to_contain_text("B01")
    loc("#content button").filter(has_text="Enfant perdu").click()
    expect(loc("#content")).to_contain_text("Aucun secours réel")
    expect(loc("#guide")).to_be_hidden()
    loc("#close").click()
    loc("#end").click()
    page.set_viewport_size({"width": 390, "height": 844})
    loc('[data-lang="ar"]').click()
    ask("متى موعد الرحلة القادمة إلى باريس؟")
    expect(loc("html")).to_have_attribute("dir", "rtl")
    expect(loc("[data-boarding]")).to_have_count(1)
    fits()
    shot("13-arabe")
    loc("#close").click()
    loc("#end").click()
    page.set_viewport_size({"width": 1080, "height": 1920})
    loc("#access").click()
    expect(loc("#content input")).to_have_count(5)
    fits()
    shot("14-confort")
    lab.configure(Settings(alert="staff"))
    expect(loc("#alert")).to_be_visible(timeout=8500)
    expect(loc("#modal")).to_be_hidden()
    lab.configure(Settings())
    expect(loc("#normal")).to_be_visible(timeout=8500)
    expect(loc("#end")).to_be_hidden()
    assert not errors, errors


if __name__ == "__main__":
    with demo() as host, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"),
                                     args=["--enable-unsafe-swiftshader", "--autoplay-policy=no-user-gesture-required"])
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 768},
                                    locale="fr-FR", timezone_id="Africa/Casablanca")
            exercise(page, host)
            print("NourIA • Accueil, services, urgence, embarquements et effacement vérifiés.")
        finally:
            browser.close()
