"""Recette facultative. Avec Playwright et Chromium installé, lancer depuis la racine."""
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
url = 'http://127.0.0.1:8765'
server = subprocess.Popen([sys.executable, '-B', 'start.py'], cwd=root)
try:
    for _ in range(100):
        if server.poll() is not None:
            raise RuntimeError("Port 8765 occupé ou démarrage impossible")
        try:
            with urlopen(url+'/health',timeout=.3) as r:
                if r.status==200: break
        except OSError:
            time.sleep(.08)
    else:
        raise RuntimeError('Serveur indisponible')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        page = browser.new_page()
        page.set_default_timeout(5500)
        errors=[]
        page.on('pageerror', lambda e: errors.append(str(e)))
        for route in [(root/'avatar/index.html').as_uri(), url+'/avatar/']:
            page.goto(route)
            page.wait_for_function('''document.querySelectorAll("#gallery img").length === 20 &&
                [...document.querySelectorAll("#gallery img")].every(el => el.naturalWidth>0)''')
            page.keyboard.press('ArrowRight')
            expect(page.locator('#hero')).to_have_attribute('src','./PNG/02_RIHLA_bienvenue.png')
        page.route('**/v1/avatar/media', lambda r:r.fulfill(json={'accueil':None}))
        for width,height in [(1366,768),(390,844),(1080,1920)]:
            page.set_viewport_size({'width':width,'height':height})
            page.goto(url)
            page.click('#host-play')
            expect(page.locator('#host')).to_have_attribute('data-state','waiting')
            if width==1366:
                expect(page.locator('#host')).to_have_attribute('data-state','welcome',timeout=6500)
            page.click('[data-flight=RX101]')
            expect(page.locator('#host-caption')).to_contain_text('A03 · 30 min')
            page.click('#coffee')
            expect(page.locator('#host-caption')).to_contain_text('48 min')
            page.click('#busy')
            expect(page.locator('#host-caption')).to_contain_text('36 min')
            page.click('#busy')
            page.click('[data-flight=RX102]')
            expect(page.locator('#host-caption')).to_contain_text('A01 · 29 min')
            page.click('[data-flight=RX103]')
            expect(page.locator('#host-caption')).to_contain_text('B04')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.click('#end')
            expect(page.locator('#host')).to_have_attribute('data-state','idle')
            expect(page.locator('#gate')).to_be_hidden()
        page.route('**/v1/route', lambda r:r.fulfill(status=503))
        page.click('[data-flight=RX101]')
        expect(page.locator('#host')).to_have_attribute('data-state','error')
        expect(page.locator('#gate')).to_be_hidden()
        page.unroute('**/v1/route')
        page.unroute('**/v1/avatar/media')
        page.route('**/v1/avatar/media',lambda r:r.fulfill(json={'accueil':'/avatar/media/accueil.mp4'}))
        page.route('**/avatar/media/accueil.mp4',lambda r:r.fulfill(status=404))
        page.reload()
        expect(page.locator('#host-play')).to_have_text('Lire l’accueil')
        page.click('#host-play')
        expect(page.locator('#host-caption')).to_contain_text('Vidéo indisponible')
        page.click('[data-flight=RX102]')
        expect(page.locator('#host-caption')).to_contain_text('A01')
        # Réutiliser une séquence synthétique muette comme doublure du lecteur.
        # Sa lecture vérifie l'intégration HTML, pas le rendu neuronal.
        page.unroute('**/avatar/media/accueil.mp4')
        page.route('**/avatar/media/accueil.mp4',lambda r:r.fulfill(
            path=str(root/'references/mvp/fixtures/01.webm'),content_type='video/webm'))
        page.reload()
        expect(page.locator('#host-play')).to_have_text('Lire l’accueil')
        page.click('#host-play')
        expect(page.locator('#host-video')).to_be_visible()
        page.click('[data-flight=RX103]')
        expect(page.locator('#host-video')).to_be_hidden()
        expect(page.locator('#host-caption')).to_contain_text('B04')
        page.click('#end')
        assert not errors,errors
        browser.close()
        print('OK · photos, accueil, vols, pause, affluence, reset, pannes et trois formats')
finally:
    server.terminate()
    server.wait(timeout=5)
