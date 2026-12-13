"""Offline, deterministic 24 fps camera. Use only with scripts/reel/build.mjs.

The edit follows a real drive, a recorded duel, and the two photographs
captured and projected in Silver on the Vltava. All camera angles below
are 3D renders. The game HUD is retained on selected play shots.
"""
from argparse import ArgumentParser
from base64 import b64decode
import json
from typing import NamedTuple
from pathlib import Path
import shutil
import time
from playwright.sync_api import sync_playwright

FPS = 24
DEMO = 'http://localhost/prague-drive-camera.html'


class Shot(NamedTuple):
    name: str
    frame: int
    count: int


# Name, first frame, length. Half-open timecodes.
SEQUENCES = [
    Shot('quay', 0, 98), Shot('saffron', 98, 94),
    Shot('bonnet', 192, 72), Shot('first-trip', 264, 72), Shot('turn', 336, 48),
    Shot('tramline', 384, 72), Shot('vltava', 456, 60), Shot('roll', 516, 60),
    Shot('shop', 576, 42), Shot('clerk', 618, 54), Shot('workshop', 672, 72),
    Shot('start', 744, 72), Shot('pursuit', 816, 48), Shot('bend', 864, 48),
    Shot('long-lens', 912, 48), Shot('overtake', 960, 72),
    Shot('driver', 1032, 72), Shot('wheels', 1104, 48), Shot('home', 1152, 48),
    Shot('brass', 1200, 9), Shot('gauges', 1209, 6), Shot('arch', 1215, 9),
    Shot('finish', 1224, 24), Shot('projector', 1248, 53),
    Shot('kampa', 1301, 63), Shot('end', 1364, 100)
]
assert sum(length for _, _, length in SEQUENCES) == 1464


def lens(name, i, count):
    t, u = i / FPS, i / (count - 1)
    shots = {
        'quay': dict(shot='river', t=19 + t),
        'saffron': dict(shot='gt'),
        'bonnet': dict(shot='drive', t=1.65+t, view=2),
        'first-trip': dict(shot='drive', t=4.65+t, screen=True),
        'turn': dict(shot='turn', t=7.65+t),
        'tramline': dict(shot='drive', t=11.4+t, weather=0, view=3),
        'vltava': dict(shot='drive', t=21.6+t, weather=0,
                       orbit=[-.52-.38*u, 6.2, 2.02-.57*u, .64, .94, 46]),
        'roll': dict(shot='stop', weather=0, screen=True),
        'shop': dict(shot='window'), 'clerk': dict(shot='pickup'),
        'workshop': dict(shot='garage', paint=9, weather=0),
        'start': dict(shot='drive', t=1+t, screen=True),
        'pursuit': dict(shot='lap', t=2.1+t, view=2),
        'bend': dict(shot='lap', t=9.32+t, view=4),
        'long-lens': dict(shot='lap', t=13.86+t, view=1),
        'overtake': dict(shot='lap', t=16.74+t, view=3),
        'driver': dict(shot='lap', t=21.4+t, cockpit=True, weather=2),
        'wheels': dict(shot='lap', t=27.5+t, view=5, weather=2),
        'home': dict(shot='lap', t=52.3+t, view=3, weather=2),
        'brass': dict(shot='lap', t=56.5+t, view=5, weather=2),
        'gauges': dict(shot='lap', t=57.4+t, cockpit=True, weather=2),
        'arch': dict(shot='lap', t=58.12+t, view=4, weather=2),
        'finish': dict(shot='lap', t=59.68+t, view=2, weather=2),
        'projector': dict(shot='screening', t=.6+t, weather=2),
        'kampa': dict(shot='screening', t=4.2+t, weather=2),
        'end': dict(shot='title', t=6+t)
    }
    return {'t': t, 'u': u, **shots[name]}


def run(args):
    width, height = (768, 432) if args.preview else (1280, 720)
    source = args.source.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
            args=['--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
        page = browser.new_page(viewport={'width':width, 'height':height})
        page.set_default_timeout(180000)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('console', lambda m: errors.append(m.text)
                if m.type == 'error' or 'GL_INVALID_' in m.text else None)
        page.route('**/*', lambda r: r.fulfill(path=source, content_type='text/html')
                   if r.request.url == DEMO else r.abort())
        page.add_init_script("""window.requestAnimationFrame = () => 1;
          window.cancelAnimationFrame = () => {};
          window.AudioContext = window.webkitAudioContext = undefined;""")
        page.goto(DEMO)
        page.wait_for_selector('#load', state='detached')
        page.evaluate('document.fonts.ready')
        assert not errors, errors
        page.evaluate("reel.setup('story',1)")
        with (out/'sound.jsonl').open('w') as trace:
            for name, first, length in SEQUENCES:
                if first > args.last:
                    break
                if name == 'roll':
                    page.evaluate('reel.stopAtGoal()')
                if name == 'shop':
                    page.evaluate('reel.finishStoryDrive()')
                if name == 'start':
                    page.evaluate("reel.setup('duel',1)")
                if name == 'pursuit':
                    lap = page.evaluate('reel.fullLap()')
                    (out/'lap.json').write_text(json.dumps(lap))
                if name == 'projector':
                    page.evaluate('reel.visitScreening()')
                if name == 'end':
                    page.evaluate("reel.setup('story',1)")
                print(name, first, round(time.monotonic()-started, 1), flush=True)
                for i in range(length):
                    frame = i+first
                    if frame > args.last:
                        break
                    path = out / f'{frame:04}.jpg'
                    selected = ((not args.preview or i in {0, length // 2, length-1})
                                and (not args.shots or name in args.shots))
                    draw = selected and frame >= args.first and (not path.is_file() or args.replace)
                    options = lens(name,i,length)
                    options['draw'] = draw
                    row = page.evaluate('s=>reel.shoot(s)', options)
                    if draw:
                        if options.get('screen'):
                            blob = page.screenshot(type='jpeg', quality=97)
                        else:
                            blob = b64decode(row['snap'])
                        assert blob[:2] == b'\xff\xd8' and len(blob)>10000, (frame, len(blob))
                        temp = path.with_suffix('.part')
                        temp.write_bytes(blob)
                        temp.replace(path)
                    if errors:
                        raise RuntimeError(errors)
                    trace.write(json.dumps(dict(frame=frame, label=name, **row['audio']))+'\n')
                    if frame%24==23:
                        trace.flush()
                        if not args.preview and draw:
                            print('done',frame+1,round(time.monotonic()-started,2),flush=True)
        browser.close()
    print('Finished in', round(time.monotonic()-started, 1), 'seconds',flush=True)


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--preview',action='store_true',help='Lower resolution shot checks')
    cli.add_argument('--replace',action='store_true',help='Replace existing selected frames')
    cli.add_argument('--first',type=int,default=0)
    cli.add_argument('--last',type=int,default=1463)
    cli.add_argument('--shots', nargs='+', choices=[s.name for s in SEQUENCES],
                     help='Render only these shots, in timeline order')
    run(cli.parse_args())
