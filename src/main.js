import './style.css'
import {Vector3} from 'three'
import {createWorld} from './world'
import {createControls} from './controls'
import {Mission,deadline} from './mission'
import {navigation} from './map'
import {unlockAudio,footsteps,cue,mute} from './audio'

const $=s=>document.querySelector(s)
const world=$('#world')
const {camera,tram,solids,draw,setLighting}=createWorld(world)
const controls=createControls(camera,world,solids,{interact,pause,restart,unlockAudio})
let mission=new Mission()
let paused=false, muted=false, cinematic=true, time=0, started=false
let best=Infinity
try {best=Number(localStorage.getItem('gtv.fastest'))||Infinity}catch{}

function lighting(){
  document.body.classList.toggle('cinema',cinematic)
  $('#fx').setAttribute('aria-pressed',String(cinematic))
  setLighting(cinematic)
}
const grain=$('#grain').getContext('2d')
const texture=grain.createImageData(480,320)
for(let i=0;i<texture.data.length;i+=4){
  texture.data[i]=texture.data[i+1]=texture.data[i+2]=Math.random()*255
  texture.data[i+3]=255
}
grain.putImageData(texture,0,0)
lighting()
const sun=new Vector3()
function glare(){
  sun.set(-.295,.54,-1).add(camera.position).project(camera)
  const el=$('#sun')
  el.hidden=sun.z>1
  el.style.setProperty('--x',(1+sun.x)*50+'%')
  el.style.setProperty('--y',Math.max(0,1-sun.y)*50+'%')
}

function modal(eyebrow,title,description,button){
  controls.setActive(false)
  $('#modal').hidden=false
  $('#eyebrow').textContent=eyebrow
  $('h2').textContent=title
  $('p').textContent=description
  $('#primary').textContent=button
  $('#reset').hidden=mission.finished
  $('#primary').focus()
}
function pause(){
  if(mission.finished)return
  paused=!paused
  if(paused){
    modal('Grand Theft Valka  /  01','Last Exposure',
      'Your wife left a roll of film at Fotografie. Collect the prints and reach Valka at the café before it closes. You have 30 seconds from pickup.\n\nMove with WASD, sprint with Shift. Drag to look, press E at each door. F toggles cinematic lighting.','Resume')
  }else{
    $('#modal').hidden=true
    controls.setActive(true)
    world.focus()
  }
}
function restart(){
  paused=false
  mission=new Mission()
  $('#modal').hidden=true
  $('#objective').textContent='Pick up the photos'
  $('#chapter').textContent='Mission 01'
  controls.reset()
  controls.setActive(true)
  world.focus()
}
function interact(){
  if(paused||!mission.interact(camera.position))return
  $('#action').hidden=true
  if(mission.stage==='delivery'){
    $('#objective').textContent='Meet Valka at the café'
    $('#chapter').textContent='Café closing soon'
    cue([440,660])
  }else{
    const t=mission.elapsed
    best=Math.min(t,best)
    try {localStorage.setItem('gtv.fastest',best)}catch{}
    cue([392,494,587,784])
    modal('Last Exposure  /  Mission complete','Delivered',
      'Valka has the prints. Your wife’s photo of the last tram made it into the café window.\n\nTime  '+t.toFixed(2)+' s     ·     Best  '+best.toFixed(2)+' s','Play again')
  }
}
$('#action').onclick=interact
$('#pause').onclick=pause
$('#reset').onclick=restart
$('#primary').onclick=()=>mission.finished?restart():pause()
$('#fx').onclick=()=>{cinematic=!cinematic;lighting();world.focus()}
$('#sound').onclick=()=>{
  muted=!muted
  mute(muted)
  $('#waves').setAttribute('d',muted?'M16 9l6 6M16 15l6-6':'M16 9q3 3 0 6M19 6q6 6 0 12')
  world.focus()
}
window.addEventListener('keydown',e=>{
  if(e.code==='KeyF'&&!e.repeat&&!e.ctrlKey&&!e.metaKey&&!paused&&!mission.finished)$('#fx').click()
})
document.addEventListener('visibilitychange',()=>{
  if(document.hidden&&started&&!paused&&!mission.finished)pause()
})
function hud(){
  const carrying=mission.stage==='delivery'
  const near=mission.inRange(camera.position)
  $('#help').hidden=near||started
  $('#action').hidden=!near
  if(near)$('#action b').textContent=carrying?'Give photos to Valka':'Collect prints · 30s run'
  const clock=$('#clock')
  clock.hidden=!carrying
  if(carrying){
    const left=deadline-mission.elapsed
    clock.textContent=left.toFixed(1)+' s'
    clock.classList.toggle('urgent',left<8)
  }
  navigation(camera,mission,tram)
  if(cinematic)glare()
}
let previous
function frame(now){
  const dt=Math.max(0,Math.min(.25,(now-(previous??now))/1000))
  previous=now
  if(!paused&&!mission.finished){
    time+=dt
    const metres=controls.update(dt)
    if(metres>.001)started=true
    footsteps(dt,metres,camera.position,tram)
    mission.tick(dt)
    draw(time)
    hud()
    if(mission.stage==='lost'){
      cue([294,220])
      modal('Last Exposure  /  Time expired','Café closed',
        'The prints arrived too late. Sprint along the pavement and cross behind the tram.','Try again')
    }
  }
  requestAnimationFrame(frame)
}
frame(performance.now())
$('#load').remove()
