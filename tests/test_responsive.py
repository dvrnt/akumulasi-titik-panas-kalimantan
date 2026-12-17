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
         (562, 717), (702, 896), (720, 720), (768, 1024), (1366, 768), (1920, 1080)]
LAYERS = '[aria-controls="layers"]'
SOURCES = '[aria-controls="sources"]'
POLYGONS = 'path.leaflet-interactive'


class StaticFiles(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check_layout(page, overview=True):
    page.evaluate('() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(true))))')
    width, height = page.viewport_size['width'], page.viewport_size['height']
    assert page.evaluate('document.documentElement.scrollWidth') <= width, 'Horizontal scroll'
    assert page.evaluate('document.documentElement.scrollHeight') <= height + 1, 'Vertical overflow'
    regions = {}
    for name in ['.topbar', '.metrics', '.controls', '.leaflet-control-zoom',
                 '.leaflet-control-attribution', '#featureInfo', '#resetView']:
        box = page.locator(name).bounding_box()
        if name == '#featureInfo' and not box:
            continue
        assert box, name
        left, top = box['x'], box['y']
        right, bottom = left + box['width'], top + box['height']
        assert left >= -1 and right <= width + 1, (name, box)
        assert top >= -1 and bottom <= height + 1, (name, box)
        regions[name] = left, top, right, bottom
    for a, b in combinations(regions, 2):
        x1, y1, x2, y2 = regions[a]
        u1, v1, u2, v2 = regions[b]
        assert min(x2, u2) <= max(x1, u1) + 1 or min(y2, v2) <= max(y1, v1) + 1, (a, b, 'overlap')
    assert page.evaluate('''() => {
      const canvas = document.querySelector('.fixed-hotspot-dots');
      const box = document.querySelector('#map').getBoundingClientRect();
      return Math.abs(box.width - canvas.clientWidth) <= 1 && Math.abs(box.height - canvas.clientHeight) <= 1;
    }'''), 'Dot canvas does not match the map'
    if overview:
        assert page.evaluate('map.getBounds().contains([[-4.18, 108.85], [4.39, 118.99]])'), 'Region clipped'
    targets = page.locator('.layer:visible, button:visible, .leaflet-control-zoom a')
    assert targets.evaluate_all('els => els.every(e => e.offsetWidth >= 44 && e.offsetHeight >= 44)')
    assert page.locator('.metrics strong').all_text_contents() == ['11.929', '6.016', '50,4%']


def polygon_point(page):
    # Find a real hit on a concession, not the empty center of a MultiPolygon bounding box.
    return page.evaluate('''() => {
      const box = document.getElementById('map').getBoundingClientRect();
      for (let y = Math.ceil(box.top + 65); y < box.bottom - 25; y += 6) {
        for (let x = Math.ceil(box.left + 15); x < box.right - 60; x += 6) {
          if (document.elementFromPoint(x, y)?.matches('path.leaflet-interactive')) return [x, y];
        }
      }
      throw Error('No tappable concession');
    }''')


def exercise(page):
    page.evaluate('document.fonts.ready')
    assert page.locator('h1').inner_text() == 'Akumulasi Titik Panas di Kalimantan'
    assert page.locator('h1 + .subtitle').inner_text() == '1-28 Agustus 2026 | kepercayaan tinggi'
    assert page.evaluate("""getComputedStyle(document.querySelector('h1')).fontFamily.startsWith('Lora') &&
                             [...document.fonts].some(f => f.family === 'Lora' && f.status === 'loaded')""")
    assert page.locator('.layer input:checked').count() == 5
    assert page.locator(SOURCES).text_content().strip() == 'Sumber'
    assert page.locator('#sources h2').text_content().strip() == 'Sumber'
    for width, height in SIZES:
        page.set_viewport_size({'width': width, 'height': height})
        check_layout(page)
        assert page.locator('h1, .subtitle').evaluate_all(
            "els => els.every(el => getComputedStyle(el).textAlign === 'left')")
        if width <= 900 and height > width:
            lat, lng, span = page.evaluate('''() => [map.getCenter().lat, map.getCenter().lng,
                map.getBounds().getEast() - map.getBounds().getWest()]''')
            assert abs(lat - 1.48) < .05 and abs(lng - 114.68) < .05 and abs(span - 13.25) < .55, (lat, lng, span)
        if height > 520:
            assert page.is_visible(LAYERS) and not page.is_visible('.panel')
            assert page.locator('h1').bounding_box()['y'] < page.locator('.subtitle').bounding_box()['y']
        if page.locator(LAYERS).is_visible():
            for button, panel in [(LAYERS, '#layers'), (SOURCES, '#sources')]:
                page.tap(button)
                check_layout(page)
                assert page.locator(panel).is_visible() and page.locator('.panel:visible').count() == 1
            page.keyboard.press('Escape')
            assert not page.locator('.panel:visible').count()
        else:
            assert page.locator('.panel:visible').count() == 2
    print(f'Layout and map framing OK at {len(SIZES)} sizes')

    page.set_viewport_size({'width': 390, 'height': 844})
    check_layout(page)
    page.touchscreen.tap(*polygon_point(page))
    page.wait_for_selector('#dismissInfo')
    check_layout(page)
    page.tap('#dismissInfo')
    assert not page.is_visible('#featureInfo')
    page.tap(LAYERS)
    for index, label in enumerate(page.locator('.layer').all()):
        objects = page.locator(POLYGONS if index else '.fixed-hotspot-dots')
        original = 4 if index else 1
        label.tap()
        assert objects.count() == original - 1
        label.tap()
        assert objects.count() == original
    page.tap(LAYERS)
    check_layout(page)
    initial = page.evaluate('map.getZoom()')
    page.tap('.leaflet-control-zoom-in')
    page.wait_for_function('z => map.getZoom() > z', arg=initial)
    zoom = page.evaluate('map.getZoom()')
    page.tap(LAYERS)
    check_layout(page, overview=False)
    page.set_viewport_size({'width': 844, 'height': 390})
    check_layout(page, overview=False)
    assert page.evaluate('map.getZoom()') == zoom, 'Rotation lost manual zoom'
    page.tap('#resetView')
    check_layout(page)
    print('Tap, all five toggles, zoom, rotation and reset OK')


def run(browser, url):
    for touch in (True, False):
        page = browser.new_page(has_touch=touch, is_mobile=touch)
        page.set_default_timeout(10000)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        # Avoid bulk tile requests. Keep the Leaflet controls, SVG, canvas and datasets real.
        page.route('https://*.openstreetmap.org/**', lambda route: route.abort())
        if touch:
            page.goto(url, wait_until='domcontentloaded')
            page.wait_for_selector(POLYGONS)
            exercise(page)
        else:
            page.route('**/high-summary.json', lambda route: route.abort(), times=1)
            page.route('**/concessions-lite.geojson', lambda route: route.abort(), times=1)
            page.goto(url, wait_until='domcontentloaded')
            page.click('#retryMap')
            page.wait_for_selector('.fixed-hotspot-dots')
            page.click(LAYERS)
            page.wait_for_selector('#retryLayers')
            assert page.locator('.fixed-hotspot-dots').is_visible()
            page.click('#retryLayers')
            page.wait_for_selector(POLYGONS)
            page.click(LAYERS)
            check_layout(page)
            page.mouse.move(*polygon_point(page))
            page.wait_for_selector('#featureInfo')
            page.mouse.move(0, 0)
            page.wait_for_selector('#featureInfo', state='hidden')
            print('Desktop hover and recovery from each data failure OK')
        assert not errors, errors
        page.close()


if __name__ == '__main__':
    handler = partial(StaticFiles, directory=str(ROOT))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
            run(browser, f'http://127.0.0.1:{server.server_port}/')
            browser.close()
        finally:
            server.shutdown()
