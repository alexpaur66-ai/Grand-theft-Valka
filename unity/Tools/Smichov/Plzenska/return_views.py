"""Eye-height views of the Štefánikova return of Plzeňská 23/2 (not Unity captures).

    python3 unity/Tools/Smichov/Plzenska/return_views.py --chromium /path/to/chrome

Tasks 62–64. Left column: the installed Houses.bytes (or --before, a git
revision). Right column: a fresh mesh-only bake of the working tree in
temporary storage, so the sheets can be made without committing a bake.
Both corners of the return, by day and at blue hour, from the drive line,
the tram stop, both crossings and the Štefánikova pavement. Eye positions come
from stefanikova.viewpoints(): GT driver's eye on the drive line, 1.6 m above
the pavement elsewhere. Reuses views.mjs (offline Three.js in Chromium); the
blue hour pass reproduces only the shop-pane, fascia and lamp terms of
PragueSurface.Interior(). Writes views/stefanikova-day.jpg and
views/stefanikova-dusk.jpg.
"""
import argparse
import io
import unicodedata
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import buildings  # noqa: E402
import views as kit  # noqa: E402  (server and pack list of the front views)

HOUSES = 'unity/Assets/PragueDrive/Resources/Smichov/Houses.bytes'
# name: (eye, target, vertical fov) in Unity metres, +X east, +Z north.
# Eyes match the rows of stefanikova.py; the targets frame the corner.
VIEWS = {
    'glass turn · GT eye leaving Anděl (lane 0 m)': ((-0.1, 1.10, -0.3), (-4.2, 5.0, 18.0), 56),
    'glass turn · Plzeňská zebra, north kerb': ((-1.9, 1.64, 4.8), (-4.0, 5.5, 18.0), 64),
    'glass turn · tram stop U1040Z1': ((-15.1, 1.72, -8.7), (-6.5, 6.5, 18.0), 52),
    'return · Štefánikova crossing, west end': ((5.3, 1.64, 11.1), (-5.0, 5.5, 24.0), 62),
    'north corner · Štefánikova pavement': ((2.8, 2.16, 31.5), (-6.5, 5.5, 30.5), 70),
}
SIZE = (800, 450)


def render(page, houses, night):
    urls = [houses] + [kit.RES + p + '.bytes' for p in kit.PACKS]
    page.evaluate("([u,c])=>kit.load(u,c,95)", [urls, [-8, 16]])
    page.evaluate("n=>kit.light(n)", night)
    shots = []
    for name, (eye, target, fov) in VIEWS.items():
        page.evaluate("([a,b,f])=>kit.shot(a,b,f)", [eye, target, fov])
        shots.append((name, page.screenshot(type='png')))
    return shots


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--before', help='git revision for the left column (default: installed Houses.bytes)')
    cli.add_argument('--chromium', default=shutil.which('chromium'))
    cli.add_argument('--out', type=Path, default=HERE / 'views')
    args = cli.parse_args()
    if args.before:
        before = subprocess.run(['git', 'show', '--end-of-options', f'{args.before}:{HOUSES}'], cwd=PROJECT,
                                stdout=subprocess.PIPE, check=True).stdout
    else:
        before = (PROJECT / HOUSES).read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        buildings.build(Path(tmp), True)
        after = (Path(tmp) / 'Houses.bytes').read_bytes()
    server = kit.serve()
    args.out.mkdir(exist_ok=True)
    try:
        port = int(server.stdout.readline())
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=args.chromium,
                                         args=['--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
            page = browser.new_page(viewport={'width': SIZE[0], 'height': SIZE[1]})
            page.on('pageerror', lambda e: print(e, flush=True))
            page.route('**/views.html', lambda r: r.fulfill(content_type='text/html', body='<title>Štefánikova</title>'))
            page.route('**/before/Houses.bytes', lambda r: r.fulfill(body=before))
            page.route('**/after/Houses.bytes', lambda r: r.fulfill(body=after))
            page.goto(f'http://127.0.0.1:{port}/unity/Tools/Smichov/Plzenska/views.html')
            page.evaluate("async ()=>{window.kit=await import('./views.mjs')}")
            page.evaluate("([w,h])=>kit.setup(w,h)", list(SIZE))
            for night in (False, True):
                columns = [render(page, '/before/Houses.bytes', night), render(page, '/after/Houses.bytes', night)]
                sheet = Image.new('RGB', (SIZE[0]*2, SIZE[1]*len(VIEWS)))
                for c, shots in enumerate(columns):
                    for r, (name, png) in enumerate(shots):
                        tile = Image.open(io.BytesIO(png)).convert('RGB')
                        draw = ImageDraw.Draw(tile)
                        label = (f"{'before' if c == 0 else 'after'} · {name} · "
                                 f"{'blue hour' if night else 'day'} · offline Three.js")
                        draw.rectangle((0, 0, SIZE[0], 16), fill=(20, 20, 20))
                        # The default bitmap font has no Czech glyphs.
                        plain = unicodedata.normalize('NFKD', label.replace('·', '|'))
                        draw.text((5, 2), plain.encode('ascii', 'ignore').decode(), fill=(255, 255, 255))
                        sheet.paste(tile, (c*SIZE[0], r*SIZE[1]))
                path = args.out / f"stefanikova-{'dusk' if night else 'day'}.jpg"
                sheet.resize((sheet.width*3//4, sheet.height*3//4), Image.LANCZOS).save(path, quality=82)
                print('wrote', path.relative_to(PROJECT))
            browser.close()
    finally:
        server.terminate()
        server.wait()


if __name__ == '__main__':
    main()
