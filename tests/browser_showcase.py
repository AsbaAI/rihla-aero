"""Démo autonome : trois bornes, reprise directe et isolation des capteurs."""
from datetime import datetime, timezone
import os

from playwright.sync_api import expect, sync_playwright

from browser_directions import demo
from tools.export_demo import export


def check_map(page, kiosk, origin):
    expect(page.locator("nav [aria-current]")).to_contain_text(kiosk)
    expect(page.locator(f'#visual [data-place="{origin}"] text')).to_have_text(kiosk)
    expect(page.locator('#visual [data-place="gate.B04"] .routeDestination')).to_have_count(1)
    expect(page.locator("#visual .routeStroke")).to_have_count(1)


def automatic(page, host):
    # L'horloge manuelle laisse le même temps de lecture sur les machines CI lentes.
    page.clock.install(time=datetime(2026, 1, 1, tzinfo=timezone.utc))
    page.clock.pause_at(datetime(2026, 1, 1, 0, 1, tzinfo=timezone.utc))
    response = page.goto(host + "/demo/#start")
    policy = response.headers["permissions-policy"]
    assert "camera=()" in policy and "microphone=()" in policy
    expect(page.locator("#play")).to_have_text("Pause")
    expect(page.locator("#visual")).to_contain_text("Présence simulée")
    page.evaluate("document.fonts.ready")
    previous = 0
    for second, content in [(6, "Sans escalier"), (11, "RX103"), (16, "B04"),
                            (23, "QR de démonstration"), (29, "Lecture du QR"),
                            (35, "B04"), (42, "Lecture du QR"), (48, "B04"),
                            (56, "Fin du trajet"), (61, "Fin du trajet")]:
        page.clock.fast_forward((second - previous) * 1000)
        previous = second
        expect(page.locator("#visual")).to_contain_text(content)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if second == 16:
            check_map(page, "B01", "node.b01")
        elif second == 35:
            check_map(page, "B02", "node.checkin")
        elif second == 48:
            check_map(page, "B03", "node.hallB")
    expect(page.locator("#play")).to_have_text("Rejouer")
    assert page.locator("progress").evaluate("p => p.value === p.max")
    page.clock.fast_forward(60000)
    expect(page.locator("#play")).to_have_text("Rejouer")


def controls(page, host):
    page.goto(host + "/demo/")
    expect(page.get_by_role("link", name="Quitter la démonstration")).to_have_attribute("href", "/")
    page.get_by_role("button", name="Démarrer la démo").click()
    page.locator("#services").click()
    expect(page.locator("#play")).to_have_text("Reprendre")
    page.locator("#options").get_by_text("Salle de prière").click()
    expect(page.locator("#instructions")).to_contain_text("À gauche")
    expect(page.locator("#serviceMap .routeDestination")).to_have_count(1)
    page.locator("#options").get_by_text("Aide urgente").click()
    expect(page.locator("#instructions")).to_contain_text("Aucun appel réel")
    expect(page.locator("#serviceMap svg")).to_have_count(0)
    page.get_by_role("button", name="Fermer").click()
    expect(page.locator("#play")).to_have_text("Pause")
    page.locator("#play").click()
    page.clock.fast_forward(60000)
    expect(page.locator("#visual")).to_contain_text("Présence simulée")
    page.locator("#next").click()
    page.get_by_text("Présenter le billet").click()
    page.get_by_text("Voir le trajet").click()
    check_map(page, "B01", "node.b01")
    page.locator("#next").click()
    expect(page.locator(".pass")).to_be_visible()
    page.get_by_text("Simuler l’indice de tenue").click()
    page.get_by_text("Aller directement à B03").click()
    expect(page.locator("#visual")).to_contain_text("Tenue similaire")
    for text in ("Dakar", "B04", "Driss"):
        expect(page.locator("#story")).not_to_contain_text(text)
    page.get_by_text("Je n’ai plus le code").click()
    expect(page.locator("#line")).to_contain_text("reste confidentiel")
    expect(page.locator("#visual svg")).to_have_count(0)
    page.get_by_text("Revenir au scénario").click()
    page.get_by_text("Valider le QR").click()
    check_map(page, "B03", "node.hallB")
    page.locator("#previous").click()
    expect(page.locator("#visual")).to_contain_text("Tenue similaire")
    page.locator("#restart").click()
    page.locator("nav").get_by_text("B03").click()
    expect(page.locator("#visual")).to_contain_text("Lecture du QR simulée")


if __name__ == "__main__":
    with demo() as host, sync_playwright() as pw, pw.chromium.launch(
            executable_path=os.getenv("RIHLA_BROWSER")) as browser:
        page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
        page.on("websocket", lambda ws: errors.append(ws.url))
        page.on("request", lambda r: errors.append(r.url) if not r.url.startswith(host + "/")
                or r.method != "GET" or r.resource_type in {"fetch", "xhr", "eventsource"} else None)
        page.expose_function("reportCapture", lambda: errors.append("getUserMedia"))
        page.add_init_script("""
            navigator.mediaDevices.getUserMedia = async () => {
                await window.reportCapture();
                throw Error("Capture interdite dans la démo");
            };
        """)
        automatic(page, host)
        page.set_viewport_size({"width": 1440, "height": 900})
        controls(page, host)
        offline = browser.new_page(offline=True)
        offline.on("pageerror", lambda error: errors.append(str(error)))
        offline.on("request", lambda r: errors.append(r.url))
        offline.set_content(export())
        offline.locator("#play").click()
        expect(offline.locator("#play")).to_have_text("Pause")
        offline.locator("#play").click()
        for _ in range(4):
            offline.locator("#next").click()
        expect(offline.locator("#visual img")).to_be_visible()
        offline.get_by_text("Aller directement à B03").click()
        offline.get_by_text("Valider le QR").click()
        check_map(offline, "B03", "node.hallB")
        offline.locator("#localHome").click()
        expect(offline.locator("#headline")).to_contain_text("trois bornes")
        offline.wait_for_function("() => Array.from(document.images).every(i => i.complete && i.naturalWidth)", timeout=5000)
        assert not errors, errors
        print("Démo de 60 s, services et reprise B01 → B03 sans capteurs ni API vérifiés")
