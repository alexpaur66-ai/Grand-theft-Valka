"""Draw the stereo sleeve and transparent end lettering from the game's artwork."""
from argparse import ArgumentParser
from base64 import b64encode
from pathlib import Path
from shutil import which
import re

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'src/assets'


def data(path, mime=None):
    if mime is None:
        mime = {'.jpg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml',
                '.woff2': 'font/woff2'}[path.suffix]
    return f'data:{mime};base64,' + b64encode(path.read_bytes()).decode('ascii')


def fonts():
    face = ''
    for family, name, weight in [('Display', 'barlow-condensed', 700),
                                  ('Label', 'barlow-condensed', 600),
                                  ('Body', 'barlow', 600)]:
        for language in ['latin-ext', 'latin']:
            file = ROOT / f'node_modules/@fontsource/{name}/files/{name}-{language}-{weight}-normal.woff2'
            face += f'@font-face{{font-family:{family};src:url({data(file)}) format("woff2");font-weight:{weight}}}'
    return face


def caption():
    return '''<div class="credit"><i></i> GRAND THEFT VALKA</div>'''


FAN = '''
.credit{font:700 23px/1 Display;letter-spacing:.255em;display:flex;align-items:center;gap:18px}
.credit i{display:block;height:20px;width:55px;transform:skewX(-13deg);
  background:linear-gradient(90deg,#ef4321 0 28%,transparent 28% 35%,#fd8028 35% 63%,transparent 63% 70%,#ffd54f 70%)}
'''


def slate():
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
{fonts()}{FAN}
*{{margin:0;box-sizing:border-box}}
body{{height:100vh;padding-top:190px;padding-left:85px;color:#fff6e3;
  background:linear-gradient(90deg,#0b120ffe,#0e1717e0 20%,#0d1616bd 33%,#0b141413 60%,transparent 72%)}}
.credit{{margin-left:45px}}
img{{display:block;margin-top:16px;width:508px;filter:drop-shadow(1px 6px 3px #12060533)}}
small{{display:block;padding:30px 0 0 4px;font:600 18px Label;color:#ffe9bd;letter-spacing:.3em}}
</style></head><body>{caption()}<img src="{data(ART/'drive-mark.svg')}">
<small>MALÁ STRANA &nbsp; / &nbsp; PRAHA &nbsp; / &nbsp; 1974</small></body></html>'''


def sleeve():
    # Cut the GT and the city from the same vector plate used at startup.
    picture = (ART / 'embankment.svg').read_text()
    defs = re.search(r'<defs>(.*?)</defs>', picture, re.S)[1]
    gt = picture.split('<g transform="translate(465 265) scale(1.12)">')[1].rsplit('</g>', 1)[0]
    skyline = picture.split('    <g fill="#db6840">')[1].split('    <path d="M0 235')[0]
    grooves = ''.join(f'<circle cx="796" cy="907" r="{r}"/>' for r in range(218, 581, 6))
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
{fonts()}*{{margin:0}}
body{{background:#ede2c2}}
svg{{font-family:Display,sans-serif;width:100vw;height:100vh;display:block}}
</style></head><body><svg viewBox="0 0 1600 1600" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">
<defs>{defs}
 <linearGradient id="dusk" x2="0" y2="1">
   <stop stop-color="#c33825"/><stop offset=".48" stop-color="#eb542a"/><stop offset="1" stop-color="#ffb238"/>
 </linearGradient>
 <linearGradient id="grooves" x1=".2" y1=".95" x2=".94" y2=".08">
   <stop stop-color="#262123"/><stop offset=".52" stop-color="#414744"/><stop offset=".83" stop-color="#211c20"/>
   <stop offset="1" stop-color="#495055"/>
 </linearGradient>
 <clipPath id="cover"><rect x="54" y="54" width="1492" height="1492" rx="6"/></clipPath>
 <filter id="grain" x="0" y="0" width="100%" height="100%">
   <feTurbulence type="fractalNoise" baseFrequency=".58" numOctaves="3" stitchTiles="stitch"/>
   <feColorMatrix type="saturate" values="0"/>
 </filter>
</defs>
<g clip-path="url(#cover)">
 <path fill="url(#dusk)" d="M54 54h1492v1492H54Z"/>
 <circle cx="796" cy="907" r="600" fill="#151f24"/>
 <g fill="none" stroke="url(#grooves)" stroke-width="1.65">{grooves}</g>
 <circle cx="796" cy="907" r="363" fill="url(#sun)"/>
 <g transform="translate(-641 570) scale(2.02)">
   <g fill="#db6840">{skyline}
 </g>
 <rect x="40" y="1088" width="1528" height="537" fill="#162125"/>
 <path d="M0 1098h1600m-1600 9h1600" stroke="#ffd276" stroke-width="3"/>
 <g transform="translate(400 1171) scale(2.59)">{gt}</g>
 <g fill="#f6e8bc">
   <text x="112" y="141" font-size="43" letter-spacing="9">GRAND THEFT VALKA</text>
   <text x="1495" y="140" font-size="39" text-anchor="end" letter-spacing="7">STEREO</text>
   <g stroke="#f6e8bc" fill="none" stroke-width="5">
     <circle cx="1225" cy="126" r="20"/><circle cx="1252" cy="126" r="20"/>
   </g>
   <path d="M112 173H1494" fill="none" stroke="#ffe8b0" stroke-width="4"/>
 </g>
 <g transform="translate(98 450) skewX(-10)" font-size="338" font-weight="700">
   <text x="-5" y="13" textLength="1360" lengthAdjust="spacingAndGlyphs" fill="#351e1e">VALKA RADIO</text>
   <text textLength="1360" lengthAdjust="spacingAndGlyphs" fill="#ffefd0">VALKA RADIO</text>
 </g>
 <path d="M108 1353H1495" stroke="#e2b779" stroke-width="4"/>
 <text x="102" y="1476" fill="#fbeaC8" font-size="104" font-weight="700" letter-spacing="2">PRAGUE DRIVE</text>
 <text x="759" y="1428" fill="#ffae43" font-size="44" letter-spacing="6">ORIGINAL SOUNDTRACK</text>
 <text x="760" y="1478" fill="#e7d4b2" font-size="31" font-family="Label" letter-spacing="8">PRAHA   •   1974   /   VR 001</text>
</g>
<rect width="1600" height="1600" opacity=".16" filter="url(#grain)" style="mix-blend-mode:soft-light"/>
</svg></body></html>'''


def draw(page, body, size):
    page.set_viewport_size(dict(zip(['width', 'height'], size)))
    page.set_content(body)
    page.evaluate('document.fonts.ready')
    page.evaluate('Promise.all([...document.images].map(im=>im.decode()))')


def render(out):
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'), args=['--disable-gpu'])
        page = browser.new_page()
        page.route('**/*', lambda route: route.abort())
        draw(page, slate(), (1280, 720))
        page.screenshot(path=out/'end.png', omit_background=True)
        draw(page, sleeve(), (1600, 1600))
        page.screenshot(path=out/'Valka-Radio.jpg', type='jpeg', quality=95)
        browser.close()


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    render(parser.parse_args().folder)
