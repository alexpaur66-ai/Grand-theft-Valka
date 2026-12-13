import { engine, cue, footsteps } from './audio.js'
import { directLens, lenses, setLensPose } from './director.js'
import { download, photoCopy } from './album.js'
import { clamp } from './city.js'
import { formatTime } from './journey.js'
import './replay.css'

const $=selector=>document.querySelector(selector)
export function createReplay({film,world,duel,settings,beforeRender,finish}){
  const stage=$('#replay'),scrub=$('#timeline')
  const status=$('#stillStatus')
  const {camera}=world
  const reduced=matchMedia('(prefers-reduced-motion:reduce)')
  let active=false,held=false,rate=1,index=0,playhead=0,previous=null,hide=0
  let saved,lastCut=-1,stillUntil=0,dirty=false
  function showControls(){
    hide=2.65
    stage.classList.remove('clean')
  }
  function selectLens(i){
    index=i%lenses.length
    $('#replayLens').textContent=lenses[index]
    dirty=true
    showControls()
  }
  function changeRate(){
    rate=rate===1?.5:1
    $('#replayRate').textContent=rate+'×'
    showControls()
  }
  function mix(frame,dt){
    footsteps(dt,0,frame.car,frame.tram)
    engine(frame.car,frame.car,frame.time,held,settings,{
      heading:-camera.rotation.y,tram:frame.tram,rival:frame.rival,solids:world.solids,raceDay:true,
      camera:{x:camera.position.x,y:camera.position.y,z:camera.position.z,heading:-camera.rotation.y}
    })
  }
  function draw(dt=0){
    const frame=film.at(playhead)
    const cut=frame.cut!==lastCut
    const lens=directLens(frame,playhead,camera.aspect,index,film)
    lastCut=frame.cut
    setLensPose(camera,lens)
    world.playback(frame,dt,cut)
    duel.draw(frame.time,world.night,settings.quality.toLowerCase(),frame.rival,cut)
    beforeRender(frame,dt)
    world.draw(frame.time,frame.car)
    mix(frame,dt)
    scrub.value=String(playhead)
    const time=formatTime(frame.elapsed)
    $('#replayTime').textContent=time
    scrub.setAttribute('aria-valuetext',time)
    dirty=false
  }
  function pause(stop){
    held=stop
    previous=null
    $('#replayPause').textContent=held?'Play':'Pause'
    showControls()
    mix(film.at(playhead),0)
  }
  function seek(t){
    playhead=clamp(t,0,film.duration)
    lastCut=-1
    previous=null
    dirty=true
    showControls()
  }
  function toggle(){
    if(held&&playhead>=film.duration)seek(0)
    pause(!held)
  }
  function start(title){
    if(active||!film.available)return
    saved={position:camera.position.clone(),quaternion:camera.quaternion.clone(),fov:camera.fov,
      studio:world.coupe.root.userData.studio}
    // A long lens can fill the frame with the car from across the street.
    // Retain the detailed body even on Low. Mirrors still use the proxy.
    world.coupe.root.userData.studio=true
    stage.hidden=false
    stage.focus({preventScroll:true})
    $('#replayBug b').textContent=title
    scrub.max=String(film.duration)
    status.hidden=true
    stillUntil=0
    rate=1
    $('#replayRate').textContent='1×'
    active=true
    seek(0)
    selectLens(reduced.matches?2:0)
    pause(false)
    draw()
  }
  function close(){
    if(!active)return
    active=false
    stage.hidden=true
    camera.position.copy(saved.position)
    camera.quaternion.copy(saved.quaternion)
    camera.fov=saved.fov
    world.coupe.root.userData.studio=saved.studio
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()
    world.tracks.reset()
    finish()
  }
  function capture(){
    draw()
    download(photoCopy(world.renderer.domElement,settings.fx),'Prague-Drive-Replay-'+Date.now())
    cue('shutter')
    status.hidden=false
    status.textContent='Clean still saved'
    stillUntil=1.6
  }
  function advance(now){
    const dt=previous==null?0:clamp((now-previous)/1000,0,.25)
    previous=now
    if(stillUntil>0){
      stillUntil-=dt
      if(stillUntil<=0)status.hidden=true
    }
    if(!held){
      playhead=Math.min(film.duration,playhead+dt*rate)
      if(playhead>=film.duration)pause(true)
      else if((hide-=dt)<=0)stage.classList.add('clean')
      draw(dt*rate)
    }else if(dirty)draw()
  }
  $('#replayPause').onclick=toggle
  $('#replayExit').onclick=close
  $('#replayStill').onclick=capture
  $('#replayRate').onclick=changeRate
  $('#replayLens').onclick=()=>selectLens(index+1)
  scrub.oninput=()=>seek(Number(scrub.value))
  scrub.onpointerdown=()=>pause(true)
  stage.onpointermove=showControls
  stage.onpointerdown=showControls
  stage.onfocusin=showControls
  window.addEventListener('keydown',event=>{
    if(!active||event.ctrlKey||event.metaKey||event.altKey)return
    event.stopPropagation()
    showControls()
    const code=event.code
    if(code==='Tab'||(code==='Enter'&&event.target.closest?.('button')))return
    event.preventDefault()
    if(code==='ArrowLeft'||code==='ArrowRight')return seek(playhead+(code==='ArrowLeft'?-5:5))
    if(event.repeat)return
    if(code==='Escape')return close()
    if(code==='KeyP'||code==='Space'||code==='Enter')return toggle()
    if(code==='KeyC')return selectLens(index+1)
    if(code==='KeyH')return capture()
    if(code==='KeyL')return changeRate()
    if(code==='KeyR'||code==='Home'){seek(0);return pause(false)}
    if(code==='End'){seek(film.duration);return pause(true)}
  },true)
  document.addEventListener('visibilitychange',()=>{
    if(active&&document.hidden)pause(true)
  })
  return {advance,start,draw,hold:()=>pause(true)}
}
