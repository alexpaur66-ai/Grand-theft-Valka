"""Rebuild the Unity street's mesh pack from the browser game generators."""
import argparse
import base64
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
ART = HERE.parents[1] / 'Assets/PragueDrive/Resources/Architecture'
ROUTE = '/unity/Tools/Architecture/'


def serve():
    return subprocess.Popen(
        ['node', '--input-type=module', '-e', """
            import {createServer} from 'vite'
            const dev=await createServer({
              server:{host:'127.0.0.1',port:0,open:false,hmr:false},
              optimizeDeps:{include:['three']},logLevel:'silent'
            })
            await dev.listen()
            console.log(dev.httpServer.address().port)
        """], cwd=PROJECT, text=True, stdout=subprocess.PIPE)


def write_geometry(page, target):
    packed = base64.b64decode(page.evaluate('street.exportData()'))
    subprocess.run(['node', '--input-type=module', '-e', """
        import {gunzipSync} from 'node:zlib'
        import {readFileSync} from 'node:fs'
        import {writePack} from '../shared/pack.mjs'
        writePack(process.argv[1],JSON.parse(gunzipSync(readFileSync(0)).toString()))
    """, str(target)], input=packed, cwd=HERE, check=True)


def compare(page, pack):
    # Rebuild in memory and compare with the committed resources. Sign
    # widths and lettering depend on the DejaVu fonts named in the README.
    page.evaluate("async url=>{window.street=await import(url); await street.build()}", './' + pack.lower() + '.mjs')
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / (pack + '.bytes')
        write_geometry(page, target)
        same = target.read_bytes() == (ART / (pack + '.bytes')).read_bytes()
    print(f'{pack}.bytes rebuild matches: {same}', flush=True)
    mismatches = [] if same else [pack + '.bytes']
    for name in page.evaluate('street.inventory()')['maps']:
        data = base64.b64decode(page.evaluate('n=>street.mapData(n)', name).split(',', 1)[1])
        matches = data == (ART / (name + '.jpg')).read_bytes()
        print(f'{name}.jpg rebuild matches: {matches}', flush=True)
        if not matches:
            mismatches.append(name + '.jpg')
    if mismatches:
        raise SystemExit('Fresh build differs for ' + ', '.join(mismatches) +
                         '. Check the Chromium version and installed fonts.')


def bake(page, pack):
    ART.mkdir(exist_ok=True, parents=True)
    stats = page.evaluate('street.inventory()')
    total = 0
    for name in stats['maps']:
        head, data = page.evaluate('n=>street.mapData(n)', name).split(',', 1)
        ext = '.png' if head.startswith('data:image/png') else '.jpg'
        encoded = base64.b64decode(data)
        if ext == '.png':
            # Indexed sRGB pigments with a one-bit alpha cutout are ample
            # for the plaster. Keep the signs at their full spatial resolution.
            encoded = subprocess.run([
                'magick', 'png:-', '+dither', '-colors', '255', '-type', 'PaletteAlpha',
                '-strip', '-define', 'png:compression-level=9', 'png:-'
            ], input=encoded, stdout=subprocess.PIPE, check=True).stdout
        size = (ART / (name + ext)).write_bytes(encoded)
        print(f'{name + ext:28s} {size:10,d} bytes', flush=True)
        total += size
    print(f'Texture bytes: {total:,}', flush=True)
    write_geometry(page, ART / (pack + '.bytes'))


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--andel', action='store_true', help='Use the Anděl landmark instead of the street')
    cli.add_argument('--inventory', action='store_true', help='Print source scene inventory and exit')
    cli.add_argument('--check', action='store_true', help='Verify packed geometry and texture references')
    cli.add_argument('--show', nargs='+', help='Render selected checks to .proof/')
    cli.add_argument('--night', action='store_true', help='Approximate the blue hour shop light in --show views')
    cli.add_argument('--chromium', default=shutil.which('chromium'))
    args = cli.parse_args()
    pack = 'Andel' if args.andel else 'Street'
    server = serve()
    try:
        port = int(server.stdout.readline())
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=args.chromium,
                                         args=['--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
            page = browser.new_page(viewport={'width': 1200, 'height': 720})
            page.on('console', lambda e: print(e.text, flush=True) if e.type == 'error' else None)
            page.on('pageerror', lambda e: print(e, flush=True))
            page.route('**/bake.html', lambda route: route.fulfill(content_type='text/html', body='<title>Archive</title>'))
            page.goto(f'http://127.0.0.1:{port}{ROUTE}bake.html')
            if args.check or args.show:
                page.evaluate("async ()=>{window.kit=await import('./preview.mjs')}")
                print(json.dumps(page.evaluate("p=>kit.inspect(p)", pack), indent=2))
                if args.show:
                    page.evaluate("kit.preview()")
                    if args.night:
                        page.evaluate("kit.night()")
                    out = HERE / '.proof'
                    out.mkdir(exist_ok=True)
                    for key in args.show:
                        page.evaluate("key=>kit.shot(key)", key)
                        suffix = '-night' if args.night else ''
                        page.screenshot(path=out / (key + suffix + '.jpg'), quality=94)
                if args.check and args.andel:
                    compare(page, pack)
                return
            page.evaluate("async url=>{window.street=await import(url); await street.build()}", './' + pack.lower() + '.mjs')
            if args.inventory:
                print(json.dumps(page.evaluate("street.inventory()"), indent=2))
                return
            bake(page, pack)
    finally:
        server.terminate()
        server.wait()


if __name__ == '__main__':
    run()
