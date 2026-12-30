"""Guidage en navigateur réel sur un serveur de simulation éphémère."""

from contextlib import contextmanager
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


@contextmanager
def demo(*, tls=None):
    with patch.dict(os.environ, RIHLA_SETTINGS_PATH=":memory:", RIHLA_USB_KIOSK="",
                    RIHLA_LLM_URL="", RIHLA_FIDS_URL="",
                    # Question supplémentaire, vérifiée par browser_visitor.py seulement.
                    RIHLA_RECOGNITION=os.getenv("RIHLA_RECOGNITION", "0")), socket.socket() as sock:
        from services.main import app

        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False, **(tls or {})))
        runner = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        runner.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            scheme = "https" if tls else "http"
            yield f"{scheme}://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            runner.join(6)


def check_side(page, side):
    cue = page.locator("#turnCue")
    expect(cue).to_be_visible(timeout=7500)
    expect(cue).to_have_attribute("data-turn", side)
    expect(cue.locator("#stage")).to_have_attribute("data-pose", side)
    assert cue.evaluate("""(cue, side) => {
        const arrow = cue.querySelector('.turnArrow').getBoundingClientRect();
        const avatar = cue.querySelector('#stage').getBoundingClientRect();
        return side === 'left' ? arrow.right <= avatar.left : arrow.left >= avatar.right;
    }""", side)


def check_autoclose(page, count):
    page.wait_for_function("n => cueDurations.length >= n", arg=count, timeout=5000)
    elapsed = page.evaluate("cueDurations.at(-1)")
    assert 2850 <= elapsed < 3900, elapsed
    expect(page.locator("#turnCue")).to_be_hidden()
    expect(page.locator("#stageSlot #stage")).to_have_count(1)


def check_floor(page, selector):
    # Échantillonner le sol, indépendamment du personnage, de la résolution
    # du canevas et de la présence de la grande flèche temporaire à l'écran.
    assert page.locator(selector).evaluate("""canvas => {
        const {width, height} = canvas;
        const start = Math.floor(height * .6);
        const pixels = canvas.getContext("2d").getImageData(0, start, width, height - start).data;
        let red = 0;
        for (let i = 0; i < pixels.length; i += 4) {
            if (pixels[i] > 185 && pixels[i+1] < 45 && pixels[i+2] < 65) red++;
        }
        return red > width * height * .003;
    }""")


def check_narration(page):
    # Avancer l'horloge des films, sans attendre 12 secondes par scénario.
    # Le texte envoyé à la synthèse doit toujours être celui affiché.
    samples = page.evaluate("""async () => {
        const {filmCues} = await import('/tour/tour.js');
        const {showDirections} = await import('/directions.js');
        const row = document.createElement('li');
        document.querySelector('#steps').append(row);
        const run = (lang, to, turn, simulated = true) => {
            const steps = [{from:'node.b01', to, turn}];
            const speech = [];
            const ui = showDirections(steps, lang, () => 'Test', text => {
                if (text !== document.querySelector('#guidanceText').textContent)
                    throw Error('Décalage voix / image');
                speech.push(text);
            }, () => {});
            const cue = filmCues(steps, (i, dir, play, shot) => ui(i, dir, play, false, shot),
                                 null, lang, simulated);
            cue(.1, false);
            if (speech.length) throw Error('Annonce pendant la pause');
            for (const t of [.2, .4, 6, 8, 10.1]) cue(t, true);
            return speech;
        };
        const result = ['fr', 'en', 'es', 'ar', 'ma'].map(lang => [
            run(lang, 'node.central', 'straight'), run(lang, 'poi.help', 'straight'),
            run(lang, 'poi.prayer', 'left'), run(lang, 'poi.wc', 'right'),
            run(lang, 'node.central', 'straight', false)
        ]);
        row.remove();
        document.querySelector('#wayfinding').hidden = true;
        return result;
    }""")
    for (craft, cross, left, right, plain), (shop, pharmacy, turn_left, turn_right, after) in zip(samples, [
        ("Bab Fès", "pharmacie", "à gauche", "à droite", "Continuez"),
        ("Bab Fès", "pharmacy", "turn left", "turn right", "Keep going"),
        ("Bab Fès", "farmacia", "a la izquierda", "a la derecha", "Continúa"),
        ("باب فاس", "الصيدلية", "يساراً", "يميناً", "تابع السير"),
        ("باب فاس", "الفرماسيان", "على اليسر", "على الليمن", "كمّل"),
    ], strict=True):
        assert len(craft) == len(cross) == len(plain) == 2  # un départ et une arrivée
        assert len(left) == len(right) == 3  # et un rappel en sortie de virage
        assert shop in craft[0] and pharmacy in cross[0]
        assert turn_left in left[0] and turn_right in right[0]
        assert after in left[1] == right[1]
        assert shop not in plain[0] and 'Test' in plain[0]
    assert 'Information' in samples[0][1][0]


def exercise(page, url):
    from services.terminal.runtime import lab
    lab.configure(lab.settings.model_copy(update={"voice_style": "male"}))
    # Une synthèse sans événement de fin simule une longue annonce.
    page.add_init_script("""
        window.spoken = [];
        window.clips = [];
        const NativeAudio = window.Audio;
        window.Audio = function (src) {
            const clip = new NativeAudio(src);
            clip.addEventListener('playing', () => {
                clips.push(src);
                if (src === '/voice/left-fr.mp3') {
                    document.body.dataset.left = String(clips.filter(value=>value === src).length);
                    clip.addEventListener("ended", () => {
                        window.leftFinishedWithCue = !document.querySelector("#turnCue").hidden;
                    });
                }
            });
            return clip;
        };
        speechSynthesis.speak = item => {
            window.currentLine = item;
            spoken.push(item.text);
        };
    """)
    page.goto(url)
    check_narration(page)
    page.evaluate("""() => {
        const cue = document.querySelector("#turnCue");
        window.cueDurations = [];
        let start;
        new MutationObserver(() => {
            if (!cue.hidden) start = performance.now();
            else if (start != null) {
                cueDurations.push(performance.now() - start);
                start = null;
            }
        }).observe(cue, {attributes: true, attributeFilter: ["hidden"]});
    }""")
    assert page.evaluate("""async () => {
        const {orientPlan} = await import('/arrow.js');
        return [0,90,180,270].map(deg => {
            const plan = {video:{},steps:[{turn:'straight'},{turn:'right'}]};
            orientPlan(plan,deg);
            return [...plan.steps.map(s=>s.turn),!!plan.video];
        });
    }""") == [[turn, "right", turn == "straight"]
              for turn in ("straight", "left", "backTurn", "right")]
    page.locator("#access").click()
    page.get_by_role("checkbox", name="Parler plus lentement").check()
    page.locator("#content .major").click()
    page.locator("#sound").click()
    page.evaluate("spoken.length = 0")
    page.locator("#services").click()
    expect(page.locator("#modal #stage")).to_be_visible()
    page.locator("#content button").filter(has_text="prière").click()
    cue = page.locator("#turnCue")
    expect(page.locator("#map.tracing .routeStroke")).to_be_visible()
    expect(cue).to_be_hidden()
    expect(page.locator("#firstStep")).to_contain_text("gauche")
    check_side(page, "left")
    expect(cue.locator(".turnName")).to_have_text("À gauche")
    assert cue.evaluate("""el => {
        const animation = el.getAnimations().find(a => a.animationName === "cueExit");
        if (!animation) return false;
        const frames = animation.effect.getKeyframes();
        return animation.effect.getTiming().duration === 3000 &&
               frames.at(-1).opacity === "0" && frames.at(-2).offset === .92;
    }""")
    assert page.evaluate("spoken.length") == 1
    # L’introduction ne libère jamais la synthèse. La flèche doit quand
    # même disparaître, et le rappel vocal en attente est annulé.
    check_autoclose(page, 1)
    expect(page.locator("#film video")).to_have_attribute(
        "src", "/v2/films/b01-prayer-direct.mp4", timeout=8000
    )
    page.evaluate("currentLine.onend()")
    assert not page.evaluate("clips.includes('/voice/left-fr.mp3')")
    expect(page.locator("#seconds")).to_have_text("12 s")
    walker = page.locator("#film .walker")
    expect(walker).to_be_visible()
    expect(walker).to_have_attribute("data-turn", "left")
    prayer = page.locator("#film video")
    # La fin de l'introduction libère la première consigne du film. Le
    # rappel ne doit plus se déclencher après la pause ou au cours du saut.
    expect(page.locator("#guidanceText")).to_contain_text("Au Café Atlas, tournez à gauche")
    page.wait_for_function("() => spoken.at(-1) === document.querySelector('#guidanceText').textContent")
    prayer.evaluate("v => { v.pause(); v.currentTime = 11.99; }")
    expect(walker).to_have_attribute("data-tile", "159")
    check_floor(page, "#film canvas.tourView")
    expect(page.locator("#guidanceText")).to_contain_text("Taqabbal Allah")
    expect(page.locator("#stageSlot #stage")).to_have_count(1)
    page.locator("#repeatTurn").click()
    check_side(page, "left")
    expect(page.locator("body")).to_have_attribute("data-left", "1")
    assert page.evaluate("spoken.length") == 2
    # La voix ralentie termine son annonce après la disparition du geste.
    check_autoclose(page, 2)
    expect(page.locator("#film video")).to_be_visible()
    page.wait_for_function("() => window.leftFinishedWithCue === false", timeout=5000)
    page.locator("#repeatTurn").click()
    check_side(page, "left")
    page.keyboard.press("Escape")
    expect(cue).to_be_hidden()
    page.locator("#end").click()

    # En arabe, la droite reste la droite. Aucun mouvement automatique si
    # l'appareil demande la réduction des animations. La reprise reste possible.
    page.emulate_media(reduced_motion="reduce")
    page.set_viewport_size({"width": 420, "height": 820})
    page.locator('[data-lang="ar"]').click()
    page.locator("#services").click()
    page.locator("#content button").filter(has_text="المراحيض").click()
    expect(page.locator("#map:not(.tracing) svg")).to_be_visible()
    expect(page.locator("#film video")).to_have_count(0)
    page.locator("#repeatTurn").click()
    check_side(page, "right")
    expect(cue.locator(".turnArrow")).to_have_css("animation-name", "none")
    check_autoclose(page, 4)
    expect(page.locator("#film video")).to_have_count(0)
    page.locator("#repeatTurn").click()
    check_side(page, "right")
    cue.locator(".turnSkip").click()
    expect(cue).to_be_hidden()
    expect(page.locator("#map svg")).to_be_visible()
    page.locator("#filmTab").click()
    expect(walker).to_be_visible()
    expect(walker).to_have_attribute("data-turn", "right")
    expect(walker).to_have_attribute("data-tile", "40")
    page.locator("#film video").evaluate("v => { v.pause(); v.currentTime = 3.1; }")
    expect(walker).to_have_attribute("data-tile", "40")
    page.locator("#tourTab").click()
    expect(walker).to_have_count(0)
    expect(page.locator("#tour .walker")).to_be_visible()
    expect(page.locator("#tour .walker")).to_have_attribute("data-turn", "right")
    # Agrandir occupe l'écran sans déborder, Échap revient à l'étape en cours.
    before = page.locator("#tour .tourScene").bounding_box()
    page.locator("#wideView").click()
    page.wait_for_timeout(300)
    after = page.locator("#tour .tourScene").bounding_box()
    assert after["width"] * after["height"] > before["width"] * before["height"], (before, after)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(page.locator("#ask")).to_be_in_viewport()
    page.keyboard.press("Escape")
    expect(page.locator("body")).not_to_have_attribute("data-wide", "")
    expect(page.locator("#tour .walker")).to_have_attribute("data-turn", "right")
    check_floor(page, "#tour canvas")
    assert page.evaluate("""() => performance.getEntriesByType('resource')
        .some(r => r.name.endsWith('/tour/cmn/11-services.webp') && r.decodedBodySize > 0)""")
    page.locator("#end").click()
    expect(page.locator(".walkLayer")).to_have_count(0)

    # Une annulation pendant le tracé ne peut pas réveiller l'ancien trajet.
    page.emulate_media(reduced_motion="no-preference")
    page.locator('[data-lang="fr"]').click()
    page.locator("#services").click()
    page.locator("#content button").filter(has_text="Toilettes").click()
    expect(page.locator("#map.tracing .routeStroke")).to_be_visible()
    page.locator("#end").click()
    page.wait_for_timeout(4400)
    expect(cue).to_be_hidden()
    expect(page.locator("#stageSlot #stage")).to_be_visible()
    expect(page.locator("#film video")).to_have_count(0)

    from services.terminal.schemas import Settings

    # Un nouveau calcul sans changement garde la position et respecte la pause.
    page.set_viewport_size({"width": 1366, "height": 768})
    page.locator('[data-flight="RX101"]').click()
    expect(page.locator("#seconds")).to_have_text("27 s")
    page.locator("#filmTab").click()
    movie = page.locator("#film video")
    expect(movie).to_have_js_property("readyState", 4)
    page.locator("#replay").click()
    movie.evaluate("v => v.currentTime = 13")
    expect(movie).to_have_js_property("paused", True)
    expect(page.locator("#guideAvatar #stage .portrait")).to_be_visible()
    expect(page.locator("#guideAvatar #stage")).to_be_in_viewport()
    expect(page.locator("#film canvas.tourView")).to_be_visible()
    expect(page.locator("#stepCount")).to_have_text("3 / 4")
    check_floor(page, "#film canvas.tourView")
    expect(page.locator("#wayfinding")).to_have_attribute("data-turn", "left")
    expect(page.locator("#guidanceText")).to_contain_text("Galerie A")
    expect(page.locator("#steps [aria-current=step]")).to_contain_text("Galerie A")
    expect(page.locator("#ask")).to_be_in_viewport()
    assert page.locator("#film").bounding_box()["width"] >= 1366 * .7
    expect(walker).to_be_visible()
    expect(walker).to_have_attribute("data-turn", "left")
    paused_tile = walker.get_attribute("data-tile")
    left = walker.bounding_box()["x"]
    page.wait_for_timeout(150)
    expect(walker).to_have_attribute("data-tile", paused_tile)
    movie.evaluate("v => v.currentTime = 14.5")
    expect(walker).not_to_have_attribute("data-tile", paused_tile)
    assert walker.bounding_box()["x"] < left
    movie.evaluate("v => v.currentTime = 17")
    expect(page.locator("#wayfinding")).to_have_attribute("data-turn", "straight")
    expect(page.locator("#guidanceText")).to_contain_text("Continuez tout droit")
    expect(walker).to_have_attribute("data-turn", "straight")
    movie.evaluate("v => v.currentTime = 26")
    expect(page.locator("#wayfinding")).to_have_attribute("data-turn", "arrival")
    expect(page.locator("#guidanceText")).to_contain_text("Bonne chance")
    expect(walker).to_have_attribute("data-turn", "arrival")
    movie.evaluate("v => v.currentTime = 13")
    expect(page.locator("#wayfinding")).to_have_attribute("data-turn", "left")
    for size, paused in [(110, True), (115, False)]:
        with page.expect_response("**/v2/route", timeout=10000):
            lab.configure(Settings(arrow_size=size))
        expect(movie).to_have_js_property("readyState", 4)
        expect(movie).to_have_js_property("paused", paused)
        assert movie.evaluate("v => v.currentTime >= 12.9")
        if paused:
            page.locator("#replay").click()
            expect(movie).to_have_js_property("paused", False)
    # Une visite 3D mise en pause garde aussi son image après actualisation.
    page.locator("#tourTab").click()
    play = page.locator("#tour button").nth(1)
    expect(play).to_have_text("Pause")
    page.wait_for_timeout(950)
    play.click()
    expect(play).to_have_text("Lecture")
    tile = page.locator("#tour .walker").get_attribute("data-tile")
    with page.expect_response("**/v2/route", timeout=10000):
        lab.configure(Settings(arrow_size=120))
    expect(play).to_have_text("Lecture")
    expect(page.locator("#tour .walker")).to_have_attribute("data-tile", tile)
    page.wait_for_timeout(350)
    expect(page.locator("#tour .walker")).to_have_attribute("data-tile", tile)
    page.locator("#filmTab").click()
    expect(movie).to_have_js_property("readyState", 4)
    # Une déviation, en revanche, révoque l'ancienne vue et sa position.
    with page.expect_response("**/v2/route", timeout=10000):
        lab.configure(Settings(force_busy=True))
    expect(movie).to_have_count(0)
    expect(page.locator("#firstStep")).to_contain_text("À droite")
    page.locator("#filmTab").click()
    expect(movie).to_have_attribute("src", "/v2/films/b01-a03-east.mp4")
    expect(movie).to_have_js_property("readyState", 4)
    assert movie.evaluate("v => v.currentTime < 5")
    expect(walker).to_have_attribute("data-turn", "right")
    expect(walker).to_be_visible()
    expect(walker).not_to_have_attribute("data-tile", walker.get_attribute("data-tile"))
    page.locator("#planTab").click()
    expect(page.locator(".walkLayer")).to_have_count(0)
    page.locator("#end").click()

    # Même destination, première direction différente sur chaque borne.
    # Aucun film à panneau fixe ne doit contredire l'orientation corrigée.
    lab.configure(Settings(orientation={"B01": 90, "B02": 180}, arrow_seconds=0, arrow_size=125))
    for kiosk, turn in (("B01", "left"), ("B02", "backTurn")):
        page.goto(url + "/?kiosk=" + kiosk)
        page.locator("#services").click()
        page.locator("#content button").filter(has_text="Information").click()
        expect(page.locator("#firstTurn")).to_have_attribute("data-turn", turn)
        expect(page.locator("#filmTab")).to_be_hidden()
        expect(page.locator("#map:not(.tracing) svg")).to_be_visible()
        if turn == "backTurn":
            expect(page.locator("#tourTab")).to_be_hidden()
        page.locator("#repeatTurn").click()
        expect(cue).to_be_visible()
        expect(cue).to_have_attribute("data-turn", turn)
        expect(cue).to_have_css("--arrow-scale", "1.25")
        page.keyboard.press("Escape")
        page.locator("#end").click()


if __name__ == "__main__":
    with demo() as host, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
        try:
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(error))
            exercise(page, host)
            assert not errors, errors
            print("NourIA • Orientation, départ, vidéo, réécoute, arabe et arrêt vérifiés.")
        finally:
            browser.close()
