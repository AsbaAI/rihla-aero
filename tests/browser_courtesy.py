"""Pas d’interruption vocale pendant le guidage, politesse ensuite, demande de service et appel à l’aide."""

import os
import json
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from browser_directions import demo
from services.terminal import speech
from services.terminal.runtime import lab


def exercise_courtesy(page, host):
    # Le micro virtuel et la synthèse sont simulés comme dans la recette
    # mains libres. Le dialogue et le guidage passent par le serveur réel.
    from browser_interactive import close_route_prompt, setup

    setup(page)
    page.add_init_script("""
        window.synthetic = true;
        window.answers = [];
        const fetchResponse = window.fetch;
        window.fetch = async (...args) => {
            const r = await fetchResponse(...args);
            if (r.headers.get("content-type")?.includes("ndjson"))
                r.clone().text().then(t => answers.push(t));
            return r;
        };
    """)
    page.emulate_media(reduced_motion="no-preference")
    ui = page.locator
    video = ui("#film video")

    def speak():
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=10000)
        page.evaluate("talk()")

    def read(response):
        if "ndjson" in response.headers["content-type"]:
            page.wait_for_function("() => answers.length > 0", timeout=5000)
            first, last = (json.loads(line) for line in page.evaluate("answers.shift()").splitlines())
            assert last["answer"]["message"].startswith(first["first"])
            return last["answer"]
        return response.json()

    def ask(text):
        ui("#question").fill(text)
        with page.expect_response("**/v2/ask") as answer:
            ui("#send").click()
        assert answer.value.ok
        return read(answer.value)

    settings = lab.settings.model_copy(update={"arrow_seconds": 3, "voice_style": "system"})
    replies = iter(["Mon vol RX101", "Comment allez-vous ?"])
    # Paroles captées pendant le guidage, sans demande adressée à la borne.
    overheard = ""

    def decode(raw, lang, *, partial=False):
        if partial:
            return ""
        return overheard or next(replies)

    with patch.object(lab, "settings", settings), patch.object(
        speech, "recognize", side_effect=decode
    ) as recognize:
        page.goto(host)
        expect(ui("#webNotice")).to_be_visible()
        ui("#mic").click()
        ui("#content .major").click()
        speak()
        expect(ui("#intentTitle")).to_contain_text("RX101")
        ui("#checkYes").click()
        expect(ui("#destination")).to_contain_text("A03")
        count = recognize.call_count
        expect(ui("#map.tracing")).to_be_visible()
        expect(ui("#mic")).to_have_attribute("data-phase", "guiding")
        overheard = "On se retrouve ce soir à la maison"
        page.evaluate("talk()")
        expect(ui("#turnCue")).to_be_visible(timeout=8500)
        expect(ui("#mic")).to_have_attribute("data-phase", "guiding")
        page.evaluate("talk()")
        expect(video).to_have_js_property("paused", False, timeout=8000)
        expect(video).not_to_have_js_property("currentTime", 0)
        start = video.evaluate("""v => {
            window.routeVideo = v;
            v.addEventListener('pause', () => { window.routePaused = true; });
            const card = document.getElementById('checkRequest');
            new MutationObserver(() => {
                if (!card.hidden) window.askedToConfirm = true;
            }).observe(card, { attributeFilter: ['hidden'] });
            return v.currentTime;
        }""")

        # Une parole sans demande reconnue n'interrompt ni la vidéo ni la carte.
        expect(ui("#mic")).to_have_attribute("data-phase", "guiding")
        expect(ui("#voiceStatus")).to_contain_text("Vous pouvez parler")
        page.evaluate("talk()")
        page.wait_for_timeout(1450)
        assert recognize.call_count > count
        assert not page.evaluate("Boolean(window.askedToConfirm || window.routePaused)")
        assert video.evaluate("(v, from) => v === routeVideo && v.currentTime > from", start)
        video.evaluate("v => v.currentTime = v.duration - .4")
        expect(video).to_have_js_property("ended", True)
        # La fin de la vidéo est suivie du remerciement et du QR protégés.
        page.evaluate("talk()")
        close_route_prompt(page)
        page.wait_for_timeout(900)
        overheard = ""
        count = recognize.call_count
        # Après fermeture volontaire du QR, une nouvelle demande est possible.
        with page.expect_response(lambda response: (
            response.url.endswith("/v2/ask") and not response.request.post_data_json.get("preview")
        ), timeout=10000) as answer:
            speak()
        assert answer.value.ok
        greeting = read(answer.value)
        assert greeting["agent"] == "welcome" and greeting["intent"] == "how_are_you", greeting
        expect(ui("#reply")).to_contain_text(greeting["message"])
        expect(ui("#reply")).to_be_in_viewport()
        expect(ui("#checkRequest")).to_be_hidden()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        assert page.evaluate("text => lines.join(' ').includes(text)", greeting["message"])
        expect(video).to_have_js_property("ended", True)
        assert not page.evaluate("Boolean(window.askedToConfirm)")
        assert sum(not c.kwargs.get("partial") for c in recognize.call_args_list[count:]) == 1
        expect(ui("#destination")).to_contain_text("A03")

        # Une pause volontaire doit être respectée elle aussi.
        ui("#replay").click()
        expect(video).to_have_js_property("paused", False)
        expect(ui("#mic")).to_have_attribute("data-phase", "guiding")
        ui("#replay").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        # Une vraie demande arrête la vidéo et propose le nouveau trajet.
        ui("#replay").click()
        expect(video).to_have_js_property("paused", False)
        expect(ui("#mic")).to_have_attribute("data-phase", "guiding")
        overheard = "Où est la pharmacie ?"
        page.wait_for_timeout(400)
        page.evaluate("talk()")
        expect(ui("#intentTitle")).to_contain_text("pharmacie", ignore_case=True, timeout=6000)
        expect(video).to_have_js_property("paused", True)
        overheard = ""
        ui("#checkNo").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=10000)

        ui("#mic").click()
        expect(video).to_have_js_property("paused", True)
        paused = video.evaluate("v => v.currentTime")
        thanks = ask("Merci beaucoup !")
        assert thanks["intent"] == "thanks", thanks
        expect(ui("#reply")).to_contain_text(thanks["message"])
        expect(ui("#reply")).to_be_in_viewport()
        assert video.evaluate("v => v === routeVideo && v.paused")
        assert abs(video.evaluate("v => v.currentTime") - paused) < .1
        expect(ui("#destination")).to_contain_text("A03")

        service = ask("Bonjour, où est la salle de prière, s’il vous plaît ?")
        assert service["poi"] == "poi.prayer", service
        expect(ui("#destination")).to_contain_text("prière")
        alert = ask("Merci, mais j’ai perdu ma fille près des toilettes !")
        assert alert["assist"] == "lost_child", alert
        expect(ui("#modal #title")).to_have_text("Enfant perdu")
        expect(ui("#modal")).to_contain_text("sans appel réel")
        expect(ui("#guide")).to_be_hidden()
        expect(video).to_have_count(0)
        expect(ui("#checkRequest")).to_be_hidden()


if __name__ == "__main__":
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1"), demo() as host, \
            sync_playwright() as p, patch.object(speech, "available", return_value=True):
        browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"), args=["--disable-webgl"])
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            exercise_courtesy(page, host)
            assert not errors, errors
            print("NourIA • Courtoisie vocale, vidéo, demande de service et urgence vérifiées.")
        finally:
            browser.close()
