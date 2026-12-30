"""Recette du parcours immersif sur serveur local jetable.

Le clip joue le rôle de capteur et les MP3 passent par le vrai lecteur du
navigateur. Seuls le micro et le clavier du scanner USB sont simulés.
"""

from os import environ
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

URL = environ.get("RIHLA_BASE_URL", "http://127.0.0.1:8765").rstrip("/")
if urlsplit(URL).hostname not in {"localhost", "127.0.0.1"}:
    raise ValueError("La recette exige une borne locale de démonstration.")


def exercise_immersive(page):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.add_init_script("""
      window.prompts = [];
      const NativeAudio = window.Audio;
      window.Audio = function(src) {
        const clip = new NativeAudio(src);
        clip.addEventListener("playing", () => {
          window.prompts.push(src);
          document.body.dataset.lastPrompt=src;
        });
        return clip;
      };
      window.SpeechRecognition = class {
        start() { window.currentMic = this; }
        abort() { window.currentMic = null; }
      };
    """)
    # Couverture explicite du pack MP3 historique sélectionné dans la console.
    def legacy_voice(route):
        response = route.fetch()
        route.fulfill(response=response, json={**response.json(), "voice_style": "male"})
    page.route("**/v2/status?*", legacy_voice)
    page.goto(URL + "/?reader=usb")
    expect(page.locator(".flight").first).to_be_enabled()
    expect(page.locator("#end")).to_be_hidden()
    expect(page.locator("#home .portrait img.front")).to_be_visible()
    expect(page.locator("#robot")).to_be_hidden()
    expect(page.locator("#stage")).to_have_attribute("data-portrait", "ready")
    # Source opérateur unique. Aucune interaction tactile avant le salut.
    auth = {"Authorization": "Bearer " + environ["RIHLA_ADMIN_TOKEN"], "X-Rihla": "1"}
    source = URL + "/v2/admin/source"
    params = {"role": "kiosk", "kiosk": "B01", "source": "01"}
    assert page.request.post(source, headers=auth, data=params).ok
    try:
        expect(page.locator("body")).to_have_attribute("data-last-prompt", "/voice/greet-fr.mp3", timeout=10000)
        expect(page.locator("#stage")).to_have_attribute("data-pose", "wave")
        assert page.evaluate("window.prompts") == ["/voice/greet-fr.mp3"]
        # Un appui légèrement prolongé pendant le salut doit rester sur le
        # même départ, même si une nouvelle image a été affichée entre-temps.
        page.locator('[data-flight="RX101"]').click(delay=125)
        expect(page.locator("#destination")).to_contain_text("A03")
        expect(page.locator("body")).to_have_attribute("data-last-prompt", "/voice/early-fr.mp3")
        expect(page.locator("#end")).to_be_hidden(timeout=13000)
        expect(page.locator("#guide")).to_be_hidden()
        assert page.evaluate("window.prompts") == ["/voice/greet-fr.mp3", "/voice/early-fr.mp3"]
    finally:
        assert page.request.post(source, headers=auth, data={**params, "source": "off"}).ok

    def ask(question):
        page.locator("#question").fill(question)
        page.locator("#send").click()

    def speak(question):
        page.evaluate("text => window.currentMic.onresult({results: [[{transcript:text}]]})", question)

    ask("Où est ma porte ?")
    expect(page.locator("#reply")).to_contain_text("numéro de vol")
    page.locator("#mic").click()
    page.locator("#content .major").click()
    expect(page.locator("#stage")).to_have_attribute("data-pose", "listen")
    speak("Je veux scanner mon billet")
    expect(page.locator("#modal #stage")).to_have_attribute("data-pose", "point")
    expect(page.locator("body")).to_have_attribute("data-last-prompt", "/voice/scan-fr.mp3")
    reader = page.locator('#content input[type="password"]')
    expect(reader).to_be_focused()
    reader.fill("RX102")
    reader.press("Enter")
    expect(page.locator("#content h2")).to_contain_text("RX102")
    expect(page.locator("#guide")).to_be_hidden()
    page.locator("#content button").last.click()
    page.evaluate("currentMic.onresult({results: [[{transcript:'oui',confidence:.21}]]})")
    expect(page.locator("#guide")).to_be_hidden()
    expect(page.locator("#modalNotice")).to_contain_text("oui")
    page.locator("#content button").last.click()
    speak("oui")
    expect(page.locator("#destination")).to_have_text("Porte A01")
    expect(page.locator("body")).to_have_attribute("data-last-prompt", "/voice/tight-fr.mp3")
    expect(page.locator("#advice")).to_contain_text("risquez d’être en retard")
    for option in ("coffee", "stay", "shop"):
        expect(page.locator("#" + option)).to_be_hidden()
    ask("Puis-je prendre un café avant l’embarquement ?")
    expect(page.locator("#reply")).to_be_visible()
    expect(page.locator("#destination")).to_have_text("Porte A01")
    expect(page.locator("#stats dd").last).to_have_text("-13 min")
    page.locator("#back").click()
    ask("Où est ma porte ?")
    expect(page.locator("#reply")).to_contain_text("numéro de vol")
    page.emulate_media(reduced_motion="reduce")
    ask("Je veux rejoindre le vol RX101 sans escaliers.")
    expect(page.locator("#firstStep")).to_contain_text("À droite · Est")
    expect(page.locator("#mobility")).to_be_visible()
    expect(page.locator("#map svg")).to_be_visible()
    expect(page.locator("#film video")).to_have_count(0)
    expect(page.locator("#end")).to_be_in_viewport()
    page.locator("#mic").click()
    page.locator("#content .major").click()
    speak("Je veux visiter la boutique Atlas")
    expect(page.locator("#steps .pause")).to_contain_text("Boutique Atlas")
    expect(page.locator("#mobility")).to_be_visible()
    expect(page.locator("#stats dd").last).to_have_text("+39 min")
    page.locator("#mic").click()
    speak("Je préfère attendre ici")
    expect(page.locator("#advice")).to_contain_text("15:49")
    expect(page.locator("#shop")).to_be_hidden()
    page.locator("#end").click()
    for language in ["en", "ar", "es", "ma"]:
        page.locator(f'[data-lang="{language}"]').click()
        page.locator("#demo").click()
        page.locator("#tryWelcome").click()
        folder = "/voice"
        expect(page.locator("body")).to_have_attribute("data-last-prompt", f"{folder}/greet-{language}.mp3")
        page.locator("#scan").click()
        expect(page.locator("body")).to_have_attribute("data-last-prompt", f"/voice/scan-{language}.mp3")
        page.locator("#close").click()
        page.locator('[data-flight="RX101"]').click()
        expect(page.locator("#shop")).to_contain_text({
            "en": "family", "ar": "العائلة", "es": "familia", "ma": "للعائلة كاملة",
        }[language])
        if language == "en":
            expect(page.locator("body")).to_have_attribute("data-last-prompt", "/voice/early-en.mp3")
        else:
            assert f"/voice/early-{language}.mp3" not in page.evaluate("window.prompts")
        page.locator("#end").click()
    assert not errors, errors
    print("NourIA • Présence, avatar, audio, scan USB simulé, confirmation et guidage vérifiés.")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=environ.get("RIHLA_BROWSER"),
            args=["--enable-unsafe-swiftshader", "--autoplay-policy=no-user-gesture-required"],
        )
        try:
            exercise_immersive(browser.new_page(viewport={"width": 1366, "height": 768}))
        finally:
            browser.close()
