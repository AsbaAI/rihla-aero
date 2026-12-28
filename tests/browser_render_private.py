"""Ouverture mobile sans boîte HTTP, avec serveur local TLS et secret éphémère."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from browser_directions import demo
import preparer_render


def exercise(browser, host, password):
    # Seul ce serveur de test sur la boucle locale a un certificat auto-signé.
    page = browser.new_page(ignore_https_errors=True, viewport={"width": 390, "height": 844},
                            is_mobile=True, has_touch=True, reduced_motion="reduce")
    ui = page.locator
    page.add_init_script("delete Object.hasOwn")
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda req: requests.append(req.url))
    address = host + "/?kiosk=B02&voiceDebug=1"
    assert page.goto(address).status == 200
    expect(ui("#user")).to_have_value("rihla")
    assert requests == [address]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if output := os.getenv("RIHLA_AUDIT_DIR"):
        page.screenshot(path=Path(output) / "connexion.png")
    ui("#password").fill("incorrect")
    ui("button").tap()
    expect(ui("[role=alert]")).to_contain_text("incorrect")
    expect(ui("#password")).to_have_value("")
    assert not page.context.cookies()
    page.route("**/v2/status?*", lambda r: r.fulfill(status=503), times=1)
    ui("#password").fill(password)
    ui("button").tap()
    expect(ui("#loadingStatus")).to_contain_text("automatique")
    expect(ui("#startup")).to_be_hidden(timeout=9000)
    expect(ui("#kioskLocation")).to_contain_text("B02")
    assert not any(url.endswith(".css") for url in requests)
    assert page.url == address and all(password not in url for url in requests)
    assert page.evaluate("document.cookie === ''")
    assert not any("/v2/presence" in url for url in requests)
    page.route("**/conversation.js", lambda r: r.abort(), times=1)
    page.reload()
    expect(ui("#loadingStatus")).to_contain_text("interrompu")
    ui("#startup a").tap()
    expect(ui("#startup")).to_be_hidden()
    expect(ui("#kioskLocation")).to_contain_text("B02")
    page.route("**/v2/status?*", lambda r: r.fulfill(status=401), times=1)
    page.reload()
    expect(ui("#startup a")).to_have_text("Se reconnecter")
    page.context.clear_cookies()
    ui("#startup a").tap()
    expect(ui("#password")).to_be_visible()
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    engine = sys.argv[1] if len(sys.argv) > 1 else "chromium"
    password = secrets.token_urlsafe(32)
    env = dict(RENDER="true", RENDER_EXTERNAL_HOSTNAME="rihla-prive.onrender.com",
               RIHLA_RENDER_PRIVATE="1", RIHLA_INTERACTIVE="1", RIHLA_AUTO_MEDIA="0",
               RIHLA_ACCESS_PASSWORD=password, NOURIA_MODE="presentation", OPENAI_API_KEY="")
    with TemporaryDirectory() as tmp:
        tls = dict(ssl_keyfile=tmp + "/key.pem", ssl_certfile=tmp + "/cert.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=localhost", "-keyout", tls["ssl_keyfile"], "-out", tls["ssl_certfile"]],
                       check=True, capture_output=True)
        executable = os.getenv("RIHLA_WEBKIT" if engine == "webkit" else "RIHLA_BROWSER")
        with patch.dict(os.environ, **env), patch.object(preparer_render, "YOLO", Path(__file__)), \
                patch("services.terminal.speech.available", return_value=True), \
                patch("services.agents.dialogue.enabled", return_value=False), demo(tls=tls) as host, \
                sync_playwright() as p, getattr(p, engine).launch(executable_path=executable) as browser:
            exercise(browser, host, password)
            print(engine, "OK accès privé, interruption et reconnexion")
