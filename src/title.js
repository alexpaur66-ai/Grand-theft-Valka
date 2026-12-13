import { cue, setTheme, unlockAudio } from './audio.js'
import { skies } from './storage.js'
import './title.css'

// The film opens on an actual tram stop. Pan slowly across the tail of the
// GT. Vertical screens keep the car between the lettering and the menu.
export function establishingShot(camera,seconds){
  const progress=Math.sin(.14*seconds)
  const wide=camera.aspect>1.2
  const portrait=camera.aspect<.8
  const fov=wide?Math.min(56,Math.max(33,43*1.78/camera.aspect)):portrait?75:61
  const x=wide?1.06+.34*progress:.11+.43*progress
  const height=1.09+.18*Math.sin(.212*seconds)
  camera.position.set(x,height,(wide?45.36:44.88)+.18*Math.sin(.12*seconds))
  camera.lookAt(wide?x+.56-.135*progress:portrait?3.15:2.63,wide?1.52:1.13,38.85)
  if(camera.fov!==fov){
    camera.fov=fov
    camera.updateProjectionMatrix()
  }
}

export function createTitle({settings,start,weather,quality,enableSound}){
  const stage=document.querySelector('#title')
  const music=document.querySelector('#titleMusic')
  const climate=document.querySelector('#titleWeather')
  const graphics=document.querySelector('#titleQuality')
  const choices=[...stage.querySelectorAll('[data-start]')]
  let drives=choices.filter(option=>!option.hidden)
  const reduced=matchMedia('(prefers-reduced-motion: reduce)')
  let current=0,playing=false

  function select(index){
    if(index!==current)cue('select')
    current=(index+drives.length)%drives.length
    for(const [i,drive] of drives.entries()){
      drive.classList.toggle('selected',current===i)
      if(current===i)drive.setAttribute('aria-current','true')
      else drive.removeAttribute('aria-current')
    }
  }
  function listen(on){
    playing=on
    if(on){
      unlockAudio()
      enableSound()
    }
    setTheme(on?'title':null)
    music.setAttribute('aria-pressed',String(on))
    music.querySelector('span').textContent=on?'Silver on the Vltava':'Play theme'
  }
  function begin(i){
    if(stage.hidden)return
    stage.hidden=true
    unlockAudio()
    listen(false)
    cue('resume')
    start(drives[i].dataset.start)
  }
  function syncChoices(){
    graphics.querySelector('span').textContent=settings.quality
    graphics.setAttribute('aria-label','Graphics quality · '+settings.quality)
    climate.querySelector('span').textContent=skies[settings.weather]
  }
  function cycle(){
    weather()
    syncChoices()
  }
  for(const button of choices){
    button.addEventListener('focus',()=>select(drives.indexOf(button)))
    button.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')select(drives.indexOf(button))})
    button.addEventListener('click',()=>begin(drives.indexOf(button)))
  }
  music.onclick=()=>listen(!playing)
  climate.onclick=cycle
  graphics.onclick=()=>{quality();syncChoices()}
  // Handle keys at capture so menu navigation cannot steer the car. W
  // deliberately propagates after starting for immediate acceleration.
  window.addEventListener('keydown',e=>{
    if(stage.hidden||e.altKey||e.ctrlKey||e.metaKey||e.code==='Tab')return
    if(!e.repeat&&e.code==='KeyW'){
      begin(current)
      return
    }
    e.stopPropagation()
    if(e.repeat)return
    if(e.code==='Enter'||e.code==='Space'){
      if(e.target.closest?.('#titleSettings button'))return
      e.preventDefault()
      begin(current)
    }else if(e.code==='ArrowUp'||e.code==='ArrowDown'){
      e.preventDefault()
      unlockAudio()
      select(current+(e.code==='ArrowUp'?-1:1))
      drives[current].focus({preventScroll:true})
    }else if(e.code==='KeyT')cycle()
    else if(e.code==='KeyQ')graphics.click()
    else if(e.code==='KeyV')listen(!playing)
  },true)
  function show(recent=null,note=''){
    const status=document.querySelector('#titleStatus')
    status.hidden=!note
    status.textContent=note
    const resume=choices.find(option=>option.dataset.start==='continue')
    resume.hidden=!recent
    resume.lastElementChild.textContent=recent?.label??''
    stage.classList.toggle('returning',!!recent)
    drives=choices.filter(option=>!option.hidden)
    stage.hidden=false
    syncChoices()
    select(0)
  }
  return {show,position:(camera,time)=>establishingShot(camera,reduced.matches?0:time)}
}
