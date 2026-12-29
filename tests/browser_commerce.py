"""Démonstration locale du trajet hors ligne et d’un bon décodé depuis l’écran de la borne."""

from io import BytesIO
import os
from pathlib import Path
import secrets
import socket
import sys
from threading import Thread
import time
from unittest.mock import patch

from PIL import Image
from playwright.sync_api import expect, sync_playwright
import uvicorn
import zxingcpp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.main import app
from services.terminal.runtime import lab
from services.terminal.schemas import Settings


def scan(qr):
    expect(qr).to_be_visible()
    qr.evaluate("image => image.decode()")
    with Image.open(BytesIO(qr.screenshot())) as image:
        return zxingcpp.read_barcode(image).text


def check_arabic_minutes(page, url):
    lab.configure(Settings(guidance=False, voice=True, vision=False, voice_style="system"))
    page.add_init_script("""window.lines = [];
        Object.defineProperty(window, 'speechSynthesis', {value: {
          cancel(){}, getVoices:()=>[], speak(item){ lines.push(item.text); item.onend?.(); }
        }});
    """)
    page.goto(url)
    ui = page.locator
    for lang, question, unit in (("ar", "أين قاعة الصلاة؟", "دقائق"), ("ma", "فين المصلى؟", "دقايق")):
        ui(f'[data-lang="{lang}"]').click()
        if ui("#sound").get_attribute("aria-pressed") == "false":
            ui("#sound").click()
        page.evaluate("lines.length = 0")
        ui("#question").fill(question)
        ui("#send").click()
        duration = f"5 {unit}"
        expect(ui("#firstStep")).to_contain_text(duration)
        expect(ui("#steps")).to_contain_text(duration)
        expect(ui("#stats dd").first).to_have_text(duration)
        assert page.evaluate("lines.join(' ')").count(f"خمس {unit}") == 1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        ui("#routeQr").click()
        assert duration in scan(ui("#routeFinish img"))
        ui("#hideRouteQr").click()
        ui("#end").click()


def exercise(page, url, key):
    page.set_default_timeout(8000)
    page.goto(url)
    page.locator('[data-flight="RX101"]').click()
    page.locator("#routeQr").click()
    route = scan(page.locator("#routeFinish img"))
    assert "A03" in route and "RX101" not in route
    expect(page.locator("#routeFinish [role=timer]")).to_contain_text("8 s")
    page.locator("#hideRouteQr").click()
    page.locator("#coffee").click()
    small = scan(page.locator("#couponCard img"))
    page.locator("#couponCard .passZoom").click()
    voucher = scan(page.locator("#couponDetail img"))
    assert voucher == small and "Cafe Atlas" in voucher and "-10%" in voucher
    page.locator("#close").click()
    page.locator("#coffee").click()
    page.locator("#shop").click()
    page.locator("#couponCard .passZoom").click()
    assert "Boutique Atlas" in scan(page.locator("#couponDetail img"))
    page.locator("#close").click()
    page.locator("#couponCard .plain").click()
    expect(page.locator("#couponCard")).to_have_count(0)
    page.locator("#shop").click()
    expect(page.locator("#stats dd").first).to_have_text("30 min")
    expect(page.locator("#coffee")).to_be_hidden()
    expect(page.locator("#shop")).to_be_hidden()
    page.locator("#end").click()
    page.locator('[data-flight="RX102"]').click()
    expect(page.locator("#guide")).to_be_visible()
    expect(page.locator("#couponCard")).to_have_count(0)
    page.locator("#end").click()
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(url + "/v2/merchant")
    page.locator("#deskKey").fill(key)
    code = page.locator("#deskCode")
    status = page.locator("#deskStatus")
    code.fill(voucher)
    code.press("Enter")
    expect(status).to_contain_text("Café Atlas")
    page.locator("#deskRedeem").click()
    expect(status).to_contain_text("Bon utilisé")
    code.fill(voucher)
    code.press("Enter")
    expect(status).to_contain_text("déjà été utilisé")
    expect(page.locator("#deskRedeem")).to_be_hidden()
    page.locator("#deskClear").click()
    expect(page.locator("#deskKey")).to_have_value("")
    check_arabic_minutes(page, url)


if __name__ == "__main__":
    token = secrets.token_hex(20)
    with patch.dict(os.environ, RIHLA_SETTINGS_PATH=":memory:", RIHLA_USB_KIOSK="",
                    RIHLA_LLM_URL="", RIHLA_FIDS_URL="", RIHLA_MERCHANT_TOKEN=token), socket.socket() as sock:
        lab.configure(Settings(guidance=False, voice=False, vision=False))
        sock.bind(("127.0.0.1", 0))
        host = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        runner = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        runner.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
                try:
                    page = browser.new_page(viewport={"width": 1366, "height": 840}, reduced_motion="reduce")
                    errors = []
                    page.on("pageerror", lambda error: errors.append(error))
                    exercise(page, host, token)
                    assert not errors, errors
                    print("NourIA • QR trajet, café, boutique et utilisation unique en caisse vérifiés.")
                finally:
                    browser.close()
        finally:
            server.should_exit = True
            runner.join(6)
