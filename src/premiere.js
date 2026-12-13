import { isProgramme } from './photos.js'
import { speakerPortrait } from './portraits.js'
import { setTheme, pauseScreening, prepareScreening } from './audio.js'
import { read, save } from './storage.js'
import { distance } from './city.js'
import './premiere.css'

const duration=28
const captions=[
  [0,2.95,'Kampa','Silver on the Vltava'],
  [8.52,11.76,'Valka','“Look. It’s our bridge.”'],
  [20.62,23.57,'Your wife','“Leave this one up a little longer.”'],
  [24.9,27.87,'','Prague     •     Malá Strana']
]

// Show the actual exposures taken during the journey. Editing an album photo
// later does not change the independent pair of slides mounted for this show.
export function createPremiere({world,settings,barriers,build,finish}){
  const stage=document.querySelector('#premiere')
  const pauseButton=document.querySelector('#haltScreening')
  const caption=document.querySelector('#subtitle')
  const {camera}=world
  let archive
  function reload(){
    const address=read('programme',null)
    archive=isProgramme(address)?address:null
  }
  reload()
  let hall,active=false,held=false,occupied=false,replay=false
  let saved,started,last,elapsed=0,images,enabled=false
  function mount(on){
    if(occupied===on)return
    if(!hall)hall=build(world.scene)
    for(const box of hall.solids){
      if(on)barriers.push(box)
      else{
        const at=barriers.indexOf(box)
        if(at>=0)barriers.splice(at,1)
      }
    }
    occupied=on
  }
  function display(phase,time){
    if(!hall)return
    const age=phase==='show'?elapsed:time-started
    hall.update({
      phase,time,night:world.night,elapsed:Math.max(0,age),shots:images,
      index:Math.floor(age/14)%2,quality:settings.quality.toLowerCase(),camera
    })
  }
  function update(time,journey){
    if(active)return
    const ready=journey.silver&&!journey.finished&&journey.slides.length===2
    const after=journey.mode==='free'&&!!archive
    const shots=ready?journey.slides:after?archive:null
    if(!shots&&!enabled)return
    if(!shots){
      mount(false)
      display('off',time)
      images=null
      enabled=false
      return
    }
    if(!enabled||images!==shots){
      started=time
      if(ready)prepareScreening()
    }
    enabled=true
    images=shots
    mount(true)
    display(ready?'ready':'after',time)
  }
  function canReplay(player,journey){
    return !!(hall&&occupied&&archive&&journey.mode==='free'&&!active&&distance(hall.cue,player)<2.45)
  }
  function pause(value){
    held=value
    pauseScreening(held)
    last=null
    pauseButton.textContent=held?'Resume':'Pause'
    stage.classList.toggle('held',held)
  }
  function draw(){
    const view=hall.lens(elapsed,camera.aspect)
    camera.position.fromArray(view.at)
    camera.lookAt(...view.target)
    camera.fov=view.fov
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()
    const time=started+elapsed
    display('show',time)
    world.draw(time,camera.position)
    const line=captions.find(([from,to])=>elapsed>=from&&elapsed<to)
    caption.hidden=!line
    if(line&&caption.lastElementChild.textContent!==line[3]){
      speakerPortrait(caption.querySelector('img'),line[2])
      caption.firstElementChild.textContent=line[2]
      caption.lastElementChild.textContent=line[3]
    }
    stage.style.setProperty('--closing',String(Math.max(0,1-(duration-elapsed)/.7)))
  }
  function start(time,journey){
    replay=journey.mode==='free'
    if(!replay){
      archive=journey.slides.slice()
      save('programme',archive)
    }
    images=archive
    mount(true)
    active=true
    started=time
    saved={position:camera.position.clone(),quaternion:camera.quaternion.clone(),fov:camera.fov}
    elapsed=0
    stage.hidden=false
    stage.focus({preventScroll:true})
    pause(false)
    draw()
    setTheme('epilogue',.29)
  }
  function end(){
    if(!active)return
    active=false
    pauseScreening(false)
    setTheme(null,.6)
    camera.position.copy(saved.position)
    camera.quaternion.copy(saved.quaternion)
    camera.fov=saved.fov
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()
    stage.hidden=true
    display('after',started)
    finish(replay)
  }
  function advance(now){
    if(!active||held)return
    if(last!=null)elapsed+=Math.max(0,(now-last)/1000)
    last=now
    if(elapsed>=duration)return end()
    draw()
  }
  pauseButton.onclick=()=>pause(!held)
  document.querySelector('#skipScreening').onclick=end
  window.addEventListener('keydown',e=>{
    if(!active||e.ctrlKey||e.altKey||e.metaKey||e.code==='Tab')return
    e.stopPropagation()
    if(e.repeat)return
    if((e.code==='Enter'||e.code==='Space')&&e.target.closest?.('button'))return
    e.preventDefault()
    if(['KeyP','Space'].includes(e.code))pause(!held)
    if(['Enter','Escape','KeyE'].includes(e.code))end()
  },true)
  document.addEventListener('visibilitychange',()=>{
    if(active&&document.hidden)pause(true)
  })
  return {start,advance,draw,canReplay,update,reload,hold:()=>pause(true)}
}
