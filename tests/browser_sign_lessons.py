"""Trois niveaux de réponse aux signes et apprentissage d'un mot par l'équipe."""
import json
import os
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from browser_directions import demo
from browser_signs import ENGINE, INPUTS, capture, resume_if_needed
from services.terminal import speech

# Le même mot fait par une autre personne : amplitude et position différentes.
PERSON = """
  window.person = async (id, language, seed, warp = 0) => {
    const data = await (await fetch("/vendor/signs/" + language + ".json")).json();
    const ref = data.signs.find(sign => sign.id === id), n = k => Math.sin(seed * 9.1 + k * 12.9) * .5;
    const s = .75 + n(1) * .12;
    for (const [i, row] of ref.frames.entries()) frame(row.filter(Boolean).map(points => ({
      points: points.map(([x, y], j) => ({
        x: .5 + (x - .5) * s * ref.width / ref.height * video.videoHeight / video.videoWidth + n(i + j) * .006
          + warp * Math.sin(i / 3 + j),
        y: y * s + .12 + warp * Math.cos(i / 2 + j * 2), z: 0,
      }))
    })));
    hideHands();
  };
  window.failModel = onError;
"""


def run(page, host):
    ui = page.locator
    page.set_default_timeout(7000)
    page.add_init_script(INPUTS)
    page.add_locator_handler(ui("#resumeAudio"), resume_if_needed, no_wait_after=True)
    engine = ENGINE.replace("  window.failModel = onError;\n", PERSON)
    page.route("**/sign-engine.js", lambda route: route.fulfill(content_type="text/javascript", body=engine))
    status = ui("#signStatus")

    page.goto(host + "/?signes=apprendre")
    expect(ui("#localVideo")).to_be_visible(timeout=14000)
    expect(ui("#voiceStatus")).not_to_be_empty()
    ui("#signs").click()
    ui("[data-sign-lang=lsf]").click()
    expect(ui("#signHint")).to_contain_text("apprentissage")
    flight = ui("[data-sign=flights]")
    flight.click()
    expect(status).to_have_attribute("data-state", "signShow")
    # Le geste sert d'exemple pour « Mon vol ». Il vient d'un autre dictionnaire.
    for seed in (1, 2, 3):
        page.evaluate("seed => person('train', 'mosl', seed)", seed)
        expect(flight).to_contain_text(f"{seed}/5")
    page.evaluate("pose('Open_Palm'); hideHands()")
    expect(flight).to_contain_text("3/5")
    capture(page, "lesson")
    with page.expect_download() as download:
        ui("#signExport").click()
    saved = Path(download.value.path()).read_text()
    assert len(json.loads(saved)["signs"]) == 3
    ui("#signForget").click()
    expect(flight).to_contain_text("0/5")
    ui("#signImport").set_input_files({"name": "s.json", "mimeType": "application/json", "buffer": saved.encode()})
    expect(flight).to_contain_text("3/5")

    # En service, sans le mode apprentissage : le mot appris est reconnu.
    page.goto(host)
    expect(ui("#localVideo")).to_be_visible(timeout=14000)
    expect(ui("#voiceStatus")).not_to_be_empty()
    ui("#signs").click()
    ui("[data-sign-lang=lsf]").click()
    expect(status).to_have_attribute("data-state", "signReady")
    expect(ui("#signLesson")).to_be_hidden()
    page.evaluate("person('train', 'mosl', 8)")
    expect(ui("#signChoice")).to_contain_text("Mon vol")
    ui("#signNo").click()
    # Geste approximatif : trois propositions au plus, choix au toucher, confirmation.
    page.evaluate("person('coffee', 'lsf', 5, .035)")
    expect(ui("#signNear")).to_be_visible()
    expect(status).to_have_attribute("data-state", "signNear")
    assert 1 <= ui("#signNear button").count() <= 3
    expect(ui("#signNear button").first).to_contain_text("%")
    expect(ui("#signCheck")).to_be_hidden()
    capture(page, "near")
    ui("#signNear button").first.click()
    expect(ui("#signNear")).to_be_hidden()
    expect(ui("#signCheck")).to_be_visible()
    ui("#signNo").click()
    flight.click()
    ui("#signYes").click()
    expect(ui("#signDialog")).to_be_hidden()
    expect(ui("#flightBoard")).to_be_in_viewport()
    # Une autre langue des signes ne reprend pas ce mot.
    ui("#signs").click()
    ui("[data-sign-lang=asl]").click()
    expect(status).to_have_attribute("data-state", "signReady")
    expect(flight).to_contain_text("À toucher")
    assert page.evaluate("[document.querySelector('#signDialog')].every(el => el.scrollWidth <= el.clientWidth + 2)")


if __name__ == "__main__":
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", RIHLA_AUTO_MEDIA="1", OPENAI_API_KEY=""), \
            demo() as host, sync_playwright() as pw, patch.object(speech, "available", return_value=True):
        from services.main import app

        with patch.object(app.state, "protected", True), \
                pw.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"), args=["--disable-webgl"]) as browser:
            for size in ({"width": 390, "height": 844}, {"width": 1280, "height": 800}):
                context = browser.new_context(viewport=size, has_touch=True, reduced_motion="reduce")
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error, errors=errors: errors.append(str(error)))
                run(page, host)
                assert not errors, errors
                print("sign_lessons", size["width"], "OK", flush=True)
                context.close()
