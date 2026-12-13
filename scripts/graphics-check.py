"""Compare the geometry counter to WebGL calls in the extracted game.

This is a repeatable draw-count check. A controlled clock and skipped GPU
submissions make frame-rate measurements meaningless in this test.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import re
from shutil import which
from statistics import mean

from playwright.sync_api import sync_playwright
from playtest import CLOCK, DEFAULT, URL, click, text, tick

# Wrap the playtest clock's draw filters. Three still traverses, culls and
# submits the scene, including intermittent shadow, reflection and mirror work.
# Count each submission before the test clock can omit its rasterization.
COUNTER = """
(() => {
  let calls=0, triangles=0
  const gl=WebGL2RenderingContext.prototype
  for (const name of ['drawArrays','drawElements','drawArraysInstanced','drawElementsInstanced']) {
    const submit=gl[name]
    const size=name.includes('Elements')?1:2
    const instanced=name.endsWith('Instanced')
    gl[name]=function(...args) {
      calls++
      if(args[0]===this.TRIANGLES)
        triangles+=args[size]*(instanced?args[args.length-1]:1)/3
      return submit.apply(this,args)
    }
  }
  window.submissions=()=>{
    // The first frame opens the interval, the next twelve fill 1200 ms.
    progress(1,100,false)
    return Array.from({length:12},()=>{
      calls=triangles=0
      progress(1,100,false)
      return {calls,triangles}
    })
  }
})()
"""


def sample(page, camera):
    key=page.keyboard.press
    tick(page,3,100)
    key('i')
    batch=page.evaluate('submissions()')
    shown=text(page,'#frameStats')
    key('i')
    calls=[frame['calls'] for frame in batch]
    triangles=[frame['triangles'] for frame in batch]
    result=dict(quality=text(page,'#quality'),weather=text(page,'#weather'),camera=camera,
                meanCalls=round(mean(calls),2),maxCalls=max(calls),
                meanTriangles=round(mean(triangles)),maxTriangles=round(max(triangles)))
    match=re.search(r'(\d+) draws\s+·\s+(\d+)k triangles',shown)
    assert match and min(calls)>0 and min(triangles)>0, (result,shown)
    # Match JavaScript's Math.round, including its treatment of half steps.
    expected=(int(mean(calls)+.5), int(mean(triangles)/1000+.5))
    actual=tuple(map(int,match.groups()))
    if actual!=expected:
        raise RuntimeError(f'{result} showed {shown!r}, expected {expected}')
    print(result,flush=True)
    return result


def audit(page):
    key=page.keyboard.press
    key('Enter')
    tick(page,3)
    result=[]
    for tier in ('High','Medium','Low'):
        if text(page,'#quality')!=tier:
            key('p')
            click(page,'#optionsTab')
            click(page,'#quality')
            key('Escape')
            tick(page,3)
        assert text(page,'#quality')==tier
        for _ in range(3):
            result.append(sample(page,'chase'))
            for _ in range(3):
                key('c')
            result.append(sample(page,'cockpit'))
            key('c')
            key('t')
    assert len({(r['quality'],r['weather'],r['camera']) for r in result})==18
    return result


def main(args):
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium,
                    args=['--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':810})
        page.set_default_timeout(240000)
        page.route('**/*',lambda r:r.fulfill(path=args.file.resolve(),content_type='text/html')
                   if r.request.url==URL else r.abort())
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda e:errors.append(e.text)
                if e.type=='error' or 'GL_INVALID_' in e.text else None)
        page.add_init_script(CLOCK+';window.AudioContext=window.webkitAudioContext=undefined;'+COUNTER)
        page.goto(URL)
        page.wait_for_selector('#load',state='detached')
        data=audit(page)
        browser.close()
        if errors:
            raise RuntimeError(errors)
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    print('All 18 counter comparisons passed. This run measures submitted geometry only.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('file',nargs='?',type=Path,default=DEFAULT)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--chromium',default=which('chromium'))
    main(parser.parse_args())
