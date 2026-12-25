"""Tester le fichier autonome dans un navigateur sans joindre aucun service."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parent
html = (root / 'dist/Control-Center.html').read_text(encoding="utf-8")
origin = "https://panel.invalid/"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("RIHLA_BROWSER"))
    page = browser.new_page(viewport={"width": 1440, "height": 1040}, service_workers="block")
    page.set_default_timeout(3400)
    errors, remote = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def intercept(route):
        if route.request.url == origin and route.request.resource_type == "document":
            route.fulfill(status=200, body=html, content_type="text/html")
        else:
            remote.append(route.request.url)
            route.abort()

    def shot(name):
        if folder := os.getenv("CONTROL_SCREENSHOTS"):
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(Path(folder) / (name + ".png")))

    page.route("**/*", intercept)
    page.goto(origin)
    assert not errors, errors
    q = page.locator
    expect(q("tbody tr")).to_have_count(9)
    shot("parc")
    q('[data-agent="0"] button').click()
    expect(q("#drawer")).to_contain_text("protégé")
    expect(q("#drawer [data-command],#drawer form")).to_have_count(0)
    page.keyboard.press("Escape")
    q('[data-days="7"]').click()
    expect(q("#cursor")).to_have_attribute("max","6")
    q("#org").select_option("Atlas Motors")
    expect(q("tbody tr")).to_have_count(2)
    q("#site").select_option("Casablanca · Showroom")
    expect(q("tbody tr")).to_have_count(1)
    q('[data-agent="1"] button').click()
    q('[name=profile]').select_option("Approfondi")
    expect(q('[name=tokens]')).to_have_value("1024")
    shot("reglages")
    q('#settings button.primary').click()
    q('#apply').click()
    page.reload()
    q('[data-agent="1"] button').click()
    expect(q('[name=tokens]')).to_have_value("1024")
    q('[data-command=undo]').click()
    q('#apply').click()
    q('[data-agent="1"] button').click()
    expect(q('[name=tokens]')).to_have_value("384")
    q('[data-command=stop]').click()
    q('[data-cancel]').click()
    expect(q("#drawer .active")).to_have_count(1)
    for command, state in [("pause","paused"),("resume","active"),("stop","stopped"),("start","active"),("reboot","active")]:
        if not q("#drawer").is_visible():
            q('[data-agent="1"] button').click()
        q('[data-command='+command+']').click()
        q('#apply').click()
        expect(q('tr[data-agent="1"] .'+state)).to_have_count(1)
    q('[data-tab="log"]').click()
    expect(q('.log')).to_have_count(7)
    q('#reset').click()
    q('#apply').click()
    q('#org').select_option("NourIA")
    expect(q('#plot')).to_contain_text("Aucune télémétrie")
    q('#plot').click()
    expect(q('#cursor')).to_be_hidden()
    expect(q('#reading')).to_have_text("")
    assert not errors, errors
    q('#org').select_option("")
    expect(q('#cursor')).to_be_visible()
    q('#plot').click(position={"x": 45, "y": 80})
    expect(q('#cursor')).to_have_value("0")
    total = q("#metrics article strong").first.inner_text()
    for period in (7, 30):
        q('[data-days="' + str(period) + '"]').click()
        q('#cursor').press("End")
        expect(q('#reading')).to_contain_text("30/06 · " + total)
    q('[data-days="1"]').click()
    q('#toast').wait_for(state="hidden",timeout=5500)
    for width in [1024, 768, 390, 360]:
        page.set_viewport_size({"width":width,"height":850})
        for tab in ("home","bot","office","models","log"):
            q('[data-tab='+tab+']').click()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,tab)
            assert q("#menu button").evaluate_all("buttons=>buttons.every(b=>b.scrollWidth<=b.clientWidth+1)")
            if width==390 and tab=="home":
                shot("mobile")
    assert not remote and not errors,(remote,errors)
    browser.close()
    print("Navigation, chargement, protection, commandes, historique, mobile et absence de trafic vérifiés.")
