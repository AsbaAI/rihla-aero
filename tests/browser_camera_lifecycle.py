"""Cycle de vie des capteurs virtuels sur Chromium et WebKit mobile."""
import os
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from browser_directions import demo
from browser_interactive import api, proximity, speech


def moving_preview(page):
    # WebKit peut rester à HAVE_FUTURE_DATA même si la caméra fonctionne.
    # Vérifier la progression réelle de la vidéo sur les deux moteurs.
    preview = page.locator("#localVideo")
    expect(preview).to_be_visible()
    page.wait_for_function("""start => {
        const v = document.querySelector('#localVideo');
        return v && !v.paused && v.videoWidth > 0 && v.readyState >= 2 && v.currentTime > start + .15;
    }""", arg=preview.evaluate("v => v.currentTime"), timeout=6500)


def wait_for_someone(page, notice="Micro coupé"):
    """La mire de Chrome ne montre personne : micro éteint, aucune conversation."""
    expect(page.locator("#voiceStatus")).to_contain_text(notice, timeout=12000)
    expect(page.locator("#mic")).not_to_have_attribute("data-phase", "listening")


# Un passager simulé : son visage, ses lèvres et sa voix dans les mêmes pistes.
ACTOR = """{
      window.moving = window.mask = false;
      window.person = 'near'; // 'far' ou 'none'
      window.calls = 0;
      navigator.mediaDevices.getUserMedia = async () => {
        calls++;
        const image = new Image();
        image.src = '/portrait/01.webp';
        await image.decode();
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = 224;
        const ctx = canvas.getContext('2d');
        const video = canvas.captureStream(20);
        const ac = new AudioContext();
        ac.resume();
        document.addEventListener("pointerdown", () => ac.resume());
        const dest = ac.createMediaStreamDestination();
        const sample = await ac.decodeAudioData(await (await fetch('/voice/coffee-fr.mp3')).arrayBuffer());
        let start = -1;
        window.talk = () => {
          const clip = ac.createBufferSource();
          clip.buffer = sample;
          clip.connect(dest);
          start = ac.currentTime;
          clip.start(0, .4, .7);
        };
        let open = false;
        const timer = setInterval(() => {
          if (!video.active) return clearInterval(timer);
          ctx.fillStyle = '#8a8f96';
          ctx.fillRect(0, 0, 224, 224);
          if (person === 'none') return;
          // Le même visage, deux fois plus loin.
          if (person === 'far') return ctx.drawImage(image, 72, 60, 80, 100);
          ctx.drawImage(image, 0, 0, 224, 280);
          if (mask) {
            ctx.fillStyle = 'rgb(90,175,205)';
            ctx.fill(new Path2D('M93 83 L114 78 L135 83 L132 102 L114 109 L96 102 Z'));
          } else if (moving && ac.currentTime - start < .7) {
            open = !open;
            ctx.fillStyle = '#351220';
            ctx.fillRect(106, 91, 16, open ? 6 : 1);
          }
        }, 50);
        window.voice = dest.stream.getAudioTracks()[0];
        return new MediaStream([...video.getTracks(), ...dest.stream.getTracks()]);
      };
}"""


def presence(page, host):
    """Micro éteint sans personne à 1 m, NourIA assise ; à l'approche elle se lève et salue."""
    from services.main import app
    page.add_init_script(ACTOR + "\nwindow.person = 'none';")
    ui = page.locator
    silent = "window.voice && !voice.enabled && voice.readyState === 'live'"
    with patch.object(app.state, "protected", True), patch.dict(os.environ, RIHLA_PREVIEW_FOCUS="1"), \
            patch.object(speech, "recognize", return_value="Où sont les toilettes ?") as decode:
        page.goto(host)
        moving_preview(page)
        if ui("#resumeAudio").is_visible():
            ui("#resumeAudio").click()
        else:
            page.mouse.click(10, 10)
        wait_for_someone(page)
        expect(ui("#stage")).to_have_attribute("data-approach", "away")
        page.evaluate("person = 'far'; talk()")
        page.wait_for_timeout(1800)
        assert page.evaluate(silent) and not decode.called
        expect(ui("#stage")).to_have_attribute("data-approach", "away")
        page.evaluate("person = 'near'")
        expect(ui("#stage")).to_have_attribute("data-approach", "near", timeout=6000)
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        expect(ui("#voiceStatus")).to_contain_text("Parlez face", timeout=9000)
        assert page.evaluate("voice.enabled")
        # Départ : la piste s'éteint, sans fermer la conversation ni le périphérique.
        page.evaluate("person = 'none'")
        page.wait_for_function("() => " + silent, timeout=7000)
        expect(ui("#stage")).to_have_attribute("data-approach", "away")
        page.evaluate("talk()")
        page.wait_for_timeout(1500)
        assert not decode.called
        page.evaluate("person = 'near'")
        page.wait_for_function("() => voice.enabled", timeout=6000)
        page.wait_for_timeout(600)
        page.evaluate("talk()")
        expect(ui("#intentTitle")).to_contain_text("toilettes", timeout=8000)
        assert page.evaluate("calls === 1")
        ui("#end").click()


def personal_focus(page, host):
    """Le vrai Worker YuNet reste local et filtre la même voix sur trois scènes."""
    from services.main import app
    page.add_init_script(ACTOR)
    frames = []
    page.on("request", lambda r: frames.append(r.url) if "/vision/" in r.url and r.method == "POST" else None)
    ui = page.locator
    with patch.object(app.state, "protected", True), patch.dict(os.environ, RIHLA_PREVIEW_FOCUS="1"), \
            patch.object(speech, "recognize", return_value="Où sont les toilettes ?") as decode:
        page.goto(host)
        moving_preview(page)
        if ui("#resumeAudio").is_visible():
            ui("#resumeAudio").click()
        else:
            page.mouse.click(10, 10)
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        expect(ui("#voiceStatus")).to_contain_text("Parlez face", timeout=9000)
        # L'emprunt de la caméra avant par le compteur doit garder le
        # microphone muet jusqu'au retour du cadrage, sans autre permission.
        ui("#liveCamera").click()
        ui("#cameraPanel .major").click()
        expect(ui("#voiceStatus")).to_contain_text("Caméra occupée")
        page.evaluate("window.moving = true; talk()")
        page.wait_for_timeout(1200)
        assert not decode.called
        ui("#liveCamera").click()
        moving_preview(page)
        expect(ui("#voiceStatus")).to_contain_text("Parlez face", timeout=9000)
        frames.clear()
        # Lèvres immobiles à l'image : la personne seule est quand même écoutée.
        page.evaluate("window.moving = false")
        page.evaluate("talk()")
        expect(ui("#intentTitle")).to_contain_text("toilettes", timeout=6000)
        ui("#checkNo").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=10000)
        before = decode.call_count
        page.evaluate("window.mask = true; window.moving = false")
        page.wait_for_timeout(2100)
        page.evaluate("talk()")
        expect(ui("#intentTitle")).to_contain_text("toilettes", timeout=6000)
        assert decode.call_count > before and page.evaluate("calls === 1") and not frames
        expect(ui("#voiceClock")).to_be_hidden()
        ui("#end").click()
        expect(ui("#stopVideo")).to_be_hidden()


def recover_permissions(page, host):
    """Un refus ne lance aucune boucle, même au retour du sélecteur d’applications."""
    from services.main import app
    page.add_init_script("""{
        const acquire = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        window.calls = [];
        window.mediaTracks = [];
        navigator.mediaDevices.getUserMedia = async c => {
            calls.push([!!c.audio, !!c.video]);
            if (calls.length === 1) throw new DOMException("denied", "NotAllowedError");
            const stream = await acquire(c);
            mediaTracks.push(...stream.getTracks());
            return stream;
        };
        window.visibility = hidden => {
            Object.defineProperty(document, "hidden", {configurable:true, value:hidden});
            document.dispatchEvent(new Event("visibilitychange"));
        };
    }""")
    ui = page.locator
    with patch.object(app.state, "protected", True):
        page.goto(host)
        expect(ui("#error")).to_contain_text("réglages du site")
        expect(ui("#retryMedia")).to_be_visible()
        assert page.evaluate("calls.length === 1")
        ui("#retryMedia").click()
        moving_preview(page)
        wait_for_someone(page)
        assert page.evaluate("mediaTracks.filter(t => t.kind === 'audio').every(t => !t.enabled)")
        # Le bouton reste une commande explicite, sans ouvrir la piste.
        ui("#mic").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        expect(ui("#retryMedia")).to_be_hidden()
        expect(ui("#error")).to_be_hidden()
        ui("#mic").click()
        expect(ui("#retryMedia")).to_have_text("Réactiver le micro")
        ui("#retryMedia").click()
        wait_for_someone(page)
        assert page.evaluate("calls") == [[True, True], [True, True], [True, False]]
        page.evaluate("visibility(true)")
        assert page.evaluate("mediaTracks.every(t => t.readyState === 'ended')")
        page.evaluate("visibility(false)")
        expect(ui("#retryMedia")).to_be_visible()
        assert page.evaluate("calls.length === 3")
        ui("#retryMedia").click()
        moving_preview(page)
        wait_for_someone(page)
        assert page.evaluate("mediaTracks.filter(t => t.kind === 'audio').every(t => !t.enabled)")
        # Le bouton reste une commande explicite, sans ouvrir la piste.
        ui("#mic").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        ui("#end").click()
        assert page.evaluate("calls.length === 4 && mediaTracks.every(t => t.readyState === 'ended')")


def realtime_only(page, host):
    """Sans modèle local, aucune requête Whisper ou activation mains libres implicite."""
    from services.main import app
    page.add_init_script("""{
        window.RTCPeerConnection = class {
            addTrack() {}
            createDataChannel() {
                return window.testChannel = {readyState:"open", send(){}, close(){}};
            }
            createOffer() { return {sdp:"v=0"}; }
            setLocalDescription(d) { this.localDescription = d; }
            setRemoteDescription() {
                testChannel.onmessage({data:JSON.stringify({type:"session.created"})});
            }
            close() {}
        };
    }""")
    local = []
    page.on("request", lambda req: local.append(req.url) if "/v2/transcribe" in req.url else None)
    page.route("**/v2/realtime", lambda route: route.fulfill(json={"sdp": "v=0"}))
    with patch.object(app.state, "protected", True), patch.object(speech, "available", return_value=False), \
            patch.object(api, "face_available", return_value=True), patch.dict(os.environ, OPENAI_API_KEY="test"):
        page.goto(host)
        expect(page.locator("#localVideo")).to_be_visible()
        # Personne devant la borne : aucune session distante n'est ouverte.
        wait_for_someone(page)
        assert not page.evaluate("window.testChannel")
        page.locator("#mic").click()
        expect(page.locator("#webNotice")).to_have_attribute("data-engine", "live", timeout=12000)
        page.locator("#handsFree").click()
        expect(page.locator("#liveNear")).not_to_be_checked()
        page.locator("#content .major").click()
        expect(page.locator("#modalNotice")).to_contain_text("Realtime")
        expect(page.locator("#standby")).to_be_hidden()
        page.locator("#close").click()
        page.locator("#end").click()
        assert not local


def delayed(page, host):
    from services.main import app
    page.add_init_script("""{
        const acquire = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        window.calls = 0;
        navigator.mediaDevices.getUserMedia = async constraints => {
            calls++;
            const stream = await acquire(constraints);
            window.tracks = stream.getTracks();
            await new Promise(resolve => {window.authorize = resolve; document.body.dataset.testReady = 'yes'});
            return stream;
        };
    }""")
    with patch.object(app.state, "protected", True):
        page.goto(host)
        expect(page.locator('body')).to_have_attribute('data-test-ready', 'yes')
        page.locator('[data-lang=en]').click()
        page.evaluate("authorize()")
        moving_preview(page)
        wait_for_someone(page, "Mic off")
        expect(page.locator("html")).to_have_attribute("lang", "en")
        assert page.evaluate("calls === 1 && tracks.length === 2 && tracks.every(t => t.enabled === (t.kind === 'video')) && tracks.every(t => t.readyState === 'live')")
        page.locator('#end').click()
        assert page.evaluate("tracks.every(t => t.readyState === 'ended')")


def flow_only(page, host):
    def status(route):
        response = route.fetch()
        route.fulfill(response=response, json={**response.json(), 'scan': False})
    page.add_init_script("""{
        const schedule = window.setTimeout;
        window.setTimeout = (fn, ms, ...args) =>
            schedule(fn, ms === 30000 && fn.name === 'update' ? 850 : ms, ...args);
    }""")
    page.route("**/v2/status?*", status)
    page.goto(host)
    page.locator('#liveCamera').click()
    expect(page.locator('.cameraModes button').last).to_be_hidden()
    page.locator('#cameraPanel .major').click()
    expect(page.locator('.cameraModel')).to_contain_text("OpenCV")
    with page.expect_response('**/v2/status?*', timeout=6000):
        pass
    expect(page.locator('#cameraPanel')).to_be_visible()
    page.locator('#liveCamera').click()


def handoff(page, host):
    page.add_init_script("""{
        window.captures = [];
        const acquire = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        navigator.mediaDevices.getUserMedia = async c => {
            const stream = await acquire(c);
            captures.push(...stream.getVideoTracks());
            return stream;
        };
    }""")
    with patch.object(api, 'face_available', return_value=True), patch.object(proximity, 'detect_zone', return_value='away'):
        page.goto(host)
        page.locator('#handsFree').click()
        page.locator('#content .major').click()
        expect(page.locator('.cameraSensor')).to_have_js_property('readyState', 4)
        for _ in range(2):
            page.locator('#liveCamera').click()
            page.locator('#cameraPanel .major').click()
            expect(page.locator('.cameraModel')).to_contain_text('OpenCV')
            page.locator('#liveCamera').click()
            expect(page.locator('.cameraSensor')).to_have_js_property('readyState', 4)
            assert page.evaluate("captures.length === 1 && captures[0].readyState === 'live'")
        page.locator('#standby').click()
        assert page.evaluate("captures.every(t => t.readyState === 'ended')")


if __name__ == '__main__':
    with patch.dict(os.environ, RIHLA_INTERACTIVE='1', RIHLA_AUTO_MEDIA='1', OPENAI_API_KEY=''), \
            demo() as host, sync_playwright() as pw, patch.object(speech, 'available', return_value=True), \
            pw.chromium.launch(executable_path=os.getenv('RIHLA_BROWSER'), args=[
                '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--disable-webgl']) as browser:
        failed = []
        for case in (delayed, flow_only, handoff, recover_permissions, realtime_only, presence, personal_focus):
            page = browser.new_page(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            try:
                case(page, host)
                assert not errors, errors
                print(case.__name__, 'OK', flush=True)
            except Exception as error:
                print(case.__name__, repr(error)[:500], errors, flush=True)
                failed.append(case.__name__)
            finally:
                page.close()
        assert not failed, failed
