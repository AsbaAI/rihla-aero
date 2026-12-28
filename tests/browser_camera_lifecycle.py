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
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        expect(ui("#retryMedia")).to_be_hidden()
        expect(ui("#error")).to_be_hidden()
        ui("#mic").click()
        expect(ui("#retryMedia")).to_have_text("Réactiver le micro")
        ui("#retryMedia").click()
        expect(ui("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        assert page.evaluate("calls") == [[True, True], [True, True], [True, False]]
        page.evaluate("visibility(true)")
        assert page.evaluate("mediaTracks.every(t => t.readyState === 'ended')")
        page.evaluate("visibility(false)")
        expect(ui("#retryMedia")).to_be_visible()
        assert page.evaluate("calls.length === 3")
        ui("#retryMedia").click()
        moving_preview(page)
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
        expect(page.locator("#mic")).to_have_attribute("data-phase", "listening", timeout=12000)
        expect(page.locator("html")).to_have_attribute("lang", "en")
        assert page.evaluate("calls === 1 && tracks.length === 2 && tracks.every(t => t.readyState === 'live')")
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
        for case in (delayed, flow_only, handoff, recover_permissions, realtime_only):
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
