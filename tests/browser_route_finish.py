"""Parcours complet de la carte jusqu'au mémo puis au retour à l'accueil."""

from io import BytesIO
import os
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from playwright.sync_api import expect, sync_playwright
import zxingcpp

from browser_directions import demo


def exercise(page, host):
    page.set_default_timeout(10000)
    page.add_init_script("""
        window.lines = [];
        Object.defineProperty(window, 'speechSynthesis', {value: {
            cancel(){}, getVoices(){return []}, speak(item){
                lines.push([item.text, performance.now(), item.lang]);
                item.onstart?.();
                setTimeout(() => item.onend?.(), item.text.startsWith("¡Buen viaje") ? 2200 : 80);
            }
        }});
        window.addEventListener('DOMContentLoaded', () => {
            window.events = [];
            const guide = document.getElementById('guide');
            let last;
            new MutationObserver(() => {
                const phase = guide.hidden ? 'home' :
                    (document.getElementById('routeFinish')?.dataset.phase || 'route');
                if (last !== phase) events.push([phase, performance.now()]);
                last = phase;
            }).observe(guide, {attributes:true, subtree:true, childList:true});
        });
    """)
    page.goto(host)
    ui = page.locator
    finish = ui("#routeFinish")
    qr = finish.locator("img")

    def service(place):
        ui("#services").click()
        ui("#content button").filter(has_text=place).click()
        expect(ui("#destination")).to_contain_text(place)

    def read_qr():
        expect(qr).to_be_in_viewport(ratio=1, timeout=9000)
        with Image.open(BytesIO(qr.screenshot())) as image:
            result = zxingcpp.read_barcode(image)
            assert result
            return result.text

    def shot(name):
        if output := os.getenv("RIHLA_DIALOG_SHOTS"):
            page.screenshot(path=Path(output) / (name + ".png"))

    # Le mode sans animation présente directement le plan. Mesurer les délais
    # réels pour vérifier que le QR reste affiché huit secondes après décodage.
    ui("#sound").click()
    service("prière")
    expect(finish).to_have_attribute("data-phase", "thanks", timeout=6200)
    expect(finish).to_have_text("Merci !")
    shot("merci")
    assert "prière" in read_qr().lower()
    expect(ui("#modal")).to_be_hidden()
    expect(ui("#ask")).to_be_in_viewport()
    expect(ui("#mic")).to_be_in_viewport()
    shot("qr")
    expect(ui("#home")).to_be_visible(timeout=13000)
    expect(finish).to_have_count(0)
    expect(ui("#destination")).to_be_empty()
    times = dict(page.evaluate("events"))
    delays = [round(times[b] - times[a]) for a, b in
              (("route", "thanks"), ("thanks", "qr"), ("qr", "home"))]
    print("Délais de fin de trajet en ms", delays, flush=True)
    for actual, expected in zip(delays, (3000, 2000, 8000)):
        assert expected - 150 <= actual <= expected + 1300, delays
    assert page.evaluate("lines.map(([text])=>text).slice(-3)") == [
        "Merci !", "Scannez ce code pour garder votre itinéraire.", "Bon voyage ! À très bientôt.",
    ]

    # Le film en pause n'est pas une arrivée. Après la fin réelle, prolonger
    # avec le bouton, puis saisir une demande retire le QR sans revenir à l'accueil.
    ui('[data-flight="RX101"]').click()
    ui("#filmTab").click()
    movie = ui("#film video")
    expect(movie).not_to_have_js_property("currentTime", 0)
    movie.evaluate("v => { v.pause(); v.currentTime=v.duration-1; }")
    page.wait_for_timeout(3300)
    expect(finish).to_have_count(0)
    ui("#replay").click()
    expect(movie).to_have_js_property("ended", True)
    route = read_qr()
    assert "A03" in route and "RX101" not in route
    shot("gate")
    page.wait_for_timeout(1350)
    ui("#keepRoute").click()
    expect(finish.locator("[role=timer]")).to_contain_text("10 s")
    ui("#question").fill("les toilettes")
    expect(finish).to_have_count(0)
    ui("#send").click()
    expect(ui("#destination")).to_contain_text("Toilettes")
    expect(qr).to_be_visible(timeout=8000)
    ui("#hideRouteQr").click()
    expect(finish).to_have_count(0)
    expect(ui("#guide")).to_be_visible()
    ui("#end").click()

    # La demande est française, le choix manuel prévaut jusqu'au dernier mot.
    ui('[data-lang="es"]').click()
    ui("#sound").click()
    ui("#question").fill("Où sont les toilettes ?")
    ui("#send").click()
    assert "Baños" in read_qr()
    expect(ui("#home")).to_be_visible(timeout=13000)
    expect(ui("#home #stage.speaking")).to_be_visible()
    expect(ui("#reply")).to_have_text("¡Buen viaje! ¡Hasta pronto!")
    assert page.evaluate("lines.slice(-3).every(line=>line[2]==='es-ES')")
    expect(ui("#reply")).to_be_hidden(timeout=4000)
    expect(ui("html")).to_have_attribute("lang", "es")
    expect(ui("#guide")).to_be_hidden()
    assert page.evaluate("lines.filter(([text])=>text.startsWith('¡Buen viaje')).length===1")
    ui('[data-lang="fr"]').click()

    # En cas d'échec du serveur, ne pas annoncer un QR inexistant et ne
    # jamais réafficher celui d'une autre destination ou d'un autre passager.
    page.route("**/v2/route-qr", lambda route: route.fulfill(status=409))
    service("prière")
    expect(finish).to_have_attribute("data-phase", "unavailable", timeout=8000)
    expect(finish).to_contain_text("QR indisponible")
    expect(qr).to_have_count(0)
    ui("#help").click()
    expect(ui("#modal")).to_be_visible()
    expect(finish).to_have_count(0)
    ui("#close").click()
    page.unroute("**/v2/route-qr")
    with patch.dict(os.environ, NOURIA_ROUTE_HOST="nouria.test"):
        service("prière")
        link = read_qr()
        assert link.startswith("https://nouria.test/v2/itinerary/")
        expect(finish.locator("a")).to_have_attribute("href", link)
        expect(finish.locator("a")).to_be_in_viewport(ratio=1)
        shot("qr-telephone")
        expect(ui("#home")).to_be_visible(timeout=12000)
        phone = page.context.browser.new_page(viewport={"width": 390, "height": 844})
        try:
            response = phone.goto(link.replace("https://nouria.test", host))
            assert response.ok
            expect(phone.locator("li").last).to_contain_text("Salle de prière")
            expect(phone.locator("video, audio, script")).to_have_count(0)
        finally:
            phone.close()


if __name__ == "__main__":
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", OPENAI_API_KEY=""), demo() as url, \
            sync_playwright() as p, p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER")) as browser:
        from services.terminal.runtime import lab
        lab.configure(lab.settings.model_copy(update={"voice_style": "system"}))
        page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        exercise(page, url)
        page.set_viewport_size({"width":1440, "height":900})
        page.goto(url + "/?view=passenger")
        page.locator("#question").fill("Toilettes")
        page.locator("#send").click()
        expect(page.locator("#routeFinish img")).to_be_visible(timeout=9000)
        panel = page.locator("#routeFinish").bounding_box()
        plan = page.locator("#map").bounding_box()
        assert plan["x"] + plan["width"] <= panel["x"], (plan, panel)
        expect(page.locator("#move")).to_be_hidden()
        if page.locator("#transferAtFinish").count():
            page.locator("#transferAtFinish").click()
            expect(page.locator("#modal")).to_be_visible()
        assert not errors, errors
        print("NourIA • Fin du trajet, chronométrage, QR décodé, interruption et reprise vérifiés.")
