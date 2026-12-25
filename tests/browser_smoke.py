"""Recette Playwright locale sur données fictives, paramètres par défaut et deux bornes.

Démarrer le serveur sans flux externe et lancer python tests/browser_smoke.py.
Avec RIHLA_TEST_CLIPS=1, décode aussi les trois vidéos (Chromium compatible H.264).
Avec RIHLA_TEST_CAMERA=1, injecte une webcam synthétique FFmpeg dans Chromium.
"""

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

URL = os.getenv("RIHLA_BASE_URL", "http://127.0.0.1:8765").rstrip("/")
if urlsplit(URL).hostname not in {"localhost", "127.0.0.1"}:
    raise ValueError("Utiliser un serveur local de démonstration.")


def exercise(page):
    page.goto(URL)
    expect(page.locator("#resume")).to_be_hidden()
    page.locator('[data-flight="RX101"]').click()
    expect(page.locator("#destination")).to_have_text("Porte A03")
    expect(page.locator("#stats dd").first).to_have_text("30 min")
    expect(page.locator("#stats dd").last).to_have_text("+55 min")
    expect(page.locator("#advice")).to_contain_text("très en avance")
    expect(page.locator("#shop")).to_contain_text("10 %")
    expect(page.locator("#shop")).to_contain_text("toute la famille")
    page.locator("#shop").click()
    expect(page.locator("#stats dd").last).to_have_text("+45 min")
    expect(page.locator("#steps .pause")).to_contain_text("Boutique Atlas · 10 min")
    expect(page.locator("#map")).to_contain_text("Atlas")
    expect(page.locator("#coffee")).to_be_hidden()
    page.locator("#question").fill("Suis-je en retard ?")
    with page.expect_response("**/v2/route"):
        page.locator("#send").click()
    expect(page.locator("#stats dd").last).to_have_text("+45 min")
    expect(page.locator("#steps .pause")).to_contain_text("Atlas")
    page.locator("#shop").click()
    page.locator("#stay").click()
    expect(page.locator("#advice")).to_contain_text("15:55")
    expect(page.locator("#shop")).to_be_hidden()
    page.locator("#stay").click()
    page.locator("#coffee").click()
    expect(page.locator("#stats dd").first).to_have_text("48 min")
    expect(page.locator("#stats dd").last).to_have_text("+37 min")
    page.locator("#coffee").click()
    expect(page.locator("#stats dd").first).to_have_text("30 min")
    page.locator("#tourTab").click()
    expect(page.locator("#tour canvas")).to_be_visible()
    page.locator("#tour button").last.click()
    expect(page.locator("#tour strong")).to_contain_text("2 / 4")
    page.locator("#access").click()
    page.locator("#content input").last.check()
    page.locator("#content .major").click()
    expect(page.locator("#stats dd").first).to_have_text("36 min")
    page.locator("#move").click()
    page.locator("#content .major").click()
    code = page.locator("#content output").inner_text()
    assert code.isdigit() and len(code) == 6
    page.locator("#content a").click()
    expect(page).to_have_url(URL + "/?kiosk=B02")
    expect(page.locator("#terminal")).to_contain_text("B02")
    page.locator("#resume").click()
    expect(page.locator("#modal")).to_be_visible()
    page.locator("#content input").fill(code)
    page.locator("#content .major").click()
    expect(page.locator("#move")).to_be_visible()  # B02 peut générer un nouveau code pour B03.
    expect(page.locator("#stats dd").first).to_have_text("22 min")
    page.locator("#end").click()
    expect(page.locator("#guide")).to_be_hidden()
    page.locator('[data-flight="RX102"]').click()
    expect(page.locator("#stats dd").last).to_have_text(
        "-5 min"
    )  # Reprise à B02, 21 minutes de trajet.
    expect(page.locator("#coffee")).to_be_hidden()
    page.locator("#question").fill("Mon vol ZZ 999")
    page.locator("#send").click()
    expect(page.locator("#guide")).to_be_hidden()
    expect(page.locator("#reply")).to_contain_text("retrouvé")
    page.locator("#question").fill("Où est ma porte ?")
    page.locator("#send").click()
    expect(page.locator("#reply")).to_contain_text("numéro de vol")
    expect(page.locator("#guide")).to_be_hidden()
    page.locator("#question").fill("Where is the prayer room?")
    page.locator("#send").click()
    expect(page.locator("#destination")).to_have_text("Prayer room")
    page.locator("#question").fill("J’ai perdu mon enfant")
    page.locator("#send").click()
    expect(page.locator("#content")).to_contain_text("B02")
    page.locator("#close").click()
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator('[data-lang="ar"]').click()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#end").click()
    if os.getenv("RIHLA_TEST_CLIPS") == "1":
        page.goto(URL)
        for idx, result in enumerate(["Bonjour", "RX102", "détour"]):
            page.locator("#demo").click()
            page.locator("#clips").click()
            page.locator("#content button").nth(idx).click()
            expect(page.locator("#modal")).to_contain_text(result, timeout=15000)
            page.locator("#close").click()
        page.locator("#end").click()


def exercise_return(browser):
    """Deux profils isolés, aucun partage de cookies ou stockage local."""
    a, b = browser.new_page(), browser.new_page()
    try:
        a.goto(URL)
        # Même si le serveur tarde, la reprise ne doit pas être proposée avant
        # l’arrivée du premier état et la mise en place du tableau de départs.
        b.add_init_script("""
            const initialFetch = window.fetch.bind(window);
            const ready = new Promise(resolve => window.statusReady = resolve);
            window.fetch = async (path, opts) => {
                if (String(path).startsWith('/v2/status?')) await ready;
                return initialFetch(path, opts);
            };
        """)
        b.goto(URL + "/?kiosk=B02")
        expect(b.locator("#resume")).to_be_hidden()
        b.evaluate("statusReady()")
        expect(b.locator("#resume")).to_be_visible()
        a.locator("#access").click()
        for check in a.locator("#content input").all():
            check.check()
        a.locator("#content .major").click()
        a.locator("#question").fill("Où se trouve la porte du vol RX101 ?")
        a.locator("#send").click()
        expect(a.locator("#destination")).to_have_text("Porte A03")
        a.locator("#move").click()
        expect(a.locator("#remember")).not_to_be_checked()
        a.locator("#remember").check()
        a.locator("#content .major").click()
        code = a.locator("#content output").inner_text()
        assert len(code) == 12 and code.isdigit()
        a.locator("#content .major").click()
        for attempt in range(3):
            b.locator("#resume").click()
            b.locator("#content input").fill(code)
            b.locator("#content .major").click()
            if attempt == 2:
                expect(b.locator("#modalNotice")).to_contain_text("invalide")
                expect(b.locator("#guide")).to_be_hidden()
                break
            expect(b.locator("#stats dd").first).to_have_text("22 min")
            for setting in ["large", "contrast", "seated"]:
                assert b.locator("html").evaluate("(el, name) => el.classList.contains(name)", setting)
            b.locator("#end" if attempt == 0 else "#forget").click()
            expect(b.locator("#guide")).to_be_hidden()
            expect(b.locator("#forget")).to_be_hidden()
        print(
            "NourIA • Deux profils, reprise longue, réutilisation et révocation validées."
        )
    finally:
        a.close()
        b.close()


def exercise_films(page):
    """Lire des MP4 locaux, basculer sur le plan et vérifier le repli navigateur."""
    page.set_viewport_size({"width": 1366, "height": 768})
    page.goto(URL)
    page.locator("#question").fill("Comment aller à la zone 1 ?")
    page.locator("#send").click()
    expect(page.locator("#destination")).to_have_text("Zone 1 · Formalités")
    movie = page.locator("#film video")
    # Le plan se dessine avant la flèche temporaire et la vidéo.
    expect(page.locator("#map svg")).to_be_visible()
    expect(page.locator("#map .routeStroke")).to_have_count(1)
    expect(movie).to_have_attribute("src", "/v2/films/b01-zone1-direct.mp4", timeout=13000)
    expect(movie).to_have_js_property("readyState", 4)
    expect(movie).to_have_js_property("paused", False)
    assert movie.evaluate("v => v.muted && v.duration === 17")
    page.locator("#planTab").click()
    expect(movie).to_have_count(0)
    expect(page.locator("#map svg")).to_be_visible()
    page.locator("#filmTab").click()
    expect(movie).to_have_js_property("readyState", 4)
    expect(movie).to_have_js_property("paused", False)
    page.locator("#replay").click()
    assert movie.evaluate("v => v.paused")
    page.locator("#replay").click()
    expect(movie).to_have_count(1)
    page.locator("#access").click()
    page.locator("#content input").last.check()
    page.locator("#content .major").click()
    expect(movie).to_have_attribute("src", "/v2/films/b01-zone1-east.mp4", timeout=13000)
    expect(page.locator("#stats dd").first).to_have_text("14 min")
    expect(page.locator("#seconds")).to_have_text("17 s")
    page.locator("#end").click()
    expect(movie).to_have_count(0)
    page.route("**/v2/films/b01-a03-direct.mp4", lambda route: route.abort())
    try:
        page.locator('[data-flight="RX101"]').click()
        expect(page.locator("#map svg")).to_be_visible()
        expect(page.locator("#error")).to_contain_text("Vidéo indisponible", timeout=14000)
        expect(movie).to_have_count(0)
        page.locator("#end").click()
    finally:
        page.unroute("**/v2/films/b01-a03-direct.mp4")


def admin_exercise(page, token):
    """Exécuté uniquement sur le processus de démo jetable de la recette."""
    page.goto(URL + "/admin/")
    page.locator("#key").fill(token)
    page.locator("#access button").click()
    page.locator('[data-tab="films"]').click()
    expect(page.locator("#filmStatus")).to_contain_text("48 / 48", timeout=20000)
    expect(page.locator("#preview video")).to_have_attribute(
        "src", "/v2/films/b01-zone1-direct.mp4"
    )
    page.locator('[data-tab="campaign"]').click()
    expect(page.locator("#preview video")).to_have_count(0)
    page.locator("#ad").fill("Offre du salon")
    page.locator("#apply button").first.click()
    expect(page.locator("#message")).to_contain_text("appliquée")
    page.goto(URL)
    expect(page.locator("#ad")).to_be_visible()
    page.locator("#demo").click()
    page.locator("#clips").click()
    expect(page.locator("#modal")).to_be_visible()
    page.locator("#close").click()
    page.locator('[data-flight="RX101"]').click()
    expect(page.locator("#guide")).to_be_visible()
    auth = {"Authorization": "Bearer " + token, "X-Rihla": "1"}
    settings = page.request.get(URL + "/v2/admin/overview", headers=auth).json()[
        "settings"
    ]
    # Un exercice prioritaire coupe le guidage et retire l'annonce. Ne pas restaurer l'ancien plan.
    try:
        res = page.request.post(
            URL + "/v2/admin/config", headers=auth, data={**settings, "alert": "paused"}
        )
        assert res.ok
        expect(page.locator("#alert")).to_be_visible(timeout=9500)
        expect(page.locator("#guide")).to_be_hidden()
        expect(page.locator("#ad")).to_be_hidden()
    finally:
        assert page.request.post(
            URL + "/v2/admin/config", headers=auth, data=settings
        ).ok
    expect(page.locator("#normal")).to_be_visible(timeout=9500)
    expect(page.locator("#guide")).to_be_hidden()
    expect(page.locator("#end")).to_be_hidden()
    page.goto(URL + "/admin/")
    page.locator("#key").fill(token)
    page.locator("#access button").click()
    page.locator('[data-tab="campaign"]').click()
    page.locator("#ad").fill("")
    page.locator("#apply button").first.click()
    expect(page.locator("#message")).to_contain_text("appliquée")
    page.locator("#out").click()
    expect(page.locator("#access")).to_be_visible()


def fake_camera(playwright, directory):
    """La vraie API getUserMedia reçoit uniquement le clip synthétique 02."""
    clip = Path(__file__).resolve().parents[1] / "fixtures/videos/02.mp4"
    camera = Path(directory) / "camera.y4m"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-i",
            str(clip),
            "-vf",
            "scale=640:360,fps=10,format=yuv420p",
            str(camera),
        ],
        check=True,
    )
    args = [
        "--use-fake-device-for-media-stream",
        "--use-fake-ui-for-media-stream",
        "--use-file-for-fake-video-capture=" + str(camera),
    ]
    browser = playwright.chromium.launch(
        executable_path=os.getenv("RIHLA_BROWSER"), args=args
    )
    try:
        page = browser.new_page()
        page.goto(URL)
        page.locator("#scan").click()
        expect(page.locator("video.mirror")).to_be_visible()
        expect(page.locator("#content h2")).to_contain_text("RX102", timeout=18000)
        expect(page.locator("video")).to_have_count(0)
        page.locator("#content .major").click()
        expect(page.locator("#destination")).to_have_text("Porte A01")
        expect(page.locator("#stats dd").last).to_have_text("-13 min")  # Départ de B01.
        page.locator("#end").click()
        print("NourIA • Webcam virtuelle et confirmation de billet validées.")
    finally:
        browser.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
        try:
            screen = browser.new_page(viewport={"width": 1366, "height": 768})
            errors = []
            screen.on("pageerror", lambda error: errors.append(error))
            if os.getenv("RIHLA_TEST_ADMIN") == "1":
                admin_exercise(screen, os.environ["RIHLA_ADMIN_TOKEN"])
            if os.getenv("RIHLA_TEST_CLIPS") == "1":
                exercise_films(screen)
            exercise(screen)
            exercise_return(browser)
            assert not errors, errors
            print("NourIA • Recette navigateur réussie.")
        finally:
            browser.close()
        if os.getenv("RIHLA_TEST_CAMERA") == "1":
            with TemporaryDirectory() as folder:
                fake_camera(playwright, folder)
    subprocess.run(
        [sys.executable, "-B", str(Path(__file__).with_name("browser_feed.py"))],
        check=True,
    )
    if os.getenv("RIHLA_TEST_ADMIN") == "1" and os.getenv("RIHLA_TEST_CLIPS") == "1":
        subprocess.run(
            [sys.executable, "-B", str(Path(__file__).with_name("browser_immersive.py"))],
            check=True,
        )
