"""Run with Python + Playwright Chromium. Set CHROMIUM_PATH to use a local binary."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from itertools import combinations
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SIZES = [(667, 375), (844, 390), (320, 568), (360, 800), (390, 844), (430, 932),
         (720, 720), (768, 1024), (1366, 768), (1920, 1080)]


class StaticFiles(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check_layout(page):
    page.evaluate('() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(true))))')
    width, height = page.viewport_size.values()
    assert page.evaluate('document.documentElement.scrollWidth') <= width, 'Horizontal scroll'
    regions = {}
    for name in ['.topbar', '.metrics', '.controls', '.leaflet-control-zoom',
                 '.leaflet-control-attribution', '#featureInfo', '#resetView']:
        box = page.locator(name).bounding_box() if page.locator(name).count() else None
        if not box:
            continue
        left, top = box['x'], box['y']
        right, bottom = left + box['width'], top + box['height']
        assert left >= -1 and right <= width + 1, (name, box)
        assert top >= -1 and bottom <= height + 1, (name, box)
        regions[name] = left, top, right, bottom
    for a, b in combinations(regions, 2):
        x1, y1, x2, y2 = regions[a]
        u1, v1, u2, v2 = regions[b]
        assert min(x2, u2) <= max(x1, u1) + 1 or min(y2, v2) <= max(y1, v1) + 1, (a, b, 'overlap')


def exercise(page, url):
    page.goto(url, wait_until='domcontentloaded')
    page.wait_for_selector('.fixed-hotspot-dots')
    page.wait_for_selector('#loading', state='hidden')
    errors = []
    for width, height in SIZES:
        page.set_viewport_size({'width': width, 'height': height})
        try:
            check_layout(page)
        except AssertionError as error:
            errors.append(f'{width}x{height}: {error}')
    assert not errors, '\n'.join(errors)
    print(f'Layout OK at {len(SIZES)} sizes')


if __name__ == '__main__':
    handler = partial(StaticFiles, directory=str(ROOT))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        page = browser.new_page(has_touch=True, is_mobile=True)
        # Test the real leaflet controls and local data without requesting hundreds of basemap tiles.
        page.route('https://*.openstreetmap.org/**', lambda route: route.abort())
        exercise(page, f'http://127.0.0.1:{server.server_port}/')
        browser.close()
        server.shutdown()
