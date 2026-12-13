"""Record one continuous drive to the film box with the standard HUD, radio off."""
from argparse import ArgumentParser
from pathlib import Path
from shutil import which
from time import monotonic
import json
import sys

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from playtest import CLOCK, tick

ORIGIN = 'http://localhost/camera.html'
FPS = 24
READ = """() => {
  const el=id=>document.getElementById(id)
  return {
    keys:el('turnKey').hidden?null:el('turnKey').textContent,
    distance:parseFloat(el('objective').textContent.split('·').pop()),
    next:el('next').textContent,
    action:el('actions').hidden?'':el('action').querySelector('b').textContent,
    audio:window.reel.listen()
  }
}"""


def take(args):
    path = args.output
    path.mkdir(exist_ok=True,parents=True)
    start = monotonic()
    errors, trace, decisions = [], [], []
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium,
            args=['--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':args.width,'height':args.width*9//16})
        page.set_default_timeout(240000)
        page.route('**/*',lambda r:r.fulfill(path=args.source.resolve(),content_type='text/html')
                   if r.request.url==ORIGIN else r.abort())
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda e:errors.append(e.text) if e.type=='error' or 'GL_INVALID_' in e.text else None)
        # Capture every display frame. Only the small shot list or frames
        # already on disk are skipped in a proof or a resumed render.
        page.add_init_script(CLOCK+';window.AudioContext=window.webkitAudioContext=undefined')
        page.goto(ORIGIN)
        page.wait_for_selector('#load',state='detached')
        page.evaluate('document.fonts.ready')
        page.keyboard.press('Enter')
        braking, arrived, last = False, None, -120
        print('Loaded', round(monotonic()-start, 1), flush=True)
        for n in range(FPS*45):
            if n==10:
                page.keyboard.down('w')
                decisions.append((n,'Accelerate'))
            frame=path/f'{n:04d}.jpg'
            render=not frame.is_file() and (not args.proof or n%72==0)
            tick(page,1,1000/FPS,render)
            info=page.evaluate(READ)
            trace.append(info.pop('audio'))
            if errors:
                raise RuntimeError(errors)
            if render:
                blob=page.screenshot(type='jpeg',quality=96)
                if not blob.startswith(b'\xff\xd8') or len(blob)<15000:
                    raise RuntimeError('Invalid picture at '+str(n))
                partial=frame.with_suffix('.partial')
                partial.write_bytes(blob)
                partial.replace(frame)
            if n%48==0:
                print(n,info,round(monotonic()-start, 1),flush=True)
            if info['keys'] and n-last>60 and int(info['next'].split()[0])<=26:
                last=n
                page.keyboard.press(info['keys'].lower())
                decisions.append((n,info['keys']))
            if not braking and info['next']=='Brake' and info['distance']<=5:
                page.keyboard.up('w')
                page.keyboard.down('s')
                braking=True
                decisions.append((n,'Brake'))
            if arrived is None and info['action'].startswith('Take film'):
                arrived=n
                page.keyboard.up('w')
                page.keyboard.up('s')
                decisions.append((n,'Film box'))
            if arrived and n>=arrived+FPS*2:
                break
        assert arrived and info['action'].startswith('Take film'), info
        assert len([key for n,key in decisions if key=='D'])==2,decisions
        assert all(not row['radio'] for row in trace)
        (path/'drive.json').write_text(json.dumps(trace))
        (path/'directions.json').write_text(json.dumps(decisions))
        print(len(trace),'frames',decisions,round(monotonic()-start,1),flush=True)
        browser.close()


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--proof',action='store_true')
    parser.add_argument('--width',type=int,default=960)
    parser.add_argument('--chromium',default=which('chromium'))
    args=parser.parse_args()
    if args.width%32:
        parser.error('Width must be divisible by 32')
    take(args)
