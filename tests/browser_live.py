"""Parcours local. Utiliser le serveur de démo sur 8765 et installer YuNet pour la caméra."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8765"
# Aucun service vocal externe. Les événements sont commandés par le test.
SPEECH = """
window.lines = [];
window.cancels = 0;
speechSynthesis.cancel = () => cancels++;
speechSynthesis.speak = u => {
  lines.push({text: u.text, lang: u.lang, end: u.onend, boundary: u.onboundary});
  u.onstart();
};
"""


def camera(pw, directory):
    # Photo du kit, fixe et en boucle. Le détecteur et son chronomètre sont réels.
    path = Path(directory) / "face.y4m"
    subprocess.run([
        "ffmpeg", "-loglevel", "error", "-i", str(ROOT / "apps/terminal/portrait/01.webp"),
        "-vf", "crop=480:360:0:0", "-pix_fmt", "yuv420p", str(path)
    ], check=True)
    browser = pw.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"), args=[
        "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
        "--use-file-for-fake-video-capture=" + str(path),
    ])
    try:
        p = browser.new_page(viewport={"width": 1080, "height": 1920})
        p.add_init_script(SPEECH)
        p.goto(URL)
        for cancel in (True, False):
            p.locator("#welcomeCam").click()
            p.locator("#content .major").click(timeout=3000)
            expect(p.locator("#attentionState")).to_contain_text("3 / 4 s", timeout=10000)
            assert p.evaluate("lines.length") == 0
            if cancel:
                p.locator("#welcomeCam").click()
                p.wait_for_timeout(1200)
                assert p.evaluate("lines.length") == 0
        expect(p.locator("#reply")).to_have_text("Bonjour, comment puis-je vous aider ?")
        expect(p.locator(".companion img")).to_have_attribute("data-pose", "02")
        expect(p.locator("#attentionPanel")).to_be_hidden()
        assert p.evaluate("lines.length") == 1
        if os.getenv("RIHLA_CAPTURE"):
            p.screenshot(path=os.environ["RIHLA_CAPTURE"], full_page=True)
        p.evaluate("lines[0].end()")
        expect(p.locator(".companion img")).to_have_attribute("data-pose", "11")
        p.locator("#question").fill("Où est ma porte pour le vol RX101 ?")
        p.locator("#send").click()
        expect(p.locator("#destination")).to_have_text("Porte A03")
        assert p.evaluate("lines.length === 2 && lines[1].text.includes('A03')")
        p.locator("#end").click()
        expect(p.locator(".companion img")).to_have_attribute("data-pose", "01")
        print("YuNet • interruption à 3 s, accueil unique, écoute et RX101")
    finally:
        browser.close()


def exercise(browser):
    p = browser.new_page()
    p.add_init_script(SPEECH)
    errors = []
    p.on("pageerror", lambda e: errors.append(e))
    p.goto(URL)
    face = p.locator(".companion img")
    p.locator("#sound").click()
    # Retenir la première réponse jusqu'à l'affichage de la deuxième.
    pending = []
    p.route("**/v2/route", lambda route: pending.append((route, route.fetch())), times=1)
    p.locator('[data-flight="RX101"]').click()
    expect(face).to_have_attribute("data-pose", "11")
    p.locator('[data-flight="RX102"]').click()
    expect(p.locator("#destination")).to_have_text("Porte A01")
    route, response = pending.pop()
    route.fulfill(response=response)
    p.evaluate("lines[0].end()")
    p.wait_for_timeout(300)
    expect(p.locator("#destination")).to_have_text("Porte A01")
    assert p.evaluate("lines.length === 2 && lines[1].text.includes('A01') && cancels > 0")
    p.keyboard.press("Escape")
    expect(face).to_have_attribute("data-pose", "01")
    p.locator("#back").click()
    for width, height, lang, locale in [(390, 844, "ar", "ar-MA"), (1080, 1920, "en", "en-US"),
                                         (1440, 1000, "fr", "fr-FR")]:
        p.set_viewport_size({"width": width, "height": height})
        p.locator(f'[data-lang="{lang}"]').click()
        p.locator('[data-flight="RX101"]').click()
        expect(p.locator("#destination")).to_contain_text("A03")
        p.locator("#planTab").click()
        expect(face).to_be_visible()
        assert p.evaluate("lines.at(-1).lang") == locale
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        box = p.locator("#map").bounding_box()
        assert face.bounding_box()["y"] >= box["y"] + box["height"]
        assert p.locator("#reply").inner_text() == p.evaluate("lines.at(-1).text")
        p.locator("#back").click()
    p.locator("#end").click()
    p.goto(URL + "/?kiosk=B02")
    p.locator("#sound").click()
    for flight, gate, pose in [("RX101", "A03", "12"), ("RX103", "B04", "13")]:
        p.locator(f'[data-flight="{flight}"]').click()
        expect(p.locator("#destination")).to_contain_text(gate)
        expect(face).to_have_attribute("data-pose", "04")
        p.evaluate("lines.at(-1).boundary({charIndex:lines.at(-1).text.length - 1})")
        expect(face).to_have_attribute("data-pose", pose)
        p.locator("#back").click()
    count = p.evaluate("lines.length")
    p.route("**/v2/route", lambda r: r.fulfill(json={"decision": "BLOCK"}), times=1)
    p.locator('[data-flight="RX101"]').click()
    expect(p.locator("#error")).to_contain_text("personnel")
    expect(p.locator("#guide")).to_be_hidden()
    assert p.evaluate("lines.length") == count
    p.locator("#end").click()
    # Le lecteur utilise ici un film fictif local, sans voix ni animation faciale.
    p.evaluate("""async () => {
      const {createPortrait} = await import('/portrait.js');
      const frame = document.querySelector('.companion');
      window.testPlayer = createPortrait(frame);
      window.playTest = movie => testPlayer.present({
        greeting: true, movie, locale: 'fr-FR', audio: true, text: 'Bonjour'
      });
      lines.length = 0;
      playTest('/clips/01.mp4');
    }""")
    expect(p.locator(".companion video")).to_be_visible()
    assert p.evaluate("lines.length") == 0
    p.evaluate("testPlayer.stop()")
    expect(p.locator(".companion video")).to_have_count(0)
    p.evaluate("playTest('/portrait/absent.mp4')")
    expect(face).to_have_attribute("data-pose", "02")
    assert p.evaluate("lines.length") == 1
    p.evaluate("""() => {
      HTMLMediaElement.prototype.play = () => Promise.reject(new Error('autoplay'));
      playTest('/clips/01.mp4');
    }""")
    expect(p.locator(".companion video")).to_have_count(0)
    assert p.evaluate("lines.length") == 2
    p.emulate_media(reduced_motion="reduce")
    p.evaluate("playTest('/clips/01.mp4')")
    expect(p.locator(".companion video")).to_have_count(0)
    assert p.evaluate("lines.length") == 3
    assert not errors, errors
    print("Portrait • ordre, interruption, langues, formats, vidéo, repli et mouvement réduit")


if __name__ == "__main__":
    with sync_playwright() as pw, TemporaryDirectory() as directory:
        if os.getenv("RIHLA_TEST_FACE") == "1":
            camera(pw, directory)
        browser = pw.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
        try:
            exercise(browser)
        finally:
            browser.close()
