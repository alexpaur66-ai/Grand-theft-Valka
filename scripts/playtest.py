"""Optional keyboard smoke test for the portable game. See the README for setup.

Only the browser clock and drawing frequency are controlled. Choose routes
from the visible driving cues and interact through the shipped UI. This
exercises the real simulation but cannot measure frame pacing or GPU cost.
"""
import argparse
import base64
import json
from pathlib import Path
import shutil
from struct import unpack

from playwright.sync_api import sync_playwright

DEFAULT = Path(__file__).resolve().parents[1] / 'dist/offline/Last-Exposure.html'
URL = 'http://localhost/Valka-Drive.html'
CLOCK = """(() => {
  const callbacks = new Map()
  let serial = 0, time = 0, paint = true
  window.requestAnimationFrame = fn => {callbacks.set(++serial, fn); return serial}
  window.cancelAnimationFrame = id => callbacks.delete(id)
  window.progress = (n, ms, draw=false) => {
    for(let i=0; i<n; i++) {
      paint = draw && i===n-1
      const next = [...callbacks.values()]
      callbacks.clear()
      time += ms
      for(const fn of next) fn(time)
    }
    paint = true
  }
  for(const name of ['drawElements','drawArrays','drawElementsInstanced','drawArraysInstanced','clear',
    'blitFramebuffer','clearBufferfv','clearBufferuiv']){
    const real = WebGL2RenderingContext.prototype[name]
    WebGL2RenderingContext.prototype[name] = function(...args) {
      if(paint) return real.apply(this,args)
    }
  }
})()"""


def tick(page, frames=1, ms=50, draw=False):
    page.evaluate('args => progress(...args)', [frames, ms, draw])


def hold(page, key, seconds):
    page.keyboard.down(key)
    tick(page, round(20 * seconds))
    page.keyboard.up(key)
    tick(page, 2)


def text(page, selector):
    return page.locator(selector).text_content()


def click(page, selector):
    # A click which does not await animation frames from the test clock.
    assert page.is_visible(selector) and page.is_enabled(selector), selector
    page.eval_on_selector(selector, 'element=>element.click()')


def choose(page, mode):
    page.keyboard.press('p')
    click(page, '[data-mode=' + mode + ']')
    tick(page)


def drive(page, trial=False, parking=False, photo=False):
    page.keyboard.down('w')
    for _ in range(75):
        event = page.evaluate("""([trial,parking,photo])=>{
          const el=s=>document.querySelector(s)
          for(let n=0;n<12;n++){
            if(!el('#result').hidden)return 'finish'
            if(photo&&!el('#readyPhoto').hidden)return 'stop'
            if(!el('#turnKey').hidden&&parseFloat(el('#next').textContent)<=27)
              return el('#turnKey').textContent.toLowerCase()
            const metres=parseFloat(el('#objective').textContent.split('·').pop())
            if(!trial&&!photo&&el('#next').textContent==='Brake'&&metres<=(parking?1:5))return 'stop'
            if(!trial&&!photo&&!el('#actions').hidden&&el('#action b').textContent!=='Get out')return 'stop'
            progress(1,200)
          }
          return ''
        }""", [trial, parking, photo])
        if event in ('a', 'd'):
            page.keyboard.press(event)
            tick(page, 1, 100)
        elif event in ('finish', 'stop'):
            page.keyboard.up('w')
            if event == 'stop':
                page.keyboard.down('s')
                tick(page, 4 if photo else 2, 190 if photo else 200)
                page.keyboard.up('s')
                tick(page)
            assert trial == (event == 'finish')
            return
    raise AssertionError('Route stalled at ' + text(page, '#objective'))


def story(page, detour):
    stops = ['Take film', 'Collect the second roll', 'Park and get out']
    if not detour:
        stops.pop(1)
    for index, action in enumerate(stops):
        drive(page)
        assert action in text(page, '#action b'), text(page, '#action b')
        assert page.is_visible('#quick') == (index == 0)
        page.keyboard.press('q' if index == 0 and not detour else 'e')
        tick(page, 1, 100)
    tick(page)
    hold(page, 'w', 2.45)
    tick(page, 1, 1000 / 60)
    assert 'Collect prints' in text(page, '#action b')
    page.keyboard.press('e')
    tick(page)
    assert page.is_visible('#clock')
    page.keyboard.press('p')
    clock = text(page, '#clock b')
    tick(page, 10, 250)
    assert text(page, '#clock b') == clock
    page.keyboard.press('p')
    for _ in range(80):
        if not page.locator('#walkGuide.wait').count():
            break
        tick(page, 1, 100)
    page.keyboard.down('Shift')
    # A fixed strafe can overshoot into the outdoor tables if the player
    # collected the envelope from the near edge of the pickup zone.
    page.keyboard.down('d')
    page.evaluate("""() => {
      for(let i=0;i<140;i++){
        progress(1,25)
        if(document.querySelector('#walkGuide').textContent.includes('sprint'))return
      }
      throw Error('Missed the curb after crossing the tracks')
    }""")
    page.keyboard.up('d')
    tick(page, 2)
    page.keyboard.down('w')
    page.evaluate("""() => {
      for(let i=0;i<225;i++){
        progress(1,50)
        if(document.querySelector('#action b').textContent.includes('Give Valka'))return
      }
      throw Error('Missed the café handover')
    }""")
    page.keyboard.up('w')
    page.keyboard.up('Shift')
    tick(page, draw=True)
    assert 'Give Valka' in text(page, '#action b'), text(page, '#walkGuide')
    page.keyboard.press('e')
    assert text(page, '#result h2') == 'Delivered'
    assert page.locator('#album .print').count() == (3 if detour else 1)
    print('Kampa' if detour else 'Direct', text(page, '#stats'), flush=True)

    assert page.is_visible('#award') == detour
    click(page, '#after')
    tick(page, draw=True)
    assert text(page, '#chapter') == 'Explore'
    assert page.evaluate("localStorage.getItem('gtv.exhibit')") == ('3' if detour else '1')
    page.keyboard.press('p')
    click(page, '#garageTab')
    green = '#paints button:nth-child(7)'
    assert page.get_attribute(green, 'aria-disabled') == str(not detour).lower()
    if detour:
        click(page, green)
        assert page.get_attribute(green, 'aria-pressed') == 'true'
    page.keyboard.press('p')
    tick(page, draw=True)


def circuit(page):
    choose(page, 'trial')
    assert text(page, '#clock b') == '0:00.00'
    drive(page, trial=True)
    assert page.is_visible('#result')
    assert 'Gold' in text(page, '#result h2'), text(page, '#result h2')
    assert page.evaluate("JSON.parse(localStorage.getItem('gtv.circuit')).splits.length") == 10
    print('Circuit', text(page, '#result h2'), flush=True)
    assert 'River racing' in text(page, '#award')
    click(page, '#primary')
    page.keyboard.press('p')
    click(page, '#garageTab')
    click(page, '#paints button:nth-child(8)')
    assert text(page, '#finishName') == 'River racing'
    page.keyboard.press('p')
    tick(page)
    hold(page, 'w', 2)
    page.keyboard.press('x')
    tick(page, draw=True)
    assert '+5 s' in text(page, '#message')
    assert text(page, '#clock b').startswith('0:07.')


def album(page):
    choose(page, 'free')
    page.keyboard.press('m')
    click(page, '#destinations button:first-child')
    tick(page)
    page.keyboard.press('h')
    tick(page)
    assert text(page, '#frameTip strong') == 'In frame'
    page.keyboard.press('Enter')
    tick(page)
    page.keyboard.press('m')
    assert '1 / 5' in text(page, '#assignment')
    with page.expect_download() as save:
        click(page, '#printAlbum')
    data = save.value.path().read_bytes()
    assert data.startswith(b'\x89PNG') and len(data) > 40000
    assert unpack('>2I', data[16:24]) == (1920, 1064)
    click(page, '#openGallery')
    page.wait_for_selector('#postcard', state='visible')
    assert text(page, '#postcardName') == 'Clock tower'
    assert page.locator('#proofs button:enabled').count() == 1
    with page.expect_download() as card:
        click(page, '#postcardSave')
    assert unpack('>2I', card.value.path().read_bytes()[16:24]) == (1500, 1000)
    page.keyboard.press('Escape')
    assert page.is_visible('#fullmap')
    page.keyboard.press('m')
    page.keyboard.press('e')
    tick(page)
    assert page.is_hidden('#dial')
    page.keyboard.press('e')
    tick(page)
    assert page.is_visible('#dial')
    for _ in range(3):
        page.keyboard.press('c')
    page.keyboard.press('t')
    tick(page, draw=True)
    assert page.is_hidden('#dial')
    assert page.get_attribute('body', 'data-weather') == '2'
    page.keyboard.down('b')
    tick(page)
    assert page.is_visible('#dial')
    page.keyboard.up('b')
    page.keyboard.press('i')
    tick(page, 8, 200, True)
    assert 'fps' in text(page, '#frameStats') and 'p95' in text(page, '#frameStats')
    page.keyboard.press('i')
    assert page.is_hidden('#frameStats')
    print('City album, postcard, enter and exit, cockpit, weather and rear view passed', flush=True)


def collection(page):
    """Drive the full photo tour, print five postcards, then transfer to an empty profile."""
    choose(page, 'free')
    key = page.keyboard.press
    views = ['Clock tower', 'Fotografie', 'Stone bridge', 'Twin spires', 'Kampa pavilion']
    for i, view in enumerate(views):
        key('m')
        click(page, f'#destinations button:nth-child({i+1})')
        tick(page)
        if i == 4:
            drive(page, parking=True)
            assert 'pavilion' in text(page, '#action b')
            key('e')
            tick(page)
            page.keyboard.down('Shift')
            hold(page, 'w', 5.55)
            page.keyboard.up('Shift')
            tick(page)
        elif i:
            drive(page, photo=True)
        assert page.is_visible('#readyPhoto'), view
        if i:
            key('t')
            tick(page)
        key('h')
        tick(page, draw=True)
        assert text(page, '#frameTip strong') == 'In frame', view
        key('Enter')
        tick(page)
        assert text(page, '#counter') == f'{i+1} / 5'
    assert page.evaluate("localStorage['gtv.kampa']") == 'true'
    key('m')
    with page.expect_download() as dl:
        click(page, '#printAlbum')
    sheet = dl.value.path().read_bytes()
    assert unpack('>2I', sheet[16:24]) == (1920, 1064)
    click(page, '#openGallery')
    cards = set()
    for i, view in enumerate(views):
        if i:
            key('ArrowRight')
        page.wait_for_selector('#postcard', state='visible')
        assert text(page, '#postcardName') == view
        with page.expect_download() as dl:
            click(page, '#postcardSave')
        card = dl.value.path().read_bytes()
        assert unpack('>2I', card[16:24]) == (1500, 1000)
        cards.add(card)
    assert len(cards) == 5
    click(page, '#postcardVisit')
    tick(page)
    assert 'Fotografie' in text(page, '#objective')
    key('p')
    click(page, '#savesTab')
    with page.expect_download() as dl:
        click(page, '#export')
    profile = dl.value.path().read_bytes()
    photos = [v for k, v in json.loads(profile)['state'].items() if k.startswith('view.')]
    assert len(set(photos)) == 5
    # This page owns a fresh, isolated Playwright context.
    page.evaluate('localStorage.clear()')
    page.reload(wait_until='load')
    page.wait_for_selector('#load', state='detached')
    page.evaluate('document.fonts.ready')
    key('Enter')
    tick(page)
    key('p')
    click(page, '#savesTab')
    page.set_input_files('#importInput', dict(name='album.json', mimeType='application/json', buffer=profile))
    page.wait_for_function("!document.querySelector('#confirmRestore').hidden", polling=100)
    click(page, '#replaceSave')
    key('Enter')
    tick(page)
    choose(page, 'free')
    key('m')
    assert '5 / 5' in text(page, '#assignment')
    assert page.evaluate("localStorage['gtv.kampa']") == 'true'
    with page.expect_download() as dl:
        click(page, '#printAlbum')
    assert sheet == dl.value.path().read_bytes()
    print('Five-stop drive, gallery, five postcards and identical album after transfer passed.', flush=True)


def park(page):
    choose(page, 'free')
    page.keyboard.press('m')
    click(page, '#destinations button:last-child')
    tick(page)
    drive(page, parking=True)
    assert 'pavilion' in text(page, '#action b')
    page.keyboard.press('e')
    tick(page)
    page.keyboard.down('Shift')
    hold(page, 'w', 5.55)
    page.keyboard.up('Shift')
    tick(page)
    assert page.is_visible('#readyPhoto')
    page.keyboard.press('h')
    tick(page, draw=True)
    assert text(page, '#frameTip strong') == 'In frame'
    page.keyboard.press('Enter')
    tick(page)
    assert text(page, '#counter') == '1 / 5'
    assert 'parked GT' in text(page, '#objective')
    print('Drove to Kampa, entered through the north gate and photographed the pavilion', flush=True)


def return_visit(page):
    # Save the first view and a non-default configuration, then reload the
    # same URL. Check the visible state before changing modes again.
    key = page.keyboard.press
    key('p')
    click(page, '#soundTab')
    click(page, '#sound')
    click(page, '#optionsTab')
    click(page, '#quality')
    assert text(page, '#quality') == 'Medium'
    click(page, '#quality')
    click(page, '#garageTab')
    click(page, '#paints button:nth-child(4)')
    click(page, '#driveTab')
    click(page, '[data-mode=free]')
    key('t')
    tick(page)
    key('m')
    click(page, '#destinations button:first-child')
    tick(page)
    key('h')
    tick(page, draw=True)
    key('Enter')
    tick(page)
    assert '1 / 5' in text(page, '#counter')

    page.reload(wait_until='load')
    page.wait_for_selector('#load', state='detached')
    page.evaluate('document.fonts.ready')
    key('Enter')
    tick(page, 1, 1000 / 60, True)
    key('p')
    assert text(page, '#quality') == 'Low'
    assert text(page, '#finishName') == 'Lagoon'
    assert page.get_attribute('#sound', 'aria-pressed') == 'false'
    assert page.get_attribute('body', 'data-weather') == '2'
    click(page, '[data-mode=free]')
    tick(page)
    key('m')
    assert '1 / 5' in text(page, '#assignment')
    assert page.is_visible('#printAlbum')
    key('m')

    # Miss the deadline on purpose. The retry should start at the shop
    # with a fresh timer that only begins after collecting the prints.
    choose(page, 'run')
    hold(page, 'w', 6.3)
    hold(page, 'a', 1.5)
    tick(page)
    assert 'Collect prints' in text(page, '#action b')
    key('e')
    tick(page)
    assert page.is_visible('#clock')
    tick(page, 155, 200)
    assert text(page, '#result h2') == 'Café closed'
    click(page, '#primary')
    tick(page)
    assert page.is_hidden('#clock')
    assert 'Collect prints' in text(page, '#action b')
    key('e')
    tick(page, draw=True)
    assert page.is_visible('#clock') and text(page, '#clock b').startswith('29.')
    print('Reload restored the album and settings. Retry reset the café countdown.', flush=True)


def duel(page):
    key = page.keyboard.press
    choose(page, 'duel')
    assert page.locator('#lights .lit').count() == 1
    assert text(page, '#clock b') == '0:00.00'
    tick(page, 9, 250)
    assert page.locator('#lights .lit').count() == 3
    key('p')
    assert not page.is_enabled('#rescue')
    tick(page, 22, 250)
    key('p')
    assert text(page, '#clock b') == '0:00.00'
    drive(page, trial=True)
    assert text(page, '#result h2') == 'River Duel won'
    best = page.evaluate("localStorage['gtv.duelBest']")
    assert 52 < float(best) < 66
    assert page.evaluate("localStorage['gtv.duel']==='true'&&!localStorage['gtv.circuit']")
    click(page, '#watchRace')
    assert page.is_visible('#replay')
    tick(page, 13, 240, True)
    key('p')
    clock = text(page, '#replayTime')
    tick(page, 10, 225)
    assert text(page, '#replayTime') == clock
    key('l')
    assert text(page, '#replayRate') == '0.5×'
    for name in ['Trackside', 'Chase', 'Front', 'Crane', 'Wheels', 'Director']:
        key('c')
        assert text(page, '#replayLens') == name
    key('ArrowRight')
    tick(page, draw=True)
    assert text(page, '#replayTime') != clock
    with page.expect_download() as still:
        key('h')
    assert still.value.path().read_bytes().startswith(b'\x89PNG')
    key('Escape')
    assert page.is_visible('#result') and page.is_hidden('#replay')
    assert page.evaluate("localStorage['gtv.duelBest']") == best
    click(page, '#primary')
    tick(page, 23, 240)
    key('x')
    tick(page)
    assert 'Recovery' in text(page, '#lights b')
    tick(page, 42, 250)
    drive(page, trial=True)
    assert text(page, '#result h2') == 'Second place'
    assert page.evaluate("localStorage['gtv.duelBest']") == best
    key('p')
    click(page, '#garageTab')
    click(page, '#paints button:nth-child(10)')
    assert text(page, '#finishName') == 'Bohemian night'
    print('Duel won in', round(float(best), 2), 's. Replay, recovery, loss and reward passed.', flush=True)


def walk_to_show(page):
    page.keyboard.down('Shift')
    page.keyboard.down('w')
    for _ in range(95):
        tick(page, 1, 120)
        if text(page, '#action b') == 'Start the screening':
            break
    page.keyboard.up('w')
    page.keyboard.up('Shift')
    assert text(page, '#action b') == 'Start the screening'
    page.keyboard.press('e')
    tick(page, 1, 60)
    assert page.is_visible('#premiere')


def silver(page):
    key = page.keyboard.press
    choose(page, 'silver')
    for i, action in enumerate(['Photograph the bridge', 'Photograph the spires', 'Park and walk']):
        drive(page, parking=i == 2)
        assert action in text(page, '#action b')
        key('e')
        tick(page)
        if i < 2:
            assert text(page, '#frameTip strong') == 'In frame'
            if i == 1:
                key('2')
            key('Enter')
            tick(page)
    walk_to_show(page)
    tick(page, 1, 4750, True)
    key('p')
    tick(page, 1, 30000)
    assert page.is_visible('#premiere')
    key('p')
    tick(page)
    tick(page, 1, 12500, True)
    tick(page, 1, 11300)
    assert page.is_hidden('#premiere')
    assert text(page, '#result h2') == 'A full house'
    assert page.evaluate("""localStorage['gtv.silver']==='true' &&
        !localStorage['gtv.progress.silver'] &&
        JSON.parse(localStorage['gtv.programme']).every((photo,i) =>
          photo===JSON.parse(localStorage['gtv.view.'+['bridge','spires'][i]]))""")
    click(page, '#after')
    tick(page)
    assert text(page, '#action b') == 'Replay the screening'
    key('e')
    tick(page)
    assert page.is_visible('#premiere')
    key('Escape')
    tick(page, draw=True)
    assert page.is_hidden('#premiere') and page.is_visible('#hud')
    print('Both slides, the east gate, screening, pause, photo match and replay passed.', flush=True)


def saves(page):
    key = page.keyboard.press
    drive(page)
    key('e')
    tick(page)
    choose(page, 'silver')
    drive(page)
    key('e')
    tick(page)
    key('Enter')
    tick(page)
    key('p')
    click(page, '#savesTab')
    assert page.locator('#chapters button').count() == 2
    with page.expect_download() as download:
        click(page, '#export')
    saved = download.value.path().read_bytes()
    assert b'progress.story' in saved and b'progress.silver' in saved
    page.set_input_files('#importInput', dict(name='broken.json', mimeType='application/json', buffer=b'{bad'))
    page.wait_for_function("document.querySelector('#report').textContent.includes('readable')", polling=120)
    assert page.is_hidden('#confirmRestore')
    click(page, '#chapters button:nth-child(2)')
    tick(page)
    assert 'Kampa' in text(page, '#objective')
    drive(page)
    key('e')
    tick(page)
    drive(page)
    key('e')
    tick(page)
    assert 'Collect' in text(page, '#objective')
    page.reload(wait_until='load')
    page.wait_for_selector('#load', state='detached')
    page.evaluate('document.fonts.ready')
    assert 'café' in text(page, '[data-start=continue] strong')
    key('Enter')
    tick(page)
    assert 'Collect prints' in text(page, '#action b')
    key('e')
    tick(page)
    assert text(page, '#clock b').startswith('29.')
    key('p')
    click(page, '#savesTab')
    for action in ['#keepSave', '#replaceSave']:
        page.set_input_files('#importInput', dict(name='profile.json', mimeType='application/json', buffer=saved))
        page.wait_for_function("!document.querySelector('#confirmRestore').hidden", polling=100)
        click(page, action)
        assert page.evaluate("JSON.parse(localStorage['gtv.progress.story']).stage") == (
            'pickup' if action == '#keepSave' else 'park')
    assert 'Stone bridge' in text(page, '[data-start=continue] strong')
    key('Enter')
    tick(page)
    assert 'spires' in text(page, '#objective')
    drive(page)
    key('e')
    tick(page)
    key('Enter')
    tick(page)
    drive(page, parking=True)
    key('e')
    tick(page)
    key('p')
    click(page, '#savesTab')
    click(page, '#titleScreen')
    key('Enter')
    tick(page)
    walk_to_show(page)
    tick(page, 1, 5000, True)
    key('Escape')
    assert page.evaluate("!localStorage['gtv.progress.silver']&&!!localStorage['gtv.progress.story']")
    print('Exported', len(saved), 'bytes. Rejection, cancel, restore and separate story slots passed.', flush=True)


def studio(page):
    key = page.keyboard.press
    key('n')
    tick(page, 2, 120)
    key('p')
    click(page, '#soundTab')
    assert page.is_visible('#recordPlayer')
    first = text(page, '#selection strong')
    click(page, '#audition')
    assert page.get_attribute('#audition', 'aria-pressed') == 'true'
    tracks = set()
    for control in ['#nextTrack', '.skipRecord', 'n', '#nextTrack']:
        if control == 'n':
            key('n')
        else:
            click(page, control)
        tick(page)
        tracks.add(text(page, '#selection strong'))
        assert text(page, '#selection strong') == text(page, '#recordPlayer .song')
    assert tracks == {'Blue Hour on Kampa', 'Last Tram Home', 'Silver on the Vltava', 'Radlice Redline'}
    assert text(page, '#selection strong') == first
    click(page, '.needleSwitch')
    assert page.get_attribute('#audition', 'aria-pressed') == 'false'
    key('v')
    assert page.get_attribute('#audition', 'aria-pressed') == 'true'
    click(page, '#driveTab')
    assert page.is_hidden('#recordPlayer')
    assert page.get_attribute('#audition', 'aria-pressed') == 'false'
    click(page, '#soundTab')
    key('v')
    page.focus('#musicVolume')
    key('Home')
    key('PageUp')
    assert page.input_value('#musicVolume') == '10'
    key('Escape')
    tick(page)
    assert page.is_hidden('#recordPlayer')
    assert page.get_attribute('#audition', 'aria-pressed') == 'false'
    assert page.evaluate("JSON.parse(localStorage['gtv.settings']).musicVolume") == .1
    key('h')
    tick(page)
    key('g')
    key('3')
    key('f')
    key('=')
    page.mouse.click(540, 392)
    tick(page, draw=True)
    assert text(page, '#ev') == '+0.5 EV'
    assert page.is_visible('#photoGrid')
    if page.is_visible('#filmStock'):
        assert text(page, '#filmStock') == 'Silver'
        assert page.is_visible('#focusPoint')
    screen = text(page, '#pngSize')
    key('l')
    size = tuple(map(int, text(page, '#pngSize').split(' × ')))
    assert size[0] == 2560 and size[1] > 1400
    with page.expect_download() as download:
        click(page, '#saveShot')
    saved = download.value.path().read_bytes()
    assert saved.startswith(b'\x89PNG') and len(saved) > 45000
    assert unpack('>2I', saved[16:24]) == size
    key('l')
    assert text(page, '#pngSize') == screen
    assert page.evaluate('() => {const c=document.querySelector("#world");return [c.width,c.height]}') == list(map(int, screen.split(' × ')))
    key('0')
    assert page.is_hidden('#focusPoint') and text(page, '#ev') == '0.0 EV'
    key('h')
    tick(page, draw=True)
    assert page.is_visible('#hud') and page.is_hidden('#photoGrid')
    print('Record player, radio skip, mix, focus, silver stock, exposure, grid and large PNG passed.', flush=True)


def family(p):
    key=p.keyboard.press
    wait=lambda js:p.wait_for_function(js,polling=100)
    key('p')
    click(p,'#savesTab')
    click(p,'#editCast')
    assert p.is_visible('#cast')
    input_=p.locator('#castFile')
    click(p,'#cast .portrait')
    input_.set_input_files({'name':'empty.jpg','mimeType':'image/jpeg','buffer':b'not-a-picture'})
    wait("document.querySelector('#castReport').textContent.includes('JPEG')")
    for i in range(3):
        fixture=p.evaluate("""(i)=>{
           const c=document.createElement('canvas')
           c.width=780;c.height=540
           const g=c.getContext('2d')
           g.fillStyle=['#cb5e27','#ad3233','#366b75'][i]
           g.fillRect(0,0,c.width,c.height)
           g.fillStyle='#f2cb83'
           for(let x=15;x<1060;x+=85)g.fillRect(x,0,3,c.height)
           g.beginPath();g.arc(390,270,150,0,2*Math.PI);g.fill()
           g.fillStyle='#14202d'
           g.font='bold 189px sans-serif';g.textAlign='center';g.fillText('YWV'[i],390,333)
           return c.toDataURL('image/png').split(',')[1]
        }""",i)
        click(p,'#cast>div:nth-child('+str(i+1)+') .portrait')
        input_.set_input_files({'name':'monogram.png','mimeType':'image/png','buffer':base64.b64decode(fixture)})
        wait("!document.querySelector('#familyCrop').hidden")
        if i==1:
            key('ArrowRight')
            key('ArrowLeft')
            p.focus('#portraitZoom')
            key('ArrowRight')
        click(p,'#cropApply')
        wait("document.querySelectorAll('#cast img').length=="+str(i+1))
    click(p,'#castDone')
    with p.expect_download() as dl:
        click(p,'#export')
    save=dl.value.path().read_text()
    assert 'portrait' not in save and 'data:image/' not in save
    key('p')
    for _ in range(3):key('c')
    tick(p)
    tick(p,1,193,True)
    drive(p)
    tick(p)
    assert p.is_visible('#storyNote img')
    tick(p,1,193,True)
    p.reload()
    p.wait_for_selector('#load', state='detached')
    wait("document.querySelectorAll('#cast img').length===3")
    key('Enter')
    tick(p)
    key('p')
    click(p,'#savesTab')
    click(p,'#editCast')
    click(p,'#cast>div:nth-child(2)>button:last-child')
    assert p.evaluate("localStorage.getItem('gtv.portrait.partner')===null")
    print('Local-only portrait files, crop, cockpit, notes, export exclusion, reload and removal passed')


def adaptive(page):
    key = page.keyboard.press

    def size():
        return page.evaluate('() => {const c=document.querySelector("#world");return [c.width,c.height]}')

    key('p')
    click(page, '#optionsTab')
    before = size()
    assert page.get_attribute('#adaptive', 'aria-pressed') == 'false'
    click(page, '#adaptive')
    key('Escape')
    tick(page, 82, 60)
    first = size()
    assert first[0] < before[0] and first[0] >= 850, (before, first)
    tick(page, 36, 60)
    second = size()
    assert second[0] < first[0]
    key('h')
    tick(page, draw=True)
    assert page.is_visible('#photoStrip') and size() == before
    assert text(page, '#pngSize') == ' × '.join(map(str, before))
    key('h')
    tick(page)
    assert size() == second
    tick(page, 1, 30_000)
    assert size() == second
    tick(page, 970, 16)
    assert size() == before
    assert page.evaluate("JSON.parse(localStorage['gtv.settings']).adaptive") is True
    key('p')
    click(page, '#optionsTab')
    click(page, '#adaptive')
    key('Escape')
    tick(page, 120, 65, True)
    assert size() == before
    print('Resolution steps, photo size and recovery passed.', before, first, second, flush=True)


def recovery(page):
    """Lose a real WebGL context in motion, back up a checkpoint and resume."""
    key = page.keyboard.press
    drive(page)
    key('e')
    tick(page)
    hold(page, 'w', 1.4)
    tick(page, draw=True)
    before = text(page, '#objective')
    page.evaluate("""() => {
      const gl=document.querySelector('#world').getContext('webgl2')
      window.gpuTest=gl.getExtension('WEBGL_lose_context')
      gpuTest.loseContext()
    }""")
    page.wait_for_selector('#gpuRecovery[open]', state='visible')
    for action in ('p', 'Escape', 'r', 'w'):
        key(action)
    tick(page, 75, 200)
    assert page.is_visible('#gpuRecovery') and page.is_visible('#menu')
    assert text(page, '#objective') == before
    with page.expect_download() as dl:
        click(page, '#gpuBackup')
    assert json.loads(dl.value.path().read_bytes())['state']['progress.story']['stage'] == 'park'
    page.evaluate('gpuTest.restoreContext()')
    page.wait_for_selector('#gpuRecovery', state='hidden')
    assert page.is_visible('#menu')
    key('Escape')
    tick(page, draw=True)
    assert page.is_hidden('#menu')
    assert abs(float(text(page, '#objective').split('·')[-1].split()[0]) -
               float(before.split('·')[-1].split()[0])) <= 1
    hold(page, 'w', 1.25)
    tick(page, draw=True)
    assert before != text(page, '#objective')
    # A valid GL buffer must contain street pixels after restoration.
    assert page.evaluate("""() => {
      progress(1, 30, true)
      const gl=document.querySelector('#world').getContext('webgl2')
      const data=new Uint8Array(32*32*4)
      gl.readPixels(512,280,32,32,gl.RGBA,gl.UNSIGNED_BYTE,data)
      return new Set(data).size > 15
    }""")
    print('Graphics reset, frozen controls, emergency save, restored street and resume passed.', flush=True)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, default=DEFAULT, nargs='?')
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    parser.add_argument('--case', choices=['all', 'kampa', 'direct', 'circuit', 'album', 'park', 'return',
                        'duel', 'silver', 'saves', 'studio', 'family', 'adaptive', 'collection', 'recovery'], default='all')
    parser.add_argument('--screens', type=Path, help='Save the final frame of each case')
    args = parser.parse_args()
    if not args.file.is_file():
        parser.error('Build the game first with npm run offline')
    if args.screens:
        args.screens.mkdir(parents=True, exist_ok=True)
    cases = {'kampa': lambda p: story(p, True), 'direct': lambda p: story(p, False),
             'circuit': circuit, 'album': album, 'park': park, 'return': return_visit,
             'duel': duel, 'silver': silver, 'saves': saves, 'studio': studio, 'family': family,
             'adaptive': adaptive, 'collection': collection, 'recovery': recovery}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium,
                                    args=['--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
        for name, play in cases.items():
            if args.case not in ('all', name):
                continue
            errors = []
            page = browser.new_page(viewport={'width': 1080, 'height': 608})
            page.set_default_timeout(180_000)
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.on('console', lambda e: errors.append(e.text)
                    if e.type == 'error' or 'GL_INVALID_' in e.text else None)
            # Only serve the supplied file. The portable game needs no other requests.
            def local_only(route):
                if route.request.url == URL:
                    return route.fulfill(path=args.file, content_type='text/html')
                errors.append('External request: ' + route.request.url)
                return route.abort()
            page.route('**/*', local_only)
            page.add_init_script(CLOCK)
            page.goto(URL, wait_until='load')
            page.wait_for_selector('#load', state='detached')
            page.evaluate('document.fonts.ready')
            assert page.is_visible('#title')
            page.keyboard.press('Enter')
            tick(page, 1, 1000 / 60, True)
            assert not errors, errors
            try:
                play(page)
                assert not errors, errors
            finally:
                if args.screens:
                    page.screenshot(path=args.screens / (name + '.png'))
                page.close()
        browser.close()


if __name__ == '__main__':
    run()
