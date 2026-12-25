"""Confort sur demande et séparation de deux voyageurs, sur une borne éphémère."""

import os
import re

from playwright.sync_api import expect, sync_playwright

from browser_directions import demo


COMFORT_OPTIONS = ("Contraste élevé", "Parler plus lentement", "Commandes à hauteur réduite")


def close_session(page):
    with page.expect_response("**/v2/end") as end:
        page.locator("#end").click()
    assert end.value.ok
    expect(page.locator("#end")).to_be_hidden()
    expect(page.locator("#guide")).to_be_hidden()
    expect(page.locator("#turnCue")).to_be_hidden()
    expect(page.locator("#couponCard, #routeQr")).to_have_count(0)
    expect(page.locator("#question")).to_have_value("")
    expect(page.locator("#comfortOffer")).to_be_hidden()
    expect(page.locator("#home")).to_be_visible()
    expect(page.locator("html")).to_have_attribute("lang", "fr")
    expect(page.locator("html")).to_have_attribute("dir", "ltr")
    expect(page.locator("#sound")).to_have_attribute("aria-pressed", "false")
    expect(page.locator("#access")).to_have_attribute("aria-pressed", "false")
    expect(page.locator("html:is(.contrast, .seated, .large)")).to_have_count(0)


def offer(page):
    page.locator("#demo").click()
    page.locator("#tryComfort").click()
    expect(page.locator("#stage")).to_have_attribute("data-pose", "wave")
    prompt = page.locator("#comfortOffer")
    expect(prompt).to_be_visible(timeout=8500)
    expect(prompt).to_contain_text("sans escaliers")
    assert page.locator("#comfortText").inner_text() in page.evaluate("spoken")
    expect(page.locator("#access")).to_have_attribute("aria-pressed", "false")
    expect(page.locator("html:is(.contrast, .seated, .large)")).to_have_count(0)
    # La proposition ne qualifie jamais la personne qui se présente.
    transcript = prompt.inner_text() + " " + page.evaluate("spoken.join(' ')")
    assert not re.search(r"\b(?:âgée?|âge|senior|handicap\w*|déficien\w*)\b", transcript, re.I)


def comfort(page):
    offer(page)
    page.locator("#comfortYes").click()
    expect(page.locator("#comfortOffer")).to_be_hidden()
    expect(page.locator("html.large.contrast.seated")).to_have_count(1)
    assert 0 < page.evaluate("rates.at(-1)") < 1
    expect(page.locator("#access")).to_have_attribute("aria-pressed", "true")
    page.locator("#access").click()
    for option in COMFORT_OPTIONS:
        expect(page.get_by_role("checkbox", name=option)).to_be_checked()
    expect(page.locator("#content input:checked")).to_have_count(5)
    page.locator("#close").click()
    with page.expect_response("**/v2/route") as route:
        page.locator('[data-flight="RX101"]').click()
    assert route.value.request.post_data_json["accessible"]
    assert all(step["step_free"] for step in route.value.json()["payload"]["steps"])
    expect(page.locator("#mobility")).to_contain_text("sans marches")
    close_session(page)

    # La proposition peut être déclinée. Les préférences ne sont pas mémorisées.
    offer(page)
    page.locator("#comfortNo").click()
    expect(page.locator("#comfortOffer")).to_be_hidden()
    page.locator("#access").click()
    expect(page.locator("#content input:checked")).to_have_count(0)
    page.locator("#close").click()
    page.locator("#end").click()

    # Interagir avant l'annonce doit annuler la suggestion différée.
    page.emulate_media(reduced_motion="no-preference")
    page.locator("#demo").click()
    page.locator("#tryComfort").click()
    expect(page.locator("body[data-arrival] #salute")).to_be_visible()
    expect(page.locator("#stageSlot")).to_have_css("position", "fixed")
    page.locator("#question").press("B")
    expect(page.locator("#salute")).to_be_hidden()
    page.emulate_media(reduced_motion="reduce")
    page.locator("#question").press("Backspace")
    page.wait_for_timeout(5600)
    expect(page.locator("#comfortOffer")).to_be_hidden()
    page.locator("#end").click()


def independent_options(page):
    access = page.locator("#access")
    for option in COMFORT_OPTIONS:
        access.click()
        expect(page.locator("#content input:checked")).to_have_count(0)
        page.get_by_role("checkbox", name=option).check()
        page.locator("#content .major").click()
        expect(access).to_have_attribute("aria-pressed", "true")
        page.locator('[data-lang="es"]').click()
        expect(access).to_have_attribute("aria-pressed", "true")
        access.click()
        expect(page.locator("#content input:checked")).to_have_count(1)
        page.locator("#close").click()
        page.locator("#end").click()
        expect(access).to_have_attribute("aria-pressed", "false")


def commercial_refusal(page):
    for lang, code, direction, gate, no_coffee, bags, no_offer in (
        ("es", "es", "ltr", "Puerta", "Sin café", "bolsos", "No gracias"),
        ("ma", "ary", "rtl", "البوابة", "ما بغيتش قهوة", "الصاكات", "باراكا"),
    ):
        page.locator(f'[data-lang="{lang}"]').click()
        expect(page.locator("html")).to_have_attribute("lang", code)
        expect(page.locator("html")).to_have_attribute("dir", direction)
        with page.expect_response("**/v2/session") as session:
            page.locator('[data-flight="RX101"]').click()
        assert session.value.request.post_data_json["lang"] == lang
        expect(page.locator("#destination")).to_have_text(gate + " A03")
        expect(page.locator("#mobility")).to_be_hidden()
        expect(page.locator("#shop")).to_be_visible()
        expect(page.locator("#coffee")).to_be_visible()
        page.locator("#question").fill(no_coffee)
        page.locator("#send").click()
        expect(page.locator("#reply")).to_contain_text(bags)
        page.locator("#question").fill(no_offer)
        with page.expect_response("**/v2/route") as response:
            page.locator("#send").click()
        assert response.value.json()["payload"]["advice"] == "STAY_SELECTED"
        expect(page.locator("#shop")).to_be_hidden()
        expect(page.locator("#coffee")).to_be_hidden()
        expect(page.locator("#couponCard")).to_have_count(0)
        # Revenir à l'itinéraire direct ne doit pas réactiver la sollicitation.
        with page.expect_response("**/v2/route"):
            page.locator("#stay").click()
        expect(page.locator("#guide")).to_be_visible()
        expect(page.locator("#shop")).to_be_hidden()
        expect(page.locator("#coffee")).to_be_hidden()
        close_session(page)


def equipment_offer(page, url):
    # Signal synthétique du capteur opérateur. Les images ne sont pas accessibles à la page.
    page.add_init_script("""
        window.EventSource = class {
          constructor() { window.presence = this; }
          close() {}
        };
        window.signal = (state, hint) => window.presence.onmessage({
          data:JSON.stringify({kiosk:"B01",state,comfort_hint:hint})
        });
    """)
    page.goto(url)
    expect(page.locator("#services")).to_be_enabled()
    page.evaluate("signal('present',false)")
    expect(page.locator("#end")).to_be_visible()
    expect(page.locator("#comfortOffer")).to_be_hidden()
    page.evaluate("signal('present',true)")
    expect(page.locator("#comfortOffer")).to_be_visible(timeout=6500)
    page.locator("#comfortNo").click()
    page.evaluate("signal('present',true)")
    page.wait_for_timeout(500)
    expect(page.locator("#comfortOffer")).to_be_hidden()
    page.evaluate("signal('absent',false)")
    expect(page.locator("#end")).to_be_hidden(timeout=6000)


def no_shop(page, url):
    from services.terminal.runtime import lab
    from services.terminal.schemas import Settings
    lab.configure(Settings(voice_style="system", shopping_minutes=65))
    page.goto(url)
    page.locator('[data-flight="RX101"]').click()
    expect(page.locator("#coffee")).to_be_visible()
    expect(page.locator("#shop")).to_be_hidden()
    page.locator("#question").fill("Pas de café")
    page.locator("#send").click()
    expect(page.locator("#advice")).to_contain_text("15:55")
    expect(page.locator("#destination")).to_contain_text("A03")
    close_session(page)


def exercise(page, url):
    page.set_default_timeout(9000)
    page.add_init_script("""
        window.spoken = [];
        window.rates = [];
        speechSynthesis.speak = item => {
            spoken.push(item.text);
            rates.push(item.rate);
            queueMicrotask(() => item.onend?.());
        };
        window.sensorCalls = 0;
        navigator.mediaDevices.getUserMedia = async () => {
            sensorCalls++;
            throw new Error('Unexpected camera request');
        };
    """)
    vision_requests = []
    page.on("request", lambda r: vision_requests.append(r.url) if "/v2/vision/" in r.url else None)
    page.goto(url)
    expect(page.locator("#services")).to_be_enabled()
    comfort(page)
    commercial_refusal(page)
    independent_options(page)
    no_shop(page, url)
    equipment_offer(page, url)
    assert not vision_requests, vision_requests
    assert page.evaluate("sensorCalls") == 0


if __name__ == "__main__":
    with demo() as host, sync_playwright() as p:
        # Les textes et le débit sont capturés avant toute synthèse système.
        from services.terminal.runtime import lab
        from services.terminal.schemas import Settings

        lab.configure(Settings(voice_style="system"))
        browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 840}, reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda error: errors.append(error))
            exercise(page, host)
            assert not errors, errors
            print("NourIA • Confort, refus, espagnol, darija et fin de session vérifiés.")
        finally:
            browser.close()
