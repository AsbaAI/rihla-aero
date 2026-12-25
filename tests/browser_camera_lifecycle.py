"""Real Chromium media tracks, fake hardware and a local demo server."""
import os
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
from browser_directions import demo
from browser_interactive import api, proximity, shared_input, speech


def delayed(page, host):
    from services.main import app
    shared_input(page)
    page.add_init_script("""{
        const acquire = navigator.mediaDevices.getUserMedia;
        navigator.mediaDevices.getUserMedia = async constraints => {
            const stream = await acquire(constraints);
            await new Promise(resolve => {window.authorize = resolve; document.body.dataset.testReady = 'yes'});
            return stream;
        };
    }""")
    with patch.object(app.state, "protected", True):
        page.goto(host)
        expect(page.locator('body')).to_have_attribute('data-test-ready', 'yes')
        page.locator('[data-lang=en]').click()
        page.evaluate("authorize()")
        expect(page.locator('#localVideo')).to_be_visible()
        assert page.evaluate("calls === 1 && tracks.every(t => t.readyState === 'live')")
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
        for case in (delayed, flow_only, handoff):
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
