"""Parcours mobile sur WebKit avec caméra, paroles et fournisseur simulés."""

import os
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from browser_interactive import (
    demo, exercise_auto, exercise_key_refused, exercise_near_realtime,
    exercise_languages, exercise_early, exercise_realtime, speech,
)


# Sur WebKit les objets natifs peuvent perdre les méthodes surchargées.
# Remplacer uniquement les entrées du banc. Le lecteur vidéo, les pistes,
# le traitement Web Audio et les temporisateurs restent ceux du navigateur.
INPUTS = """
    Object.defineProperty(window, "speechSynthesis", {
      value: {cancel(){}, getVoices:()=>[], speak(item){item.onend?.();}}
    });
    Object.defineProperty(navigator, "mediaDevices", {value: {
      async getUserMedia({video, audio}) {
        if (!video || audio) throw Error("Entrée inattendue");
        const canvas = document.createElement("canvas");
        canvas.width = 480;
        canvas.height = 270;
        const stream = canvas.captureStream(10);
        const ctx = canvas.getContext("2d");
        const tick = setInterval(() => {
          if (!stream.active) return clearInterval(tick);
          ctx.fillRect(0, 0, 480, 270);
        }, 100);
        return stream;
      }
    }});
"""


if __name__ == "__main__":
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", OPENAI_API_KEY=""), demo() as host, \
            sync_playwright() as p, patch.object(speech, "available", return_value=True), \
            p.webkit.launch(executable_path=os.getenv("RIHLA_WEBKIT")) as browser:
        for test in (exercise_auto, exercise_near_realtime, exercise_key_refused, exercise_realtime, exercise_early, exercise_languages):
            page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                                    has_touch=True, reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.context.add_init_script(INPUTS)
            page.add_locator_handler(page.locator("#resumeAudio"), lambda button: button.tap(),
                                     no_wait_after=True)
            test(page, host)
            assert not errors, errors
            page.close()
            print("WebKit OK", test.__name__, flush=True)
