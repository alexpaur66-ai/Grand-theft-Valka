import { spindle, pivot, atRest, dialAngle, rotationPeriod, stylusAngle } from './mechanics.js'
import './console.css'

const colors=['#f0a049','#5cc3bf','#d7deed','#ff6943']
const faces=['#542310','#073343','#202940','#4b1117']

function gauge(x,side){
  const marks=[]
  for(let i=0;i<=28;i++){
    const degrees=-35+2.5*i
    const length=i%4===0?10:i%2===0?6:3
    marks.push(`<path d="M0 -102v${length}" stroke="${i>=20?'#b53420':'#553624'}" stroke-width="${i%4===0?1.9:1}" transform="rotate(${degrees})"/>`)
    if(i%4===0){
      const db=['−20','10','7','5','3','0','+1','+3'][i/4]
      marks.push(`<text fill="${i>=20?'#b53420':'#553624'}" font-size="12" transform="rotate(${degrees})" y="-107">${db}</text>`)
    }
  }
  return `<g transform="translate(${x} 776)" text-anchor="middle">
    <rect x="-97" y="-54" width="194" height="112" rx="7" fill="#e6d6bb"/>
    <rect x="-97" y="-58" width="194" height="113" rx="7" fill="#222222"/>
    <rect x="-90" y="-52" width="180" height="100" rx="3" fill="url(#vuGlass)"/>
    <g transform="translate(0 76)">
      <path d="M-50 -76Q0 -106 50 -76" fill="none" stroke="#683815" stroke-width="3"/>
      <path d="M24 -87Q39 -83 50 -76" fill="none" stroke="#c44224" stroke-width="5"/>
      ${marks.join('')}
      <text y="-59" font-size="17" font-weight="700" fill="#603323">VU</text>
      <text y="-40" font-size="12" fill="#652a14">${side}</text>
      <g clip-path="url(#indicatorSlot)">
        <path d="M-1 0L-.9 -105L.9 -105L1 0Z" class="needle" fill="#6f271c"/>
      </g>
    </g>
    <path d="M-90 -52H90V-24L-90 15Z" fill="#fffbeb" opacity=".17"/>
    <path d="M-89 38H89V51H-89Z" fill="#211e1b"/>
    <path d="M-89 37H89" stroke="#bba077"/>
  </g>`
}

function base(){
  const wheels=[]
  for(let angle=0;angle<360;angle+=1.5){
    wheels.push(`<path transform="rotate(${angle})" d="M0 -314v5" stroke-width="3.6" stroke="#e8dfcd"/>`)
  }
  return `<svg viewBox="0 0 1040 870" aria-hidden="true">
    <defs>
      <clipPath id="indicatorSlot"><rect x="-88" y="-125" width="176" height="92"/></clipPath>
      <linearGradient id="deckAlloy" x1=".09" y1="0" x2=".94" y2=".91">
        <stop stop-color="#9f9d91"/><stop offset=".19" stop-color="#eee4cd"/>
        <stop offset=".36" stop-color="#d3cfbd"/><stop offset=".69" stop-color="#b8b9af"/>
        <stop offset=".85" stop-color="#dbd6c6"/><stop offset="1" stop-color="#969891"/>
      </linearGradient>
      <linearGradient id="deckChrome">
        <stop stop-color="#67665d"/><stop offset=".08" stop-color="#c3bfb4"/>
        <stop offset=".32" stop-color="#fff8ea"/><stop offset=".53" stop-color="#918f89"/>
        <stop offset=".74" stop-color="#4c4a46"/><stop offset=".81" stop-color="#605e56"/>
        <stop offset=".9" stop-color="#ece5d5"/><stop offset="1" stop-color="#656965"/>
      </linearGradient>
      <linearGradient id="deckBlack" x2=".6" y2="1">
        <stop stop-color="#464944"/><stop offset=".45" stop-color="#282a27"/><stop offset="1" stop-color="#0f1213"/>
      </linearGradient>
      <radialGradient id="vuGlass" cx=".51" cy=".46" r=".74">
        <stop stop-color="#ffffcc"/><stop offset=".43" stop-color="#f9d791"/>
        <stop offset=".77" stop-color="#c4823d"/><stop offset="1" stop-color="#66351a"/>
      </radialGradient>
      <pattern id="grillHoles" patternUnits="userSpaceOnUse" width="9" height="9">
        <circle r="2.6" cx="4.25" cy="5.5" fill="#fff0d3"/>
        <circle r="2.6" cx="4.25" cy="4.25" fill="#292a27"/>
      </pattern>
      <g id="deckScrew">
        <circle r="10" fill="#ffffee" cy="1"/><circle r="10" fill="#62615d"/>
        <circle r="8.5" fill="url(#deckChrome)"/><rect x="-7" y="-1.5" width="14" height="3" fill="#3e3d39"/>
      </g>
    </defs>
    <rect x="17" y="15" rx="14" width="1006" height="839" fill="#24201b" stroke="#fcddab" stroke-opacity=".35" stroke-width="3"/>
    <rect x="24" y="24" rx="11" width="992" height="824" fill="url(#deckAlloy)" stroke="#131b1b" stroke-width="5"/>
    <rect x="30" y="29" rx="10" width="980" height="813" fill="none" stroke="#fff6e2" stroke-width="2"/>
    <path d="M27 694H1013V845H27Z" fill="#171c1c"/>
    <path d="M27 697H1013" stroke="#fff7d6" stroke-width="3"/>
    <path d="M27 709H1013V843H27Z" fill="url(#deckAlloy)"/>
    <path d="M27 709H1013" stroke="#90866e" stroke-width="4"/>
    <g transform="translate(${spindle.x} ${spindle.y})">
      <circle r="328" cx="-2" cy="7" fill="#31231d" opacity=".6"/>
      <circle r="325" fill="#0b0d0a" stroke="#b3b1a6" stroke-width="4"/>
      <circle r="318" fill="#514e46" stroke="url(#deckChrome)" stroke-width="7"/>
      ${wheels.join('')}
      <circle r="305" stroke="#131719" stroke-width="5" fill="#262629"/>
      <circle r="297" stroke="#666761" stroke-width="2" fill="none"/>
    </g>
    <g>
      <use href="#deckScrew" transform="translate(59 61) rotate(30)"/>
      <use href="#deckScrew" transform="translate(975 61) rotate(-51)"/>
      <use href="#deckScrew" transform="translate(974 657) rotate(65)"/>
      <use href="#deckScrew" transform="translate(60 655) rotate(-29)"/>
    </g>
    <g fill="#262d2c" text-anchor="middle" font-weight="700">
      <text x="878" y="413" font-size="40" font-style="italic" letter-spacing="2">VLTAVA</text>
      <path d="M798 423h160" stroke="#b22e1a" stroke-width="4"/>
      <text x="878" y="448" font-size="18" letter-spacing="2">STEREO  •  74</text>
      <text x="878" y="605" font-size="15" letter-spacing="2.4">HI-FI  /  PRAHA</text>
      <text x="528" y="753" font-size="16" text-anchor="start" letter-spacing="2.5">VALKA RADIO</text>
      <text x="528" y="807" font-size="29" text-anchor="start">33 ⅓   <tspan font-size="16" letter-spacing="2">RPM</tspan></text>
    </g>
    <rect x="808" y="486" width="142" height="82" fill="url(#grillHoles)"/>
    <g transform="translate(779 502)">
      <rect width="32" height="46" x="-46" y="-16" rx="5" fill="#0004"/>
      <rect width="32" height="46" x="-41" y="-26" rx="5" fill="url(#deckBlack)"/>
      <path d="M-39 0h26" stroke="#111" stroke-width="9"/>
      <path d="M-37 -18v18m22 -18v18" stroke="url(#deckChrome)" stroke-width="8"/>
    </g>
    <g transform="translate(${pivot.x} ${pivot.y})">
      <circle r="119" cy="6" fill="#0005"/>
      <circle r="118" fill="url(#deckBlack)" stroke="#f7eddb" stroke-width="2"/>
      <circle r="98" fill="#0d1012" stroke="#55564f" stroke-width="2"/>
      <circle r="86" fill="url(#deckAlloy)" stroke="#11191a" stroke-width="4"/>
      <circle r="69" stroke="#333" stroke-width="3" fill="#1b2122"/>
      <path d="M-96 -11h10m12 73 9-7m151 0 8 6" fill="none" stroke="#edd9bc" stroke-width="3"/>
      <use href="#deckScrew" transform="translate(106 -3) rotate(91)"/>
      <use href="#deckScrew" transform="translate(-102 7) rotate(-44)"/>
    </g>
    ${gauge(154,'L')}${gauge(361,'R')}
    <path stroke="#252820" stroke-width="2" d="M479 730V819M691 730V819"/>
    <path stroke="#fffbf4" stroke-width="1" d="M481 730V819M693 730V819"/>
    <circle cx="976" cy="768" r="15" fill="#232820" stroke="#bab2a1" stroke-width="3"/>
    <circle id="onAir" cx="976" cy="768" r="9" fill="#551408"/>
  </svg>`
}

// The stylus ends precisely 512 units from the pivot. The angled cartridge
// at the end of the tube stays approximately tangent to the groove.
function arm(){
  return `<svg class="tonearm" viewBox="0 0 1040 870" aria-hidden="true">
    <g transform="translate(${pivot.x} ${pivot.y})">
      <g transform="rotate(-3.8)">
        <rect x="-19" y="-132" width="38" height="183" rx="7" fill="url(#deckChrome)" stroke="#303234" stroke-width="3"/>
        <rect x="-11" y="26" width="21" height="405" rx="2" fill="url(#deckChrome)" stroke="#1f2523" stroke-width="2"/>
        <rect x="-41" y="-125" width="82" height="72" rx="10" fill="url(#deckChrome)" stroke="#2e2a23" stroke-width="3"/>
        <rect x="-43" y="-90" width="86" height="23" fill="url(#deckBlack)"/>
        ${Array.from({length:14},(_,i)=>`<rect x="${i*6-39}" width="1.9" y="-88" height="${i%3?8:16}" fill="#f8f1e1"/>`).join('')}
        <path d="M-37 -117h73m-74 55h76" stroke="#fff3cf" stroke-width="2"/>
        <rect x="-18" y="390" width="36" height="47" rx="4" fill="url(#deckChrome)" stroke="#251f19" stroke-width="3"/>
        <path d="M-17 417h34m-34-8h34m-34-8h34" stroke="#25241d" stroke-width="3"/>
      </g>
      <g transform="translate(0 512) rotate(19)">
        <rect x="-17" y="-94" width="34" height="103" rx="7" fill="url(#deckBlack)" stroke="#131515" stroke-width="2"/>
        <path fill="#171919" d="M-20 -3v-64h37L70 -39V-25L18 -37V-3Z"/>
        <path d="M12 -60L66 -34" stroke="#515148" stroke-width="4"/>
        <rect x="-20" y="-33" width="40" height="42" rx="3" fill="#953214"/>
        <rect x="-20" y="-33" width="38" height="36" rx="3" fill="#ff731e"/>
        <path d="M-11 -24L0 -9 11 -24H3L0 -18L-3 -24Z" fill="#241b18"/>
        <circle r="4" cy="-48" cx="-8" fill="#aaa99d"/>
        <circle r="4" cy="-48" cx="8" fill="#aaa99d"/>
      </g>
      <circle r="52" fill="url(#deckChrome)" stroke="#111312" stroke-width="3"/>
      <circle r="42" fill="url(#deckBlack)"/>
      <circle r="36" fill="#212423" stroke="#515752" stroke-width="1.5"/>
      <circle r="23" fill="url(#deckChrome)" stroke="#000" stroke-width="2"/>
      <use href="#deckScrew" transform="rotate(-22)"/>
    </g>
  </svg>`
}

// The label and its cut-out are stationary relative to the disc. The
// reflections stay fixed relative to the room's window.
function pressing(){
  return `<div class="vinyl" aria-hidden="true">
    <svg class="recordLabel" viewBox="0 0 216 216">
      <circle cx="108" cy="108" r="107" fill="var(--paper)"/>
      <circle cx="108" cy="108" r="100" stroke="var(--letter)" fill="none" stroke-width="1.7"/>
      <circle cx="108" cy="108" r="97" stroke="var(--letter)" fill="none" stroke-width=".7"/>
      <g text-anchor="middle" fill="var(--letter)">
        <text x="108" y="60" font-weight="700" font-size="35" font-style="italic" letter-spacing="1">VALKA</text>
        <text x="108" y="76" font-size="11" letter-spacing="5">RADIO</text>
        <path d="M24 87H192V95H24ZM24 120H192V128H24Z"/>
        <text x="50" y="112" font-size="14">33 ⅓</text>
        <text x="165" y="112" font-size="14" class="cutNo"/>
        <text x="108" y="149" font-size="16" font-weight="700" class="song"/>
        <text x="108" y="168" font-size="11" letter-spacing="2">PRAHA • 1974</text>
        <g transform="translate(96 176) skewX(-18)">
          <path d="M0 0h7v10H0zM10 0h7v10h-7zM20 0h7v10h-7z"/>
        </g>
      </g>
      <circle cx="108" cy="108" r="31" stroke="#fff3ce" stroke-opacity=".32" fill="var(--paper)"/>
      <circle cx="108" cy="108" r="30" stroke="#0003" fill="none"/>
      <circle cx="108" cy="108" r="11" fill="#120f0e"/>
    </svg>
    <div class="stud"></div>
  </div>`
}

function build(){
  const panel=document.createElement('aside')
  panel.id='recordPlayer'
  panel.hidden=true
  panel.setAttribute('aria-label','Valka Radio record player')
  panel.innerHTML=`<div class="case">
    ${base()}${pressing()}${arm()}
    <button class="needleSwitch" title="Listen or stop" aria-label="Listen to the selected record" aria-pressed="false">
      <svg viewBox="0 0 30 30"><path d="M7 2V28L28 15Z"/></svg></button>
    <button class="skipRecord" title="Next record (N)" aria-label="Next record">
      <svg viewBox="0 0 30 30"><path d="M3 2V28L22 15Z M23 2H28V28H23Z"/></svg></button>
  </div>`
  return panel
}

export function createRecordPlayer({toggle,next}){
  let panel,disc,armature,needles,power,player,motion
  let current=-1,playing=false,transition=false
  const reduce=matchMedia('(prefers-reduced-motion: reduce)')
  function setup(){
    panel=build()
    document.getElementById('modal').append(panel)
    player=panel.querySelector('.case')
    disc=panel.querySelector('.recordLabel')
    armature=panel.querySelector('.tonearm')
    needles=panel.querySelectorAll('.needle')
    power=panel.querySelector('.needleSwitch')
    power.onclick=toggle
    panel.querySelector('.vinyl').onclick=toggle
    panel.querySelector('.skipRecord').onclick=next
    update(null)
  }
  function show(on){
    if(on&&!panel)setup()
    if(!panel)return
    panel.hidden=!on
    if(!on)update(null)
  }
  function change(number,song){
    if(!panel||current===number)return
    if(playing)transition=true
    current=number
    player.style.setProperty('--paper',colors[number])
    player.style.setProperty('--letter',faces[number])
    disc.querySelector('.song').textContent=song.title
    disc.querySelector('.cutNo').textContent='V • 0'+(number+1)
  }
  function listen(on,disabled=false){
    if(!panel)return
    power.disabled=disabled
    if(playing!==on)transition=true
    playing=on
    player.classList.toggle('spinning',on)
    power.setAttribute('aria-pressed',String(on))
    power.querySelector('path').setAttribute('d',on?'M4 4H26V26H4Z':'M7 2V28L28 15Z')
    if(!on)update(null)
  }
  function update(state){
    if(!panel)return
    const seconds=state?.elapsed??0
    const progress=state?.duration?seconds/state.duration:0
    const angle=reduce.matches?0:360*(seconds/rotationPeriod%1)
    disc.style.transform='rotate('+angle+'deg)'
    const armAngle=playing?stylusAngle(progress):atRest
    // Only animate lifting and lowering the arm. Restarting a transition
    // every frame would never let the needle settle into a moving groove.
    const rotation='rotate('+armAngle+'deg)'
    if(transition){
      if(!reduce.matches&&!panel.hidden){
        const from=getComputedStyle(armature).transform
        motion?.cancel()
        motion=armature.animate([{transform:from},{transform:rotation}],{
          duration:playing?615:480,easing:'cubic-bezier(.34,0,.23,1)'
        })
      }
      transition=false
    }
    armature.style.transform=rotation
    for(const [i,level] of [state?.left,state?.right].entries()){
      const position=reduce.matches&&state?0.3:(level||0)
      needles[i].style.transform='rotate('+dialAngle(position)+'deg)'
    }
  }
  return {show,change,listen,update}
}
