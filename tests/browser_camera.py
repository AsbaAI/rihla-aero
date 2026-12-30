"""Essai privé de la caméra dans Chromium, sur des images synthétiques en mémoire."""

import os
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from browser_directions import demo


def exercise(page, host):
    # Le banc monte le module avec le vrai serveur local, sans ouvrir une webcam physique.
    page.route(host + "/camera-fixture", lambda route: route.fulfill(content_type="text/html", body="""
        <!doctype html><html lang="fr"><meta charset="utf-8">
        <meta name="viewport" content="width=device-width">
        <link rel="stylesheet" href="/terminal.css"><link rel="stylesheet" href="/camera.css">
        <main><section class="dialogue">
          <button id="liveCamera">Caméra</button>
          <form id="ask"><input placeholder="Demande"></form>
        </section></main><div style="height:120vh"></div></html>
    """))
    page.goto(host + "/camera-fixture")
    page.evaluate("""async () => {
        const {createCamera} = await import("/camera.js");
        const {api} = await import("/network.js");
        const canvas = document.createElement("canvas");
        canvas.width = 960;
        canvas.height = 540;
        const ctx = canvas.getContext("2d");
        const qr = new Image();
        qr.src = "/v2/ticket/RX102.png";
        await qr.decode();
        window.test = {tracks:[], dates:[], errors:[], side:[], x:null, qr:false};
        setInterval(() => {
            ctx.fillStyle = "white";
            ctx.fillRect(0, 0, 960, 540);
            if (test.qr) ctx.drawImage(qr, 285, 75, 390, 390);
            if (test.x != null) {
                ctx.fillStyle = "black";
                ctx.fillRect(test.x, 70, 100, 380);
            }
        }, 50);
        navigator.mediaDevices.getUserMedia = async constraints => {
            if (constraints.audio) throw Error("microphone");
            test.side.push(constraints.video.facingMode.ideal);
            if (test.refuse) throw new DOMException("refus", "NotAllowedError");
            if (test.delay) await new Promise(resolve => {test.resume = resolve});
            const stream = canvas.captureStream(10);
            test.tracks.push(stream.getVideoTracks()[0]);
            return stream;
        };
        navigator.mediaDevices.enumerateDevices = async () => [
            {kind:"videoinput"}, {kind:"videoinput"}
        ];
        const {session_id} = await api("session", {kiosk:"B01", lang:"fr"});
        const button = document.getElementById("liveCamera");
        window.camera = createCamera({
            button, session:async () => session_id, lang:() => "fr",
            flights:() => [{code:"RX102"}],
            onError:message => test.errors.push(message),
            onTicket:code => {test.ticket = code},
            onPresence:() => {test.welcome = true},
            api:async (path,body,id) => {
                if (body instanceof Blob) {
                    test.dates.push(performance.now());
                    if (body.type !== "image/jpeg" || body.size > 524288) throw Error("frame");
                }
                return api(path,body,id);
            },
        });
        button.onclick = () => camera.open();
    }""")
    panel = page.locator("#cameraPanel")
    start = page.get_by_role("button", name="Accepter et activer")
    page.locator("#liveCamera").click()
    expect(panel).to_be_visible()
    assert not page.evaluate("test.tracks.length || test.dates.length")
    start.click()
    expect(panel.locator(".cameraModel")).to_have_text("OpenCV")
    expect(panel.locator(".cameraStats")).to_contain_text("Mouvements")
    page.evaluate("test.x = 305")
    expect(panel.locator(".cameraStats strong")).to_have_text("1")
    page.evaluate("test.x = 535")
    expect(panel.locator(".cameraStats bdi")).to_have_text("→ 1 ← 0")
    page.evaluate("test.x = 305")
    expect(panel.locator(".cameraStats bdi")).to_have_text("→ 1 ← 1")
    assert page.evaluate("test.dates.every((t,i,a) => !i || t-a[i-1] > 450)")
    assert not page.evaluate("test.welcome")
    page.get_by_role("button", name="Retourner").click()
    page.wait_for_function("() => test.tracks.length === 2")
    assert page.evaluate("test.side") == ["user", "environment"]
    assert page.evaluate("test.tracks[0].readyState") == "ended"
    page.evaluate("scrollTo(0, document.body.scrollHeight)")
    page.locator(".cameraQuickStop").click()
    assert page.evaluate("test.tracks.every(t => t.readyState === 'ended') && !camera.active()")

    page.evaluate("test.x = null; test.qr = true; camera.open(true)")
    expect(panel.locator(".cameraSamples a")).to_have_count(3)
    start.click()
    page.wait_for_function("() => test.ticket === 'RX102'", timeout=10000)
    assert page.evaluate("test.tracks.every(t => t.readyState === 'ended') && !camera.active()")
    assert not page.evaluate("test.errors")

    page.evaluate("test.refuse = true; camera.open()")
    start.click()
    expect(panel).to_be_hidden()
    assert "Autorisez" in page.evaluate("test.errors[0]")
    page.evaluate("test.refuse = false; test.delay = true; camera.open()")
    start.click()
    page.evaluate("camera.stop(); test.resume()")
    page.wait_for_function("() => test.tracks.length === 4 && test.tracks[3].readyState === 'ended'")
    page.evaluate("test.delay = false; test.qr = false; camera.open()")
    start.click()
    expect(panel.locator(".cameraModel")).to_have_text("OpenCV")
    page.evaluate("dispatchEvent(new PageTransitionEvent('pagehide'))")
    assert page.evaluate("test.tracks.every(t => t.readyState === 'ended') && !camera.active()")
    assert len(page.evaluate("test.errors")) == 1


def exercise_proximity(page):
    # Une caméra verticale et des réponses simulées rendent la recette indépendante de YuNet.
    page.evaluate("""async () => {
        const {createProximity} = await import('/proximity.js');
        const canvas = document.createElement('canvas');
        canvas.width = 540;
        canvas.height = 960;
        const ctx = canvas.getContext('2d');
        const render = setInterval(() => ctx.fillRect(0, 0, 540, 960), 60);
        window.approach = {zones: [], errors: [], stops: 0, calls: 0, render};
        navigator.mediaDevices.getUserMedia = async constraints => {
            if (constraints.audio) throw Error('microphone');
            if (approach.refuse) throw new DOMException('refus', 'NotAllowedError');
            const stream = canvas.captureStream(10);
            approach.track = stream.getVideoTracks()[0];
            return stream;
        };
        const replies = ['far', 'middle', 'near', 'away', 'near', 'near', 'middle', 'near', 'near'];
        window.standby = createProximity({
            lang: () => 'fr',
            onZone: zone => approach.zones.push(zone),
            onError: message => approach.errors.push(message),
            onStop: () => approach.stops++,
            api: async (path, jpeg, id, signal) => {
                const bitmap = await createImageBitmap(jpeg);
                if (id || path !== 'vision/proximity?framing=1' || bitmap.width !== 448 ||
                    bitmap.height !== 448 || jpeg.type !== 'image/jpeg') throw Error('format');
                bitmap.close();
                approach.calls++;
                if (replies.length) return {zone: replies.shift()};
                approach.signal = signal;
                await new Promise(resolve => {approach.resolve = resolve});
                return {zone: 'near'};
            },
        });
    }""")
    assert not page.evaluate("standby.active() || approach.track")
    assert page.evaluate("standby.start()")
    sensor = page.locator("video.cameraSensor")
    expect(sensor).to_have_count(1)
    assert sensor.evaluate("""v => v.isConnected && v.muted && v.playsInline &&
        v.getAttribute('aria-hidden') === 'true' && v.srcObject.getVideoTracks()[0] === approach.track &&
        getComputedStyle(v).pointerEvents === 'none' && v.offsetWidth === 1 && v.offsetHeight === 1""")
    page.wait_for_function("() => approach.signal && approach.zones.at(-1) === 'away'", timeout=12000)
    assert page.evaluate("approach.zones") == ["far", "middle", "away", "near", "away"]
    assert page.evaluate("standby.active() && approach.track.readyState === 'live'")
    page.evaluate("dispatchEvent(new PageTransitionEvent('pagehide')); approach.resolve()")
    expect(sensor).to_have_count(0)
    assert page.evaluate("approach.signal.aborted && approach.track.readyState === 'ended'")
    assert page.evaluate("!standby.active() && approach.stops === 1 && !approach.errors.length")
    page.evaluate("clearInterval(approach.render); approach.refuse = true")
    assert not page.evaluate("standby.start()")
    expect(sensor).to_have_count(0)
    assert "Autorisez" in page.evaluate("approach.errors[0]")
    assert page.evaluate("!standby.active() && approach.stops === 2")


if __name__ == "__main__":
    with patch.dict(os.environ, RIHLA_INTERACTIVE="1", RIHLA_YOLO_ONNX=""), demo() as host, sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
        try:
            page = browser.new_page(viewport={"width": 375, "height": 760})
            errors = []
            page.on("pageerror", lambda error: errors.append(error))
            exercise(page, host)
            exercise_proximity(page)
            assert not errors, errors
            print("NourIA • Consentement, OpenCV, passages, QR, proximité, refus et arrêt vérifiés.")
        finally:
            browser.close()
