"""Parcours mobile sur WebKit avec caméra, paroles et fournisseur simulés."""

import os
from unittest.mock import patch

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

from browser_camera_lifecycle import delayed, personal_focus, realtime_only, recover_permissions
from browser_interactive import (
    demo, exercise_auto, exercise_focus_realtime, exercise_focus_solo, exercise_focus_mask, exercise_focus_group, exercise_key_refused, exercise_near_realtime,
    exercise_languages, exercise_early, exercise_realtime, exercise_silent_track, exercise_confidence, speech,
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


# Une piste audio silencieuse permet de tester les permissions combinées
# avant le premier geste. Le contexte du banc ne doit pas bloquer celui de la borne.
MEDIA_INPUTS = INPUTS + """
    {
      const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
      navigator.mediaDevices.getUserMedia = async ({video, audio}) => {
        const stream = video ? await capture({video}) : new MediaStream();
        if (audio) {
          const context = new AudioContext();
          const track = context.createMediaStreamDestination().stream.getAudioTracks()[0];
          stream.addTrack(track);
          const timer = setInterval(() => {
            if (track.readyState === 'ended') {
              clearInterval(timer);
              context.close();
            }
          }, 250);
        }
        return stream;
      };
    }
"""


def resume_if_needed(button):
    try:
        button.tap(timeout=1000)
    except PlaywrightTimeoutError:
        # Le navigateur peut reprendre l'audio tout seul avant le geste.
        if button.is_visible():
            raise


if __name__ == "__main__":
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", OPENAI_API_KEY=""), demo() as host, \
            sync_playwright() as p, patch.object(speech, "available", return_value=True), \
            p.webkit.launch(executable_path=os.getenv("RIHLA_WEBKIT")) as browser:
        media_cases = (recover_permissions, delayed, realtime_only)
        for test in (*media_cases, personal_focus, exercise_silent_track, exercise_confidence, exercise_focus_solo, exercise_focus_mask, exercise_focus_group, exercise_focus_realtime, exercise_auto, exercise_near_realtime,
                     exercise_key_refused, exercise_realtime, exercise_early, exercise_languages):
            page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                                    has_touch=True, reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.context.add_init_script(MEDIA_INPUTS if test in media_cases else INPUTS)
            page.add_locator_handler(page.locator("#resumeAudio"), resume_if_needed,
                                     no_wait_after=True)
            if test is exercise_focus_realtime:
                # Le téléphone utilise son profil normal, sans paire de micros calibrée.
                test(page, host, paired=False)
            else:
                test(page, host)
            assert not errors, errors
            page.close()
            print("WebKit OK", test.__name__, flush=True)
