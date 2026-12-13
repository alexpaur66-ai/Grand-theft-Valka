"""Check an extracted desktop edition on loopback using the browser's real clock."""
from argparse import ArgumentParser
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from shutil import which
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from player.serve import player_server


@contextmanager
def local_web(root):
    with player_server(root, 0) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield 'http://127.0.0.1:'+str(http.server_port)
        finally:
            http.shutdown()
            thread.join()


def test_media_server(base, root):
    assert (root/'serve.py').read_bytes()==(Path(__file__).parent/'player/serve.py').read_bytes()
    movie=root/'Prague-Drive.mp4'
    size=movie.stat().st_size
    def fetch(url, headers=None, method='GET'):
        client=HTTPConnection('127.0.0.1',urlsplit(base).port,timeout=8)
        try:
            client.request(method,url,headers=headers or {})
            response=client.getresponse()
            return response.status,response.headers,response.read()
        finally:
            client.close()
    assert fetch('/')[2]==(root/'Start.html').read_bytes()
    assert fetch('/serve.py')[0]==404
    status,meta,data=fetch('/Prague-Drive.mp4',method='HEAD')
    assert status==200 and not data and meta['Accept-Ranges']=='bytes'
    assert int(meta['Content-Length'])==size and meta['Content-Type']=='video/mp4'
    mid=size//2
    for request,start,end in [('0-123',0,123),(f'{mid}-{mid+254}',mid,mid+254),
                              ('-512',size-512,size-1),
                              (f'{size-36}-',size-36,size-1),(f'{size-10}-{size+1}',size-10,size-1)]:
        status,meta,data=fetch('/Prague-Drive.mp4',{'Range':'bytes='+request})
        assert status==206 and meta['Content-Range']==f'bytes {start}-{end}/{size}'
        with movie.open('rb') as source:
            source.seek(start)
            assert data==source.read(end-start+1)
    assert fetch('/Prague-Drive.mp4',{'Range':f'bytes={size}-'})[0]==416
    print('Player server returned matching movie segments and file sizes.',flush=True)


def test_tour(page,capture):
    assert page.is_visible('#tour')
    assert page.get_attribute('#tour','aria-pressed')=='false'
    assert page.locator('#scene').evaluate('a=>a.paused&&!a.currentSrc')
    for w,h in [(325,640),(390,844),(844,390),(1366,700)]:
        page.set_viewport_size(dict(width=w,height=h))
        assert page.evaluate("""() => {
            const box=s=>document.querySelector(s).getBoundingClientRect()
            return box('.turn').right<box('#tour').left&&box('#tour').right<box('#full').left&&
                   box('#full').right<=box('#camera').right
        }"""),(w,h)
    page.click('#tour')
    record=page.locator('#music')
    scene=page.locator('#scene')
    position=record.evaluate('a=>a.currentTime')
    assert position>0 and record.evaluate('a=>a.paused')
    for i in range(1,10):
        page.wait_for_function("""index=>{
            const a=document.querySelector('#scene'), img=document.querySelector('#still')
            return !a.paused&&a.src.endsWith('/0'+index+'.mp3')&&a.currentTime>.14&&
                   Math.round(a.duration)===(index===9?18:14)&&img.complete&&img.src.includes('/0'+index+'-')
        }""",arg=i,timeout=20000)
        assert page.get_attribute('#tour','aria-pressed')=='true'
        assert record.evaluate('a=>a.paused&&a.currentTime')==position
        if i==4:
            capture('listening')
        if i==7:
            page.keyboard.press('ArrowRight')
        else:
            scene.evaluate('a=>a.currentTime=a.duration-.21')
    page.wait_for_function("!document.querySelector('#music').paused")
    assert page.get_attribute('#tour','aria-pressed')=='false'
    assert record.evaluate('a=>a.currentTime')>=position
    page.click('#tour')
    page.keyboard.press('ArrowLeft')
    page.keyboard.press('ArrowRight')
    page.wait_for_function("""()=>{
        const a=document.querySelector('#scene')
        return !a.paused&&a.src.endsWith('/09.mp3')&&a.currentTime>.1
    }""")
    page.keyboard.press('Escape')
    page.wait_for_function("""()=>{
        return !document.querySelector('#music').paused&&document.querySelector('#scene').paused
    }""")
    page.click('#browse')
    assert page.get_attribute('#tour','aria-pressed')=='false'
    page.keyboard.press('ArrowRight')
    print('Nine stereo scenes, auto-advance, quick skips and restoring the record passed.',flush=True)


def test_player(page, base, root, capture):
    test_media_server(base,root)
    page.goto(base+'/Start.html')
    page.evaluate('document.fonts.ready')
    page.evaluate("document.querySelector('#street').decode()")
    assert page.locator('#music').evaluate('el=>el.paused')
    for w, h in [(1440, 865), (1280, 720), (1920, 1080), (844, 390), (940, 700), (768, 1024),
                 (390, 844), (325, 640), (414, 896), (1024, 768), (1366, 700)]:
        page.set_viewport_size(dict(width=w, height=h))
        assert page.evaluate("""() => {
            const box=s=>document.querySelector(s).getBoundingClientRect()
            return document.body.scrollWidth<=innerWidth+1 &&
                  box('.actions').bottom<box('#radio').top &&
                  box('#choose').right<=innerWidth+1 &&
                  box('#now').right<=box('#transport').left+1 &&
                  box('.credit').right<=box('nav').left+1
        }"""), (w,h)
        if w in (1440, 390, 844):
            capture(f'cover{w}')
    assert page.get_attribute('header a','href') == 'Drivers-Guide.pdf'
    assert (root/'Drivers-Guide.pdf').read_bytes().startswith(b'%PDF')
    assert (root/'Music/liner-notes.txt').is_file()
    assert page.get_attribute('.go','href') == 'Prague-Drive.html'
    page.click('#spin')
    page.wait_for_function("document.querySelector('#music').currentTime>.1")
    page.click('#mute')
    assert page.locator('#music').evaluate('a=>a.muted')
    page.focus('#volume')
    page.keyboard.press('Home')
    page.keyboard.press('End')
    assert page.locator('#music').evaluate('a=>!a.muted&&a.volume===1')
    for n in range(1,6):
        page.click('#choose')
        if n == 2:
            capture('records')
        page.click(f'#songs button:nth-child({n})')
        page.wait_for_function("""index=>{
            const a=document.querySelector('#music')
            return a.currentTime>.12&&!a.paused&&a.duration>60&&a.src.includes('/0'+index+'-')
        }""", arg=n)
        assert page.inner_text('#song') == page.inner_text(f'#songs button:nth-child({n}) b')
    page.click('#nextTrack')
    assert 'Blue Hour' in page.inner_text('#song')
    page.click('#previous')
    assert 'Film suite' in page.inner_text('#song')
    page.wait_for_function("document.querySelector('#music').currentTime>.2")
    page.focus('#seek')
    page.keyboard.press('End')
    page.wait_for_function("document.querySelector('#song').textContent.includes('Blue Hour')")
    page.click('#browse')
    photos = sorted((root/'Stills').glob('*.jpg'))
    assert len(photos)==9
    for i, file in enumerate(photos):
        page.evaluate("document.querySelector('#still').decode()")
        assert page.get_attribute('#still','src') == 'Stills/'+file.name
        assert page.locator('#still').evaluate('img=>[img.naturalWidth,img.naturalHeight]') == [2560,1440]
        if i==6:
            capture('race-still')
            with page.expect_download() as export:
                page.click('#full')
            assert export.value.path().read_bytes() == file.read_bytes()
        page.keyboard.press('ArrowRight')
    if (root/'Scenes').is_dir():
        test_tour(page,capture)
    page.keyboard.press('ArrowLeft')
    assert page.get_attribute('#still','src') == 'Stills/'+photos[-1].name
    page.keyboard.press('Escape')
    page.focus('#volume')
    page.keyboard.press('ArrowLeft')
    page.click('#mute')
    quiet=page.locator('#music').evaluate('a=>a.volume')
    page.click('#watch')
    page.wait_for_function("document.querySelector('video').currentTime>.25")
    assert page.locator('#music').evaluate('a=>a.paused')
    assert page.locator('video').evaluate('v=>[v.volume,v.muted]') == [quiet,True]
    page.locator('video').evaluate('v=>{v.volume=.55;v.muted=false}')
    assert page.locator('video').evaluate('v=>[v.videoWidth,v.videoHeight,Math.round(v.duration)]') == [1280,720,61]
    def captions(name, line):
        expected=(root/(name+'.en.vtt')).read_text(encoding='utf8')
        assert page.evaluate('name=>captions[name+".mp4"]',name)==expected
        page.wait_for_function("""line=>{
            const tracks=document.querySelector('video').textTracks
            const track=tracks[0]
            return tracks.length===1&&track.mode==='showing'&&track.cues?.[0]?.text.includes(line)
        }""",arg=line,timeout=14000)
        assert page.locator('video').evaluate("""v=>{
            const cues=Array.from(v.textTracks[0].cues)
            return cues.length>=10&&cues.every((c,i)=>c.startTime>=0&&c.startTime<c.endTime&&
              c.endTime<=v.duration&&(!i||c.startTime>=cues[i-1].endTime))
        }""")
    page.locator('video').evaluate('v=>v.textTracks[0].mode="showing"')
    captions('Prague-Drive','Silver on the Vltava')
    if (root/'First-drive.mp4').is_file():
        page.click('#trip')
        page.wait_for_function('''()=>{
            const v=document.querySelector('video')
            return v.currentTime>.2&&v.src.endsWith('First-drive.mp4')&&Math.round(v.duration)===29
        }''')
        assert page.locator('#music').evaluate('a=>a.paused')
        assert page.get_attribute('#movieFile','href')=='First-drive.mp4'
        captions('First-drive','Engine idles')
        capture('first-drive')
        if page.is_visible('#lesson'):
            page.locator('video').evaluate('v=>v.pause()')
            for second,key in [(7.5,'D'), (17,'W'), (20,'D'), (24,'W'), (26.4,'S'),
                               (28,'Q / E'), (2,'W')]:
                page.locator('video').evaluate('(v,t)=>{v.currentTime=t}',second)
                page.wait_for_function("""p=>{
                    const v=document.querySelector('video')
                    return !v.seeking&&Math.abs(v.currentTime-p[0])<.1&&
                      document.querySelector('#lesson kbd').textContent===p[1]
                }""", arg=[second,key],timeout=12000)
                if second==7.5:
                    assert page.locator('video').evaluate("""v=>{
                        const cue=v.textTracks[0].activeCues[0]
                        return cue&&cue.text.includes('through the gears')
                    }""")
                    capture('captioned')
                    page.locator('video').evaluate('v=>v.textTracks[0].mode="disabled"')
                    capture('right-turn')
                if second==28:
                    for w,h in [(325,640),(390,844),(844,390),(1366,700)]:
                        page.set_viewport_size(dict(width=w,height=h))
                        assert page.evaluate("""() => {
                            const box=s=>document.querySelector(s).getBoundingClientRect()
                            return box('#lesson').right+4<box('#movieFile').left&&
                                   box('#movieFile').right<=box('#film').right&&
                                   box('#trip').right<box('#film .close').left
                        }"""), (w,h)
                    capture('quay')
            print('Both turn cues, brake, route choice and backward seek passed.',flush=True)
        page.click('#mainFilm')
        page.wait_for_function("""()=>{
            const v=document.querySelector('video')
            return v.currentTime>.1&&v.src.endsWith('Prague-Drive.mp4')&&Math.round(v.duration)===61
        }""")
        assert page.is_hidden('#lesson')
        assert page.get_attribute('#movieFile','href')=='Prague-Drive.mp4'
        if page.evaluate('cues.length'):
            assert page.locator('video').evaluate('v=>v.textTracks[0].mode')=='disabled'
        page.locator('video').evaluate('v=>v.textTracks[0].mode="showing"')
        captions('Prague-Drive','Silver on the Vltava')
        print('English sound captions, cue timing and video changes passed.',flush=True)
    page.keyboard.press('Escape')
    page.wait_for_function("!document.querySelector('#music').paused")
    assert page.locator('#music').evaluate('a=>[a.volume,a.muted]')==[.55,False]
    assert page.locator('video').evaluate('v=>v.paused')
    page.click('#spin')
    assert page.locator('#music').evaluate('a=>a.paused')
    assert page.is_hidden('#problem')
    print('Start page passed at 11 sizes. Five tracks, seek, nine stills, export and film handoff passed.',flush=True)


def play(page, base, from_launcher, capture):
    page.set_viewport_size({'width':960, 'height':540})
    if from_launcher:
        page.click('.go')
    else:
        page.goto(base+'/Prague-Drive.html', wait_until='domcontentloaded')
    page.wait_for_url(base+'/Prague-Drive.html',wait_until='domcontentloaded')
    assert urlsplit(page.url).path=='/Prague-Drive.html'
    # On software rasterizers even a few High frames can be expensive.
    # Select the real loading-screen option if the game is still assembling.
    page.wait_for_function('''()=>{
      const load=document.querySelector('#loadQuality')
      return (load&&!load.hidden)||document.querySelector('#title')?.hidden===false
    }''', polling=100)
    for _ in range(2):
        if not page.evaluate('''()=>{
           const load=document.querySelector('#loadQuality')
           return load&&!load.hidden&&load.querySelector('span').textContent!=='Low'
        }'''):
            break
        page.keyboard.press('q')
    # Wait for a positive readiness signal. At navigation commit the splash
    # may not yet have been parsed at the end of the single-file document.
    page.wait_for_selector('#title',state='visible')
    page.wait_for_selector('#load',state='detached')
    print('The title screen is ready.',flush=True)
    page.evaluate('document.fonts.ready')
    for _ in range(3):
        if page.inner_text('#titleQuality span').lower()=='low':
            break
        page.keyboard.press('q')
    assert page.inner_text('#titleQuality span').lower()=='low'
    print('Graphics set to Low.',flush=True)
    capture('title')
    page.keyboard.press('Enter')
    page.wait_for_selector('#objective')
    before=page.inner_text('#objective')
    print('Opening',before,flush=True)
    page.keyboard.down('w')
    page.wait_for_function("""start=>{
      const dist=s=>parseFloat(s.split('·').pop())
      return dist(start)-dist(document.querySelector('#objective').textContent)>9
    }""", arg=before,polling=160)
    page.keyboard.up('w')
    capture('driving')
    page.keyboard.press('p')
    page.wait_for_selector('#menu')
    print('Drove on the normal browser clock.',page.inner_text('#objective'),flush=True)
    page.click('#soundTab')
    page.click('#audition')
    page.wait_for_function("document.querySelector('#audition').getAttribute('aria-pressed')==='true'")
    capture('audio')
    page.keyboard.press('Escape')
    page.wait_for_selector('#menu',state='hidden')
    assert page.is_visible('#dial')
    print('Pause, audio panel and resume passed.',flush=True)


def main(args):
    root=args.folder.resolve()
    if args.screens:
        args.screens.mkdir(exist_ok=True,parents=True)
    complete=(root/'Start.html').is_file()
    assert args.only!='player' or complete
    assert (root/'Prague-Drive.html').is_file()
    with local_web(root) as base, sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium,
            args=['--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        page=browser.new_page()
        page.set_default_timeout(240000)
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.on('console', lambda e:errors.append(e.text) if e.type=='error' or 'GL_INVALID_' in e.text else None)
        page.on('request',lambda r: errors.append('Unexpected request '+r.url)
                if not r.url.startswith((base+'/', 'data:', 'blob:')) else None)

        def capture(name):
            if args.screens:
                page.screenshot(path=args.screens/(name+'.png'))

        try:
            if complete and args.only!='game':
                test_player(page,base,root,capture)
                assert not errors,errors
            if args.only!='player':
                play(page,base,complete and args.only!='game',capture)
            assert not errors,errors
        finally:
            if errors:
                print('Browser errors',errors)
            browser.close()


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='Extracted folder containing Prague-Drive.html')
    parser.add_argument('--chromium', default=which('chromium'))
    parser.add_argument('--only',choices=['game','player'])
    parser.add_argument('--screens',type=Path)
    main(parser.parse_args())
