"""Moteur MediaPipe réel, sans caméra physique. Photos de contrôle sur option."""
import argparse
from base64 import b64encode
from hashlib import sha256
import os
from urllib.request import urlopen
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from browser_directions import demo


SAMPLES = {
    # Ensemble de tests officiel de MediaPipe. Aucun fichier de test dans la livraison.
    "thumb_up": ("5d673c081ab13b8a1812269ff57047066f9c33c07db5f4178089e8cb3fdc0291", "Thumb_Up"),
    "victory": ("84cb8853e3df614e0cb5c93a25e3e2f38ea5e4f92fd428ee7d867ed3479d5764", "Victory"),
    "pointing_up": ("ecf8ca2611d08fa25948a4fc10710af9120e88243a54da6356bacea17ff3e36e", "Pointing_Up"),
    "fist": ("43fa1cabf3f90d574accc9a56986e2ee48638ce59fc65af1846487f73bb2ef24", "Closed_Fist"),
    "right_hands": ("4b5134daa4cb60465535239535f9f74c2842aba3aa5fd30bf04ef5678f93d87f", None),
}


def fixtures():
    for name, (digest, _) in SAMPLES.items():
        with urlopen(f"https://storage.googleapis.com/mediapipe-assets/{name}.jpg", timeout=20) as r:
            image = r.read(1_000_000)
        assert sha256(image).hexdigest() == digest
        yield name, "data:image/jpeg;base64," + b64encode(image).decode()


SETUP = """
async images => {
  const {createSignEngine} = await import('/sign-engine.js');
  const {createSignCommands} = await import('/sign-commands.js');
  const canvas = document.createElement('canvas');
  canvas.width = 640;
  canvas.height = 480;
  const ctx = canvas.getContext("2d");
  const pictures = {};
  for (const [name, url] of Object.entries(images)) {
    const img = new Image();
    img.src = url;
    await img.decode();
    pictures[name] = img;
  }
  let scene, hue = 0;
  const stream = canvas.captureStream(25);
  const paint = setInterval(() => {
    ctx.fillStyle = '#aaa';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = 'hsl(' + hue++ % 360 + ',80%,50%)';
    ctx.fillRect(0, 0, 2, 2);
    if (!scene) return;
    const k = Math.min(canvas.width / scene.width, canvas.height / scene.height);
    const w = k * scene.width, h = k * scene.height;
    ctx.drawImage(scene, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h);
  }, 35);
  const video = document.createElement('video');
  video.muted = video.playsInline = true;
  document.body.append(video);
  video.srcObject = stream;
  await Promise.race([video.play(), new Promise((_, reject) =>
    setTimeout(() => reject(Error('camera')), 8000))]);
  let labels = [], times = [], accepted = null, decoder;
  window.sample = async name => {
    scene = pictures[name];
    const start = performance.now() + 300;
    decoder = undefined;
    times = []; labels = []; accepted = null;
    while ((times.length < 13 || (scene && name !== "right_hands" && !accepted)) &&
           performance.now() < start + 6500) {
      if (window.failure) throw Error(window.failure);
      await new Promise(resolve => setTimeout(resolve, 50));
      if (performance.now() < start) { times = []; labels = []; }
      else decoder ??= createSignCommands();
    }
    const hz = Math.round((times.length - 1) * 10000 / (times.at(-1) - times[0])) / 10;
    return { n: times.length, hz, last: labels.slice(-3), accepted };
  };
  window.start = () => {
    window.ready = false;
    window.stopTracker = createSignEngine(video, {
      onReady() { window.ready = true; },
      onFrame(hands, t) {
        if (hands.some(h => !['Left', 'Right'].includes(h.side) || h.points.length !== 21 ||
          !Number.isFinite(h.score) || h.score < 0 || h.score > 1 ||
          !h.points.every(p => [p.x,p.y,p.z].every(Number.isFinite)))) window.failure = 'landmarks';
        if (times.length && t <= times.at(-1)) window.failure = 'clock';
        times.push(t);
        labels.push(hands.map(h => [h.gesture, Math.round(h.score * 100) / 100]));
        const event = decoder?.sample(hands, t);
        if (event?.accepted) accepted = event.command;
      },
      onError(reason) { window.failure = reason; }
    });
  };
  window.stopAndCheck = async () => {
    stopTracker();
    const n = times.length;
    await new Promise(resolve => setTimeout(resolve, 250));
    return times.length === n && video.srcObject === stream && stream.active && !video.paused;
  };
  window.finish = () => {
    clearInterval(paint);
    stream.getTracks().forEach(t => t.stop());
  };
  // Fermeture avant même la fin du chargement. Aucun rappel tardif.
  createSignEngine(video, {
    onReady() { window.failure = 'late ready'; },
    onFrame() { window.failure = 'late frame'; },
    onError() { window.failure = 'late error'; }
  })();
  start();
}
"""


def exercise(browser, engine, host, images):
    page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: errors.append((r.method, r.url[:80]))
            if r.method != "GET" or not r.url.startswith(host + "/") else None)
    # Conserver les en-têtes CSP, tester ce module sans démarrer le reste de la borne.
    page.route(host + "/", lambda r: r.fulfill(response=r.fetch(), body="<html><body></body></html>"))
    page.goto(host)
    page.evaluate(SETUP, images)
    for attempt in (0, 1):
        if attempt:
            page.evaluate("start()")
        page.wait_for_function("() => window.ready || window.failure", timeout=50000)
        assert page.evaluate("!window.failure"), page.evaluate("window.failure")
        empty = page.evaluate("sample('empty')")
        assert empty["n"] >= 5 and not any(empty["last"]), empty
        print(engine, "fond vide", empty, flush=True)
        for name in images if attempt == 0 else []:
            result = page.evaluate("sample", name)
            print(engine, name, result, flush=True)
            assert result["n"] >= 5
            labels = result["last"]
            target = SAMPLES[name][1]
            if target:
                assert all(len(row) == 1 and row[0][0] == target for row in labels)
                assert result["accepted"] == target
            else:
                assert all(len(row) == 2 for row in labels) and not result["accepted"]
        assert page.evaluate("stopAndCheck()")
    page.evaluate("finish()")
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=["chromium", "webkit", "both"], nargs="?", default="both")
    parser.add_argument("--examples", action="store_true", help="Télécharger cinq photos de test Google en mémoire")
    args = parser.parse_args()
    images = dict(fixtures()) if args.examples else {}
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", OPENAI_API_KEY=""), demo() as host, sync_playwright() as pw:
        for engine in ("chromium", "webkit") if args.engine == "both" else (args.engine,):
            options = ({"executable_path": os.getenv("RIHLA_WEBKIT"),
                        "env": {**os.environ, "LIBGL_ALWAYS_SOFTWARE": "1", "WEBKIT_DISABLE_DMABUF_RENDERER": "1"}}
                       if engine == "webkit" else {"executable_path": os.getenv("RIHLA_BROWSER"),
                                                  "args": ["--enable-unsafe-swiftshader"]})
            with getattr(pw, engine).launch(**options) as browser:
                exercise(browser, engine, host, images)
