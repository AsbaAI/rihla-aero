"""Reprise sur appareils indépendants avec caméra synthétique et code de secours."""
import os

from browser_directions import demo, expect, sync_playwright


def exercise(browser, host):
    errors = []

    def kiosk(name, mobile=False):
        size = {"width": 390, "height": 844} if mobile else {"width": 1280, "height": 850}
        p = browser.new_page(viewport=size, reduced_motion="reduce")
        p.set_default_timeout(10000)
        p.on("pageerror", lambda exc: errors.append(str(exc)))
        p.goto(host + "/?kiosk=" + name)
        expect(p.locator("#kioskLocation")).to_contain_text(name)
        expect(p.locator("#startDemo")).to_be_visible()
        expect(p.locator("#demo")).to_be_hidden()
        expect(p.locator("#services")).to_be_hidden()
        expect(p.locator("#access")).to_be_visible()
        expect(p.locator("#help")).to_be_visible()
        expect(p.locator("#question")).to_be_visible()
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        return p

    a, b, c = kiosk("B01"), kiosk("B02"), kiosk("B03", True)

    def issue(reusable):
        a.locator("#moreActions").click()
        expect(a.locator("#services")).to_be_visible()
        a.locator("#departures").click()
        a.locator('[data-flight="RX103"]').click()
        expect(a.locator("#destination")).to_contain_text("B04")
        a.locator("#move").click()
        expect(a.locator("#remember")).not_to_be_checked()
        if reusable:
            a.locator("#remember").check()
        a.locator("#content .major").click()
        qr = a.locator("#content .journeyQR").get_attribute("src")
        code = a.locator("#content output").inner_text()
        assert len(code) == (12 if reusable else 6)
        assert code not in a.url
        a.locator("#content .major").click()
        expect(a.locator("#guide")).to_be_hidden()
        expect(a.locator("#content output")).to_have_count(0)
        return code, qr

    def enter(p, code):
        p.locator("#content input").fill(code)
        p.locator("#content .major").click()

    def check(p, minutes, clock, arrival):
        expect(p.locator("#destination")).to_contain_text("B04")
        expect(p.locator("#autoLanguage")).to_have_attribute("aria-pressed", "true")
        expect(p.locator("#continuation")).to_contain_text("bon chemin")
        expect(p.locator("#stats")).to_be_hidden()
        p.locator("#schedule").click()
        expect(p.locator("#stats dd").first).to_have_text(f"{minutes} min")
        expect(p.locator("#stats dd").nth(1)).to_have_text(arrival)
        expect(p.locator("#time")).to_have_text(clock)
        expect(p.locator("#stay")).to_be_hidden()
        expect(p.locator("#advice")).to_contain_text("retard")
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert p.evaluate("!localStorage.length && !sessionStorage.length")

    expect(a.locator("#resume")).to_be_hidden()
    a.locator("#access").click()
    for box in a.locator("#content input").all():
        box.check()
    a.locator("#content .major").click()
    code, qr = issue(True)
    b.locator("#resume").click()
    expect(b.locator("#guide")).to_be_hidden()
    b.evaluate("""async src => {
      // La page lit le vrai PNG, capturé en direct puis transmis au décodeur JPEG.
      window.BarcodeDetector = undefined;
      const canvas = document.createElement("canvas"), img = new Image();
      img.src = src;
      await img.decode();
      canvas.width = canvas.height = 500;
      let draw = () => canvas.getContext("2d").drawImage(img, 0, 0, 500, 500);
      navigator.mediaDevices.getUserMedia = async () => {
        window.feed = canvas.captureStream(10);
        draw();
        return feed;
      };
    }""", qr)
    with b.expect_response("**/v2/resume-qr") as r:
        b.locator("#scanJourney").click()
    assert r.value.ok
    check(b, 23, "15:14", "15:37")
    assert b.evaluate("feed.getTracks().every(t => t.readyState === 'ended')")
    expect(b.locator("#move")).to_be_hidden()
    c.locator("#resume").click()
    enter(c, code)
    check(c, 5, "15:32", "15:37")
    expect(c.locator("#firstTurn")).to_have_attribute("data-turn", "right")
    expect(c.locator("#firstStep")).to_contain_text("B04")
    expect(c.locator("#mobility")).to_be_visible()
    for name in ("contrast", "large", "seated"):
        assert c.locator("html").evaluate("(el, c) => el.classList.contains(c)", name)
    expect(b.locator("#guide")).to_be_hidden(timeout=9000)
    c.locator("#forget").click()
    expect(c.locator("#time")).to_have_text("15:00")
    expect(c.locator("#guide")).to_be_hidden()
    c.locator("#resume").click()
    enter(c, code)
    expect(c.locator("#modalNotice")).to_contain_text("invalide")
    c.locator("#close").click()
    c.locator("#end").click()

    once, _ = issue(False)
    c.locator("#resume").click()
    c.evaluate("""() => { navigator.mediaDevices.getUserMedia = async () => {throw Error('denied')} }""")
    c.locator("#scanJourney").click()
    expect(c.locator("#modalNotice")).to_be_visible()
    enter(c, once.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")))
    check(c, 5, "15:26", "15:31")
    expect(c.locator("#forget")).to_be_hidden()
    b.locator("#resume").click()
    enter(b, once)
    expect(b.locator("#modalNotice")).to_contain_text("invalide")
    c.locator("#end").click()
    # Plusieurs demandes au clavier, sans recréer la session ni toucher au micro.
    for question, code, fragment in [
        ("Hello", "en", "Hello"), ("Hola", "es", "Hola"),
        ("كنهضر بالدارجة", "ary", "مرحبا"), ("كيف الحال؟", "ar", "بخير"),
        ("كيف داير؟", "ary", "لاباس"), ("Bonjour", "fr", "Bonjour"),
    ]:
        c.locator("#question").fill(question)
        c.locator("#send").click()
        expect(c.locator("html")).to_have_attribute("lang", code)
        expect(c.locator("#reply")).to_contain_text(fragment)
        expect(c.locator("#autoLanguage")).to_have_attribute("aria-pressed", "true")
    for lang in ["ar", "ma", "es", "en", "fr"]:
        c.locator("#languageMenu").click()
        c.locator(f'[data-lang="{lang}"]').click()
        expect(c.locator("#languages")).to_be_hidden()
        assert c.evaluate("document.documentElement.scrollWidth <= innerWidth"), lang
    assert not errors, errors
    print("B01 → B02 → B03 et B01 → B03, QR, refus caméra, code, préférences et effacement OK")


if __name__ == "__main__":
    os.environ["NOURIA_MODE"] = "presentation"
    with demo() as url, sync_playwright() as driver, driver.chromium.launch(
        executable_path=os.getenv("RIHLA_BROWSER"), args=["--disable-webgl"]
    ) as browser:
        exercise(browser, url)
