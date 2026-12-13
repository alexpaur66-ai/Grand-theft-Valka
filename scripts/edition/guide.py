"""Print the field guide from the street map, in-engine photographs and game fonts."""
from argparse import ArgumentParser
from html import escape
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright

from artwork import ART, FAN, ROOT, caption, data, fonts

PLATES = ROOT / 'docs/illustrations'


def picture(name, alt, style=''):
    return f'<img src="{data(PLATES / (name + ".jpg"))}" alt="{escape(alt)}" class="{style}">'


def keys(items):
    return '<dl>' + ''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k, v in items) + '</dl>'


def stop(mark, name, detail):
    return f'<div class="stop"><b>{mark}</b><div><h3>{name}</h3><p>{detail}</p></div></div>'


def leaf(number, chapter, heading, content, style=''):
    return f'''<section class="page {style}">
        <header>{caption()}<span>{chapter}</span></header>
        <main><h2>{heading}</h2>{content}</main>
        <footer><span>Prague Drive &nbsp; / &nbsp; Driver’s guide</span>
        <span>Malá Strana &nbsp; • &nbsp; 1974 &nbsp; / &nbsp; <strong>0{number}</strong></span></footer>
        </section>'''


def map_svg():
    card=['''<svg viewBox="0 0 488 566" role="img" aria-label="Story route. Drive north to the river, then back to Fotografie by the direct or Kampa route." xmlns="http://www.w3.org/2000/svg"><defs>
    <pattern id="tiles" width="31" height="27" patternUnits="userSpaceOnUse"><rect x="1" y="1" width="29" height="25" rx="1" fill="#26353b"/></pattern></defs>
    <rect width="488" height="566" fill="#1e2c32"/><rect width="488" height="566" fill="url(#tiles)"/>
    <path d="M428 0H488V566H428Z" fill="#23506b"/><path d="M430 0V566" stroke="#688b9b" stroke-width="2"/>
    <text font-family="Display" font-size="16" letter-spacing="3" x="462" y="249" fill="#87b5c6" transform="rotate(90 462 249)">VLTAVA</text>
    <rect x="254" y="318" width="137" height="174" rx="4" fill="#315246"/>
    <rect x="267" y="331" width="111" height="148" rx="18" stroke="#739187" stroke-width="2" fill="none"/>
    <path d="M322.5 318V492M254 405H390" stroke="#739187" stroke-width="2"/>
    <circle cx="322.5" cy="405" r="13" fill="#162e28" stroke="#85a293" stroke-width="3"/>
    <path d="M68 55H407V505H68ZM238 55V505M68 296H407" stroke="#6c7878" stroke-linejoin="round" fill="none" stroke-width="21"/>
    <path d="M68 55H407V505H68ZM238 55V505M68 296H407" stroke="#b6bcaa" stroke-linejoin="round" fill="none" stroke-width="1.5" stroke-dasharray="6 5"/>
    <path d="M407 117V505H68V296" stroke="#71dcc3" stroke-width="7" stroke-linejoin="round" fill="none"/>
    <path d="M407 117V296H68" stroke="#ffc65b" stroke-width="6" stroke-dasharray="11 6" fill="none"/>
    <path d="M73 235V55H407V117M68 296V200" stroke="#ffc65b" stroke-width="6" stroke-linejoin="round" fill="none"/>
    <path d="M68 200H52V187H85V120" stroke="#f8f2e6" stroke-width="3.5" stroke-dasharray="4.5 4" stroke-linejoin="round" fill="none"/>
    <path d="M73 218L62 242L73 239L84 242Z" fill="#ffffff" stroke="#19262c" stroke-width="2"/>
    <g fill="#e2ecea" font-family="Display" font-size="14" letter-spacing="1.45" text-anchor="middle">
    <text x="231" y="30">MOSTECKÁ</text><text x="184" y="550">VÍTĚZNÁ</text>
    <text x="152" y="274">NA KAMPĚ</text>
    <text x="215" y="172" transform="rotate(-90 215 172)">ÚJEZD</text>
    <text x="38" y="400" transform="rotate(-90 38 400)">KARMELITSKÁ</text>
    <text x="380" y="213" transform="rotate(-90 380 213)">NÁBŘEŽÍ</text>
    <text x="323" y="376" fill="#a2d4b8">KAMPA</text>
    <text x="327" y="449" fill="#bddcc9" font-size="12">PAVILION</text>
    <text x="30" y="41">N</text><path d="M30 11L24 25L30 22L36 25Z" fill="#fffdf0"/>
    </g><g font-family="Body" font-size="17" fill="#f7f2e1">
    <text x="99" y="239">Start</text><text x="99" y="204">Fotografie</text>
    <text x="110" y="125">Kavárna</text><text x="380" y="122" text-anchor="end">Quay</text>
    <text x="279" y="535" fill="#b9ece1">South gate</text>
    </g>''']
    for x,y,n,col in [(407,117,1,'#ffc65b'),(322,505,2,'#71dcc3'),(52,200,3,'#ffc65b'),(85,120,4,'#f8f2e6')]:
        card.append(f'<circle cx="{x}" cy="{y}" r="16" fill="{col}" stroke="#142329" stroke-width="3"/><text font-family="Display" font-size="21" x="{x}" y="{y+7}" fill="#122027" text-anchor="middle">{n}</text>')
    return ''.join(card)+'</svg>'


STYLE = '''
@page{size:A4;margin:0}
*{box-sizing:border-box}
html{margin:0;background:#dfd6c0}
body{margin:0;color:#11252b;font:600 17px/1.4 Body,sans-serif;print-color-adjust:exact;-webkit-print-color-adjust:exact}
section{--paper:#faf3e2;--ink:#12272d;--sub:#3a5357;--muted:#4e686b;--mark:#af371c;--line:#14303835;
  background:var(--paper);color:var(--ink);position:relative;width:210mm;height:296.9mm;
  padding:0 13mm;break-after:page;overflow:hidden}
section:last-of-type{break-after:auto}
.dark{--paper:#11252b;--ink:#fff5df;--sub:#dae3dd;--muted:#abc7c2;--mark:#ffcb55;--line:#d5e8e538}
img{display:block;width:100%;object-fit:cover}
header,footer,.tag{display:flex;justify-content:space-between;align-items:center;
  font:700 16px/1 Display;letter-spacing:.123em;text-transform:uppercase;color:var(--muted)}
header{height:76px;border-bottom:1px solid var(--line)}
header>span,footer strong{color:var(--mark)}
footer{position:absolute;bottom:0;left:13mm;right:13mm;height:61px;border-top:1px solid var(--line);font-size:15px}
header .credit{font-size:16px;color:var(--ink);letter-spacing:.19em;gap:12px}
header .credit i{height:14px;width:39px}
h1,h2,h3,h4,p,figure,dl,dd{margin:0}
h1,h2,h3,h4,dt,.label,.headline{font:700 58px/.98 Display;text-transform:uppercase}
h2{margin:24px 0 15px;letter-spacing:-.012em}
h3{font-size:29px;line-height:1.05;margin:0 0 8px}
h4{font-size:22px}
p{color:var(--sub)}
p+p{margin-top:12px}
strong{color:var(--ink);font-weight:600}
p.lede{font-size:19px;line-height:1.43;max-width:672px;margin-bottom:21px}
.label,figcaption{font:600 16px/1.24 Label;letter-spacing:.08em;color:var(--muted);text-transform:uppercase}
.label{color:var(--mark);font:700 17px/1.15 Display;letter-spacing:.145em;margin:0 0 10px}
figcaption{margin-top:9px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:30px;margin:23px 0 0}
.rule{border-top:1px solid var(--line);padding-top:21px;margin-top:23px}
.flag{border-left:6px solid var(--mark);padding:1px 0 1px 17px;margin-top:22px}
dl>div{display:grid;grid-template-columns:28% 1fr;gap:3%;align-items:center;border-bottom:1px solid var(--line);
  padding:8px 0;font-size:16px;line-height:1.23}
dt{font:700 19px/1.12 Display;text-transform:uppercase;color:var(--ink)}
dd{color:var(--sub)}
dl>div:last-child{border:0}
.stop{display:grid;grid-template-columns:35px 1fr;gap:13px;margin-top:18px}
.stop:first-child{margin-top:0}
.stop>b{font:700 21px/33px Display;width:33px;height:33px;text-align:center;background:var(--ink);color:var(--paper);border-radius:50%}
.stop h3{margin:1px 0 6px;font-size:27px}
.cover{background:#0e2127}
.cover .hero{height:604px;margin:0 -13mm;position:relative}
.cover .hero>img{position:absolute;width:100%;height:520px;bottom:0;object-position:58% 50%}
.cover .hero:after{content:"";position:absolute;inset:0;
  background:linear-gradient(#0e2127 0 13%,#102228ad 26%,transparent 64%,#0e21274f 86%,#0e2127 100%),
  linear-gradient(115deg,#0e2127dd 0,#0e212730 51%,transparent 77%)}
.brand{position:absolute;top:46px;left:13mm;z-index:1}
.brand .credit{font-size:22px;letter-spacing:.24em}
.brand img{width:374px;margin-top:21px;filter:drop-shadow(0px 3px 1px #06131950)}
.stamp{position:absolute;top:44px;right:13mm;text-align:right;color:#ffcb55;z-index:1;
  font:700 20px/1.12 Display;letter-spacing:2px;text-transform:uppercase}
.stamp span{color:#fff0d0;font-size:16px}
.cover h1{font-size:55px;margin:-12px 0 16px;position:relative}
.cover .pair{margin-top:18px;gap:33px}
.cover h3{color:var(--mark)}
.cover p{color:#e2e6dd}
.mapgrid{display:grid;grid-template-columns:402px 1fr;gap:24px;align-items:start}
.mapgrid svg{width:100%;display:block}
.mapgrid .stop{grid-template-columns:30px 1fr;gap:9px}
.mapgrid .stop>b{width:29px;height:29px;font-size:19px;line-height:29px}
.mapgrid .stop p{font-size:16.5px;line-height:1.36}
.mapgrid .stop h3{font-size:24px}
.legend{display:flex;gap:14px;font:600 17px/1 Label;margin-top:13px}
.legend span{display:flex;align-items:center;gap:6px}
.legend i{width:24px;height:6px;display:block}
.still{margin-top:16px;height:145px}
.legend .trail{border-top:3px dashed #516262;height:3px}
.reelpage .photo{height:298px}.photo{height:337px;object-position:50% 50%}
.reels{grid-template-columns:1fr 235px;gap:25px}
.reels .still{margin:0 0 13px}
.times{display:grid;grid-template-columns:repeat(3,1fr);margin-top:17px;gap:7px}
.times div{background:#193139;color:#ffedc7;padding:10px 14px;font:700 24px/1.2 Display;letter-spacing:.025em}
.times div:first-child{background:#ffcb55;color:#192b30}
.times span{font:600 16px/1 Label;letter-spacing:.11em;text-transform:uppercase}
.album{width:calc(100% + 20px);margin:0 -10px}
.glass{grid-template-columns:258px 1fr;gap:21px;align-items:center}
.glass img{height:144px}
.deck{display:grid;grid-template-columns:314px 1fr;gap:26px;align-items:center}
.deck img{width:314px;height:285px;object-position:right}
.deck dl>div{display:flex;justify-content:space-between}
.deck dt{font:600 18px/1.2 Label;letter-spacing:.01em;text-transform:none}
.garage{height:224px;object-position:70% 64%}
.garagekeys dl>div{grid-template-columns:33% 1fr}
.controls h3{color:var(--mark)}
.controls .pair{gap:32px}
.controls img{height:169px;object-position:50% 89%}
.controls dl>div{padding:5px 0}.controls .rule{padding-top:17px;margin-top:17px}
.closing{height:183px;object-position:50% 72%}
.endmark{display:flex;align-items:center;justify-content:space-between;color:var(--muted);
  font:600 16px Label;text-transform:uppercase;letter-spacing:.085em}
.endmark img{width:72px;height:72px}
'''


def cover():
    return f'''<section class="page cover dark"><main>
      <div class="hero">
        {picture('street','The saffron Vltava GT on Karmelitská after rain')}
        <div class="brand">{caption()}<img alt="Prague Drive" src="{data(ART / 'drive-mark.svg')}"></div>
        <div class="stamp">Praha 1<br><span>1974</span></div>
      </div>
      <h1>Driver’s guide</h1>
      <p class="lede">Your wife left a roll of film by the river. Valka is waiting at the café. There’s a tram coming down the tracks and a saffron GT with your name on it.</p>
      <div class="pair">
        <div><h3>Start here</h3>
          <p>Extract the game ZIP. Open <strong>Prague-Drive.html</strong> in a desktop browser with WebGL 2 and graphics acceleration enabled.</p>
          <p>Choose <strong>Story drive</strong> with the arrow keys. Press <strong>Enter</strong> to start. For the opening theme, press <strong>V</strong> before you start.</p></div>
        <div><h3>Your first turn</h3>
          <p>Hold <strong>W</strong> to drive. Tap <strong>D</strong> once when the right turn lights up. Keep holding W. Turn assist follows the bend. Do the same at the next right.</p>
          <p>Release W and brake with <strong>S</strong> inside the gold ring. When you stop, the choice appears.</p></div>
      </div>
      <div class="flag"><p><strong>Find your page.</strong> Story map 02 &nbsp;·&nbsp; Photo story 03 &nbsp;·&nbsp; Racing 04 &nbsp;·&nbsp; City album 05<br>Radio and garage 06 &nbsp;·&nbsp; Keyboard reference 07 &nbsp;·&nbsp; Saves and settings 08</p></div>
      </main><footer><span>First edition &nbsp; / &nbsp; Desktop</span><span>Malá Strana &nbsp; • &nbsp; 1974 &nbsp; / &nbsp; <strong>01</strong></span></footer>
    </section>'''


def delivery():
    return leaf(2, 'Story drive', 'Last Exposure', f'''
      <p class="lede">Follow the gold line to the quay. Take the short route for one print, or collect the second roll at Kampa to bring Valka all three.</p>
      <div class="mapgrid">
        <div>
          {map_svg()}
          <div class="legend">
            <span><i style="background:#e7a32f"></i>Direct</span><span><i style="background:#36826f"></i>Via Kampa</span>
            <span><i class="trail"></i>On foot</span>
          </div>
        </div>
        <div>
          {stop('1', 'Vltava quay', 'At the red box, press <strong>Q</strong> for Fotografie or <strong>E</strong> for the riverside road south.')}
          {stop('2', 'Kampa south gate', 'Brake by the second box. Take the roll with <strong>E</strong>, then follow the route back to the tram street.')}
          {stop('3', 'Fotografie', 'Stop in the ring. Press <strong>E</strong> to get out. At the green door press <strong>E</strong> again to take the prints and start the clock.')}
          {stop('4', 'Kavárna', 'Let the tram pass, cross and sprint north with <strong>Shift + W</strong>. Stay by the curb to avoid tables. Press <strong>E</strong> at the café.')}
        </div>
      </div>
      <div class="pair rule">
        <div><h3>Thirty seconds</h3>
          <p>Missed closing time? <strong>Retry pickup</strong> takes you back to the shop door with a fresh clock. After delivery choose <strong>See the prints</strong> to visit the café window.</p></div>
        <div><figure>{picture('shop','Fotografie, the green shop on the west side of the street','still')}
          <figcaption>Look for the brass shop sign</figcaption></figure></div>
      </div>
    ''')


def silver():
    return leaf(3, 'Photo story', 'Silver on the Vltava', f'''
      <p class="lede">Your wife has set up the slide projector in Kampa. Valka wants to see Prague through your lens. The two photographs you take become the evening’s show.</p>
      <figure>{picture('screening','The bridge projected onto the pavilion screen above the audience','photo')}
      <figcaption>The bandstand &nbsp; / &nbsp; Kampa east gate</figcaption></figure>
      <div class="pair reels">
        <div>
          {stop('1', 'Catch the light', 'Brake at the Stone bridge marker. Press <strong>E</strong> to open the camera. Drag to reframe the scene and press <strong>Enter</strong> when you see <strong>In frame</strong>.')}
          {stop('2', 'Find the twin spires', 'Follow the water south. Stop opposite the two towers and photograph them the same way. Try <strong>T</strong> to change the light before taking your second slide.')}
          {stop('3', 'Take your seat', 'Park at the <strong>east gate</strong>. Press <strong>E</strong> and follow the path up the pavilion steps. Approach the projector and press <strong>E</strong> to begin the 28-second screening.')}
        </div>
        <div>
          {picture('projector','The projector on the wooden table at the pavilion','still')}
          <h3>Encore</h3>
          <p>Press <strong>Space</strong> to pause or resume the show. Press <strong>Esc</strong> to skip.</p>
          <p>Later, return to the projector in <strong>Free drive</strong> to watch your slides again.</p>
        </div>
      </div>
      <div class="flag"><p>Kampa gates &nbsp; / &nbsp; East for the show &nbsp; · &nbsp; North for the album &nbsp; · &nbsp; South for the film box</p></div>
    ''', 'dark reelpage')


def racing():
    return leaf(4, 'Time trial & River Duel', 'A lap around the river', f'''
      <p class="lede">Ten gates, four right turns and a kilometre of city streets. The other cars leave the course for race day. Watch the tracks on your return to Karmelitská.</p>
      <figure>{picture('duel','The orange GT runs alongside the number 22 Radlice RS on a wet corner','photo')}
      <figcaption>River Duel &nbsp; / &nbsp; Director camera in the race replay</figcaption></figure>
      <div class="pair">
        <div><h3>River Circuit</h3>
        <p>The clock starts when you move. Cross the gates in order. Beat your best and your next run will have a ghost car and split times to chase. <strong>X</strong> recovery adds five seconds once the run is underway.</p></div>
        <div><h3>River Duel</h3>
        <p>Challenge Irena Černá in the number 22 Radlice RS. Hold <strong>W</strong> at the lights to launch on green. Queue each turn with <strong>D</strong>. A recovery holds your GT still for five seconds while Irena races on.</p></div>
      </div>
      <div class="times"><div>1:08 &nbsp; <span>Gold</span></div><div>1:22 &nbsp; <span>Silver</span></div><div>1:45 &nbsp; <span>Bronze</span></div></div>
      <div class="rule"><h3>Watch the finish again</h3>
        <p>Open the replay from the results screen before starting a new drive. Press <strong>C</strong> for another camera, <strong>L</strong> for half speed and <strong>Space</strong> to pause. Use the left and right arrows to jump five seconds and <strong>H</strong> to save a clean still. <strong>Esc</strong> returns to the results.</p></div>
    ''')


def photography():
    return leaf(5, 'Free drive & photography', 'Five views of Prague', f'''
      <p class="lede">Open <strong>Free drive</strong>, press <strong>M</strong> and pick a photo spot. The clock tower is already in sight at the start. You can also mark any stretch of road by clicking the map.</p>
      {picture('album','Album from one drive, showing the clock tower, Fotografie, stone bridge, twin spires and Kampa pavilion','album')}
      <div class="pair">
        <div><h3>Build your album</h3>
        <p>Press <strong>H</strong> near a marked spot. Drag to aim. Press <strong>Enter</strong> at <strong>In frame</strong>. A retake replaces your earlier shot.</p>
        <p>At Kampa’s <strong>north gate</strong>, press <strong>E</strong> and walk down the path to the camera prompt.</p></div>
        <div><h3>Keep a print</h3>
        <p>For a large, clean image, use <strong>Save PNG</strong> before you press Enter. Switch sizes with <strong>L</strong> where available.</p>
        <p>Open <strong>M</strong> and choose <strong>View postcards</strong> for a framed print, or <strong>Save album</strong> for the sheet.</p></div>
      </div>
      <div class="pair glass rule">
        <div>{picture('exhibition','Album photographs hanging in the windows of Fotografie')}</div>
        <div><h3>Visit your exhibition</h3><p>Each shot fills a frame at Fotografie. Choose <strong>Set route to Fotografie</strong> from the postcard viewer. Step out by the shop to see the prints behind glass.</p></div>
      </div>
    ''')


def sound():
    tracks = keys([('01 &nbsp; Blue Hour on Kampa','1:21'),('02 &nbsp; Last Tram Home','1:12'),
                   ('03 &nbsp; Silver on the Vltava','2:04'),('04 &nbsp; Radlice Redline','1:38')])
    rewards = keys([('Kampa green','Deliver all three prints or collect all five album views.'),
                    ('River racing','Complete the River Circuit. Any finish time counts.'),
                    ('Silver screen','Project your pair of slides at Kampa.'),
                    ('Bohemian night','Beat Irena Černá in the River Duel.')])
    return leaf(6, 'Music & garage', 'Valka Radio', f'''
      <div class="deck">
        {picture('radio','The Vltava turntable, stylus and two volume meters')}
        <div><p>Press <strong>V</strong> in the GT to switch the radio on or off. Press <strong>N</strong> for the next record. For the full stereo mix, press <strong>P</strong>, open <strong>Audio</strong> and choose <strong>Listen to the record</strong>.</p>
        <div style="margin-top:10px">{tracks}</div></div>
      </div>
      <p class="flag">Try <strong>C</strong> to reach the cockpit at night. With the radio off you can hear the wipers change direction, the engine shift and the tram bell move across the street.</p><p>Press <strong>P</strong> and open <strong>Audio</strong> to balance the engine, city and music separately. On your first drive the radio is off so you can hear the GT.</p>
      <div class="rule"><div class="label">1974 &nbsp; / &nbsp; Vltava GT</div>
        <h3>Six colours and four special finishes</h3>
        <p>Pause and open <strong>Garage</strong>. Pick a paint swatch, drag to turn the car and use the wheel to zoom. The four finishes below are earned on the road.</p></div>
      <div class="pair" style="gap:21px;grid-template-columns:303px 1fr;align-items:center;margin-top:20px">
        {picture('garage','The black and turquoise Bohemian night finish in the workshop','garage')}
        <div class="garagekeys">{rewards}</div>
      </div>
    ''', 'dark')


def controls():
    road = keys([('W / S','Gas / brake, hold to reverse'),
        ('A / D','Steer or queue a turn'),
        ('Space','Handbrake'),('G','Sound the horn'),('C','Chase, high, bonnet or cockpit'),
        ('B','Hold to look back'),('Mouse','Drag to orbit, scroll to zoom'),
        ('E','Interact or exit at rest'),
        ('X / R','Recover GT / restart mode')])
    foot = keys([('W / S','Walk forward / back'),('A / D','Move sideways'),
        ('Shift','Hold to sprint'),('Drag','Turn and look around'),
        ('E / Space','Interact or enter the GT')])
    common = keys([('P / Esc','Pause, resume or back out'),
        ('M / H','Map / photo mode'),('T','Sunset, after rain or night rain'),
        ('F','Toggle cinematic lighting'),('V / N','Car radio / next track'),('I','Frame statistics')])
    camera = keys([('C','Switch camera while in the car'),
        ('1 to 4','Color, Chrome, Silver or Print'),
        ('F','Change depth. Click to focus.'),
        ('+ / −','Lighten / darken'),('0','Reset the photographic look'),
        ('G / L','Grid / image size'),('Enter','Take slide or album photo'),
        ('H / Esc','Return to the street')])
    return leaf(7, 'Keyboard & mouse', 'Quick reference', f'''
      {picture('cockpit','Gloved hands and working instruments in cockpit view','cockpit')}
      <div class="pair">
        <div><h3>Driving</h3>{road}</div>
        <div><h3>On foot</h3>{foot}
          <div class="flag" style="font-size:16px"><p>For just the delivery run, choose <strong>P</strong>, then <strong>Drive</strong> and <strong>On foot</strong>. Pick up your prints at the green door.</p></div>
        </div>
      </div>
      <div class="pair rule">
        <div><h3>In play</h3>{common}
        <p style="margin-top:14px;font-size:16px">If turn assist yields, hold <strong>W</strong> to move off when the lane clears.</p></div>
        <div><h3>In photo mode</h3>{camera}</div>
      </div>
    ''', 'controls')


def saves():
    return leaf(8, 'Saves & settings', 'Make it yours', f'''
      <div class="pair" style="margin:20px 0">
        <div><h3>Pick up the story</h3>
        <p>Each story keeps a checkpoint. Choose <strong>Continue</strong> at the title or open <strong>P</strong> then <strong>Saves</strong> to pick one. Live laps and free driving positions are temporary.</p></div>
        <div><h3>Family portraits</h3>
        <p>In <strong>Saves</strong>, open <strong>Family portraits</strong>. Add a JPEG, PNG or WebP, adjust the crop and select <strong>Use portrait</strong>. Look on the dashboard and in the family messages.</p></div>
      </div>
      {picture('blue','A tram approaches as the GT drives along Karmelitská at blue hour','closing')}
      <div class="rule"><h3>Taking a save with you</h3>
      <p>Your browser keeps progress locally. Before moving the game, clearing site data or changing browsers, open <strong>Saves</strong> and choose <strong>Export save</strong>. Keep the JSON file.</p>
      <p>Use <strong>Load file</strong> in <strong>Saves</strong>. Check the summary before you select <strong>Restore file</strong> to replace current progress. Transfers include your album and slides. Portraits stay private to this browser.</p></div>
      <div class="pair rule">
        <div><h3>For smoother driving</h3><p>Use <strong>Q</strong> at the title to change graphics. <strong>P</strong> opens <strong>Options</strong> for adaptive resolution and motion blur. Low skips live mirrors and wet reflections.</p></div>
        <div><h3>If the street stays blank</h3><p>Enable hardware acceleration and restart your browser. If local HTML files are blocked, see the local server steps in <strong>START-HERE.txt</strong>. You can play offline.</p></div>
      </div>
      <div class="endmark rule"><span>Grand Theft Valka &nbsp; / &nbsp; An original district inspired by Prague<br>All street photographs in this guide were taken in the game.</span>
        {picture('sleeve','Valka Radio album sleeve')}</div>
    ''', 'dark')


def render(output, chromium):
    document = f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
    <title>Prague Drive · Driver’s guide</title><style>{fonts()}{FAN}{STYLE}</style></head><body>
    {cover()}{delivery()}{silver()}{racing()}{photography()}{sound()}{controls()}{saves()}</body></html>'''
    output.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium)
        page = browser.new_page()
        page.emulate_media(media='print')
        page.set_content(document)
        page.evaluate('document.fonts.ready')
        page.evaluate('Promise.all(Array.from(document.images, img=>img.decode()))')
        spaces = page.evaluate("""() => Array.from(document.querySelectorAll('section.page'),page => {
          const box = el => el.getBoundingClientRect()
          const byline = box(page.querySelector('footer'))
          const content = box(page.querySelector('main'))
          const overflow = Array.from(page.querySelectorAll('p, dd, dt, h3, header, footer'))
            .filter(el=>el.scrollWidth > el.clientWidth+1).map(el=>el.innerText)
          return [Math.floor(byline.top-content.bottom),overflow]
        })""")
        print('Space above footer and overflowing lines', spaces)
        page.pdf(path=output, print_background=True, prefer_css_page_size=True, tagged=True, outline=True)
        browser.close()
    if len(spaces)!=8 or any(height < 10 or lines for height, lines in spaces):
        raise RuntimeError('Check the guide for clipped content')


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, default=ROOT/'docs/Drivers-Guide.pdf')
    parser.add_argument('--chromium', default=which('chromium'))
    args = parser.parse_args()
    render(args.output, args.chromium)
