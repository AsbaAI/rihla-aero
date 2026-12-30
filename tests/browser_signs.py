"""Cycle voix → signes → guidage sur deux moteurs, avec pistes instrumentées.
Le moteur MediaPipe lui-même a sa recette dans browser_sign_engine.py.
"""
import os
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from browser_directions import demo
from browser_webkit import MEDIA_INPUTS, resume_if_needed
from services.terminal import api, speech
from services.vision import proximity


INPUTS = MEDIA_INPUTS + """
{
  const open = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  window.calls = [];
  window.tracks = [];
  window.live = kind => tracks.filter(t => t.kind === kind && t.readyState === 'live').length;
  navigator.mediaDevices.getUserMedia = async options => {
    calls.push(!!options.audio);
    if (window.deny) throw Error('denied');
    const stream = await open(options);
    tracks.push(...stream.getTracks());
    if (window.delay) await new Promise(resolve => window.resumeRequest = resolve);
    return stream;
  };
  window.speechCount = 0;
  speechSynthesis.speak = item => {speechCount++; item.onend?.()};
}
"""

HANDS = Path(__file__).with_name("sign-commands.test.mjs").read_text().split("function hand(", 1)[1]
ENGINE = "function hand(" + HANDS.split("for (const name", 1)[0] + """
export function createSignEngine(video, {onFrame, onReady, onError}) {
  window.running = true;
  let time = performance.now();
  const frame = hands => onFrame(hands, time = Math.max(performance.now(), time + 80));
  window.hideHands = () => {for (let i=0; i<10; i++) frame([])};
  window.pose = name => {for (let i=0; i<12; i++) frame([hand(name)])};
  window.motion = async (id, language = 'mosl') => {
    const data = await (await fetch("/vendor/signs/" + language + ".json")).json();
    const ref = data.signs.find(sign => sign.id === id);
    for(const row of ref.frames) frame(row.filter(Boolean).map(points => ({
      points: points.map(([x, y]) => ({
        x: .5 + (x - .5) * .75 * ref.width / ref.height * video.videoHeight / video.videoWidth,
        y: y * .75 + .12, z: 0,
      }))
    })));
    hideHands();
  };
  window.failModel = onError;
  onReady();
  return () => {window.running = false};
}
"""


def capture(page, name):
    if folder := os.getenv("SIGN_SCREENSHOTS"):
        page.screenshot(path=str(Path(folder) / (name + ".png")))


def run(page, host):
    ui = page.locator
    page.set_default_timeout(7000)
    page.add_init_script(INPUTS)
    page.add_locator_handler(ui("#resumeAudio"), resume_if_needed, no_wait_after=True)
    page.route("**/sign-engine.js", lambda route: route.fulfill(content_type="text/javascript", body=ENGINE))
    sent = []
    page.on("request", lambda r: sent.append(r.url) if r.method == "POST" and
            any(key in r.url for key in ("/vision/", "/transcribe", "/realtime")) else None)
    page.goto(host)
    # La mire ne montre personne : la voix attend quelqu'un à un mètre.
    expect(ui("#voiceStatus")).to_contain_text("Micro coupé", timeout=14000)
    assert page.evaluate("live('audio') === 1 && live('video') === 1")
    capture(page, "home")
    ui("#signs").click()
    expect(ui("#signStatus")).to_have_attribute("data-state", "signReady")
    expect(ui("#mic")).to_be_hidden()
    assert page.evaluate("calls.length === 1 && live('audio') === 0 && live('video') === 1")
    start = page.evaluate("speechCount")
    sent.clear()
    capture(page, "signs")
    expect(ui("[data-sign-lang=mosl]")).to_have_attribute("aria-pressed", "true")
    page.evaluate("motion('wc')")
    expect(ui("#signChoice")).to_contain_text("Toilettes")
    expect(ui("#guide")).to_be_hidden()
    # Une proposition dans une langue ne peut pas être validée dans la suivante.
    ui("[data-sign-lang=lsf]").click()
    expect(ui("#signCheck")).to_be_hidden()
    expect(ui("#signStatus")).to_have_attribute("data-state", "signReady")
    expect(ui("#signChoices [data-sign=elevator]")).to_be_visible()
    expect(ui('#signChoices [data-sign="poi.train"]')).to_have_text("Gare")
    expect(ui('#signChoices [data-sign="poi.prayer"]')).to_have_count(0)
    capture(page, "lsf")
    page.evaluate("motion('elevator', 'lsf')")
    expect(ui("#signChoice")).to_contain_text("Ascenseur")
    ui("[data-sign-lang=asl]").click()
    expect(ui("#signCheck")).to_be_hidden()
    expect(ui("#signStatus")).to_have_attribute("data-state", "signReady")
    expect(ui("#signChoices [data-sign=elevator]")).to_have_count(0)
    expect(ui("#signChoices")).to_contain_text("grande vitesse")
    page.evaluate("motion('coffee', 'asl')")
    expect(ui("#signChoice")).to_contain_text("Café")
    expect(ui("#guide")).to_be_hidden()
    assert page.evaluate("calls.length === 1 && live('audio') === 0 && live('video') === 1")
    capture(page, "asl")
    page.evaluate("hideHands(); pose('Thumb_Down'); hideHands()")
    expect(ui("#signCheck")).to_be_hidden()
    ui("#signQuick").click()
    page.evaluate("pose('Victory')")
    expect(ui("#signChoice")).to_contain_text("Toilettes")
    page.evaluate("pose('Thumb_Up')")
    expect(ui("#signCheck")).to_be_visible()
    capture(page, "confirm")
    page.evaluate("hideHands(); pose('Thumb_Up')")
    expect(ui("#destination")).to_contain_text("Toilettes")
    expect(ui("#signDialog")).to_be_hidden()
    expect(ui("#signVideo")).to_have_count(0)
    expect(ui("#signMode")).to_be_visible()
    assert page.evaluate("!running && !live('audio') && !live('video')")
    assert page.evaluate("speechCount") == start and not sent, sent
    capture(page, "walk")
    ui("#back").click()
    expect(ui("#signMode")).to_be_visible()
    expect(ui("#mic")).to_be_hidden()
    ui("#signs").click()
    expect(ui("#signStatus")).to_have_attribute("data-state", "signReady")
    expect(ui("[data-sign-lang=asl]")).to_have_attribute("aria-pressed", "true")
    ui("#signPause").click()
    expect(ui("#signVideo")).to_have_count(0)
    assert page.evaluate("!running && !live('audio') && !live('video')")
    page.evaluate("window.deny = true")
    ui("#signRetry").click()
    expect(ui("#signStatus")).to_have_attribute("data-state", "signDenied")
    ui("[data-sign-lang=lsf]").click()
    expect(ui("#signStatus")).to_have_attribute("data-state", "signDenied")
    ui("[data-sign-lang=asl]").click()
    ui('[data-sign="help"]').click()
    ui("#signYes").click()
    expect(ui("#modal")).to_be_visible()
    ui("#close").click()
    page.evaluate("window.deny = false; window.delay = true")
    ui("#signs").click()
    page.wait_for_function("() => window.resumeRequest !== undefined")
    ui("#signClose").click()
    page.evaluate("resumeRequest(); window.delay = false")
    page.wait_for_function("() => !live('video')")
    ui("#signs").click()
    expect(ui("#signStatus")).to_have_attribute("data-state", "signReady")
    page.evaluate("failModel()")
    expect(ui("#signStatus")).to_have_attribute("data-state", "signFailed")
    assert page.evaluate("!live('audio') && !live('video')")
    ui("#signText").click()
    expect(ui("#question")).to_be_focused()
    ui("#end").click()
    page.route("**/vendor/signs/lsf.json", lambda route: route.fulfill(status=503))
    for lang, width in [("en", 1280), ("es", 375), ("ma", 390), ("ar", 320)]:
        page.set_viewport_size(dict(width=width, height=800))
        if ui("#languageMenu").is_visible():
            ui("#languageMenu").click()
        ui(f"[data-lang={lang}]").click()
        ui("#signs").click()
        expect(ui("#signStatus")).to_have_attribute("data-state", "signReady")
        if lang == "en":
            expect(ui("[data-sign-lang=mosl]")).to_have_attribute("aria-pressed", "true")
            ui("[data-sign-lang=lsf]").click()
            expect(ui("#signStatus")).to_have_attribute("data-state", "signFailed")
            page.evaluate("motion('wc')")
            expect(ui("#signCheck")).to_be_hidden()
            ui("[data-sign=elevator]").click()
            expect(ui("#signCheck")).to_be_visible()
            page.unroute("**/vendor/signs/lsf.json")
        ui("[data-sign-lang=asl]").click()
        expect(ui("#signStatus")).to_have_attribute("data-state", "signReady")
        expect(ui("#signCheck")).to_be_hidden()
        assert page.evaluate("!live('audio') && live('video') === 1")
        capture(page, lang)
        assert page.evaluate("""[document.documentElement, document.querySelector('#signDialog')].every(
          el => el.scrollWidth <= el.clientWidth + 2)"""), lang
        page.keyboard.press("Escape")
        expect(ui("#signDialog")).to_be_hidden()
        assert page.evaluate("!running && !live('audio') && !live('video')")
    assert page.evaluate("calls.filter(Boolean).length === 1"), page.evaluate("calls")
    ui("#exitSigns").click()
    expect(ui("#mic")).to_be_visible()
    assert not page.evaluate("live('audio')")
    ui("#mic").click()
    ui("#content .major").click()
    expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
    ui("#end").click()
    # En mains libres, la caméra d'approche doit cesser d'envoyer des
    # vignettes, y compris si l'utilisateur reste devant la borne.
    with patch.object(api, "face_available", return_value=True), \
            patch.object(proximity, "detect_zone", return_value="near"):
        page.goto(host + "/?view=passenger")
        expect(ui("#voiceStatus")).to_contain_text("Micro coupé", timeout=14000)
        ui("#moreActions").click()
        ui("#handsFree").click()
        ui("#content .major").click()
        expect(ui("#standby")).to_be_visible()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=14000)
        assert page.evaluate("live('audio') === 1 && live('video') === 1")
        ui("#signs").click()
        expect(ui("#signStatus")).to_have_attribute("data-state", "signReady")
        sent.clear()
        page.wait_for_timeout(1150)
        assert not sent and page.evaluate("!live('audio') && live('video') === 1"), sent
        ui('[data-sign="elevator"]').click()
        ui("#signYes").click()
        expect(ui("#modalNotice")).to_contain_text("sans escalier")
        expect(ui("#access")).to_have_attribute("aria-pressed", "true")
        assert page.evaluate("!live('audio') && !live('video')")


if __name__ == "__main__":
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", RIHLA_AUTO_MEDIA="1", OPENAI_API_KEY=""), \
            demo() as host, sync_playwright() as pw, patch.object(speech, "available", return_value=True):
        from services.main import app

        for name in os.getenv("SIGN_BROWSERS", "chromium webkit").split():
            wk = name == "webkit"
            path = os.getenv("RIHLA_WEBKIT" if wk else "RIHLA_BROWSER")
            args = [] if wk else ["--disable-webgl"]
            with patch.object(app.state, "protected", True), \
                    getattr(pw, name).launch(executable_path=path, args=args) as browser:
                page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True, reduced_motion="reduce")
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                try:
                    run(page, host)
                    assert not errors, errors
                    print(name, "signes OK", flush=True)
                except Exception:
                    capture(page, "failure")
                    print(name, errors, flush=True)
                    raise
