"""Photograph the game from the film build at 2560 × 1440 with four sampling positions."""
from argparse import ArgumentParser
from base64 import b64decode
from pathlib import Path
from shutil import which
from time import monotonic
from playwright.sync_api import sync_playwright

from record import DEMO

# The first frame also supplies the wide negative space for the menu.
PLATES = {
    '01-Saffron': dict(shot='stop', orbit=[.72, 6.46, 1.29, .25, 1.08, 39],
                        glass=True, shiftX=-.109, shiftY=-.024),
    '02-Vltava': dict(shot='river', t=21.12, u=.48, weather=0),
    '03-After-hours': dict(shot='title', weather=2, t=8.8),
    '04-Tram-street': dict(shot='drive', t=3.02, weather=1),
    '05-Fotografie': dict(shot='window', u=.6),
    '06-Workshop': dict(shot='garage', u=.09, weather=0),
    '07-River-duel': dict(shot='lap', t=17.45, view=3),
    '08-Night-drive': dict(shot='lap', t=22.615, cockpit=True, weather=2),
    '09-Kampa': dict(shot='screening', t=4.71, weather=2),
}


def main(args):
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    width = 768 if args.preview else 2560
    height = width * 9 // 16
    start = monotonic()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium, args=[
            '--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
        page = browser.new_page(viewport={'width': width, 'height': height})
        page.set_default_timeout(240000)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text)
                if m.type == 'error' or 'GL_INVALID_' in m.text else None)
        page.route('**/*', lambda r: r.fulfill(path=args.source.resolve(), content_type='text/html')
                   if r.request.url == DEMO else r.abort())
        page.add_init_script("""window.requestAnimationFrame=()=>1
           window.cancelAnimationFrame=()=>{}
           window.AudioContext=window.webkitAudioContext=undefined""")
        page.goto(DEMO)
        page.wait_for_selector('#load', state='detached')
        page.evaluate('document.fonts.ready')
        assert not errors, errors
        print('Loaded', round(monotonic()-start, 1), flush=True)
        lap = False
        for name, shot in PLATES.items():
            if args.only and name not in args.only:
                continue
            path = out/(name+'.jpg')
            if path.exists() and not args.replace:
                continue
            scene = shot['shot']
            if scene == 'lap':
                if not lap:
                    page.evaluate("reel.setup('duel',1)")
                    page.evaluate("reel.fullLap().duration")
                    lap = True
            elif scene == 'screening':
                page.evaluate('reel.visitScreening()')
            else:
                page.evaluate("reel.setup('story',1)")
                if scene == 'stop':
                    # Let the pedestrian pass the tail before exposing the GT.
                    page.evaluate("for (let n=0;n<43;n++)reel.shoot({shot:'stop', draw:false, u:0, t:0})")
                if scene == 'window':
                    page.evaluate("reel.finishStoryDrive()")
            opts = dict(**shot, width=width, height=height, samples=1 if args.preview or args.single else 4)
            frame = b64decode(page.evaluate('o=>window.plate(o)', opts))
            assert not errors, errors
            assert frame[:2] == b'\xff\xd8' and len(frame) > 30000
            path.write_bytes(frame)
            print(name, len(frame), round(monotonic()-start, 1), flush=True)
        browser.close()


if __name__ == '__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='HTML from scripts/reel/build.mjs')
    parser.add_argument('output', type=Path)
    parser.add_argument('--chromium', default=which('chromium'))
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--single', action='store_true')
    parser.add_argument('--replace', action='store_true')
    parser.add_argument('--only', nargs='+', choices=PLATES)
    main(parser.parse_args())
