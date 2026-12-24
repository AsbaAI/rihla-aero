"""Recette du profil privé avec un micro virtuel et des données fictives."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from browser_directions import demo
from services.terminal import speech


def exercise(page, host):
    # Le navigateur doit livrer un vrai signal PCM mais aucun modèle lourd n'est requis en CI.
    page.add_init_script("""
        window.tracks = [];
        const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        navigator.mediaDevices.getUserMedia = async constraints => {
          const stream = await capture(constraints);
          tracks.push(...stream.getTracks());
          document.body.dataset.tracks = tracks.length;
          return stream;
        };
    """)
    page.goto(host)
    ui = page.locator
    expect(ui("#liveCamera")).to_be_visible()
    expect(ui("#mic")).to_be_visible()
    assert page.evaluate("tracks.length") == 0
    ui("#mic").click()
    expect(ui("#modal #stage")).to_be_visible()
    expect(ui("#followUp")).not_to_be_checked()
    assert page.evaluate("tracks.length") == 0
    ui("#followUp").check()
    with page.expect_response("**/v2/transcribe?lang=fr", timeout=24000) as first:
        ui("#content .major").click()
    assert first.value.ok
    assert page.evaluate("tracks[0].readyState === 'ended'")
    expect(ui("#reply")).to_contain_text("numéro de vol")
    expect(ui("body")).to_have_attribute("data-tracks", "2", timeout=12000)
    expect(ui("#destination")).to_contain_text("A03", timeout=24000)
    assert page.evaluate("tracks.every(t => t.readyState === 'ended')")
    ui("#mic").click()
    expect(ui("#mic")).to_have_accessible_name("Parler à Rihla")
    ui("#mic").click()
    expect(ui("body")).to_have_attribute("data-tracks", "3")
    ui("#mic").click()
    assert page.evaluate("tracks.every(t => t.readyState === 'ended')")
    ui("#question").fill("À quelle heure j’embarque ?")
    ui("#send").click()
    expect(ui("#reply")).to_contain_text("16:45")
    ui("#question").fill("Police, j’ai besoin d’aide")
    ui("#send").click()
    expect(ui("#modal #title")).to_have_text("Police")
    expect(ui("#modal")).to_contain_text("police de l’aéroport")
    expect(ui("#modal")).to_contain_text("sans appel réel")
    expect(ui("#guide")).to_be_hidden()
    ui("#close").click()
    ui("#scan").click()
    expect(ui(".cameraSamples a")).to_have_count(3)
    assert page.evaluate("tracks.length") == 3
    ui("#end").click()
    expect(ui("#cameraPanel")).to_be_hidden()
    expect(ui("#voiceStatus")).to_be_hidden()
    ui("#mic").click()
    expect(ui("#followUp")).not_to_be_checked()


if __name__ == "__main__":
    with TemporaryDirectory() as folder, patch.dict(os.environ, RIHLA_INTERACTIVE="1"):
        wav = Path(folder) / "capture.wav"
        source = Path(__file__).resolve().parents[1] / "apps/terminal/voice/coffee-fr.mp3"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(source), "-ac", "1",
                        "-ar", "48000", "-af", "apad=pad_dur=2", str(wav)], check=True)
        with demo() as host, sync_playwright() as p, patch.object(speech, "available", return_value=True), \
                patch.object(speech, "recognize", side_effect=["Mon vol", "R X cent un"]) as recognize:
            browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"), args=[
                "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                f"--use-file-for-fake-audio-capture={wav}%noloop",
            ])
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                exercise(page, host)
                assert not errors, errors
                assert recognize.call_count == 2
                for call in recognize.call_args_list:
                    data, lang = call.args
                    assert 9600 <= len(data) <= 448000 and any(data) and lang == "fr"
                print("RIHLA • Accord, micro, relance, contexte vol, arrêt et police vérifiés.")
            finally:
                browser.close()
