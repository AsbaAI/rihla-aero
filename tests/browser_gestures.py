"""Test Chromium hors ligne. Deux zones miroir, consentement et caméra locale simulée."""
import os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1] / "apps" / "terminal"
ORIGIN = "https://gestures.invalid/"
PAGE = """
<!doctype html><meta charset="utf-8">
<link rel="stylesheet" href="gestures.css">
<style>
#content figure {margin:0;position:relative;aspect-ratio:16/9;overflow:hidden}
video.mirror {width:100%;height:100%;transform:scaleX(-1)}
[hidden]{display:none!important}
</style>
<div id="content"></div>
<script type="module">
import { openGestures } from "./gestures.js";
import { fanLanguages } from "./fan-languages.js";
window.picks = [];
window.calls = [];
window.movement = "none";
import { openMatch } from "./match.js";
window.openFan = (lang, hint) => {
    window.panel?.close();
    content.replaceChildren();
    const element = (name,text,klass) => {
        const node = document.createElement(name);
        if (text) node.textContent=text;
        if (klass) node.className=klass;
        return node;
    };
    const match = {
        team:"Atlas",opponent:"Lions",stadium:"Stade",city:"Casa",time:"12 h",
        event_id:"GAME1",phase:"upcoming",jersey:true,
        team_color:"#c1272d",opponent_color:"#1559b7",
    };
    window.matchState = {match,vision:true};
    window.panel=openMatch({
        content,scanned:true,t:key=>fanLanguages[lang][key],element,
        state:matchState,jerseyHint:hint,say:text=>window.last=text,
        act:pose=>window.pose=pose
    });
};
navigator.mediaDevices.getUserMedia = async args => {
    calls.push(args);
    if(movement==="deny")throw new Error();
    if(movement==="defer")await new Promise(r=>window.accept=r);
    const canvas=document.createElement("canvas");
    canvas.width=640;canvas.height=360;
    const context=canvas.getContext("2d");
    const stream=canvas.captureStream(12);
    const track=window.track=stream.getVideoTracks()[0];
    const paint=setInterval(()=>{
        if(track.readyState==="ended")return clearInterval(paint);
        context.fillStyle="#222";
        context.fillRect(0,0,640,360);
        context.fillStyle="#efe";
        if(movement==="both"||movement==="right")context.fillRect(60,85,90,170);
        if(movement==="both"||movement==="left")context.fillRect(480,85,90,170);
        if(movement==="body")context.fillRect(0,0,640,360);
    },80);
    return stream;
};
window.start = (lang="fr") => {
    window.panel?.close();
    content.replaceChildren();
    document.documentElement.dir=["ar","ma"].includes(lang)?"rtl":"ltr";
    const options = [{id:"coffee",label:"Café"}, {id:"shop",label:"Boutique"}];
    window.panel=openGestures({content,lang,say:msg=>window.last=msg,
        onSelect:id=>picks.push(id),options});
};
start();
</script>
"""


def check(page):
    errors, network = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    resources = {"": ("text/html", PAGE)}
    for name in ("gestures.js", "gestures.css", "fan-languages.js", "match.js"):
        resources[name] = ("text/css" if name.endswith("css") else "text/javascript",
                           (ROOT / name).read_text(encoding="utf-8"))

    def serve(route):
        key = route.request.url.removeprefix(ORIGIN)
        if key not in resources or route.request.method != "GET":
            network.append(route.request.url)
            route.abort()
        else:
            mime, body = resources[key]
            route.fulfill(status=200, content_type=mime + ";charset=utf-8", body=body)

    page.route("**/*", serve)
    page.set_default_timeout(6000)
    page.goto(ORIGIN)
    button = page.locator(".major")
    status = page.locator(".motionStatus")
    expect(button).to_be_visible()
    assert not page.evaluate("calls")
    page.locator(".motionControls button").last.click()
    assert page.evaluate("picks") == ["shop"] and not page.evaluate("calls")
    page.evaluate("picks=[];start()")
    button.click()
    expect(status).to_contain_text("une seconde")
    for movement in ("both", "body"):
        page.evaluate("v=>movement=v", movement)
        page.wait_for_timeout(1450)
        assert not page.evaluate("picks")
    page.evaluate("movement='left'")
    page.wait_for_function("() => picks.length===1")
    assert page.evaluate("picks") == ["coffee"]
    assert page.evaluate("track.readyState==='ended' && calls.every(c=>c.audio===false)")

    page.evaluate("movement='none';start('ma')")
    button.click()
    expect(status).to_contain_text("ثانية")
    page.evaluate("movement='right'")
    page.wait_for_function("() => picks.length===2")
    assert page.evaluate("picks") == ["coffee", "shop"]
    assert page.evaluate("track.readyState==='ended'")
    page.evaluate("movement='deny';start('es')")
    button.click()
    expect(status).to_contain_text("Cámara no disponible")
    page.locator(".motionControls button").first.click()
    assert page.evaluate("picks") == ["coffee", "shop", "coffee"]
    page.evaluate("movement='defer';start('en')")
    button.click()
    page.evaluate("panel.close();track=null;accept()")
    page.wait_for_function("() => track?.readyState==='ended'")
    camera_calls = page.evaluate("calls.length")
    for lang, cheer, colours in [("es", "Mucha suerte", "colores"), ("ma", "بالتوفيق", "ألوان")]:
        page.evaluate("lang=>openFan(lang,{event_id:'OTHER',side:'team'})", lang)
        expect(page.locator('[data-side][aria-pressed="true"]')).to_have_count(0)
        page.evaluate("panel.update(matchState, {event_id:'GAME1',side:'unknown'})")
        expect(page.locator('[data-side][aria-pressed="true"]')).to_have_count(0)
        page.evaluate("panel.update(matchState, {event_id:'GAME1',side:'team'})")
        expect(page.locator('[data-side="team"]')).to_have_attribute("aria-pressed", "true")
        expect(page.locator(".matchMessage")).to_contain_text(cheer)
        expect(page.locator(".matchMessage")).to_contain_text(colours)
        assert page.evaluate("pose==='cheer' && last.includes('Atlas')")
        page.locator('[data-side="neutral"]').click()
        page.evaluate("panel.update(matchState, {event_id:'GAME1',side:'opponent'})")
        expect(page.locator('[data-side="neutral"]')).to_have_attribute("aria-pressed", "true")
        expect(page.locator(".matchMessage")).not_to_contain_text(colours)
        expect(page.locator(".matchPanel video")).to_have_count(0)
        assert page.evaluate("calls.length") == camera_calls
    assert not errors and not network, (errors, network)


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
        try:
            check(browser.new_page(viewport={"width": 390, "height": 844}, service_workers="block"))
            print("NourIA • Choix par mouvement, consentement et extinction caméra vérifiés.")
        finally:
            browser.close()
