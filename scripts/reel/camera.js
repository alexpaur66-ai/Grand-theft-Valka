// This code is appended to main.js by build.mjs for a director's camera.
// The driving, assists, rival, suspension and recorded passes all run in the
// game. Expose only the capture controls, never a runtime dependency.
import { directLens as composeLap, setLensPose as frameCar } from './director.js'
import { openRoom as showroom } from './garage.js'
import { bendDirection } from "./assist.js"
import { counter as shopkeeper } from './citizens/encounter-script.js'

window.reel=(()=>{
  const {sin,cos,PI}=Math,dt=1/24
  const cap=()=>canvas.toDataURL('image/jpeg',.972).slice(23)
  let kind='',room,previousLap,held=new Set(),clock=0
  const raw=world.draw
  function push(code,down){
    if(held.has(code)===down)return
    if(down)held.add(code)
    else held.delete(code)
    canvas.dispatchEvent(new KeyboardEvent(down?'keydown':'keyup',{code,bubbles:true}))
  }
  function driveInputs(gas,brake=false){
    const {turn}=state().nav
    const sign=gas&&!assist.turn&&turn?.distance<=26?bendDirection(turn.type):0
    push('KeyW',gas)
    push('KeyS',brake)
    push('KeyA',sign===-1)
    push('KeyD',sign===1)
  }
  function clear(){for(const code of held)push(code,false)}
  function step(dt,go=true){
    driveInputs(go)
    simulate(dt)
    clock+=dt
  }
  function stopAtGoal(){
    for(let i=0;i<3800;i++){
      const brake=state().nav.meters<=(journey.stage==='eastGate'?1:4.75)
      if(brake&&journey.ready(car)){clear();return}
      driveInputs(!brake,brake)
      simulate(dt)
    }
    throw Error('Missed stop '+journey.stage+' at '+car.x+', '+car.z)
  }
  function setup(name,weather=1,paint=0){
    clear()
    $('#title').hidden=true
    clock=0
    kind=name
    chase.setView(0)
    settings.paint=paint
    coupe.setColor(...paints[paint].slice(1))
    climate(weather)
    // Suppress this single loading frame. The same action normally opens
    // play with the chase camera, before the shutter has been positioned.
    world.draw=()=>{}
    try{newJourney(name)}finally{world.draw=raw}
    $('#hud').hidden=true
  }
  function climate(index){
    if(settings.weather===index)return
    settings.weather=index
    world.setWeather(index)
    settingsUI(false)
  }
  function aim(at,target,fov){
    camera.position.fromArray(at)
    camera.lookAt(...target)
    camera.fov=fov
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()
  }
  function orbit(vehicle,angle,radius,y,lead,height,fov){
    const {heading:h,x,z}=vehicle
    aim([x-sin(h+angle)*radius,y,z+cos(h+angle)*radius],[x+sin(h)*lead,height,z-cos(h)*lead],fov)
  }
  function actorSound(source,inside=false,external=false,rail=tram,other=null){
    const pose={x:camera.position.x,y:camera.position.y,z:camera.position.z,heading:-camera.rotation.y}
    const {x,z,speed,dwell}=rail
    return {
      ...source,time,weather:settings.weather,inside,tram:{x,z,speed,dwell},
      heading:inside?-camera.rotation.y:source.heading,
      camera:external?pose:undefined,
      rival:other?.active?{...other}:undefined,
      raceDay:journey.race||journey.duel,
      traffic:solids.filter(item=>item.traffic&&Math.abs(item.x)<1000)
        .map(({x,z,speed,heading})=>({x,z,speed,heading}))
    }
  }
  function quiet(){
    const {x,z}=camera.position
    return {x,z,active:false,speed:0,heading:-camera.rotation.y,time,weather:settings.weather,metres:0}
  }
  function street(draw,ui=false,driver=false){
    const data=state()
    $('#hud').hidden=!ui
    if(journey.duel)duel.draw(time,world.night,'high')
    dressCourse(time)
    filmBoxes(journey,data.player)
    encounters(time,data.player,camera,'high',world.night,journey,exhibition)
    cockpit(driver,car,settings.weather,time,{sound:true})
    coupe.root.visible=!driver
    if(!draw)return
    markers.update(data,!ui)
    if(driver)cockpit.rearView(world.renderer,world.scene,car,time,'High')
    world.draw(time,data.player)
    if(ui)hud.render(data)
    hud.lighting(camera)
  }
  function driveTo(seconds){
    while(clock<seconds-.00001)step(Math.min(1/60,seconds-clock))
  }
  function cutTime(){
    const d=state()
    return {kind,stage:journey.stage,clock,time,x:car.x,z:car.z,h:car.heading,speed:car.speed,goal:d.nav.meters,
      index:journey.index,elapsed:journey.elapsed,rival:duel.rival.active?[duel.rival.x,duel.rival.z]:null}
  }
  function fullLap(){
    while(!journey.finished&&clock<97)step(1/60)
    clear()
    if(journey.stage!=='finish')throw Error('Did not finish the duel')
    markers.update(state(),true)
    coupe.root.userData.studio=true
    previousLap=null
    cockpit(false,car,settings.weather,time)
    $('#hud').hidden=true
    return {duration:film.duration,result:cutTime(),trace:film.frames}
  }
  function finishStoryDrive(){
    stopAtGoal()
    for(const stage of ['river','park','studio']){
      if(journey.stage!==stage)throw Error('Unexpected story stop '+journey.stage)
      interact()
      if(stage!=='studio')stopAtGoal()
    }
    if(journey.stage!=='pickup'||car.active)throw Error('Could not park at Fotografie')
  }
  function visitScreening(){
    setup('silver',1)
    for(const sky of [1,2]){
      stopAtGoal()
      climate(sky)
      interact()
      if(mode!=='photo')throw Error('Missed the tripod')
      takePhoto()
    }
    stopAtGoal()
    interact()
    if(car.active)throw Error('Missed the gate')
    push('KeyW',true)
    push('ShiftLeft',true)
    for(let n=0;n<600&&!journey.inRange(actor());n++)simulate(dt)
    clear()
    if(!journey.inRange(actor()))throw Error('Missed the projector')
    interact()
    if(mode!=='screening')throw Error('Screening did not begin')
    premiere.advance(0)
    return cutTime()
  }
  function shoot(o){
    const {shot,u,t,draw,weather=1,screen=false}=o
    const {view=0,at,look,fov}=o
    let sound
    climate(weather)
    if(shot==='river'||shot==='harbour'){
      if(shot==='river')aim([223+2.6*u,3.6-1.7*u,-36-8*u],[251+9*u,9.5-1.7*u,-106],44)
      else aim([222+4*u,1.05+u,37+7*u],[337,21+6*u,49-9*u],43)
      if(draw)world.draw(t,camera.position)
      sound=quiet()
    }else if(shot==='garage'){
      if(!room){
        room=showroom()
        room.coupe.setColor(...paints[o.paint??9].slice(1))
      }
      const a=2.74-1.51*u
      const radius=5.91+.88*u
      const cam=room.camera
      cam.aspect=camera.aspect
      cam.fov=28+3*u
      cam.position.set(radius*sin(a),.89+.72*u,radius*cos(a))
      cam.lookAt(0,.73,.12)
      cam.updateProjectionMatrix()
      cam.updateMatrixWorld()
      if(draw){
        room.prepare(world.renderer,cam,'high',t,room.coupe)
        world.interior(room.scene,cam,t)
      }
      sound={...quiet(),workshop:true}
    }else if(shot==='screening'){
      if(draw)premiere.advance(t*1000)
      sound={...quiet(),time:t}
    }else if(shot==='pickup'||shot==='window'){
      if(shot==='pickup'){
        push('KeyW',t<2.38)
        simulate(dt)
        if(t>2.5)clear()
      }else simulate(dt)
      // Keep the walking collision capsule and attention point separate
      // from the insert camera. No changes to the character's pose.
      const foot=camera.position.clone()
      const orientation=camera.quaternion.clone()
      encounters(time,foot,camera,'high',world.night,journey,exhibition)
      if(shot==='window')aim([-3.27-u,1.45+.29*u,22.8-u*2.9],[-8.4,2.84-.36*u,17.3],51)
      if(shot==='pickup')aim([shopkeeper.x+3.55-1.79*u,1.668+.05*u,shopkeeper.z+1.87-.98*u],
        [shopkeeper.x+.1,1.41+.086*u,shopkeeper.z+.12],39)
      if(draw){
        markers.update(state(),true)
        cockpit(false,car,weather,time)
        world.draw(time,foot)
      }
      sound={...quiet(),x:foot.x,z:foot.z,metres:shot==='pickup'&&t<2.38?.132:0}
      camera.position.copy(foot)
      camera.quaternion.copy(orientation)
    }else if(shot==='lap'){
      const f=film.at(t)
      const cut=previousLap==null||Math.abs(t-previousLap)>.19
      previousLap=t
      const own=composeLap(f,t,camera.aspect,view,film)
      frameCar(camera,own)
      const cockpitShot=o.cockpit===true
      if(cockpitShot){
        if(chase.mode!==3)chase.setView(3)
        chase.frame(dt,f.car,{})
      }else if(o.orbit)orbit(f.car,...o.orbit)
      world.playback(f,dt,cut)
      duel.draw(f.time,world.night,'high',f.rival,cut)
      dressCourse(f.time)
      encounters(f.time,f.car,camera,'high',world.night,journey,exhibition)
      cockpit(cockpitShot,f.car,weather,f.time,{sound:true})
      coupe.root.visible=!cockpitShot
      if(draw){
        if(cockpitShot)cockpit.rearView(world.renderer,world.scene,f.car,f.time,'High')
        world.draw(f.time,f.car)
      }
      sound={...actorSound(f.car,cockpitShot,!cockpitShot,f.tram,f.rival),time:f.time}
    }else if(shot==='title'){
      if(draw){
        markers.update(state(),true)
        cockpit(false,car,weather,t)
        coupe.root.visible=true
        opening.position(camera,t)
        world.draw(t,car)
      }
      sound=quiet()
    }else{
      const parked=shot==='gt'||shot==='stop'
      if(view!==chase.mode)chase.setView(view)
      if(parked)simulate(dt)
      else driveTo(t)
      if(shot==='gt')orbit(car,.98-.61*u,5.75+.46*u,1.4+.41*u,-.12+.4*u,.82+.18*u,41)
      else if(shot==='turn')orbit(car,.32-.48*u,7.06,3.7+.65*u,1.6,1.12,47)
      else if(o.orbit)orbit(car,...o.orbit)
      else if(at)aim(at,look,fov)
      if(draw||screen)street(draw,screen,view===3)
      sound=actorSound(car,view===3,!screen&&view!==3&&view!==2,tram,duel.rival)
    }
    sound.workshop=shot==='garage'
    return {audio:sound,snap:draw&&!screen?cap():null,info:cutTime()}
  }
  function listen(){
    const snapshot=actorSound(car,inside())
    snapshot.heading=-camera.rotation.y
    snapshot.radio=settings.radio
    return snapshot
  }
  return {shoot,setup,driveTo,fullLap,visitScreening,finishStoryDrive,stopAtGoal,cutTime,clear,listen}
})()
