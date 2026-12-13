import { createGallery } from './gallery.js'
import { displayRecovery } from './display-recovery.js'
import { buildRaceDay } from './race-day.js'
import { LapFilm } from './recording.js'
import { createReplay } from './replay.js'
import { createSaveMenu } from './save-menu.js'
import { milestones, restoreCheckpoint, remember } from './checkpoints.js'
import { createDuel } from './duel.js'
import { classify } from './race-control.js'
import { createFrameStats } from './frame-stats.js'
import { AdaptiveResolution } from './resolution.js'
import { liveries } from './liveries.js'
import './style.css'
import { createPremiere } from './premiere.js'
import { buildScreening } from './screening.js'
import { createDarkroom } from './darkroom.js'
import { createPause } from './pause.js'
import { createTitle } from './title.js'
import { Album, views, atView, framing, createLens, photoCopy, download } from './album.js'
import { parkBarriers } from './park-walk.js'
import { crossingBlocked } from './walk.js'
import { startup, stage } from './startup.js'
import { createControls } from './controls.js'
import { buildEncounters } from './encounters.js'
import { buildFilmBoxes } from './film.js'
import { buildCockpit } from './cockpit.js'
import { createChase } from './chase.js'
import { createMarkers } from './markers.js'
import { Vehicle, exitSpot, footprint, roadReset, startPose } from './driving.js'
import { TurnAssist } from './assist.js'
import { distance, headingTo, walls, inBox, walkLimits, planRoute } from './city.js'
import { Journey, stops, directions, modes, stopped, formatTime, medal, ghostAt } from './journey.js'
import { prepareAudio, radioNow, nextRadioTrack, unlockAudio, footsteps, cue, mute, engine } from './audio.js'
import { createStereo } from './stereo.js'
import { $, all, createHud, pressed } from './hud.js'
import { save, read, lapRecord, paints, qualities, skies, preferences } from './storage.js'

const canvas=$('#world')
const display=displayRecovery(canvas)
const settings=preferences()
const {world,ready}=await startup(canvas,settings)
const darkroom=createDarkroom(world,canvas)
const stats=createFrameStats($('#frameStats'),world.renderer)
const resolution=new AdaptiveResolution()
const {camera,tram,solids,coupe}=world
world.scene.add(camera)
const encounters=buildEncounters(world.scene)
const filmBoxes=buildFilmBoxes(world.scene,solids)
await stage('Vltava GT',.86)
const cockpit=buildCockpit(world.scene,camera)
const inside=()=>car.active&&chase.mode===3&&mode!=='photo'&&!controls.command().rear
const markers=createMarkers(world.scene,coupe)
const hud=createHud()
const chase=createChase(camera,tram)
let album=new Album()
const gallery=createGallery(()=>{
  mapView()
  pin(stops.studio)
})
const lens=createLens()
const car=new Vehicle()
const duel=createDuel(world.scene,solids)
const carBox=footprint(car)
const barriers=[...walls,...parkBarriers(),...solids,carBox]
const controls=createControls(camera,canvas,barriers,{
  interact,pause,restart,unlockAudio,district:true,orbit:(dx,dy)=>lens.free?lens.turn(dx,dy):chase.orbit(dx,dy)
})
const assist=new TurnAssist()
const premiere=createPremiere({
  world,settings,barriers,build:buildScreening,
  finish(replay){
    if(replay)selectScreen('play')
    else results()
  }
})
let journey,mode='title',titleTime=0,time=0,travelled=0,previous,ghost=null,split='',splitUntil=0
let best,record,duelBest,exhibition
const unlocked={}
const canUse=i=>!paints[i][2]||unlocked[paints[i][2]]
function readProfile(){
  world.exhibit(album.shots)
  const previousTime=read('fastest',null)
  best=Number.isFinite(previousTime)&&previousTime>0&&previousTime<=30?previousTime:Infinity
  record=lapRecord()
  const duelRecord=read('duelBest',null)
  duelBest=Number.isFinite(duelRecord)&&duelRecord>0?duelRecord:Infinity
  exhibition=[1,3].includes(read('exhibit',0))?read('exhibit',0):0
  Object.assign(unlocked,{
    duel:read('duel',false)===true,circuit:!!record,silver:read('silver',false)===true,
    kampa:exhibition===3||album.count===views.length||read('kampa',false)===true
  })
  if(!canUse(settings.paint))settings.paint=0
}
readProfile()
let previousView=0,immobile=0,rescuePrompt=false,turnHelp=false
const actor=()=>car.active?car:camera.position
const listener=(horn=false)=>({
  rival:duel.rival.active?duel.rival:null,raceDay:journey.mode==='trial'||journey.duel,
  inside:inside(),heading:-camera.rotation.y,tram,solids,horn
})
const paused=createPause(world,settings,unlocked,sceneFrame)
const stereo=createStereo(settings,()=>{
  paused.update()
  mute(!settings.sound,settings)
  save('settings',settings)
})
const film=new LapFilm()
let raceDay
function dressCourse(clock){
  const active=journey.mode==='trial'||journey.duel
  if(active&&!raceDay)raceDay=buildRaceDay(world.scene)
  raceDay?.(active,clock,world.night,camera,settings.quality.toLowerCase())
}
const replay=createReplay({
  film,world,duel,settings,
  beforeRender(frame){
    dressCourse(frame.time)
    encounters(frame.time,frame.car,camera,settings.quality.toLowerCase(),world.night,journey,exhibition)
    if(settings.fx)hud.lighting(camera)
  },
  finish(){
    world.advance(time,0,car,car,false,duel.rival)
    if(journey.duel)duel.draw(time,world.night,settings.quality.toLowerCase(),duel.rival,true)
    selectScreen('result')
    sceneFrame(0)
  }
})
function watchRace(){
  if(mode!=='result'||journey.stage!=='finish'||!film.available)return
  selectScreen('replay')
  cockpit(false,car,settings.weather,time)
  markers.update(state(),true)
  replay.start(modes[journey.mode].name)
}
const message=(text,seconds)=>hud.notify(text,time,seconds)
const files=createSaveMenu({
  portraits:cockpit.setPortraits,
  continueAt:slot=>newJourney(slot.mode,false,slot),
  back:()=>showTitle(),
  restore(persistent){
    album=new Album()
    Object.assign(settings,preferences())
    readProfile()
    premiere.reload()
    stereo.refresh()
    applyPreferences()
    showTitle(persistent?'Save restored':'Save restored for this session · Export before closing')
  }
})
const state=()=>{
  const nav=directions(journey,car,actor())
  return {
    car,player:actor(),heading:car.active?car.heading:-camera.rotation.y,
    nav,journey,camera,tram,solids,ghost,time,assist,settings,travelled,
    rivals:duel.rival.active?[duel.rival]:[],
    waitForTram:journey.stage==='delivery'&&crossingBlocked(actor(),tram,nav.crossing),
    album,replay:!car.active&&premiere.canReplay(actor(),journey),inside:inside(),split:time<splitUntil?split:''
  }
}

const opening=createTitle({
  settings,weather:cycleWeather,quality:cycleQuality,
  start(name){
    if(name!=='continue')return newJourney(name)
    const last=milestones()[0]
    if(last)newJourney(last.mode,false,last)
    else newJourney('story')
  },
  enableSound(){
    if(!settings.sound)$('#sound').click()
  }
})
function settingsUI(persist=true){
  paused.update()
  for(const key of ['assist','fx','sound','radio','motion','adaptive']){
    const el=$('#'+key)
    pressed(el,settings[key])
    el.textContent=settings[key]?'On':'Off'
  }
  $('#quality').textContent=settings.quality
  $('#weather').textContent=skies[settings.weather]
  const motion=$('#motion')
  motion.disabled=!world.post.supported||settings.quality==='Low'||!settings.fx
  motion.title=motion.disabled?'Requires cinematic light and Medium or High graphics.':'Keep the car sharp and blur fast-moving scenery.'
  if(motion.disabled){
    pressed(motion,false)
    motion.textContent='Unavailable'
  }
  document.body.dataset.weather=String(settings.weather)
  all('#paints button').forEach((el,i)=>{
    const [name,,edition]=paints[i]
    const locked=!canUse(i)
    pressed(el,settings.paint===i)
    el.setAttribute('aria-disabled',String(locked))
    el.title=locked?name+' · '+liveries[edition].goal:name
    el.setAttribute('aria-label',el.title)
  })
  $('#finishName').textContent=paints[settings.paint][0]
  if(persist)save('settings',settings)
}
function changeLighting(){
  document.body.classList.toggle('cinema',settings.fx)
  world.setLighting(settings.fx)
}
function award(edition){
  if(unlocked[edition])return false
  unlocked[edition]=true
  if(edition!=='circuit')save(edition,true)
  settingsUI(false)
  return true
}
for(const [i,[name,hex,edition]] of paints.entries()){
  const b=document.createElement('button')
  b.title=name
  b.setAttribute('aria-label',name)
  b.style.setProperty('--swatch',hex)
  if(edition)b.classList.add('edition')
  b.onclick=()=>{
    if(!canUse(i)){
      $('#finishName').textContent=b.title
      return
    }
    cue('select')
    settings.paint=i
    coupe.setColor(hex,edition)
    settingsUI()
    sceneFrame(0)
  }
  $('#paints').append(b)
}
for(const key of ['assist','fx','sound','radio','motion','adaptive']){
  $('#'+key).onclick=()=>{
    settings[key]=!settings[key]
    if(mode==='menu')cue('select')
    if(key==='assist')assist.reset()
    if(key==='motion')world.post.setShutter(settings.motion)
    if(key==='adaptive'){
      resolution.reset()
      sceneFrame(0)
    }
    if(key==='sound')mute(!settings.sound,settings)
    if(key==='radio'&&mode==='play'){
      const audible=settings.sound&&settings.masterVolume&&settings.musicVolume
      if(!settings.radio)message('Valka Radio · Off',1.8)
      else if(!audible)message('Radio on · Sound muted',1.8)
      else if(!car.active)message('Radio ready when you get in the GT',1.8)
    }
    if(key==='fx'){
      changeLighting()
      if(mode==='play')message(settings.fx?'Cinematic light':'Natural light',1.6)
      else sceneFrame(0)
    }
    settingsUI()
  }
}
function nextSong(){
  unlockAudio()
  const song=nextRadioTrack()
  if(!song)return
  if(mode==='play'){
    if(!settings.radio)$('#radio').click()
    if(!car.active)message(song.title+' · Ready in the GT',2.4)
    else if(!settings.sound||!settings.masterVolume||!settings.musicVolume)message(song.title+' · Muted',2)
  }else{
    cue('select')
    paused.update()
  }
}
$('#nextTrack').onclick=nextSong
function cycleWeather(){
  settings.weather=(settings.weather+1)%skies.length
  world.setWeather(settings.weather)
  settingsUI()
  if(mode==='play')message(skies[settings.weather],1.6)
  else sceneFrame(0)
}
$('#weather').onclick=cycleWeather
$('#quality').onclick=cycleQuality
function cycleQuality(){
  resolution.reset()
  settings.quality=qualities[(qualities.indexOf(settings.quality)+1)%qualities.length]
  world.setQuality(settings.quality.toLowerCase())
  settingsUI()
  sceneFrame(0)
}
function selectScreen(next){
  stats.reset()
  resolution.interrupt()
  if(['photo','screening','replay'].includes(next))world.setScale(1)
  if(mode==='play'&&(next==='menu'||next==='atlas'))cue('pause')
  if((mode==='menu'||mode==='atlas')&&next==='play')cue('resume')
  if(next!=='menu'){paused.close();files.reset()}
  mode=next
  const overlay=!['play','photo','screening','replay'].includes(mode)
  $('#modal').hidden=!overlay
  $('#photoStrip').hidden=mode!=='photo'
  darkroom.select(mode==='photo')
  $('#frameTip').hidden=true
  if(mode!=='photo')lens.select(false,car)
  $('#hud').hidden=mode!=='play'
  for(const id of ['menu','result','atlas','gallery'])$('#'+id).hidden=mode!==id
  controls.setActive(false)
  if(overlay){
    $('#'+next).scrollTop=0
    $(next==='menu'?'#resume':next==='atlas'?'#closeMap':next==='gallery'?'#galleryBack':'#primary').focus({preventScroll:true})
  }else{
    controls.setActive(mode!=='screening'&&mode!=='replay')
    canvas.focus({preventScroll:true})
  }
  engine(car,actor(),time,mode!=='play',settings,listener())
  previous=undefined
}
function holdMenu(){
  $('#brief').textContent=modes[journey.mode].brief
  for(const el of all('[data-mode]'))pressed(el,journey.mode===el.dataset.mode)
  $('#rescue').disabled=!canRecover()
  $('#photo').disabled=journey.finished
  $('#resume').textContent=journey.finished?'Results':'Resume'
  files.show({best,record,duelBest,count:album.count})
  paused.open(modes[journey.mode].name)
  selectScreen('menu')
}
function pause(){
  if(mode==='gallery')return mapView()
  if(mode==='photo')return photoMode()
  if(mode==='result')return holdMenu()
  if(mode==='play')holdMenu()
  else selectScreen(journey.finished?'result':'play')
}
function switchToCar(){
  car.active=true
  controls.setDriving(true)
  Object.assign(carBox,footprint(car))
  chase.reset(car.heading)
  assist.reset()
  travelled=0
}
function walkFrom(p,h,route){
  car.park()
  Object.assign(carBox,footprint(car))
  controls.startWalking(p,h,route)
  assist.reset()
  camera.fov=camera.aspect<1?80:64
  camera.updateProjectionMatrix()
  travelled=0
}
function newJourney(name='story',keepPose=false,slot=null){
  const resume=restoreCheckpoint(slot)
  journey=resume?.journey??new Journey(name)
  duel.reset(journey.duel)
  film.reset()
  world.tracks.reset()
  ghost=null
  splitUntil=immobile=0
  rescuePrompt=false
  assist.reset()
  hud.clear()
  if(!keepPose){
    car.reset(resume?.car??startPose)
    switchToCar()
    if(name==='run')walkFrom({x:-2.2,z:38},0)
    if(resume){
      // Reinsert moving traffic without putting a vehicle on the save spot.
      world.advance(time,0,car,car,false)
      const p=resume.foot
      if(p)walkFrom(p,p.heading,journey.silver&&settings.assist?{from:{x:204.65,z:146},to:journey.goal}:null)
      message('Continued · '+slot.label,2)
    }
  }
  world.advance(time,0,actor(),car,!journey.race,duel.rival)
  selectScreen('play')
  if(journey.race)film.capture(journey,car,duel.rival,tram,time)
  sceneFrame(0)
  if(journey.duel)cue('red')
}
function restart(){
  if(mode==='photo')return
  newJourney(journey.mode)
}
function canRecover(){
  return !journey.finished&&journey.stage!=='delivery'&&!journey.grid?.hold&&!journey.grid?.countdown
}
function recover(){
  if(!canRecover()||mode==='photo')return
  const road=duel.rival.active?[...solids,footprint(duel.rival)]:solids
  car.reset(roadReset(car,road),true)
  switchToCar()
  journey.recover()
  if(journey.race)film.restart()
  immobile=0
  rescuePrompt=false
  selectScreen('play')
  world.advance(time,0,car,car,!journey.race,duel.rival)
  if(!journey.duel)message(journey.race&&journey.started?'Recovered · +5 s':'Back on the road',2)
}
function findExit(target){
  const {minX,maxX,minZ,maxZ}=walkLimits
  return exitSpot(car,p=>p.x>minX&&p.x<maxX&&p.z>minZ&&p.z<maxZ&&!barriers.some(b=>inBox(p,b,.32)),target)
}
function interact(shortcut=false){
  if(mode!=='play')return
  if(shortcut===true&&!(journey.stage==='river'&&journey.ready(car)))return
  if(car.active){
    if(journey.race)return message('Stay in the GT for the circuit',2)
    if(!stopped(car))return message('Brake to a stop first',1.6)
    if(journey.silver&&journey.ready(car)){
      if(journey.view)return photoMode()
      const gate={x:204.65,z:146}
      const p=findExit(gate)
      if(!p)return message('Move a little to clear the doors')
      journey.collect(car)
      remember(journey)
      walkFrom(p,headingTo(p,gate),settings.assist?{from:gate,to:journey.goal}:null)
      message('Valka is at the bandstand · Follow the gravel path',3.3)
      return
    }
    if(journey.ready(car)&&journey.stage!=='studio'){
      const atQuay=journey.stage==='river'
      journey.collect(car,shortcut!==true)
      remember(journey)
      car.park()
      switchToCar()
      cue('film')
      travelled=8
      message(atQuay&&!shortcut?'One more roll at the park gates':journey.secondRoll?'Both rolls collected · Back to Fotografie':'Film collected · Back to Fotografie')
      return
    }
    const view=journey.pin?.view
    const gate=view?.approach&&distance(car,journey.pin)<18?{x:view.x,z:89.55}:null
    const p=findExit(gate)
    if(!p)return message('Move a little to clear the doors')
    const studio=journey.ready(car)&&journey.stage==='studio'
    if(studio){journey.collect(car);remember(journey)}
    walkFrom(p,studio?headingTo(p,stops.pickup):gate?headingTo(p,gate):car.heading)
    message(studio?'Collect the prints at the door':gate?'Walk through the park gates toward the pavilion':'Stand beside the GT and press E to get back in',2.6)
    return
  }
  if(premiere.canReplay(actor(),journey))return playScreening()
  if(journey.handoff(actor())){
    if(journey.stage==='screened')return playScreening()
    if(journey.stage==='delivery'){
      cue('pickup')
      controls.startWalking(camera.position,0)
      hud.clear()
    }else results()
    return
  }
  if(distance(actor(),car)<3.65&&journey.stage!=='delivery'){
    journey.reboard()
    switchToCar()
    world.advance(time,0,car,car,true)
    hud.clear()
  }else message(journey.stage==='audience'?'Climb the bandstand stairs and approach the projector':journey.stage==='delivery'?'Reach the café door on foot':'Move closer to the door or your GT',1.8)
}

function playScreening(){
  selectScreen('screening')
  markers.update(state(),true)
  premiere.start(time,journey)
}

function results(){
  remember(journey)
  const race=journey.stage==='finish'
  const lost=journey.stage==='lost'
  const album=$('#album')
  album.hidden=race||lost
  $('#watchRace').hidden=!race||!film.available
  $('#watchRace').textContent=film.trimmed?'Watch the finish':'Watch replay'
  $('#nextChapter').hidden=journey.stage!=='won'
  $('#eyebrow').textContent=modes[journey.mode].name+'  /  '+(lost?'Time expired':race?'Circuit complete':'Mission complete')
  $('#primary').textContent=lost?'Retry pickup':race?'Race again':'Play again'
  $('#after').textContent=lost?'Free drive':race?'Keep exploring':'See the prints'
  $('#award').hidden=true
  function newFinish(edition){
    if(!award(edition))return
    $('#award').textContent=liveries[edition].name+' unlocked · Select it in the pause menu'
    $('#award').hidden=false
  }
  if(lost){
    cue('lost')
    $('#result h2').textContent='Café closed'
    $('#result p').textContent='You still have the negatives. Try the final run again from Fotografie. Cross behind the tram when it’s clear and sprint along the right pavement.'
    $('#stats').textContent='30 seconds · No need to repeat the drive'
  }else if(journey.silver){
    newFinish('silver')
    album.replaceChildren(...journey.slides.map((source,i)=>{
      const sleeve=document.createElement('div')
      sleeve.className='slide'
      const photo=document.createElement('img')
      photo.src=source
      photo.alt=i?'Your twin spires slide':'Your bridge slide'
      sleeve.append(photo)
      return sleeve
    }))
    $('#result h2').textContent='A full house'
    $('#result p').textContent='Valka runs the slides a second time. Your wife slips the first one back into the box for next year.'
    $('#stats').textContent='2 slides · Kampa bandstand'
    $('#after').textContent='Stay at Kampa'
  }else if(journey.duel){
    const t=journey.elapsed
    const rival=duel.rival
    const verdict=classify(journey,rival)
    const win=verdict==='win'
    if(t<duelBest){
      duelBest=t
      save('duelBest',t)
    }
    if(win)newFinish('duel')
    $('#result h2').textContent=win?'River Duel won':verdict==='tie'?'Dead heat':'Second place'
    const finish=rival.finishTime
    const other=finish!=null?'Irena Černá  '+formatTime(finish):'Irena Černá  ·  Gate '+rival.index+' / 10'
    const report=win?'Your GT took the line ahead of the Radlice RS.':verdict==='tie'?
      'The two cars shared the line to a hundredth of a second.':
      'Irena took the line '+((Math.round(t*100)-Math.round(finish*100))/100).toFixed(2)+' seconds ahead.'
    $('#result p').textContent=report+'\n'+other
    $('#stats').textContent='You  '+formatTime(t)+'    ·    Best  '+formatTime(duelBest)+
      (journey.penalty?'    ·    Held  '+journey.penalty+' s':'')
    cue(win?'race-win':'lost')
  }else if(race){
    const t=journey.elapsed
    const pb=!record||t<record.time
    if(pb){
      record={time:t,splits:journey.splits,trace:journey.trace}
      save('circuit',record)
    }
    newFinish('circuit')
    $('#result h2').textContent=medal(t)+' · '+formatTime(t)
    $('#result p').textContent=(pb?'New personal best. You can chase this run next time.':'Personal best  '+formatTime(record.time))+
      (journey.penalty?'   Recovery penalty  +'+journey.penalty+' s':'')
    $('#stats').textContent='Gold 1:08   ·   Silver 1:22   ·   Bronze 1:45'
    cue('win')
  }else{
    const t=journey.mission.elapsed
    best=Math.min(t,best)
    save('fastest',best)
    exhibition=journey.secondRoll?3:1
    save('exhibit',exhibition)
    if(exhibition===3)newFinish('kampa')
    markers.exhibitionSize(exhibition)
    album.replaceChildren(...[1,4,2].slice(0,exhibition).map(i=>{
      const print=document.createElement('div')
      print.className='print'
      print.style.backgroundPosition=((i%3)*50)+'% '+(i<3?0:100)+'%'
      return print
    }))
    $('#result h2').textContent='Delivered'
    $('#result p').textContent=journey.secondRoll?
      'Valka hangs your wife’s three photographs in the café window. The detour to Kampa saved the last two frames.':
      'Valka hangs your wife’s tram photograph in the café window. The rest of the series is still at Kampa.'
    $('#stats').textContent='Final run  '+t.toFixed(2)+' s    ·    Best  '+best.toFixed(2)+' s'
    cue('win')
  }
  selectScreen('result')
}
function continueExploring(){
  // After handing over the prints, frame the new display from the pavement
  // outside the café. Leave the car at its actual parking spot.
  if(journey.stage==='finish')car.reset(car,true)
  if(journey.stage==='won'){
    walkFrom({x:5.98,z:exhibition===3?-33.076:-33.8},Math.PI/2)
  }
  newJourney('free',true)
}
function retry(){
  if(journey.retry()){
    walkFrom({x:-7.42,z:16},0)
    selectScreen('play')
    message('Collect the prints when you’re ready')
  }else restart()
}
function mapView(){
  if(mode==='atlas')return pause()
  if(mode!=='play'&&mode!=='gallery')return
  const free=journey.mode==='free'
  selectScreen('atlas')
  $('#fullmap').style.cursor=free?'crosshair':'default'
  $('#clearPin').hidden=!free||!journey.pin
  $('#assignment').hidden=!free
  $('#assignment').textContent='City album · '+album.count+' / '+views.length
  $('#mapPrints').hidden=!album.count
  $('#mapNote').textContent=free?'Choose a photo spot, then press H nearby. Click a street for a custom waypoint. North is up.':
    journey.title+'. The gold line shows the current route. North is up. Choose Free drive in the pause menu to set custom stops.'
  const places=free?views:[]
  $('#destinations').replaceChildren(...places.map(dest=>{
    const button=document.createElement('button'),meters=document.createElement('span')
    meters.textContent=Math.round(planRoute(actor(),dest.approach??dest,car.active?car.heading:undefined,{avoidUTurns:true}).meters)+' m'
    if(album.shots[dest.id]){
      const img=new Image()
      img.src=album.shots[dest.id]
      img.alt='Captured'
      button.append(img)
    }
    button.append(dest.name,meters)
    button.onclick=()=>pin(dest)
    return button
  }))
  hud.map.draw('full',state())
}
function pin(dest){
  if(mode!=='atlas'||!journey.setPin(dest))return
  assist.reset()
  pause()
  message(dest?.approach?'Park at the north gate · Continue on foot':dest?'Waypoint set · '+journey.pin.name:'Waypoint cleared',2.3)
}
function changeView(){
  if(!car.active||mode!=='play')return
  chase.setView((chase.mode+1)%4)
  message(['Chase camera','High camera','Bonnet camera','Driver’s seat'][chase.mode],1.6)
  canvas.focus()
}
function activeView(){
  if(journey.silver&&!journey.ready(car))return null
  return journey.view
}
function photoMode(){
  if(journey.finished||mode==='atlas'||mode==='gallery')return
  if(mode==='photo'){
    if(car.active)chase.setView(previousView)
    selectScreen('play')
    return
  }
  previousView=chase.mode
  if(previousView>=2)chase.setView(0)
  selectScreen('photo')
  setLens(!!activeView(),activeView()?.tripod)
  sceneFrame(0)
}
function cycleLens(){
  if(lens.tripod)return setLens(true)
  setLens(!lens.free,activeView()?.tripod)
}
function setLens(free,tripod){
  darkroom.mark()
  const view=activeView()
  const nearby=atView(actor(),view)
  const stand=nearby?tripod:null
  lens.select(free,car,stand)
  if(free&&!stand&&nearby)lens.face(car,view.subject)
  $('#lens').hidden=!car.active
  const canStand=activeView()?.tripod&&atView(actor(),activeView())
  $('#lens').textContent=lens.tripod?'Roof camera':lens.free?'Orbit GT':canStand?'Tripod':'Roof camera'
  $('#photoStrip span').textContent=car.active?(lens.free?'Drag to look · Scroll to zoom':'Drag to orbit · Scroll to zoom'):'Drag to look around'
}
function compose(){
  const view=activeView()
  $('#capture').hidden=$('#frameTip').hidden=!view
  if(!view)return
  const {ready,tip}=framing(camera,actor(),view)
  $('#frameTip small').textContent=view.name
  $('#frameTip strong').textContent=tip
  $('#frameTip').classList.toggle('ready',ready)
  $('#capture').disabled=!ready
}
function takePhoto(){
  if(mode!=='photo')return
  const view=activeView()
  if(!view)return saveShot()
  sceneFrame(0)
  if(!framing(camera,actor(),view).ready)return
  const stored=album.capture(view,canvas,settings.fx)
  world.exhibit(album.shots)
  cue('shutter')
  if(journey.silver){
    journey.mountSlide(car,view.id,album.shots[view.id])
    remember(journey)
    car.park()
    switchToCar()
    assist.reset()
    photoMode()
    if(album.count===views.length)award('kampa')
    message(journey.slides.length===1?'Slide 1 · Follow the river south':'Both slides ready · Drive to the park',2.45)
    return
  }
  journey.setPin(null)
  assist.reset()
  photoMode()
  const complete=album.count===views.length
  const msg=complete&&award('kampa')?'Album complete · Kampa green unlocked':
    complete?'Album complete · Open the map to save it':view.name+' · '+album.count+' of '+views.length+' · M for postcards'
  message(stored?msg:msg+' · This session only')
}
function saveShot(){
  if(mode!=='photo')return
  cue('shutter')
  const picture=darkroom.capture(()=>sceneFrame(0),source=>photoCopy(source,settings.fx))
  download(picture,'Valka-Prague-'+Date.now())
}
for(const btn of all('[data-mode]'))btn.onclick=()=>newJourney(btn.dataset.mode)
for(const btn of all('[data-code]'))controls.bindTouch(btn,btn.dataset.code)
for(const btn of all('.close'))btn.onclick=pause
const buttons={
  watchRace,
  action:()=>interact(),quick:()=>interact(true),view:changeView,openMap:mapView,compass:mapView,
  pause,resume:pause,leaveGarage:pause,reset:restart,rescue:recover,photo:photoMode,endPhoto:photoMode,saveShot,
  readyPhoto:photoMode,capture:takePhoto,lens:cycleLens,rainPhoto:cycleWeather,
  openGallery:()=>{
    if(mode!=='atlas'||!album.count)return
    cue('select')
    selectScreen('gallery')
    gallery.show(album,journey.mode==='free')
  },
  galleryBack:mapView,
  printAlbum:async()=>download(await album.sheet(),'Valka-City-Album'),
  closeMap:pause,clearPin:()=>pin(null),primary:retry,nextChapter:()=>newJourney('silver'),after:continueExploring,newDrive:holdMenu
}
for(const [id,action] of Object.entries(buttons))$('#'+id).onclick=action
$('#fullmap').onclick=event=>pin(hud.map.destination(event))
canvas.addEventListener('wheel',e=>{
  if(!car.active||!['play','photo'].includes(mode))return
  e.preventDefault()
  if(lens.free)lens.zoom(e.deltaY)
  else chase.zoom(e.deltaY)
},{passive:false})
window.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.metaKey||e.altKey||e.repeat)return
  if(e.target.matches?.('input,textarea,[contenteditable=true]'))return
  if(e.code==='KeyH'&&mode!=='result')return photoMode()
  if(e.code==='KeyM')return mapView()
  if(mode==='photo'){
    if(e.code==='Enter'&&!e.target.closest?.('button'))return takePhoto()
    if(e.code==='KeyC'&&car.active)return cycleLens()
    if(e.code==='KeyT')return cycleWeather()
  }
  if(mode!=='play')return
  if(e.code==='KeyI')stats.toggle()
  if(e.code==='KeyV')$('#radio').click()
  if(e.code==='KeyN')nextSong()
  if(e.code==='KeyT')cycleWeather()
  if(e.code==='KeyC')changeView()
  if(e.code==='KeyX')recover()
  if(e.code==='KeyQ')interact(true)
  if(e.code==='KeyF')$('#fx').click()
})
document.addEventListener('visibilitychange',()=>{
  if(document.hidden&&mode==='play')pause()
})
window.addEventListener('resize',()=>{
  if(display.interrupted)return
  resolution.reset()
  if(paused.garage.active)paused.garage.resize()
  if(mode==='atlas')hud.map.draw('full',state())
  if(mode!=='play')sceneFrame(0)
})

function drive(dt,command){
  // Sample the assistance at driving frequency even on slow renderers. The
  // vehicle then integrates its tyres and collision response at 120 Hz.
  const steps=Math.ceil(dt*60)
  for(let i=0;i<steps;i++){
    const nav=directions(journey,car,car)
    assist.step(dt/steps,car,command,nav,solids,{enabled:settings.assist,passThrough:journey.race})
  }
  if(!turnHelp&&settings.assist&&['river','bridge'].includes(journey.stage)&&travelled>37){
    turnHelp=true
    message("Tap D when the turn cue lights up",2.4)
  }
  travelled+=Math.abs(car.speed)*dt
  Object.assign(carBox,footprint(car))
  immobile=command.gas&&!assist.following&&Math.abs(car.speed)<.35?immobile+dt:0
  if(immobile>1.3&&!rescuePrompt){
    message('Hold S to reverse · X to recover',3)
    rescuePrompt=true
  }
  if(car.speed>2)rescuePrompt=false
}
function simulate(dt){
  const cmd=controls.command(dt>0)
  time+=dt
  let metres=0,raceTime=dt,driveTime=dt,before=null
  if(journey.grid){
    const grid=journey.grid
    const lights=grid.lights
    const step=grid.advance(dt)
    raceTime=step.race
    driveTime=step.drive
    before=distance(car,journey.goal)
    if(lights!==grid.lights)cue(grid.lights?'red':'green')
    if(!driveTime){
      car.throttle=cmd.gas?.73:0
      car.rpm+=((cmd.gas?4270+Math.sin(time*28)*95:960)-car.rpm)*(1-Math.exp(-dt*12))
      car.brake=true
    }
  }
  if(car.active){
    if(driveTime)drive(driveTime,cmd)
  }else{
    metres=controls.update(dt)
    travelled+=metres
  }
  world.advance(time,dt,actor(),car,!journey.race,duel.rival)
  if(journey.duel)duel.step(raceTime,car,journey.elapsed+raceTime)
  if(car.active)chase.frame(dt,car,cmd)
  footsteps(dt,metres,actor(),tram)
  engine(car,actor(),time,false,settings,listener(cmd.horn))
  stereo.update(radioNow(),time)
  const event=journey.tick(raceTime,actor(),cmd.gas||cmd.stop||Math.abs(car.speed)>.01,before)
  if(journey.race||journey.stage==='finish')film.capture(journey,car,duel.rival,tram,time)
  if(event==='gate'){
    cue('gate')
    const old=!journey.duel&&record?.splits[journey.index-1]
    if(old){
      const diff=journey.elapsed-old
      split=(diff>0?'+':'')+diff.toFixed(2)+' s'
      splitUntil=time+3.4
    }
  }else if(event==='pin'){
    message('Waypoint reached')
    cue('pin')
  }
  if(journey.mode==='trial'&&journey.race&&record&&journey.started)ghost=ghostAt(record.trace,journey.elapsed,ghost?.index)||null
}
function drawMirror(){
  cockpit.rearView?.(world.renderer,world.scene,car,time,settings.quality)
}
function sceneFrame(dt){
  world.setScale(mode==='play'&&settings.adaptive?resolution.scale:1)
  if(paused.garage.active)return paused.garage.frame(dt,time)
  if(mode==='screening')return premiere.draw()
  if(mode==='replay')return replay.draw()
  if(mode==='title'){
    titleTime+=dt
    opening.position(camera,titleTime)
    encounters(titleTime,car,camera,settings.quality.toLowerCase(),world.night,journey,exhibition)
    world.draw(titleTime,car)
    if(settings.fx)hud.lighting(camera)
    return
  }
  const photo=mode==='photo'
  if(photo&&lens.free)lens.position(camera,car)
  else if(car.active&&(photo||!dt))chase.frame(dt,car,controls.command(),photo)
  if(!car.active&&photo)controls.updateLook()
  const current=state()
  dressCourse(time)
  premiere.update(time,journey)
  if(journey.duel)duel.draw(time,world.night,settings.quality.toLowerCase())
  filmBoxes(journey,current.player)
  encounters(time,current.player,camera,settings.quality.toLowerCase(),world.night,journey,exhibition)
  cockpit(current.inside,car,settings.weather,time,{radio:settings.radio,sound:settings.sound})
  coupe.root.visible=!current.inside
  markers.update(current,photo)
  world.draw(time,actor(),photo&&car.active&&!lens.free?settings.weather:null,current.inside?drawMirror:null)
  if(photo)compose()
  if(mode==='play')hud.render(current)
  else if(settings.fx)hud.lighting(camera)
}
function frame(now){
  if(display.interrupted)return requestAnimationFrame(frame)
  const dt=Math.max(0,Math.min(.25,(now-(previous??now))/1000))
  previous=now
  if(mode==='play'){
    simulate(dt)
    if(journey.finished)results()
    else {
      if(settings.adaptive)resolution.observe(now)
      sceneFrame(dt)
      stats.frame(now)
    }
  }else if(mode==='screening')premiere.advance(now)
  else if(mode==='replay')replay.advance(now)
  else if(mode==='menu'&&!paused.garage.active)paused.frame()
  else if((mode==='photo'&&darkroom.consume())||mode==='title'||paused.garage.active)sceneFrame(dt)
  requestAnimationFrame(frame)
}
function applyPreferences(){
  resolution.reset()
  world.post.setShutter(settings.motion)
  world.setQuality(settings.quality.toLowerCase())
  world.setWeather(settings.weather)
  coupe.setColor(...paints[settings.paint].slice(1))
  markers.exhibitionSize(exhibition)
  mute(!settings.sound,settings)
  settingsUI(false)
  changeLighting()
}
function showTitle(note=''){
  paused.close()
  mode='title'
  $('#modal').hidden=$('#hud').hidden=$('#menu').hidden=true
  titleTime=0
  previous=undefined
  ghost=null
  journey=new Journey('story')
  duel.reset(false)
  film.reset()
  dressCourse(time)
  premiere.update(time,journey)
  car.reset(startPose)
  controls.setActive(false)
  world.tracks.reset()
  world.advance(time,0,car,car,false)
  filmBoxes(journey,car)
  cockpit(false,car,settings.weather,0)
  markers.update(state(),true)
  opening.show(milestones()[0],note)
  sceneFrame(0)
}
await stage('Valka Radio',.9)
prepareAudio()
applyPreferences()
await stage('Opening shot',.96)
// Apply a last-minute quality choice even while the opening shot was loading.
if($('#quality').textContent!==settings.quality)applyPreferences()
showTitle()
display.watch(()=>{
  if(mode==='play')holdMenu()
  if(mode==='replay')replay.hold()
  if(mode==='screening')premiere.hold()
  if(mode==='photo')controls.setActive(false)
},()=>{
  previous=undefined
  resolution.reset()
  world.restoreDisplay()
  if(mode==='photo')controls.setActive(true)
  if(paused.garage.active)paused.garage.resize()
  sceneFrame(0)
})
requestAnimationFrame(frame)
ready()
