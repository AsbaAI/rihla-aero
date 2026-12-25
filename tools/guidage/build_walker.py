"""Regenerate the walking animation from NourIA's own Three.js model, offline."""
import base64
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
TERMINAL = HERE.parents[1] / 'apps' / 'terminal'


def serve(request):
    name = request.request.url.removeprefix('https://rihla.invalid/')
    if not name:
        request.fulfill(body='<!doctype html><title>NourIA</title>', content_type='text/html')
    elif name in ('avatar3d.js', 'vendor/three.js', 'walker.js'):
        directory = HERE if name == 'walker.js' else TERMINAL
        request.fulfill(path=directory / name, content_type='text/javascript')
    else:
        request.abort()


def build():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('RIHLA_BROWSER'),
                                    args=['--enable-unsafe-swiftshader'])
        page = browser.new_page()
        page.route('**/*', serve)
        page.goto('https://rihla.invalid/')
        page.evaluate("async () => { window.model = (await import('/walker.js')).render(); }")
        for view in range(8):
            page.evaluate('view => model.row(view)', view)
            print('Rendered', view + 1, 'of 8', flush=True)
        data = page.evaluate('model.finish()')
        if not data.startswith('data:image/webp;base64,'):
            raise ValueError('WebP unavailable')
        (TERMINAL / 'guide-walk.webp').write_bytes(base64.b64decode(data.split(',')[1]))
        browser.close()


if __name__ == '__main__':
    build()
