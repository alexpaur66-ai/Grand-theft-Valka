import { cue } from './audio.js'
import { createPrintCamera } from './prints.js'
import './darkroom.css'

const stocks=['Color','Chrome','Silver','Print']
const apertures=['Deep focus','Soft focus','Portrait']
const $=selector=>document.querySelector(selector)

// Photographic controls are independent of the driving camera. All overlays
// are HTML and therefore stay out of PNGs and the player's slide projection.
export function createDarkroom(world,canvas){
  const toolbar=$('#photoTools'),grid=$('#photoGrid'),target=$('#focusPoint')
  const film=$('#filmStock'),focus=$('#aperture'),exposure=$('#ev')
  const toggle=$('#ruleOfThirds')
  const prints=createPrintCamera(world.renderer),size=$('#pngSize')
  let large=false
  function showSize(){
    const max=prints.size(true)
    size.hidden=max.width===canvas.width&&max.height===canvas.height
    const frame=prints.size(large)
    size.textContent=frame.width+' × '+frame.height
    size.setAttribute('aria-pressed',String(large))
    size.setAttribute('aria-label','Large PNG · '+size.textContent+' pixels')
    size.title=(large?'Use the screen resolution':'Render a larger picture')+' (L)'
  }
  size.onclick=()=>{large=!large;showSize();cue('select')}
  window.addEventListener('resize',()=>{if(active)showSize()})
  const neutral={stock:0,aperture:0,x:.5,y:.5,exposure:0}
  const look={...neutral}
  let active=false,dirty=false,down,ruler=false
  const mark=()=>{dirty=true}
  function update(){
    film.textContent=stocks[look.stock]
    focus.textContent=apertures[look.aperture]
    film.hidden=focus.hidden=!world.post.supported
    focus.setAttribute('aria-pressed',String(look.aperture!==0))
    toggle.setAttribute('aria-pressed',String(ruler))
    exposure.textContent=(look.exposure>0?'+':'')+(look.exposure||0).toFixed(1)+' EV'
    grid.hidden=!active||!ruler
    target.hidden=!active||!look.aperture
    target.style.left=look.x*100+'%'
    target.style.top=(1-look.y)*100+'%'
    $('#adjustPoint').hidden=!active||!look.aperture
    mark()
  }
  function select(on){
    if(on===active)return
    active=on
    down=null
    if(on){Object.assign(look,neutral);showSize()}
    world.post.setPhoto(on?look:null)
    toolbar.hidden=!on
    update()
  }
  function adjust(change){
    Object.assign(look,change)
    cue('select')
    update()
  }
  function ev(direction){
    adjust({exposure:direction===0?0:Math.min(2,Math.max(-2,look.exposure+direction*.5))})
  }
  film.onclick=()=>adjust({stock:(look.stock+1)%stocks.length})
  focus.onclick=()=>adjust({aperture:(look.aperture+1)%apertures.length})
  toggle.onclick=()=>{ruler=!ruler;update()}
  exposure.onclick=()=>ev(0)
  $('#brighter').onclick=()=>ev(1)
  $('#darker').onclick=()=>ev(-1)
  window.addEventListener('keydown',e=>{
    if(!active||e.ctrlKey||e.altKey||e.metaKey||e.repeat)return
    if(e.code==='KeyG')toggle.click()
    if(e.code==='KeyL'&&!size.hidden)size.click()
    if(world.post.supported){
      if(e.code==='KeyF')focus.click()
      if(/^Digit[1-4]$/.test(e.code))adjust({stock:Number(e.code.at(-1))-1})
    }
    if(['Equal','NumpadAdd'].includes(e.code))ev(1)
    if(['Minus','NumpadSubtract'].includes(e.code))ev(-1)
    if(e.code==='Digit0')adjust(neutral)
  })
  canvas.addEventListener('pointerdown',e=>{
    if(active)down={x:e.clientX,y:e.clientY,id:e.pointerId}
  })
  canvas.addEventListener('pointerup',e=>{
    if(!active||!down||down.id!==e.pointerId)return
    if(look.aperture&&Math.hypot(e.clientX-down.x,e.clientY-down.y)<4){
      const rect=canvas.getBoundingClientRect()
      adjust({x:(e.clientX-rect.x)/rect.width,y:1-(e.clientY-rect.y)/rect.height})
    }
    down=null
  })
  canvas.addEventListener('pointermove',()=>{if(active&&down)mark()})
  canvas.addEventListener('pointercancel',()=>{down=null})
  canvas.addEventListener('wheel',mark,{passive:true})
  const consume=()=>{
    const changed=dirty
    dirty=false
    return changed
  }
  return {select,consume,mark,capture:(draw,copy)=>prints.capture(large,draw,copy)}
}
