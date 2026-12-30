"""D'une borne à la suivante : accord, profil, reconnaissance, reprise, effacement."""
import os
from unittest.mock import patch

import numpy as np
from playwright.sync_api import expect, sync_playwright

from browser_camera_lifecycle import ACTOR
from browser_directions import demo
from browser_interactive import api, proximity, speech
from services.vision import visitor

LISTENING = ("data-phase", "listening")


def arrive(page, address):
    page.goto(address)
    resume = page.locator("#resumeAudio")
    page.wait_for_function("() => window.voice")
    if resume.is_visible():
        resume.click()
    else:
        page.mouse.click(10, 10)


def run(browser, host, lab):
    real = visitor.available()
    print("modèle réel" if real else "modèle simulé", flush=True)
    heard = ""
    sent = []

    def recognise(*_, **__):
        return heard

    def opened(kiosk, person="near"):
        page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
        page.add_init_script(ACTOR + f"\nwindow.person = '{person}';")
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda r: sent.append(r.url.split("/v2/")[1]) if "/v2/visitor/" in r.url else None)
        arrive(page, host + "/?kiosk=" + kiosk)
        return page

    def answer(page, text):
        nonlocal heard
        expect(page.locator("#mic")).to_have_attribute(*LISTENING, timeout=12000)
        page.wait_for_timeout(350)
        heard = text
        page.evaluate("talk()")

    errors = []
    look = visitor.Profile((None,) * 4, None, np.zeros(4), np.eye(1, 128, dtype=np.float32)[0])
    with patch.object(speech, "recognize", side_effect=recognise), \
            patch.object(visitor, "available", return_value=True), \
            patch.object(api, "face_available", return_value=True), \
            patch.object(visitor, "enrol", visitor.enrol if real else lambda raw: look), \
            patch.object(visitor, "recognise", visitor.recognise if real else (
                lambda raw, known: (next(iter(known)), "outfit") if known else None)):
        first = opened("B01")
        answer(first, "Où est le café ?")
        expect(first.locator("#intentTitle")).to_contain_text("café", ignore_case=True, timeout=8000)
        answer(first, "oui")
        # Deuxième question, distincte du trajet. Rien n'est envoyé avant le oui.
        expect(first.locator("#intentTitle")).to_contain_text("prochaine borne", timeout=8000)
        expect(first.locator("#checkHint")).to_contain_text("sans photo")
        assert not sent and not lab.visitors
        answer(first, "oui")
        expect(first.locator("#guide")).to_be_visible(timeout=8000)
        expect(first.locator("#visitorText")).to_contain_text("vous reconnaîtra jusqu’à", timeout=9000)
        assert len(lab.visitors) == 1 and sent == ["visitor/save?consent=yes&lang=fr"], sent
        first.close()

        # À la borne 2 : reconnue pendant l'accueil, sans rien redire.
        sent.clear()
        second = opened("B02", "none")
        expect(second.locator("#voiceStatus")).to_contain_text("Micro coupé", timeout=12000)
        assert not sent
        second.evaluate("person = 'near'")
        title = second.locator("#intentTitle")
        expect(title).to_contain_text("Je vous reconnais. À la borne 1", timeout=9000)
        expect(title).to_contain_text("Café")
        answer(second, "oui")
        expect(second.locator("#guide")).to_be_visible(timeout=8000)
        expect(second.locator("#destination")).to_contain_text("Café", ignore_case=True)
        expect(second.locator("#visitorButton")).to_have_text("Effacer")
        second.locator("#visitorButton").click()
        expect(second.locator("#visitorNote")).to_be_hidden()
        assert not lab.visitors
        second.close()

        # Un refus à la borne 1 laisse le trajet partir, sans profil.
        sent.clear()
        first = opened("B01")
        answer(first, "Où est le café ?")
        expect(first.locator("#intentTitle")).to_contain_text("café", ignore_case=True, timeout=8000)
        answer(first, "oui")
        expect(first.locator("#intentTitle")).to_contain_text("prochaine borne", timeout=8000)
        answer(first, "non")
        expect(first.locator("#guide")).to_be_visible(timeout=8000)
        assert not lab.visitors and not sent
        expect(first.locator("#visitorNote")).to_be_hidden()
        first.close()

        # Personne n'est attendu : aucune image ne part de la borne 2.
        second = opened("B02")
        expect(second.locator("#mic")).to_have_attribute(*LISTENING, timeout=12000)
        assert sent == ["visitor/expected?kiosk=B02"], sent

        # « Non » à la borne 2 efface le profil et rend la parole.
        sid = second.request.post(host + "/v2/session", headers={"X-Rihla": "1"}, data={"kiosk": "B01"}).json()["session_id"]
        second.request.post(host + "/v2/route", headers={"X-Rihla": "1"}, data={"session_id": sid, "flight_code": "RX101"})
        second.close()
        profile = look
        if real:
            from test_visitor import photo
            profile = visitor.enrol(photo())
        lab.enrol(sid, "en", profile)
        second = opened("B02")
        title = second.locator("#intentTitle")
        expect(title).to_contain_text("I recognise you. At kiosk 1", timeout=12000)
        expect(title).to_contain_text("RX101")
        second.locator("#checkNo").click()
        expect(second.locator("#reply")).to_contain_text("erased", timeout=6000)
        expect(second.locator("#mic")).to_have_attribute(*LISTENING, timeout=12000)
        assert not lab.visitors
        second.close()

        # Même accueil en Mains libres, avec la caméra de proximité.
        sid = lab.new("B01", "fr")
        lab.sessions[sid].poi = "poi.cafe"
        lab.enrol(sid, "fr", profile)
        zone = "away"
        near = {"zone": "near", "frame": [.4, .4, .2, .2], "mouth": [.25, .625, .5, .25],
                "close": True, "distance": .8, "covered": False}
        with patch.object(proximity, "detect_zone", side_effect=lambda raw, *, framing: zone), \
                patch.dict(os.environ, RIHLA_AUTO_MEDIA="0"):
            second = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            second.add_init_script(ACTOR)
            second.on("pageerror", lambda error: errors.append(str(error)))
            second.goto(host + "/?kiosk=B02")
            second.locator("#handsFree").click()
            expect(second.locator("#content")).to_contain_text("demandé à être reconnu")
            second.locator("#content .major").click()
            second.wait_for_timeout(1200)
            zone = near
            expect(second.locator("#intentTitle")).to_contain_text("Je vous reconnais", timeout=9000)
            second.locator("#checkYes").click()
            expect(second.locator("#guide")).to_be_visible(timeout=8000)
            second.close()
    assert not errors, errors
    print("NourIA • Accord, reconnaissance à la borne suivante, reprise, refus et effacement vérifiés.")


if __name__ == "__main__":
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", RIHLA_AUTO_MEDIA="1", RIHLA_PREVIEW_FOCUS="1",
                    RIHLA_RECOGNITION="1", OPENAI_API_KEY=""), \
            demo() as address, sync_playwright() as pw, patch.object(speech, "available", return_value=True), \
            pw.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"), args=[
                "--use-fake-ui-for-media-stream", "--disable-webgl",
                "--autoplay-policy=no-user-gesture-required"]) as chromium:
        from services.main import app
        from services.terminal.runtime import lab

        with patch.object(app.state, "protected", True):
            run(chromium, address, lab)
