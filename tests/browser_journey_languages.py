"""Recette des cinq langues avec navigateur réel, capteurs et fournisseur simulés."""

import argparse
import os
import traceback
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from browser_interactive import demo, exercise_focus_realtime, exercise_journey, exercise_manual_qr, speech
from browser_webkit import INPUTS, resume_if_needed
from journey_cases import CASES


TIMINGS = """
    window.addEventListener("DOMContentLoaded", () => {
        window.journeyPhases = [];
        const guide = document.getElementById("guide");
        new MutationObserver(() => {
            const phase = guide.hidden ? "home" :
                (document.getElementById("routeFinish")?.dataset.phase || "route");
            if (journeyPhases.at(-1)?.[0] !== phase)
                journeyPhases.push([phase, performance.now()]);
        }).observe(guide, {attributes:true, subtree:true, childList:true});
    });
"""


def check_timings(page, manual):
    events = page.evaluate("journeyPhases")
    events = events[next(i for i, (phase, _) in enumerate(events) if phase == "route"):]
    # En ouverture manuelle, la phase interne « thanks » ne contient que
    # l'indicateur de chargement du QR. Seule sa durée visible compte.
    assert [phase for phase, _ in events] == ["route", "thanks", "qr", "home"], events
    times = [t for _, t in events]
    delays = [round(b - a) for a, b in zip(times, times[1:])]
    expected = [8000] if manual else [3000, 2000, 8000]
    for actual, target in zip(delays[-len(expected):], expected):
        assert target - 150 <= actual <= target + 1300, events
    return delays[-len(expected):]


def run(engine, modes, languages):
    webkit = engine == "webkit"
    options = {"executable_path": os.getenv("RIHLA_WEBKIT")} if webkit else {
        "executable_path": os.getenv("RIHLA_BROWSER"),
        "args": ["--disable-webgl", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"],
    }
    failures = []
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", OPENAI_API_KEY=""), demo() as host, \
            patch.object(speech, "available", return_value=True), sync_playwright() as p, \
            getattr(p, engine).launch(**options) as browser:
        for lang in languages:
            for mode in modes:
                page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=webkit,
                                        has_touch=webkit, reduced_motion="reduce")
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                if webkit:
                    page.context.add_init_script(INPUTS)
                    page.add_locator_handler(page.locator("#resumeAudio"), resume_if_needed, no_wait_after=True)
                if mode != "focus":
                    page.add_init_script(TIMINGS)
                try:
                    if mode == "focus":
                        exercise_focus_realtime(page, host, lang=lang, paired=not webkit)
                    elif mode == "manual":
                        exercise_manual_qr(page, host, lang)
                    else:
                        exercise_journey(page, host, lang, automatic=mode == "auto")
                    delays = check_timings(page, mode == "manual") if mode != "focus" else []
                    assert not errors, errors
                    print(engine, lang, mode, "OK", f"{delays} ms" if delays else "", flush=True)
                except Exception:
                    traceback.print_exc()
                    failures.append((lang, mode))
                    print(engine, lang, mode, "ÉCHEC", errors, flush=True)
                finally:
                    page.close()
    if failures:
        raise SystemExit(f"Échecs {engine} {failures}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=["chromium", "webkit"])
    parser.add_argument("--lang", nargs="+", choices=CASES, default=list(CASES))
    modes = ["auto", "fixed", "manual", "focus"]
    parser.add_argument("--mode", nargs="+", choices=modes, default=modes)
    args = parser.parse_args()
    run(args.engine, args.mode, args.lang)
