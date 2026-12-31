"""Recette mains libres avec capture PCM, caméra virtuelle et détection contrôlée."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from browser_directions import demo
from journey_cases import CASES
from services.terminal import api, speech
from services.vision import proximity


# Le carré central (240 × 240) commence en (120, 15). Dans le visage de 48 × 48,
# la zone des lèvres correspond à x=228…252 et y=141…153.
FRONT = {"frame": [.4, .4, .2, .2], "mouth": [.25, .625, .5, .25], "close": True, "covered": False}
FOCUS = {"zone": "focus", "side": None, **FRONT, "candidates": [FRONT]}


def setup(page):
    page.add_init_script("""
        window.tracks = [];
        window.lines = [];
        speechSynthesis.speak = item => {
            lines.push(item.text);
            if (item.text.includes("reformuler")) document.body.dataset.correction = "true";
            setTimeout(() => item.onend?.(), item.text.startsWith("Bonjour") ? 850 : 100);
        };
        // Les tests exercent toujours la voie PCM, même sur une machine
        // qui possède un pack de dictée local.
        window.SpeechRecognition = window.webkitSpeechRecognition = undefined;
        const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        navigator.mediaDevices.getUserMedia = async constraints => {
          let stream;
          if (window.synthetic && constraints.video) {
            // Des images régulières même si la capture virtuelle de Chromium
            // partage ses ressources avec un autre navigateur du banc.
            const frame = document.createElement('canvas');
            frame.width = 480;
            frame.height = 270;
            const ctx = frame.getContext('2d');
            stream = frame.captureStream(window.crowd ? 20 : 10);
            const camera = stream.getVideoTracks()[0];
            const loop = setInterval(() => {
              if (camera.readyState === 'ended') return clearInterval(loop);
              if (window.crowd) {
                ctx.fillStyle = "#999";
                ctx.fillRect(0, 0, frame.width, frame.height);
                ctx.fillStyle = "#111";
                const moving = Math.floor(performance.now() / 180) % 2;
                if (!window.solo) {
                  ctx.fillRect(154, 142, 20, moving ? 10 : 2);
                  ctx.fillRect(306, 142, 20, moving ? 2 : 10);
                }
                const height = window.silentOpening || window.lipHeight?.() || 2;
                ctx.fillRect(230, 148 - Math.floor(height / 2), 20, height);
                if (window.neighbor) {
                  const second = window.neighbor === "talking" ? height : 2;
                  ctx.fillRect(177, 148 - Math.floor(second / 2), 20, second);
                }
                window.lastHeight = height;
                return;
              }
              ctx.fillStyle = 'hsl(' + Date.now() % 360 + ', 60%, 60%)';
              ctx.fillRect(0, 0, frame.width, frame.height);
            }, window.crowd ? 45 : 90);
          } else if (window.synthetic && constraints.audio) {
            window.audioInput = new AudioContext();
            await audioInput.resume();
            window.dest = audioInput.createMediaStreamDestination();
            stream = dest.stream;
            const wav = await fetch(window.testVoiceClip || '/voice/coffee-fr.mp3').then(r=>r.arrayBuffer());
            const sample = await audioInput.decodeAudioData(wav);
            window.talk = (front = false) => {
              const clip = audioInput.createBufferSource();
              clip.buffer = sample;
              clip.connect(dest);
              const start = audioInput.currentTime;
              // Adapter l'ouverture de la bouche à l'énergie du même extrait
              // de voix par tranches de 50 ms, sur l'horloge de lecture.
              window.lipHeight = front ? () => {
                const dt = audioInput.currentTime - start;
                if (dt >= .7) return 2;
                const data = sample.getChannelData(0), n = Math.round(sample.sampleRate * .05);
                const begin = Math.round((.4 + Math.floor(dt / .05) * .05) * sample.sampleRate);
                let sum = 0;
                for (let i = begin; i < begin+n; i++) sum += data[i] ** 2;
                return 2 + Math.min(10, Math.round(60 * Math.sqrt(sum / n)));
              } : null;
              clip.start(start, .4, .7);
            };
          } else stream = await capture(constraints);
          tracks.push(...stream.getTracks());
          return stream;
        };
    """)


def close_route_prompt(page, *, live=False):
    """Un geste volontaire permet de redemander sans attendre l'accueil."""
    mic = page.locator("#mic")
    expect(mic).to_have_attribute("data-phase", "guiding")
    if live:
        page.evaluate("emit('output_audio_buffer.stopped',{response_id:'test'})")
        expect(page.locator("#routeFinish")).to_have_attribute("data-phase", "thanks", timeout=7000)
        page.evaluate("emit('output_audio_buffer.stopped',{response_id:'test'})")
    expect(page.locator("#routeFinish img")).to_be_visible(timeout=9000)
    expect(mic).to_have_attribute("data-phase", "guiding")
    if live:
        assert page.evaluate("!micTrack.enabled && micTrack.readyState === 'live'")
        page.evaluate("emit('output_audio_buffer.stopped',{response_id:'test'})")
    page.locator("#hideRouteQr").click()
    expect(mic).to_have_attribute("data-phase", "listening")


def exercise(page, host):
    # Une vraie prise AudioWorklet lit une phrase préenregistrée puis du silence.
    setup(page)
    page.goto(host)
    ui = page.locator
    expect(ui("#liveCamera")).to_be_visible()
    expect(ui("#mic")).to_be_visible()
    assert page.evaluate("tracks.length") == 0
    ui("#mic").click()
    expect(ui("#modal #stage")).to_be_visible()
    expect(ui("#followUp")).to_be_checked()
    assert page.evaluate("tracks.length") == 0
    with page.expect_response("**/v2/transcribe?lang=fr&preview=1&language_mode=auto", timeout=24000) as first:
        ui("#content .major").click()
    assert first.value.ok
    assert first.value.json()["preview"]["flight_code"] == "RX101"
    expect(ui("#intentTitle")).to_contain_text("RX101")
    expect(ui("#voiceClock")).to_be_visible()
    expect(ui("#guide")).to_be_hidden()
    page.wait_for_timeout(2200)
    expect(ui("#guide")).to_be_hidden()
    expect(ui("#destination")).to_contain_text("A03", timeout=7000)
    close_route_prompt(page)
    assert page.evaluate("tracks.length === 1 && tracks[0].enabled")
    ui("#mic").click()
    expect(ui("#mic")).to_have_accessible_name("Parler à NourIA")
    assert page.evaluate("tracks[0].readyState === 'ended'")
    ui("#mic").click()
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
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
    assert page.evaluate("tracks.length") == 2
    ui("#end").click()
    expect(ui("#cameraPanel")).to_be_hidden()
    expect(ui("#voiceStatus")).to_be_hidden()


def exercise_noisy(page, host, *, constant=False):
    """Un son persistant ne doit pas obliger à attendre dix secondes."""
    setup(page)
    if not constant:
        # Tester le repli quand le module est indisponible. Le VAD neuronal
        # peut couper une sinusoïde avant la seconde prévisualisation.
        page.route("**/vendor/audio/rnnoise.wasm", lambda route: route.abort())
    page.add_init_script("window.synthetic = true")
    ui = page.locator
    samples = []

    def decode(raw, lang, *, partial=False):
        samples.append((partial, len(raw) / 32000))
        # La fin d'une correction doit primer sur les deux aperçus.
        return "les toilettes" if partial else "la salle de prière"

    with patch.object(speech, "recognize", side_effect=decode):
        page.goto(host)
        ui("#mic").click()
        ui("#content .major").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        # Laisser la mesure d'ambiance s'établir avant la première syllabe.
        page.wait_for_timeout(350)
        page.evaluate("""async constant => {
            await audioInput.resume();
            window.tone = audioInput.createOscillator();
            tone.frequency.value = 450;
            const volume = audioInput.createGain();
            // Avec RNNoise, la tonalité est le bruit de fond, pas le passager.
            // Superposer une vraie voix puis laisser le fond seul après la phrase.
            // Le repli sans RNNoise garde le signal modulé sur deux aperçus.
            volume.gain.value = .07;
            const pulse = audioInput.createOscillator(), depth = audioInput.createGain();
            pulse.frequency.value = 5;
            depth.gain.value = constant ? 0 : .04;
            pulse.connect(depth).connect(volume.gain);
            pulse.start();
            tone.connect(volume).connect(dest);
            window.startedTone = performance.now();
            tone.start();
            if (constant) talk();
        }""", constant)
        expect(ui("#intentTitle")).to_contain_text("prière", timeout=7000)
        elapsed = page.evaluate("tone.stop(); Math.round(performance.now() - startedTone)")
        print("Fond continu, durée avant reformulation (ms)", elapsed, samples, flush=True)
        if constant:
            # Le bruit continue après la voix. Le résultat final doit primer,
            # même si le filtre a permis de conclure dès le premier aperçu.
            assert elapsed < 6800 and samples and not samples[-1][0]
            assert all(part for part, _ in samples[:-1])
        else:
            assert elapsed < 6800 and [part for part, _ in samples] == [True, True, False]
            assert samples[1][1] < samples[2][1] < 5
        assert not page.evaluate("lines.some(t => t.includes('toilettes'))")
        expect(ui("#guide")).to_be_hidden()
        ui("#mic").click()


def exercise_constant_tone(page, host):
    exercise_noisy(page, host, constant=True)


def exercise_interrupt(page, host):
    setup(page)
    page.add_init_script("""
        window.synthetic = true;
        window.blockedSpeech = false;
        speechSynthesis.speak = item => {
            lines.push(item.text);
            item.onstart?.();
            window.blockedSpeech = true;
            window.finishSpeaking = () => { window.blockedSpeech = false; item.onend?.(); };
        };
        speechSynthesis.cancel = () => {
            if (window.blockedSpeech) window.interrupted = performance.now();
            window.blockedSpeech = false;
        };
    """)
    ui = page.locator
    replies = iter(["Comment allez-vous ?", "Où sont les toilettes ?", "Non"])

    def decode(raw, lang, *, partial=False):
        return "" if partial else next(replies)

    with patch.object(speech, "recognize", side_effect=decode):
        page.goto(host)
        ui("#mic").click()
        ui("#content .major").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        page.evaluate("talk()")
        expect(ui("#reply")).to_contain_text("Très bien")
        # Pendant la réponse, la borne écoute avec le seuil d'interruption.
        expect(ui("#mic")).to_have_attribute("data-phase", "reply")
        page.wait_for_function("() => tracks.at(-1).enabled && window.blockedSpeech")
        page.evaluate("window.onset = performance.now(); talk()")
        # Le passager coupe la parole : la borne se tait et traite la reformulation.
        page.wait_for_function("() => window.interrupted > onset")
        expect(ui("#intentTitle")).to_contain_text("toilettes")
        expect(ui("#voiceClock")).to_be_hidden()
        page.wait_for_function("() => tracks.at(-1).enabled && window.blockedSpeech")
        page.evaluate("talk()")
        expect(ui("#voiceStatus")).to_contain_text("reformuler")
        expect(ui("#guide")).to_be_hidden()
        ui("#mic").click()
        assert page.evaluate("tracks.every(t => t.readyState === 'ended')")


def exercise_device(page, host):
    # Simuler un navigateur muni du modèle, sans télécharger de poids.
    page.add_init_script("""
      window.calls = [];
      window.destroyed = 0;
      Object.defineProperty(window, "LanguageModel", { value: {
        availability: async () => "available",
        create: async () => {
          window.connected = true;
          return {
            destroy() {},
            async clone() {
              return {
                async *promptStreaming(text) {
                  window.calls.push(JSON.parse(text));
                  const result = window.modelReply || "warm";
                  yield result.slice(0, 2);
                  yield result.slice(2);
                },
                destroy() { window.destroyed++; }
              };
            }
          };
        }
      }});
    """)
    page.goto(host)
    ui = page.locator
    page.wait_for_function("() => window.connected")
    expect(ui('#stage[data-portrait="ready"] .portrait img.front')).to_be_visible()
    expect(ui("#robot")).to_be_hidden()
    assert page.evaluate("calls.length === 0")
    ui("#question").fill("Comment allez-vous ?")
    ui("#send").click()
    expect(ui("#reply")).to_contain_text("tout se passe bien")
    assert page.evaluate("calls.length === 1 && destroyed === 1 && !('passenger' in calls[0])")
    page.evaluate('window.modelReply = "une porte inventée"')
    ui("#question").fill("Merci")
    ui("#send").click()
    expect(ui("#reply")).to_contain_text("Bon voyage")
    ui("#question").fill("Je cherche la police")
    ui("#send").click()
    expect(ui("#modal #title")).to_have_text("Police")
    assert page.evaluate("calls.length === 2 && destroyed === 2")


def exercise_kits(page, host):
    """Le mode couleur est volontaire. Une scène de groupe ferme l’écoute."""
    setup(page)
    page.add_init_script("window.synthetic = window.crowd = window.solo = true")
    ui = page.locator
    zone = "group"

    def observe(raw, pair, *, framing):
        assert pair == "MA,ES" and framing
        if zone == "near":
            return {"zone": zone, "side": "team", **FRONT}
        return {"zone": zone, "side": None, "candidates": []}

    with patch.object(api, "face_available", return_value=True), patch.object(
            proximity, "detect_zone", side_effect=observe) as sensor:
        page.goto(host)
        ui("#handsFree").click()
        expect(ui("#compareKits")).not_to_be_checked()
        ui("#compareKits").check()
        expect(ui("#kit0")).to_have_value("MA")
        expect(ui("#kit1")).to_have_value("ES")
        expect(ui("#kit0 option[value=ES]")).to_have_js_property("disabled", True)
        ui("#content .major").click()
        expect(ui("#zone")).to_contain_text("Plusieurs personnes")
        expect(ui("#groupAccess")).to_be_visible()
        expect(ui("#mic")).to_be_disabled()
        assert page.evaluate("tracks.length === 1 && tracks[0].kind === 'video'")
        zone = "near"
        expect(ui("#fanWelcome")).to_contain_text("Maroc", timeout=8500)
        expect(ui("#groupAccess")).to_be_hidden()
        assert sensor.call_count >= 4
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=11000)
        assert page.evaluate("tracks.length === 2 && lines.some(s => s.includes('Maroc'))")
        zone = "group"
        page.wait_for_function("() => tracks[1].readyState === 'ended'")
        expect(ui("#fanWelcome")).to_be_hidden()
        ui("#standby").click()
        assert page.evaluate("tracks.every(t => t.readyState === 'ended')")


def exercise_focus(page, host):
    setup(page)
    page.add_init_script("window.synthetic = window.crowd = true")
    ui = page.locator
    zone = FOCUS
    with patch.object(proximity, "detect_zone", side_effect=lambda raw, *, framing: zone), \
            patch.object(api, "face_available", return_value=True), \
            patch.object(speech, "recognize", return_value="Où est la salle de prière ?") as recognize:
        page.goto(host)
        ui("#handsFree").click()
        ui("#content .major").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        expect(ui("#zone")).to_contain_text("Parlez face")
        # Deux bouches latérales en mouvement et une voix enregistrée.
        page.evaluate("talk()")
        page.wait_for_timeout(1550)
        assert recognize.call_count == 0
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        page.evaluate("talk(true)")
        expect(ui("#mic")).to_have_attribute("data-phase", "hearing")
        expect(ui("#intentTitle")).to_contain_text("prière")
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        expect(ui("#voiceClock")).to_be_hidden()
        page.wait_for_timeout(3300)
        expect(ui("#guide")).to_be_hidden()
        assert page.evaluate("tracks.length === 2")
        ui("#checkYes").click()
        expect(ui("#destination")).to_contain_text("prière")
        close_route_prompt(page)
        ui("#tourTab").click()
        ui("#tour button").filter(has_text="Lecture").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "guiding")
        count = recognize.call_count
        zone = {"zone": "group", "candidates": []}
        page.evaluate("talk(true)")
        page.wait_for_timeout(1400)
        # Un rendu 3D lent peut périmer la caméra avant la réponse "group".
        # Une fermeture de sécurité est permise, jamais une nouvelle dictée.
        expect(ui("#zone")).to_contain_text("Une à la fois")
        assert ui("#mic").get_attribute("data-phase") == "guiding" or page.evaluate(
            "tracks[1].readyState === 'ended'")
        assert recognize.call_count == count
        expect(ui("#guide")).to_be_visible()
        ui("#tour button").filter(has_text="Pause").click()
        page.wait_for_function("() => tracks[1].readyState === 'ended'")
        ui("#standby").click()
        assert page.evaluate("tracks.every(t => t.readyState === 'ended')")


def exercise_focus_solo(page, host):
    """Seul face à l’écran, l’interlocuteur est écouté même si ses lèvres se voient mal."""
    setup(page)
    page.add_init_script("window.synthetic = window.crowd = true")
    ui = page.locator
    zone = FOCUS
    with patch.object(proximity, "detect_zone", side_effect=lambda raw, *, framing: zone), \
            patch.object(api, "face_available", return_value=True), \
            patch.object(speech, "recognize", return_value="Où sont les toilettes ?") as recognize:
        page.goto(host)
        ui("#handsFree").click()
        ui("#content .major").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        expect(ui("#zone")).to_contain_text("Parlez face")
        page.evaluate("window.solo = true")
        zone = {"zone": "near", **FRONT}
        expect(ui("#zone")).to_contain_text("Caméra active")
        page.evaluate("talk()")
        expect(ui("#intentTitle")).to_contain_text("toilettes")
        expect(ui("#voiceClock")).to_be_visible()
        assert recognize.call_count >= 1 and page.evaluate("tracks.length === 2 && lastHeight === 2")
        # Si les voisins reviennent pendant la confirmation, couper la
        # validation silencieuse sans redemander les capteurs.
        page.evaluate("window.solo = false")
        zone = FOCUS
        expect(ui("#zone")).to_contain_text("Parlez face")
        expect(ui("#voiceClock")).to_be_hidden()
        # L'absence de réponse ne vaut plus confirmation pour cette demande,
        # même lorsque la personne se retrouve de nouveau seule.
        page.evaluate("window.solo = true")
        zone = {"zone": "near", **FRONT}
        expect(ui("#zone")).to_contain_text("Caméra active")
        page.wait_for_timeout(3300)
        expect(ui("#voiceClock")).to_be_hidden()
        expect(ui("#checkRequest")).to_be_visible()
        expect(ui("#guide")).to_be_hidden()
        assert page.evaluate("tracks.length === 2")
        ui("#standby").click()
        assert page.evaluate("tracks.every(t => t.readyState === 'ended')")


def exercise_focus_group(page, host):
    """Un seul locuteur visible et proche parmi deux suffit. Deux voix probables bloquent la dictée."""
    setup(page)
    page.add_init_script("window.synthetic = window.crowd = window.solo = true")
    ui = page.locator
    zone = {"zone": "near", **FRONT, "close": False, "distance": 1.5}
    with patch.object(proximity, "detect_zone", side_effect=lambda raw, *, framing: zone), \
            patch.object(api, "face_available", return_value=True), \
            patch.object(speech, "recognize", return_value="Où sont les toilettes ?") as recognize:
        page.goto(host)
        ui("#handsFree").click()
        ui("#content .major").click()
        # À 1,5 m, la caméra voit la personne mais le micro reste éteint.
        page.wait_for_function("() => tracks.length > 0")
        page.wait_for_timeout(2200)
        assert page.evaluate("tracks.length === 1") and ui("#mic").get_attribute("data-phase") is None
        # À 1 m elle est saluée et écoutée, puis suivie jusqu'à 1,25 m.
        zone = {"zone": "near", **FRONT, "distance": 1.0}
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        zone = {"zone": "near", **FRONT, "close": False, "distance": 1.2}
        page.wait_for_timeout(700)
        page.evaluate("talk(true)")
        expect(ui("#intentTitle")).to_contain_text("toilettes")
        ui("#checkNo").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=10000)
        recognize.reset_mock()
        # Un second visage entre dans le champ et bouge les lèvres en même temps.
        page.evaluate("window.neighbor = 'talking'")
        left = {**FRONT, "frame": [.18, .4, .2, .2]}
        zone = {"zone": "group", "candidates": [left, FRONT]}
        expect(ui("#zone")).to_contain_text("Parlez face")
        page.evaluate("talk(true)")
        page.wait_for_timeout(1450)
        assert recognize.call_count == 0
        expect(ui("#checkRequest")).to_be_hidden()
        page.evaluate("window.neighbor = 'quiet'; talk(true)")
        expect(ui("#intentTitle")).to_contain_text("toilettes")
        expect(ui("#voiceClock")).to_be_hidden()
        assert recognize.call_count > 0 and page.evaluate("tracks.length === 2")
        ui("#standby").click()
        assert page.evaluate("tracks.every(t => t.readyState === 'ended')")


def exercise_focus_mask(page, host):
    """Un masque stable autorise la parole sans mouvement visible, uniquement tant qu’il reste présent."""
    setup(page)
    page.add_init_script("window.synthetic = window.crowd = window.solo = true")
    ui = page.locator
    zone = {"zone": "near", **FRONT, "covered": True}
    with patch.object(proximity, "detect_zone", side_effect=lambda raw, *, framing: zone) as sensor, \
            patch.object(api, "face_available", return_value=True), \
            patch.object(speech, "recognize", return_value="Où sont les toilettes ?") as recognize:
        page.goto(host)
        ui("#handsFree").click()
        ui("#content .major").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        assert sensor.call_count >= 2
        page.evaluate("talk()")
        expect(ui("#intentTitle")).to_contain_text("toilettes")
        expect(ui("#voiceClock")).to_be_hidden()
        assert recognize.call_count > 0 and page.evaluate("tracks.length === 2 && lastHeight === 2")
        ui("#checkNo").click()
        expect(ui("#checkRequest")).to_be_hidden()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        count = recognize.call_count
        zone = {"zone": "near", **FRONT}
        # Attendre le premier nouveau cadrage même si un ancien est encore en vol.
        for _ in range(2):
            page.wait_for_event("response", predicate=lambda r: "/v2/vision/proximity?" in r.url, timeout=3000)
        expect(ui("#zone")).to_contain_text("Caméra active")
        page.evaluate("talk()")
        page.wait_for_timeout(1450)
        assert recognize.call_count == count
        expect(ui("#checkRequest")).to_be_hidden()
        ui("#standby").click()
        assert page.evaluate("tracks.every(t => t.readyState === 'ended')")


def exercise_auto(page, host):
    setup(page)
    page.add_init_script("window.synthetic = window.crowd = window.solo = true")
    ui = page.locator
    zone = "away"

    def speak():
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        page.evaluate("talk(true)")
        expect(ui("#mic")).to_have_attribute("data-phase", "hearing")

    def check(title):
        expect(ui("#intentTitle")).to_contain_text(title)
        expect(ui("#voiceClock")).to_be_visible()
        if os.getenv("RIHLA_DIALOG_SHOTS"):
            page.screenshot(path=os.getenv("RIHLA_DIALOG_SHOTS") + title.split()[0] + str(recognize.call_count) + ".png")

    answers = iter(["Où sont les toilettes ?", "Non merci.", "Salle de prière", "Oui c’est bien ça !",
                    "Un café", "Non, plutôt les toilettes", "J’ai du mal à respirer", "Porte A01"])

    def decode(raw, lang, *, partial=False):
        # Une hypothèse intermédiaire ne consomme pas la réponse suivante.
        return "" if partial else next(answers)

    with patch.object(proximity, "detect_zone", side_effect=lambda raw, *, framing: zone), \
            patch.object(api, "face_available", return_value=True), \
            patch.object(speech, "recognize", side_effect=decode) as recognize:
        page.goto(host)
        expect(ui("#handsFree")).to_be_visible()
        if os.getenv("RIHLA_DIALOG_SHOTS"):
            page.wait_for_timeout(450)
            page.screenshot(path=os.getenv("RIHLA_DIALOG_SHOTS") + "home.png")
        ui("#handsFree").click()
        assert page.evaluate("tracks.length === 0")
        ui("#content .major").click()
        expect(ui("#zone")).to_contain_text("Micro coupé")
        zone = "far"
        expect(ui('#stage[data-approach="far"]')).to_have_attribute("data-pose", "wave")
        expect(ui("#home .portrait")).to_have_attribute("data-pose", "03")
        zone = "middle"
        expect(ui("#stage")).to_have_attribute("data-approach", zone)
        expect(ui("#home .portrait")).to_have_attribute("data-pose", "04")
        assert page.evaluate("tracks.length === 1 && tracks[0].kind === 'video'")
        zone = {"zone": "near", **FRONT}
        expect(ui("#stage")).to_have_attribute("data-approach", "near")
        expect(ui("#voiceStatus")).to_contain_text("Bonjour")
        expect(ui("#home .portrait")).to_have_attribute("data-pose", "02")
        expect(ui("#home .portrait")).to_have_attribute("data-pose", "11", timeout=12000)
        # Une fenêtre silencieuse ne ferme ni la piste ni la conversation.
        page.wait_for_timeout(10600)
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        assert page.evaluate("tracks.length === 2 && tracks[1].readyState === 'live'")
        assert page.evaluate("lines.filter(text=>text.startsWith('Bonjour')).length === 1")
        speak()
        check("Les toilettes")
        # La prise de parole à la fin de la fenêtre neutralise le délai,
        # même quand la transcription arrive plus de 3 s après la question.
        page.wait_for_timeout(2100)
        speak()
        expect(ui("#voiceClock")).to_be_hidden()
        expect(ui("body")).to_have_attribute("data-correction", "true")
        expect(ui("#guide")).to_be_hidden()
        speak()
        check("Salle de prière")
        speak()
        expect(ui("#destination")).to_contain_text("prière")
        assert page.evaluate("tracks.length === 2")
        close_route_prompt(page)
        speak()
        check("Pause café")
        speak()
        check("Les toilettes")
        expect(ui("#destination")).to_contain_text("prière")
        # Une urgence pendant la confirmation interrompt le trajet.
        speak()
        expect(ui("#modal")).to_contain_text("secours")
        expect(ui("#guide")).to_be_hidden()
        expect(ui("#checkRequest")).to_be_hidden()
        expect(ui("#mic")).to_have_attribute("data-phase", "held")
        assert page.evaluate("tracks.length === 2 && tracks.every(t=>t.readyState === 'live')")
        count = recognize.call_count
        page.evaluate("talk(true)")
        page.wait_for_timeout(1450)
        assert recognize.call_count == count
        ui("#close").click()
        # Retour automatique au mode mains libres, sans second appui sur le micro.
        speak()
        check("Porte A01")
        assert page.evaluate("tracks.length === 2")
        zone = "middle"
        expect(ui("#stage")).to_have_attribute("data-approach", "middle")
        expect(ui("#checkRequest")).to_be_hidden()
        assert page.evaluate("tracks.at(-1).readyState === 'ended' && tracks[0].readyState === 'live'")
        zone = "away"
        page.wait_for_timeout(3650)
        expect(ui("#guide")).to_be_hidden()
        expect(ui("#zone")).to_contain_text("Micro coupé")
        assert sum(not call.kwargs.get("partial") for call in recognize.call_args_list) == 8
        zone = {"zone": "near", **FRONT}
        expect(ui("#voiceStatus")).to_contain_text("Bonjour")
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        greetings = page.evaluate("lines.filter(text => text.startsWith('Bonjour')).length")
        zone = "middle"
        expect(ui("#stage")).to_have_attribute("data-approach", zone)
        assert page.evaluate("tracks.at(-1).readyState === 'ended'")
        zone = {"zone": "near", **FRONT}
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        assert page.evaluate("lines.filter(text => text.startsWith('Bonjour')).length") == greetings
        # Le premier virage doit aussi être prononcé après un choix tactile,
        # même si la reprise du micro attend encore la fin du calcul.
        ui("#services").click()
        ui("#content button").filter(has_text="prière").click()
        expect(ui("#destination")).to_contain_text("prière")
        assert page.evaluate("lines.at(-1).includes('tournez à gauche')")
        ui("#standby").click()
        expect(ui("#standby")).to_be_hidden()
        assert page.evaluate("tracks.every(t=>t.readyState === 'ended')")


def exercise_languages(page, host):
    """Même canal pour le choix vocal, les corrections et les changements tactiles."""
    exercise_realtime(page, host, check_languages=True)


def check_language_turns(page):
    ui = page.locator
    expect(ui("#autoLanguage")).to_have_attribute("aria-pressed", "true")
    page.evaluate("turn('es-1', 'Hola, ¿dónde están los baños?')")
    expect(ui("#intentTitle")).to_have_text("¿Los aseos?")
    expect(ui("html")).to_have_attribute("lang", "es")
    expect(ui("#capturedLabel")).to_have_text("Has dicho")
    assert page.evaluate("""sent.some(e => e.response?.instructions?.includes('¡Hola, qué gusto recibirte! ¿Los aseos?')) &&
        sent.some(e => e.session?.instructions?.startsWith("Conservar reglas") &&
          e.session.instructions.includes('espagnol')) &&
        sent.some(e => e.session?.audio?.input?.transcription?.language === "es")""")
    assert page.evaluate("""sent.some(e => e.session?.audio?.input?.turn_detection?.threshold === .52 &&
        e.session.audio.input.transcription?.prompt?.includes("corriger sa demande"))""")
    page.evaluate("turn('es-2', 'No, la pharmacie')")
    expect(ui("#intentTitle")).to_contain_text("farmacia. ¿Quiere ir al mostrador de información?")
    page.evaluate("emit('output_audio_buffer.stopped', {response_id:'test'})")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    expect(ui("#voiceClock")).to_be_hidden()
    page.wait_for_timeout(3500)
    expect(ui("#guide")).to_be_hidden()
    expect(ui("#checkRequest")).to_be_visible()
    assert page.evaluate("sent.filter(e => e.response?.instructions?.includes('¡Hola')).length === 1")
    page.evaluate("turn('es-3', 'sí')")
    expect(ui("#guide")).to_be_visible()
    expect(ui("html")).to_have_attribute("lang", "es")
    close_route_prompt(page, live=True)
    # Une nouvelle demande peut changer de langue sur la même piste. Un
    # refus et sa reformulation restent dans la langue de la proposition.
    for code, name in (("en", "anglais"), ("ma", "darija marocaine"), ("ar", "arabe standard"),
                       ("fr", "français"), ("es", "espagnol")):
        case = CASES[code]
        assert page.evaluate("""channel === firstChannel &&
            !sent.filter(e => e.session?.audio?.input?.transcription).at(-1).session.audio.input.transcription.language""")
        page.evaluate("([key, question]) => turn(key, question)", ["auto-" + code, case.question])
        expect(ui("#intentTitle")).to_have_text(case.confirmation)
        expect(ui("#checkYes")).to_have_text(case.yes)
        expect(ui("html")).to_have_attribute("lang", "ary" if code == "ma" else code)
        expect(ui("html")).to_have_attribute("dir", "rtl" if code in {"ma", "ar"} else "ltr")
        expect(ui("#autoLanguage")).to_have_attribute("aria-pressed", "true")
        prompt = page.evaluate("sent.filter(e=>e.type === 'response.create').at(-1).response.instructions")
        assert name in prompt and case.confirmation in prompt, prompt
        page.evaluate("([key, no]) => turn(key, no)", ["reject-" + code, case.no])
        expect(ui("#checkRequest")).to_be_hidden()
        expect(ui("#voiceStatus")).to_contain_text(case.correction)
        page.evaluate("emit('output_audio_buffer.stopped', {response_id:'test'})")
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    ui('[data-lang="en"]').click()
    expect(ui("#autoLanguage")).to_have_attribute("aria-pressed", "false")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    page.evaluate("turn('en-1','Où sont les toilettes ?')")
    expect(ui("#intentTitle")).to_have_text("The restrooms?")
    expect(ui("html")).to_have_attribute("lang", "en")
    assert page.evaluate("channel === firstChannel")
    page.evaluate("turn('en-2', 'no')")
    expect(ui("#checkRequest")).to_be_hidden()
    page.evaluate("emit('output_audio_buffer.stopped', {response_id:'test'})")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    ui("#autoLanguage").click()
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    page.evaluate("turn('ma-1','عافاك فين كاينة الصيدلية؟')")
    expect(ui("html")).to_have_attribute("lang", "ary")
    expect(ui("html")).to_have_attribute("dir", "rtl")
    expect(ui("#intentTitle")).to_contain_text("الفرماسيان")
    expect(ui("#intentTitle")).to_contain_text("لمكتب المعلومات")
    assert page.evaluate("""channel === firstChannel &&
        sent.some(e => e.session?.instructions?.includes("darija marocaine")) &&
        sent.some(e => e.session?.audio?.input?.transcription?.language === "ar")""")
    ui("#end").click()
    expect(ui("html")).to_have_attribute("lang", "fr")
    expect(ui("#autoLanguage")).to_have_attribute("aria-pressed", "true")


def exercise_early(page, host):
    """Le routeur doit démarrer malgré l'absence de transcription finale."""
    exercise_realtime(page, host, check_early=True)


def check_early_turns(page):
    ui = page.locator
    requests = []
    page.on("request", lambda req: requests.append(req.post_data_json) if req.url.endswith("/v2/ask") else None)
    page.evaluate("""() => {
        window.fragment = (item_id, delta) =>
          emit('conversation.item.input_audio_transcription.delta', {item_id, delta});
        window.observe = () => {
          window.early = null;
          const card = document.getElementById('checkRequest');
          const watch = new MutationObserver(() => {
            if (card.hidden) return;
            early = Math.round(performance.now() - start);
            watch.disconnect();
          });
          watch.observe(card, {attributes: true});
          const start = performance.now();
        };
        emit('input_audio_buffer.speech_started', {item_id:'change'});
        fragment('change', 'Les toilettes');
        fragment('change', ' ou la pharmacie ?');
    }""")
    page.wait_for_timeout(360)
    expect(ui("#checkRequest")).to_be_hidden()
    assert not requests
    # Un nouveau tour invalide l'ancien, même si le texte final précédent arrive.
    page.evaluate("""() => {
        emit('input_audio_buffer.speech_started', {item_id:'bag'});
        emit('conversation.item.input_audio_transcription.completed',
             {item_id:'change', transcript:'Les toilettes'});
        fragment('bag','Où récupérer mes ');
        observe();
        fragment('bag','bagages ?');
    }""")
    expect(ui("#intentTitle")).to_contain_text("bagages", timeout=2500)
    elapsed = page.evaluate("early")
    print("Bagages avant la fin du flux (ms)", elapsed, flush=True)
    assert 0 < elapsed < 2000 and len(requests) == 1 and requests[0].get("preview")
    expect(ui("#guide")).to_be_hidden()
    page.evaluate("turn('reject', 'non')")
    expect(ui("#checkRequest")).to_be_hidden()
    page.evaluate("""() => {
        emit('output_audio_buffer.stopped', {response_id:'test'});
        emit('input_audio_buffer.speech_started', {item_id:'train'});
        observe();
        fragment('train','Où est la gare ?');
    }""")
    page.wait_for_timeout(300)
    expect(ui("#checkRequest")).to_be_hidden()
    expect(ui("#intentTitle")).to_contain_text("gare", timeout=2500)
    elapsed = page.evaluate("early")
    print("Correction sans résultat final (ms)", elapsed, flush=True)
    assert 670 < elapsed < 2400
    page.evaluate("turn('reject2', 'non, la pharmacie')")
    expect(ui("#intentTitle")).to_contain_text("pharmacie")
    page.evaluate("turn('replace', 'les toilettes')")
    expect(ui("#intentTitle")).to_contain_text("toilettes")
    # Un « oui » partiel pourrait être suivi de « enfin non ».
    page.evaluate("""() => {
        emit('input_audio_buffer.speech_started', {item_id:'maybe'});
        fragment('maybe','oui');
    }""")
    page.wait_for_function("() => sent.some(e => e.type === 'input_audio_buffer.commit')", timeout=1600)
    expect(ui("#guide")).to_be_hidden()
    assert all(r.get("preview") for r in requests)
    page.evaluate("""() => {
        emit('conversation.item.input_audio_transcription.completed',
             {item_id:'maybe',transcript:'oui'});
        emit('conversation.item.input_audio_transcription.completed',
             {item_id:'maybe',transcript:'oui'});
    }""")
    expect(ui("#destination")).to_contain_text("toilettes", ignore_case=True)
    assert [r['text'] for r in requests if not r.get("preview")] == ["les toilettes"]
    close_route_prompt(page, live=True)
    page.evaluate("""() => {
        emit('input_audio_buffer.speech_started', {item_id:'late'});
        emit('input_audio_buffer.speech_stopped', {item_id:'late'});
        observe();
        fragment('late','Où est la gare ?');
    }""")
    expect(ui("#intentTitle")).to_contain_text("gare", timeout=1900)
    elapsed = page.evaluate("early")
    print("Gare après l’arrêt du flux (ms)", elapsed, flush=True)
    assert 0 < elapsed < 1500
    page.evaluate("""() => {
        emit('input_audio_buffer.speech_started', {item_id:'refuse'});
        fragment('refuse', 'non');
    }""")
    page.wait_for_function("() => sent.filter(e => e.type === 'input_audio_buffer.commit').length === 2",
                           timeout=1600)
    page.evaluate("""emit('conversation.item.input_audio_transcription.completed',
                         {item_id:'refuse',transcript:'non'})""")
    expect(ui("#checkRequest")).to_be_hidden()
    assert [r["text"] for r in requests if not r.get("preview")] == ["les toilettes"]
    page.evaluate("turn('stop', 'stop')")


def exercise_focus_realtime(page, host, *, paired=True, lang=None):
    """Vérifier le niveau de la piste sortante, sans envoyer le son au réseau."""
    from services.main import app
    setup(page)
    case = CASES[lang or "fr"]
    if lang:
        page.add_init_script(f"window.testVoiceClip = '/voice/scan-{lang}.mp3'")
    page.add_init_script("""
        window.synthetic = window.crowd = true;
        // Le préchauffage local peut finir avant la réponse SDP. Compter les
        // chaînes actives simultanément et contrôler aussi leur libération.
        window.activePairs = new Set();
        window.maxPairs = 0;
        window.AudioWorkletNode = class extends AudioWorkletNode {
            constructor(context, name, options) {
                super(context, name, options);
                if (name === 'nouria-front') {
                    activePairs.add(this);
                    maxPairs = Math.max(maxPairs, activePairs.size);
                }
            }
            disconnect(...args) {
                super.disconnect(...args);
                if (!args.length) activePairs.delete(this);
            }
        };
    """)
    mock_realtime(page)
    ui = page.locator
    frame = FOCUS
    with patch.object(app.state, "protected", True), patch.dict(os.environ, OPENAI_API_KEY="test",
              RIHLA_AUTO_MEDIA="0", RIHLA_MIC_PROFILE="front_pair" if paired else "near_field"), \
            patch.object(proximity, "detect_zone", return_value=frame), \
            patch.object(api, "face_available", return_value=True):
        page.goto(host)
        if lang:
            ui(f'[data-lang="{lang}"]').click()
        ui("#handsFree").click()
        ui("#liveNear").check()
        ui("#content .major").click()
        expect(ui("#webNotice")).to_contain_text("Realtime ✓", timeout=12000)
        page.wait_for_function("() => sent.some(e => e.type === 'response.create')")
        page.evaluate("emit('output_audio_buffer.stopped',{response_id:'test'})")
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        if paired:
            page.wait_for_function("() => activePairs.size === 1", timeout=2500)
        assert page.evaluate("""paired => {
            const stream = new MediaStream([micTrack]);
            const meter = audioInput.createAnalyser();
            audioInput.createMediaStreamSource(stream).connect(meter);
            const packet = new Float32Array(meter.fftSize);
            window.peak = 0;
            setInterval(() => {
                meter.getFloatTimeDomainData(packet);
                for (const x of packet) peak = Math.max(peak, Math.abs(x));
            }, 25);
            // Une seule chaîne stéréo, partagée par WebRTC et le tampon local.
            const profileOK = paired
                ? tracks[1].getSettings().channelCount === 2 && activePairs.size === 1 && maxPairs === 1
                : maxPairs === 0;
            return profileOK && micTrack.enabled && micTrack.id !== tracks[1].id;
        }""", paired)
        page.evaluate("stopText => { talk(); turn('noise',stopText); }", case.stop)
        page.wait_for_timeout(1350)
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        assert page.evaluate("peak === 0")
        # La cible bouge les lèvres en silence. La phrase latérale arrive
        # après la fermeture de la bouche, hors de la fenêtre de synchronie.
        page.evaluate("window.silentOpening = 12")
        page.wait_for_function("() => lastHeight === 12")
        page.wait_for_timeout(220)
        page.evaluate("silentOpening = 0")
        page.wait_for_function("() => lastHeight === 2")
        page.wait_for_timeout(350)
        page.evaluate("talk()")
        page.wait_for_timeout(1350)
        assert page.evaluate("peak === 0")
        page.evaluate("talk(true)")
        page.wait_for_function("() => peak > .002", timeout=2500)
        # Un premier pic de sortie peut précéder les paquets du worklet.
        # Le serveur simulé ne doit pas rendre une phrase en une seule trame.
        expect(ui("#mic")).to_have_attribute("data-phase", "hearing", timeout=2500)
        page.evaluate("text => turn('front',text)", case.question)
        expect(ui("#intentTitle")).to_have_text(case.confirmation)
        ui("#checkYes").click()
        expect(ui("#destination")).to_have_text(case.destination)
        assert page.evaluate("!micTrack.enabled")
        ui("#standby").click()
        assert page.evaluate("tracks.every(t => t.readyState === 'ended') && micTrack.readyState === 'ended'")
        assert page.evaluate("paired => !activePairs.size && maxPairs === Number(paired)", paired)


def exercise_confidence(page, host):
    exercise_realtime(page, host, check_noise="scores")


def exercise_silent_track(page, host):
    exercise_realtime(page, host, check_noise="silent")


def check_noise_turns(page, mode):
    ui = page.locator
    if mode == "silent":
        # Le filtre doit réellement traiter les paquets avant d'injecter
        # une transcription fictive très confiante sur une piste silencieuse.
        page.wait_for_function("() => window.filteredPackets >= 15", timeout=5000)
        page.evaluate("turn('invented', 'Où sont les toilettes ?')")
        page.wait_for_timeout(600)
        expect(ui("#checkRequest")).to_be_hidden()
        expect(ui("#guide")).to_be_hidden()
        return

    page.evaluate("""window.scored = (item_id, transcript, logprob) => {
        emit("input_audio_buffer.speech_started", {item_id});
        emit("input_audio_buffer.speech_stopped", {item_id});
        emit("conversation.item.input_audio_transcription.completed",
             {item_id, transcript, logprobs:[{token:transcript, logprob}]});
    }""")
    page.evaluate("scored('weak', 'Where is the cafeteria?', -2.5)")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    expect(ui("html")).to_have_attribute("lang", "fr")
    expect(ui("#checkRequest")).to_be_hidden()
    page.evaluate("""() => {
        emit("input_audio_buffer.speech_started", {item_id:"revised"});
        emit("input_audio_buffer.speech_stopped", {item_id:"revised"});
        emit("conversation.item.input_audio_transcription.delta",
             {item_id:"revised", delta:"La pharmacie"});
        setTimeout(() => emit("conversation.item.input_audio_transcription.completed",
             {item_id:"revised", transcript:"La pharmacie", logprobs:[{token:"pharmacie", logprob:-3}]}), 260);
    }""")
    page.wait_for_timeout(780)
    expect(ui("#checkRequest")).to_be_hidden()
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    page.evaluate("scored('medium', 'Where are the restrooms?', -.68)")
    expect(ui("#intentTitle")).to_contain_text("restrooms")
    expect(ui("html")).to_have_attribute("lang", "fr")
    expect(ui("#checkRequest")).to_have_attribute("lang", "en")
    expect(ui("#checkYes")).to_have_text("Yes")
    page.evaluate("emit('output_audio_buffer.stopped', {response_id:'test'})")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    expect(ui("#voiceClock")).to_be_hidden()
    page.wait_for_timeout(3400)
    page.evaluate("scored('announcement', 'Dernier appel pour le vol RX101', -.02)")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    expect(ui("#checkHint")).to_contain_text("Say yes or no")
    page.evaluate("scored('maybe', 'yes', -.8)")
    expect(ui("#mic")).to_have_attribute("data-phase", "listening")
    expect(ui("#intentTitle")).to_contain_text("restrooms")
    expect(ui("#guide")).to_be_hidden()
    page.evaluate("scored('certain', 'yes', -.05)")
    expect(ui("#guide")).to_be_visible()
    expect(ui("html")).to_have_attribute("lang", "en")


def exercise_realtime(page, host, check_languages=False, check_early=False, check_noise=None):
    from services.main import app
    captured = page.locator("#capturedText")
    page.add_init_script("""
      // Ne pas laisser le périphérique de test lire le fichier de l'autre scénario.
      // Ici, les événements Realtime sont les seules prises de parole.
      const acquire = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
      navigator.mediaDevices.getUserMedia = async constraints => {
        const tracks = constraints.video ? (await acquire({video:true})).getTracks() : [];
        window.silent = new AudioContext();
        const dest = silent.createMediaStreamDestination();
        return new MediaStream([...tracks, ...dest.stream.getTracks()]);
      };
    """)
    # Les événements simulés sont les seules données de parole de ces
    # tests de protocole. Le test acoustique utilise le vrai filtre.
    if check_noise == "silent":
        page.add_init_script("""
            window.filteredPackets = 0;
            window.AudioWorkletNode = class extends AudioWorkletNode {
                constructor(context, name, options) {
                    super(context, name, options);
                    if (name === "rihla-voice") this.port.addEventListener("message", ({data}) => {
                        if (Number.isFinite(data.voice)) filteredPackets++;
                    });
                }
            };
        """)
    else:
        page.route("**/vendor/audio/rnnoise.wasm", lambda route: route.abort())
    mock_realtime(page)
    run_realtime(page, host, captured, app, check_languages, check_early, check_noise)


def mock_realtime(page):
    page.add_init_script("""
      window.sent = [];
      window.emit = (type, data={}) => channel.onmessage({data:JSON.stringify({type,...data})});
      window.turn = (item_id, transcript) => {
        emit("input_audio_buffer.speech_started", {item_id});
        emit("input_audio_buffer.speech_stopped", {item_id});
        emit("conversation.item.input_audio_transcription.completed", {item_id,transcript});
      };
      window.RTCPeerConnection = class {
        addTrack(track) { window.micTrack = track; }
        createDataChannel() {
          return window.channel = {readyState:"open", close(){}, send(raw) {
            const e = JSON.parse(raw);
            sent.push(e);
            if (e.type === "response.create") queueMicrotask(() => {
              emit("response.created", {response:{...e.response,id:"test"}});
              emit("output_audio_buffer.started", {response_id:"test"});
            });
          }};
        }
        createOffer() { return {sdp:"v=0"}; }
        setLocalDescription(s) { this.localDescription = s; }
        setRemoteDescription() {
          emit("session.created", {session:{instructions:"Conservar reglas.",
            audio:{input:window.manualSpeech ?
              {turn_detection:null, transcription:{model:"gpt-live-transcribe",prompt:"Conservar vocabulario",languages:["fr","en","ar","es"]}} :
              {turn_detection:{threshold:.52},transcription:{model:"gpt-4o-transcribe",prompt:"Conservar vocabulario"}}}}});
        }
        close() {}
      };
    """)
    page.route("**/v2/realtime", lambda route: route.fulfill(json={"sdp": "v=0"}))


def read_route_qr(qr):
    from io import BytesIO
    from PIL import Image
    import zxingcpp

    expect(qr).to_be_in_viewport(ratio=1, timeout=7000)
    with Image.open(BytesIO(qr.screenshot())) as image:
        decoded = zxingcpp.read_barcode(image)
        assert decoded
        return decoded.text


def exercise_journey(page, host, lang="fr", *, automatic=True):
    """Un seul couple caméra/micro et un seul canal, de l'approche à l'accueil."""
    from services.main import app
    case = CASES[lang]
    direction = "rtl" if lang in {"ar", "ma"} else "ltr"
    setup(page)
    # Les tours Realtime simulés émettent directement du texte sans faire bouger les lèvres.
    # L’interlocuteur porte donc un masque pendant l’ensemble de ce parcours.
    page.add_init_script(f"window.synthetic = window.crowd = window.solo = true; window.testVoiceClip = '/voice/scan-{lang}.mp3'")
    page.route("**/vendor/audio/rnnoise.wasm", lambda route: route.abort())
    mock_realtime(page)
    ui = page.locator
    requests = []
    stages = []
    routes = []
    page.on("request", lambda r: routes.append(r.post_data_json["poi"]) if r.url.endswith("/v2/route") else None)

    def check_language():
        expect(ui("html")).to_have_attribute("lang", "ary" if lang == "ma" else lang)
        expect(ui("html")).to_have_attribute("dir", direction)
        expect(ui(f'[data-lang="{lang}"]')).to_have_attribute("aria-pressed", "true")
        expect(ui("#autoLanguage")).to_have_attribute("aria-pressed", str(automatic).lower())

    def check_voice_language(*, confirming=False):
        # Le service regroupe les deux variantes sous « ar ». La consigne
        # de lecture distingue toujours la darija de l'arabe standard.
        languages = {"fr": "français", "en": "anglais", "ar": "arabe standard",
                     "es": "espagnol", "ma": "darija marocaine"}
        rules, code = page.evaluate("""() => {
            const updates = sent.filter(e => e.type === 'session.update').map(e => e.session);
            return [updates.filter(s => s.instructions).at(-1)?.instructions,
                    updates.filter(s => s.audio?.input?.transcription).at(-1)?.audio.input.transcription.language];
        }""")
        assert rules and languages[lang] in rules, rules
        fixed_code = "ar" if lang == "ma" else lang
        assert code == (fixed_code if confirming or not automatic else None), code

    def turn(key, text):
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        page.evaluate("([key, text]) => turn(key, text)", [key, text])

    def speech_overlap(stage):
        stages.append(stage)
        assert page.evaluate("""([stage, noise, stop]) => {
            if (micTrack.enabled || micTrack.readyState !== 'live' || channel !== firstChannel ||
                tracks.length !== 2 || !tracks.every(t => t.readyState === 'live' && t.enabled)) return false;
            turn('noise-' + stage, noise);
            turn('stop-' + stage, stop);
            return !micTrack.enabled && micTrack.readyState === 'live';
        }""", [stage, case.interruption, case.stop])
        expect(ui("#checkRequest")).to_be_hidden()

    def during_request(route):
        data = route.request.post_data_json
        requests.append((data["text"], data["language_mode"], data["lang"]))
        if not data.get("preview"):
            speech_overlap("processing")
        route.continue_()

    def finish_audio(expected):
        expect(ui("#stage.speaking")).to_be_attached()
        script = page.evaluate("sent.filter(e=>e.type==='response.create').at(-1).response.instructions")
        assert expected in script, (expected, script)
        page.evaluate("emit('output_audio_buffer.stopped',{response_id:'test'})")
        expect(ui("#stage.speaking")).to_have_count(0)

    page.route("**/v2/ask", during_request)
    with patch.object(app.state, "protected", True), patch.dict(os.environ, OPENAI_API_KEY="test",
            RIHLA_AUTO_MEDIA="0", NOURIA_ROUTE_HOST="nouria.test"), \
            patch.object(proximity, "detect_zone", return_value={"zone": "near", **FRONT, "covered": True}), \
            patch.object(api, "face_available", return_value=True):
        page.goto(host)
        if not automatic:
            ui(f'[data-lang="{lang}"]').click()
            check_language()
        ui("#handsFree").click()
        ui("#liveNear").check()
        ui("#content .major").click()
        expect(ui("#webNotice")).to_contain_text("Realtime ✓", timeout=12000)
        page.evaluate("window.firstChannel = channel")
        finish_audio("Bonjour" if automatic else case.greeting)
        turn("first", case.question)
        expect(ui("#intentTitle")).to_have_text(case.confirmation)
        expect(ui("#checkYes")).to_have_text(case.yes)
        expect(ui("#checkNo")).to_have_text(case.no)
        check_language()
        finish_audio(case.confirmation)
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        check_voice_language(confirming=True)
        turn("refuse", case.no)
        expect(ui("#guide")).to_be_hidden()
        expect(ui("#checkRequest")).to_be_hidden()
        finish_audio(case.correction)
        assert not routes
        turn("repeat", case.question)
        expect(ui("#intentTitle")).to_have_text(case.confirmation)
        finish_audio(case.confirmation)
        turn("confirm", case.yes)
        expect(ui("#destination")).to_have_text(case.destination)
        expect(ui("#firstStep")).to_contain_text(case.turn)
        speech_overlap("route")
        finish_audio(case.destination)
        expect(ui("#routeFinish")).to_have_attribute("data-phase", "thanks", timeout=6500)
        expect(ui("#routeFinish strong")).to_have_text(case.thanks)
        speech_overlap("thanks")
        finish_audio(case.thanks)
        qr = ui("#routeFinish img")
        expect(qr).to_be_in_viewport(ratio=1, timeout=7000)
        expect(ui("#stage")).to_have_attribute("data-pose", "point")
        expect(ui("#routeFinish strong")).to_have_text(case.scan)
        expect(ui("#routeFinish [role=timer]")).to_contain_text("8 ث" if direction == "rtl" else "8 s")
        url = ui("#routeFinish .routeLink").get_attribute("href")
        assert url.startswith("https://nouria.test/v2/itinerary/")
        speech_overlap("qr")
        finish_audio(case.scan)
        assert read_route_qr(qr) == url
        page.evaluate("talk()")
        page.wait_for_timeout(1450)
        speech_overlap("silent")
        expect(ui("#capturedText")).to_have_text(case.question)
        expect(ui("#home")).to_be_visible(timeout=9500)
        expect(ui("#reply")).to_have_text(case.wish)
        speech_overlap("wish")
        finish_audio(case.wish)
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        expect(ui("#capturedText")).to_be_empty()
        check_language()
        check_voice_language()
        # Une réponse réseau à un ancien tour peut arriver après la reprise.
        page.evaluate("""text => {
            for (const item_id of ['noise-qr', 'confirm']) {
                emit('conversation.item.input_audio_transcription.delta', {item_id,delta:text});
                emit('conversation.item.input_audio_transcription.completed', {item_id,transcript:text});
            }
        }""", case.interruption)
        page.wait_for_timeout(500)
        expect(ui("#capturedText")).to_be_empty()
        assert page.evaluate("tracks.length === 2 && tracks.every(t=>t.enabled && t.readyState==='live') && "
                             "micTrack.enabled && channel === firstChannel")
        assert stages == ["processing", "route", "thanks", "qr", "silent", "wish"], stages
        fixed = (case.question, "fixed", lang)
        mode = "auto" if automatic else "fixed"
        assert requests == [(case.question, "auto", "fr") if automatic else fixed,
                            (case.question, mode, lang), fixed], requests
        assert routes == ["poi.wc"], routes
        phone = page.request.get(url.replace("https://nouria.test", host))
        assert phone.ok and case.phone in phone.text()
        assert f'dir="{direction}"' in phone.text()
        assert '<script' not in phone.text()
        turn("next", case.next_question)
        expect(ui("#intentTitle")).to_contain_text(case.coffee)
        check_language()
        assert requests[-1] == (case.next_question, mode, lang)
        if not automatic:
            finish_audio(case.coffee)
            other = CASES["fr" if lang == "en" else "en"].question
            turn("foreign", other)
            expect(ui("#intentTitle")).to_have_text(case.confirmation)
            check_language()
            assert requests[-1] == (other, "fixed", lang)
        ui("#standby").click()
        assert page.evaluate("tracks.every(t=>t.readyState==='ended')")


def exercise_manual_qr(page, host, lang="fr"):
    """Un QR demandé à la main respecte aussi la fin de parcours et la piste audio."""
    setup(page)
    page.add_init_script(f"window.synthetic = true; window.testVoiceClip = '/voice/scan-{lang}.mp3'")
    ui = page.locator
    case = CASES[lang]
    with patch.object(speech, "recognize", return_value=case.question) as recognize:
        page.goto(host)
        ui(f'[data-lang="{lang}"]').click()
        ui("#mic").click()
        ui("#content .major").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        page.evaluate("talk()")
        expect(ui("#intentTitle")).to_have_text(case.confirmation)
        ui("#checkYes").click()
        expect(ui("#destination")).to_have_text(case.destination)
        assert recognize.call_args.args[1] == lang, recognize.call_args.args[1]
        count = recognize.call_count
        ui("#routeQr").click()
        expect(ui("#routeFinish img")).to_be_visible(timeout=3000)
        expect(ui("#mic")).to_have_attribute("data-phase", "guiding")
        page.evaluate("talk()")
        expect(ui("#routeFinish strong")).to_have_text(case.scan)
        assert case.phone in read_route_qr(ui("#routeFinish img"))
        expect(ui("#home")).to_be_visible(timeout=10500)
        expect(ui("#reply")).to_have_text(case.wish)
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        # Redire la même destination pendant le guidage ne le relance pas.
        assert recognize.call_count > count
        assert page.evaluate("tracks.length === 1 && tracks[0].readyState === 'live' && tracks[0].enabled")
        ui("#end").click()
        assert page.evaluate("tracks[0].readyState === 'ended'")


def run_realtime(page, host, captured, app, check_languages, check_early, check_noise):
    with patch.object(app.state, "protected", True), patch.dict(os.environ, OPENAI_API_KEY="test", RIHLA_PREVIEW_FOCUS="0"), patch("services.terminal.api.social_options", return_value=None):
        page.goto(host)
        expect(page.locator("#webNotice")).to_contain_text("Realtime ✓", timeout=12000)
        assert page.evaluate("""sent.some(e=>e.type === 'response.create' &&
            e.response.instructions?.includes('Bonjour'))""")
        expect(page.locator("#webNotice")).to_contain_text("Marin")
        page.evaluate("""() => {
            window.firstChannel = channel;
            emit("output_audio_buffer.stopped", {response_id:"test"});
        }""")
        expect(page.locator("#mic")).to_have_attribute("data-phase", "listening")
        if check_early:
            return check_early_turns(page)
        if check_languages:
            return check_language_turns(page)
        if check_noise:
            return check_noise_turns(page, check_noise)
        page.locator("#services").click()
        expect(page.locator("#mic")).to_have_attribute("data-phase", "held")
        assert page.evaluate("!micTrack.enabled")
        page.locator("#close").click()
        expect(page.locator("#mic")).to_have_attribute("data-phase", "listening")
        assert page.evaluate("micTrack.enabled && channel === firstChannel")
        page.evaluate("""() => {
            window.startedWord = performance.now();
            emit("input_audio_buffer.speech_started", {item_id:"a"});
            emit("conversation.item.input_audio_transcription.delta", {item_id:"a",delta:"mon toilette"});
        }""")
        expect(captured).to_be_visible()
        expect(captured).to_have_text("mon toilette")
        expect(page.locator("#intentTitle")).to_contain_text("toilettes")
        assert page.evaluate("sent.some(e => e.type === 'response.create')")
        elapsed = page.evaluate("Math.round(performance.now() - startedWord)")
        print("Proposition depuis le premier fragment simulé (ms)", elapsed, flush=True)
        assert elapsed < 3000
        # Un résultat obsolète ne doit pas valider la proposition.
        page.evaluate("""emit("conversation.item.input_audio_transcription.completed",
                          {item_id:"a",transcript:"oui"})""")
        expect(page.locator("#guide")).to_be_hidden()
        expect(page.locator("#intentTitle")).to_contain_text("toilettes")
        expect(captured).to_have_text("mon toilette")
        page.evaluate("turn('b', 'Non, la pharmacie')")
        expect(page.locator("#intentTitle")).to_contain_text("pharmacie")
        assert page.evaluate("sent.some(e => e.type === 'output_audio_buffer.clear')")
        page.evaluate("turn('c', 'non')")
        expect(page.locator("#checkRequest")).to_be_hidden()
        # Mesurer la pause depuis le fragment dans le navigateur, sans compter
        # les allers-retours entre Playwright et WebKit dans ces 600 ms.
        assert page.evaluate("""async () => {
            emit("input_audio_buffer.speech_started", {item_id:"d"});
            emit("conversation.item.input_audio_transcription.delta", {item_id:"d",delta:"la pharmacie"});
            const captured = document.querySelector("#capturedText").textContent;
            await new Promise(resolve => setTimeout(resolve, 600));
            const waiting = document.querySelector("#checkRequest").hidden &&
                            document.querySelector("#guide").hidden;
            emit("input_audio_buffer.speech_stopped", {item_id:"d"});
            emit("conversation.item.input_audio_transcription.completed",
                 {item_id:"d",transcript:"Pas la pharmacie, plutôt les toilettes"});
            return captured === "la pharmacie" && waiting;
        }""")
        expect(page.locator("#intentTitle")).to_contain_text("toilettes")
        expect(captured).to_have_text("Pas la pharmacie, plutôt les toilettes")
        page.evaluate("turn('yes', 'oui')")
        expect(page.locator("#destination")).to_contain_text("toilettes", ignore_case=True)
        expect(captured).to_have_text("Pas la pharmacie, plutôt les toilettes")
        assert page.evaluate("sent.some(e => e.response?.instructions?.includes('de marche'))")
        expect(page.locator("#mic")).to_have_attribute("data-phase", "guiding")
        assert page.evaluate("!micTrack.enabled")
        page.evaluate("turn('other', 'la pharmacie'); turn('side', 'stop')")
        expect(page.locator("#checkRequest")).to_be_hidden()
        expect(captured).to_have_text("Pas la pharmacie, plutôt les toilettes")
        assert page.evaluate("!micTrack.enabled && micTrack.readyState === 'live'")
        close_route_prompt(page, live=True)
        assert page.evaluate("micTrack.enabled && channel === firstChannel")
        page.evaluate("turn('chat', 'Comment allez-vous ?')")
        expect(page.locator("#mic")).to_have_attribute("data-phase", "answer")
        page.wait_for_function("() => sent.some(e => e.response?.instructions?.includes('Très bien'))")
        assert page.evaluate("""sent.filter(e => e.response).every(e =>
            e.response.instructions && e.response.conversation === 'none' && !e.response.input.length)""")
        page.evaluate("emit('response.output_audio_transcript.delta',{response_id:'test',delta:'Porte B99'})")
        expect(page.locator("#reply")).to_contain_text("Très bien")
        expect(page.locator("#reply")).not_to_contain_text("B99")
        # Le passager coupe la parole : « stop » pendant la réponse est entendu
        # et arrête la conversation sans attendre la fin de la phrase.
        page.evaluate("turn('e', 'stop')")
        page.wait_for_function("() => micTrack.readyState === 'ended'")
        expect(page.locator("#mic")).to_have_attribute("aria-pressed", "false")
        page.locator("#mic").click()
        expect(page.locator("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        page.evaluate("""() => {
            window.startLong = performance.now();
            emit("input_audio_buffer.speech_started", {item_id:"sans-fin"});
        }""")
        # Même si le serveur ne déclare jamais de fin de parole, le son s'arrête.
        page.wait_for_function("() => !micTrack.enabled", timeout=11500)
        elapsed = page.evaluate("Math.round(performance.now()-startLong)")
        print("Fin imposée au flux WebRTC (ms)", elapsed, flush=True)
        assert 9200 < elapsed < 11200
        assert page.evaluate("sent.filter(e => e.type === 'input_audio_buffer.commit').length === 1")
        # Un tour sans transcription ne ferme plus la conversation : le micro
        # reste ouvert et la borne écoute de nouveau.
        expect(page.locator("#mic")).to_have_attribute("data-phase", "listening", timeout=5000)
        assert page.evaluate("micTrack.readyState === 'live'")
        page.locator("#mic").click()
        expect(page.locator("#mic")).to_have_accessible_name("Parler à NourIA", timeout=5000)
        assert page.evaluate("micTrack.readyState === 'ended'")
        page.locator("#end").click()
        expect(captured).to_be_empty()
        expect(page.locator("#captured")).to_be_hidden()
        page.reload()
        expect(page.locator("#webNotice")).to_contain_text("Realtime ✓", timeout=12000)
        page.locator("#end").click()
        assert page.evaluate("micTrack.readyState === 'ended'")
        assert page.evaluate("sent.at(-1).response?.instructions.includes('Bon voyage et à très bientôt au Maroc')")
        page.evaluate("emit('output_audio_buffer.stopped',{response_id:'test'})")
        expect(page.locator("#stage.speaking")).to_have_count(0)


def exercise_key_refused(page, host):
    """Le vrai client WebRTC retombe sur la piste d'origine si le relais refuse la clé."""
    from services.main import app
    setup(page)
    page.add_init_script("window.synthetic = true")
    page.route("**/v2/realtime", lambda route: route.fulfill(status=503, json={"detail": "VOICE_KEY"}))
    with patch.object(app.state, "protected", True), patch.dict(os.environ, OPENAI_API_KEY="test",
              RIHLA_AUTO_MEDIA="0"), patch.object(speech, "recognize", return_value="les toilettes"):
        page.goto(host)
        page.locator("#mic").click()
        page.locator("#content .major").click()
        expect(page.locator("#webNotice")).to_contain_text("Clé OpenAI refusée")
        expect(page.locator("#mic")).to_have_attribute("data-phase", "listening")
        page.evaluate("talk()")
        expect(page.locator("#intentTitle")).to_contain_text("toilettes")
        assert page.evaluate("tracks.length === 1 && tracks[0].readyState === 'live'")
        page.locator("#checkNo").click()
        expect(page.locator("#checkRequest")).to_be_hidden()
        expect(page.locator("#guide")).to_be_hidden()
        expect(page.locator("#mic")).to_have_attribute("data-phase", "listening")
        expect(page.locator("#voiceStatus")).to_contain_text("10 s")
        # Le silence ne coupe plus le micro : la conversation reste ouverte.
        page.wait_for_timeout(11500)
        expect(page.locator("#mic")).to_have_attribute("aria-pressed", "true")
        assert page.evaluate("tracks[0].readyState === 'live'")
        page.locator("#mic").click()
        expect(page.locator("#mic")).to_have_accessible_name("Parler à NourIA", timeout=5000)
        assert page.evaluate("tracks[0].readyState === 'ended'")
        expect(page.locator("#guide")).to_be_hidden()


def exercise_near_realtime(page, host):
    from services.main import app
    setup(page)
    page.add_init_script("window.synthetic = window.crowd = window.solo = true")
    zone, offers = "away", []

    def unavailable(route):
        offers.append((route.request.method, route.request.headers.get("x-rihla-voice")))
        route.fulfill(status=503, json={"detail": "VOICE_QUOTA"})

    page.route("**/v2/realtime", unavailable)
    with patch.object(app.state, "protected", True), patch.dict(os.environ, OPENAI_API_KEY="test",
              RIHLA_AUTO_MEDIA="0"), patch.object(proximity, "detect_zone", side_effect=lambda raw, *, framing: zone), \
            patch.object(api, "face_available", return_value=True):
        page.goto(host)
        page.locator("#handsFree").click()
        expect(page.locator("#liveNear")).not_to_be_checked()
        expect(page.locator("#voiceChoice")).to_be_disabled()
        page.locator("#liveNear").check()
        page.locator("#voiceChoice").select_option("shimmer")
        page.locator("#content .major").click()
        zone = "middle"
        expect(page.locator("#stage")).to_have_attribute("data-approach", zone)
        assert not offers and page.evaluate("tracks.length === 1 && tracks[0].kind === 'video'")
        zone = {"zone": "near", **FRONT}
        expect(page.locator("#webNotice")).to_contain_text("Quota ou limite")
        assert offers == [("POST", "shimmer")]
        assert page.evaluate("tracks.length === 2 && tracks[1].readyState === 'live'")
        zone = "away"
        page.wait_for_function("() => tracks[1].readyState === 'ended'")
        assert page.evaluate("tracks[0].readyState === 'live'")
        page.locator("#standby").click()
        assert page.evaluate("tracks.every(t=>t.readyState === 'ended')")


def shared_input(page):
    page.add_init_script("""
        window.calls = 0;
        window.disabled = 0;
        window.tracks = [];
        window.shapes = new Set();
        window.SpeechRecognition = window.webkitSpeechRecognition = undefined;
        const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        navigator.mediaDevices.getUserMedia = async constraints => {
          calls++;
          if (!constraints.audio || !constraints.video) throw Error('Acquisition séparée');
          const video = await capture({ video: constraints.video });
          window.audioInput = new AudioContext();
          await audioInput.resume();
          const dest = audioInput.createMediaStreamDestination();
          const buffer = await fetch('/voice/coffee-fr.mp3').then(r => r.arrayBuffer());
          const sample = await audioInput.decodeAudioData(buffer);
          window.talk = () => {
            const clip = audioInput.createBufferSource();
            clip.buffer = sample;
            clip.connect(dest);
            clip.start(0, .4, .7);
          };
          tracks.push(...video.getTracks(), ...dest.stream.getAudioTracks());
          const descriptor = Object.getOwnPropertyDescriptor(MediaStreamTrack.prototype, "enabled");
          Object.defineProperty(tracks[1], "enabled", {
            get: descriptor.get,
            set(value) {
              if (!value) disabled++;
              descriptor.set.call(this, value);
            }
          });
          return new MediaStream(tracks);
        };
        speechSynthesis.speak = item => {
            item.onstart?.();
            setTimeout(() => item.onend?.(), item.text.startsWith("Bonjour") ? 1350 : 400);
        };
        document.addEventListener('DOMContentLoaded', () => {
          const el = document.querySelector('.portrait');
          new MutationObserver(() => {
            if (el.dataset.mouth) shapes.add(el.dataset.mouth);
          }).observe(el, {attributes: true});
        });
    """)


def exercise_recovery(page, host):
    """Une coupure pendant la parole garde le début et la fin de la phrase."""
    from services.main import app
    shared_input(page)
    page.add_init_script("""
        window.RTCPeerConnection = class {
          addTrack() {}
          createDataChannel() {
            return window.events = {readyState: 'open', send(){}, close(){}};
          }
          createOffer() { return {sdp: 'v=0'}; }
          setLocalDescription(s) { this.localDescription = s; }
          setRemoteDescription() { emit('session.created'); }
          close() {}
        };
        window.emit = (type, params={}) => events.onmessage({data:JSON.stringify({type,...params})});
    """)
    sessions = []

    def connect(route):
        sessions.append(True)
        if len(sessions) == 1:
            route.fulfill(status=503, json={"detail": "VOICE_BILLING"})
        else:
            route.fulfill(json={"sdp": "v=0"})

    page.route("**/v2/realtime", connect)
    notice = page.locator("#webNotice")
    with patch.object(app.state, "protected", True), patch.dict(os.environ, OPENAI_API_KEY="test", RIHLA_PREVIEW_FOCUS="0"), \
            patch.object(speech, "recognize", return_value="les toilettes") as decode:
        page.goto(host)
        expect(notice).to_contain_text("facturation", timeout=12000)
        expect(notice).not_to_contain_text("transmis à OpenAI")
        page.locator(".retryVoice").click(timeout=10000)
        expect(notice).to_contain_text("Realtime ✓")
        expect(page.locator("#mic")).to_have_attribute("data-phase", "listening")
        page.evaluate("""() => {
          const mic = document.querySelector('#mic');
          const watch = new MutationObserver(() => {
            if (mic.dataset.phase !== 'hearing') return;
            watch.disconnect();
            emit('error', {error:{type:"rate_limit_error"}});
          });
          watch.observe(mic, {attributes:true});
          talk();
        }""")
        expect(notice).to_contain_text("Limite temporaire")
        expect(page.locator("#intentTitle")).to_contain_text("toilettes")
        expect(page.locator("#capturedText")).to_have_text("les toilettes")
        assert len(sessions) == 2
        assert page.evaluate("calls === 1 && disabled === 0 && tracks.every(t => t.readyState === 'live')")
        decode.assert_called_once()
        # Une coupure à la détection n’aurait conservé que les 320 ms de prélecture.
        assert len(decode.call_args.args[0]) > 16000
        page.locator("#end").click()


def exercise_direct(page, host):
    """La même capture survit au silence, aux échanges, à la correction et au retour."""
    from services.main import app
    ui = page.locator
    page.emulate_media(reduced_motion="no-preference")
    shared_input(page)
    results = ["Tu m'entends ?", "On peut discuter ?", "Où sont les toilettes ?"]
    frames = []
    routes = []
    page.on("request", lambda r: frames.append(r.url) if "/vision/" in r.url else None)
    page.on("request", lambda r: routes.append(r.url) if r.url.endswith("/v2/route") else None)

    def same_capture():
        assert page.evaluate("""calls === 1 && disabled === 0 &&
            tracks.every(t => t.enabled && t.readyState === 'live') &&
            document.querySelector('#localVideo')?.srcObject?.getVideoTracks()[0] === tracks[0]""")

    replies = iter(results)

    def decode(raw, lang, *, partial=False):
        return "" if partial else next(replies)

    with patch.object(app.state, "protected", True), patch.dict(os.environ, RIHLA_PREVIEW_FOCUS="0"), \
            patch.object(speech, "recognize", side_effect=decode):
        page.goto(host)
        expect(ui("#stopVideo")).to_be_visible()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        assert not frames
        assert page.evaluate("shapes.size >= 2 && !document.querySelector('.portrait').dataset.mouth")
        page.wait_for_timeout(10700)
        same_capture()
        expect(ui("#voiceStatus")).to_contain_text("Aucun son reçu")
        for query, answer in zip(results[:2], ("entends bien", "compagnie")):
            expect(ui("#mic")).to_have_attribute("data-phase", "listening")
            page.evaluate("talk()")
            expect(ui("#reply")).to_contain_text(answer)
            expect(ui("#capturedText")).to_be_visible()
            expect(ui("#capturedText")).to_have_text(query)
            expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        page.evaluate("talk()")
        expect(ui("#intentTitle")).to_contain_text("toilettes")
        expect(ui("#capturedText")).to_have_text(results[-1])
        expect(ui("#voiceClock")).to_be_visible()
        ui("#editCaptured").click()
        expect(ui("#question")).to_have_value(results[-1])
        expect(ui("#checkRequest")).to_be_hidden()
        # L'ancienne proposition ne doit jamais partir pendant la saisie.
        page.wait_for_timeout(3800)
        expect(ui("#guide")).to_be_hidden()
        assert not routes
        same_capture()
        ui("#question").fill("Comment me rendre à la porte A03 ?")
        ui("#send").click()
        expect(ui("#destination")).to_contain_text("A03")
        assert len(routes) == 1
        same_capture()
        ui("#back").click()
        expect(ui("#guide")).to_be_hidden()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        same_capture()
        ui("#sound").click()
        # Tester la fin réelle du plan en gardant les deux mêmes pistes.
        page.emulate_media(reduced_motion="reduce")
        ui("#services").click()
        ui("#content button").filter(has_text="prière").click()
        expect(ui("#routeFinish img")).to_be_visible(timeout=9000)
        expect(ui("#home")).to_be_visible(timeout=13000)
        expect(ui("#mic")).to_have_attribute("data-phase", "listening")
        expect(ui("#capturedText")).to_be_empty()
        same_capture()
        assert not frames
        ui("#liveCamera").click()
        ui("#cameraPanel .major").click()
        expect(ui(".cameraModel")).to_contain_text("OpenCV", timeout=9000)
        assert frames
        expect(ui("#localVideo")).to_have_count(0)
        assert page.evaluate("calls === 1 && disabled === 0 && tracks.every(t => t.readyState === 'live')")
        ui("#liveCamera").click()
        same_capture()
        ui("#mic").click()
        assert page.evaluate("tracks[0].readyState === 'live' && tracks[1].readyState === 'ended'")
        ui("#end").click()
        assert page.evaluate("tracks.every(t => t.readyState === 'ended')")
        expect(ui("#capturedText")).to_be_empty()
        expect(ui("#captured")).to_be_hidden()
        print("Deux échanges, silence, caméra et micro", page.evaluate("({calls,disabled,visemes:shapes.size})"), flush=True)


def exercise_refusal(page, host):
    from services.main import app
    page.add_init_script("""
        window.requests = 0;
        navigator.mediaDevices.getUserMedia = async () => {
            requests++;
            throw new DOMException("denied", "NotAllowedError");
        };
    """)
    with patch.object(app.state, "protected", True):
        page.goto(host)
        expect(page.locator("#error")).to_contain_text("séparément")
        expect(page.locator("#localVideo")).to_have_count(0)
        page.locator("#question").fill("Comment tu t'appelles ?")
        page.locator("#send").click()
        expect(page.locator("#reply")).to_contain_text("NourIA")
        assert page.evaluate("requests === 1")


if __name__ == "__main__":
    from browser_courtesy import exercise_courtesy

    with TemporaryDirectory() as folder, patch.dict(os.environ, RIHLA_INTERACTIVE="1"):
        wav = Path(folder) / "capture.wav"
        source = Path(__file__).resolve().parents[1] / "apps/terminal/voice/coffee-fr.mp3"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(source), "-ac", "1",
                        "-ar", "48000", "-af", "apad=pad_dur=6", str(wav)], check=True)
        with demo() as host, sync_playwright() as p, patch.object(speech, "available", return_value=True):
            browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"), args=[
                "--disable-webgl", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                f"--use-file-for-fake-audio-capture={wav}%noloop",
            ])
            try:
                errors = []
                only = os.getenv("ONLY", "").split(",")
                for test in (exercise, exercise_focus, exercise_focus_solo, exercise_focus_group, exercise_focus_mask,
                             exercise_focus_realtime, exercise_auto,
                             exercise_kits, exercise_courtesy, exercise_device, exercise_interrupt,
                             exercise_direct, exercise_refusal, exercise_realtime, exercise_journey, exercise_manual_qr,
                             exercise_early, exercise_languages,
                             exercise_confidence, exercise_silent_track,
                             exercise_key_refused, exercise_recovery, exercise_near_realtime, exercise_noisy, exercise_constant_tone):
                    if only != [""] and test.__name__ not in only:
                        continue
                    page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
                    page.on("pageerror", lambda error: errors.append(str(error)))

                    if test == exercise:
                        with patch.object(speech, "recognize", return_value="R X cent un") as recognize:
                            test(page, host)
                            final = [call for call in recognize.call_args_list if not call.kwargs.get("partial")]
                            assert len(final) == 1, [(len(c.args[0]), c.args[1]) for c in final]
                            assert any(call.kwargs.get("partial") for call in recognize.call_args_list)
                            data, lang = final[0].args
                            assert 9600 <= len(data) <= 320000 and any(data) and lang == "auto"
                    else:
                        test(page, host)
                    print(test.__name__, "OK", flush=True)
                    page.close()
                assert not errors, errors
            finally:
                if errors:
                    print(errors)
                browser.close()
