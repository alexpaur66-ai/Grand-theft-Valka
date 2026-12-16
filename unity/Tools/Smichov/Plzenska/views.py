"""Before/after views of the Plzeňská 23/2 and 232/4 frontages (not Unity captures).

    python3 unity/Tools/Smichov/Plzenska/views.py
    python3 unity/Tools/Smichov/Plzenska/views.py --base a161114 --chromium /path/to/chrome

Three.js renders the baked Houses, Street, Fixtures, Foliage and Anděl packs
in Chromium. The blue hour pass reproduces the shop-pane, fascia and lamp terms
of PragueSurface.Interior(); everything else is an approximation. "Before"
reads Houses.bytes from the base revision with git, "after" the working tree.
Writes views/plzenska-day.jpg and views/plzenska-night.jpg.
"""
import argparse
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
HOUSES = 'unity/Assets/PragueDrive/Resources/Smichov/Houses.bytes'
RES = '/unity/Assets/PragueDrive/Resources/'
PACKS = ['Smichov/Street', 'Smichov/Fixtures', 'Smichov/Foliage', 'Smichov/Tactile', 'Architecture/Andel']
# name: (eye, target, fov) in Unity metres, +X east, +Z north.
VIEWS = {
    'GT eye leaving Anděl': ((3, 1.15, 1.5), (-26, 3.2, 17), 58),
    'GT eye abreast of 23/2': ((-14, 1.15, 0.5), (-18, 2.6, 17), 62),
    'kerb at 23/2 displays': ((-12.5, 2.05, 10.4), (-13.5, 2.2, 17), 64),
    'kerb at 232/4': ((-34, 2.4, 8.8), (-34.5, 2.6, 16), 66),
}
SIZE = (800, 450)


def serve():
    return subprocess.Popen(['node', '--input-type=module', '-e', """
        import {createServer} from 'vite'
        const dev=await createServer({server:{host:'127.0.0.1',port:0,open:false,hmr:false},
          optimizeDeps:{include:['three']},logLevel:'silent'})
        await dev.listen()
        console.log(dev.httpServer.address().port)
    """], cwd=PROJECT, text=True, stdout=subprocess.PIPE)


def render(page, houses, night):
    urls = [houses] + [RES + p + '.bytes' for p in PACKS]
    page.evaluate("([u,c])=>kit.load(u,c,95)", [urls, [-22, 12]])
    page.evaluate("n=>kit.light(n)", night)
    shots = []
    for name, (eye, target, fov) in VIEWS.items():
        page.evaluate("([a,b,f])=>kit.shot(a,b,f)", [eye, target, fov])
        shots.append((name, page.screenshot(type='png')))
    return shots


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--base', default='a161114a595b657fa0122caaa60a889c13c0753f')
    cli.add_argument('--chromium', default=shutil.which('chromium'))
    cli.add_argument('--out', type=Path, default=HERE / 'views')
    args = cli.parse_args()
    before = subprocess.run(['git', 'show', '--end-of-options', f'{args.base}:{HOUSES}'], cwd=PROJECT,
                            stdout=subprocess.PIPE, check=True).stdout
    server = serve()
    args.out.mkdir(exist_ok=True)
    try:
        port = int(server.stdout.readline())
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=args.chromium,
                                         args=['--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
            page = browser.new_page(viewport={'width': SIZE[0], 'height': SIZE[1]})
            page.on('pageerror', lambda e: print(e, flush=True))
            page.route('**/views.html', lambda r: r.fulfill(content_type='text/html', body='<title>Plzeňská</title>'))
            page.route('**/before/Houses.bytes', lambda r: r.fulfill(body=before))
            page.goto(f'http://127.0.0.1:{port}/unity/Tools/Smichov/Plzenska/views.html')
            page.evaluate("async ()=>{window.kit=await import('./views.mjs')}")
            page.evaluate("([w,h])=>kit.setup(w,h)", list(SIZE))
            for night in (False, True):
                columns = [render(page, '/before/Houses.bytes', night), render(page, RES + 'Smichov/Houses.bytes', night)]
                sheet = Image.new('RGB', (SIZE[0]*2, SIZE[1]*len(VIEWS)))
                for c, shots in enumerate(columns):
                    for r, (name, png) in enumerate(shots):
                        import io
                        tile = Image.open(io.BytesIO(png)).convert('RGB')
                        draw = ImageDraw.Draw(tile)
                        label = f"{'before' if c == 0 else 'after'} · {name} · {'blue hour' if night else 'day'} · offline Three.js"
                        draw.rectangle((0, 0, SIZE[0], 16), fill=(20, 20, 20))
                        draw.text((5, 2), label, fill=(255, 255, 255))
                        sheet.paste(tile, (c*SIZE[0], r*SIZE[1]))
                path = args.out / f"plzenska-{'night' if night else 'day'}.jpg"
                sheet.resize((sheet.width*3//4, sheet.height*3//4), Image.LANCZOS).save(path, quality=82)
                print('wrote', path.relative_to(PROJECT))
            browser.close()
    finally:
        server.terminate()
        server.wait()


if __name__ == '__main__':
    main()
