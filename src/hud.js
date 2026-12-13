import { createRaceDisplay } from './race-display.js'
import { speakerPortrait } from './portraits.js'
import { atView, views } from './album.js'
import { Vector3 } from 'three'
import { clamp, distance, nearestRoad, headingTo, wrap } from './city.js'
import { createGauge } from './gauge.js'
import { createMap } from './map.js'
import { modes, formatTime, stopped } from './journey.js'
import { deadline } from './mission.js'
import { bendDirection, queueRange } from './assist.js'

export const $=selector=>document.querySelector(selector)
export const all=selector=>[...document.querySelectorAll(selector)]
export function write(el,value){
  if(el.textContent!==value)el.textContent=value
}
export function pressed(el,value){
  el.setAttribute('aria-pressed',String(value))
}
const path=(id,icon)=>{
  const el=$(id)
  if(el.getAttribute('href')!=='#'+icon)el.setAttribute('href','#'+icon)
}
const vector=new Vector3()
const keyHints={
  drive:[['W','Gas'],['A D','Steer'],['S','Brake / reverse'],['Space','Handbrake']],
  foot:[['WASD','Move'],['Shift','Sprint'],['Mouse','Drag to look']],
  trial:[['W','Start clock'],['A D','Steer'],['S','Brake'],['Space','Handbrake']]
}
const meters=d=>Math.ceil(d)+' m'
export function createHud(){
  const grain=$('#grain').getContext('2d')
  const texture=grain.createImageData(480,320)
  for(let i=0;i<texture.data.length;i+=4){
    texture.data[i]=texture.data[i+1]=texture.data[i+2]=Math.random()*255
    texture.data[i+3]=255
  }
  grain.putImageData(texture,0,0)
  const map=createMap($('#map'),$('#fullmap'),$('#street'))
  const dial=createGauge($('#dial'))
  const updateRace=createRaceDisplay()
  let previousHint='',showUntil=0
  function notify(text,t,seconds=3.1){
    showUntil=t+seconds
    $('#message').textContent=text
    $('#message').hidden=false
  }
  function lighting(camera){
    vector.set(-.295,.54,-1).add(camera.position).project(camera)
    const el=$('#sun')
    el.hidden=vector.z>1
    el.style.setProperty('--x',(1+vector.x)*50+'%')
    el.style.setProperty('--y',Math.max(0,1-vector.y)*50+'%')
  }
  function navigation({nav,car,journey,assist,settings}){
    const {turn,points,goal}=nav
    const box=$('#direction')
    box.hidden=!turn||!car.active
    if(box.hidden)return
    const queued=assist.turn
    const type=queued?(queued.dir===1?'right':'left'):turn.type
    const bend=bendDirection(type)
    const d=distance(car,goal)
    const parking=journey.pin?.view?.approach
    const near=type==='arrive'&&d<=16&&!journey.race&&(journey.stage!=='roam'||parking)
    const arrived=journey.ready(car)||parking&&d<13&&stopped(car)
    const dir=queued?.turning?'Turning':type==='return'?'Turn around':near&&arrived?'Arrived':near&&!stopped(car)?'Brake':meters(turn.distance)
    const road=bend&&points.length>=3?nearestRoad({x:(points[1].x+points[2].x)/2,z:(points[1].z+points[2].z)/2}).road.name:goal.name
    write($('#next'),dir)
    const waiting=assist.following&&Math.abs(car.speed)<1.9&&!arrived
    write($('#road'),waiting?'Giving way to traffic':queued?.turning?'Hold your line':queued?'Turn queued':road)
    path('#arrow use',bend?'bend':type==='return'?'uturn':journey.race?'forward':'pin')
    $('#arrow').style.transform=bend<0?'scaleX(-1)':'none'
    box.classList.toggle('queued',!!queued)
    $('#turnKey').hidden=!bend||turn.distance>queueRange||!!queued||!settings.assist
    write($('#turnKey'),bend===1?'D':'A')
  }
  function waypoint({player,heading,nav,camera,car,journey}){
    const marker=$('#marker')
    const {goal}=nav
    const d=goal?distance(player,goal):Infinity
    marker.hidden=!goal||(car.active&&(d>70||nav.points.length>2||journey.ready(car)))||
      (!car.active&&(d<2.45||nav.returnToCar&&d<3.65))
    if(marker.hidden)return
    vector.set(goal.x,car.active?3.9:2.06,goal.z).project(camera)
    const turn=wrap(headingTo(player,goal)-heading)
    const behind=vector.z>1
    if(car.active&&behind){marker.hidden=true;return}
    const x=behind?(turn>0?innerWidth:0):(1+vector.x)*innerWidth/2
    const y=behind?innerHeight/2:(1-vector.y)*innerHeight/2
    marker.style.left=clamp(x,35,innerWidth-35)+'px'
    marker.style.top=clamp(y,innerHeight*.28,innerHeight*.72)+'px'
    write($('#distance'),meters(d))
  }
  function actions({car,journey,player,travelled,assist,replay}){
    let label='',subtle=false
    const ready=journey.ready(car)
    const note=$('#storyNote')
    note.hidden=!ready||journey.stage==='studio'
    if(!note.hidden){
      note.classList.toggle('fromQuay',journey.stage==='river'||journey.silver)
      const sender=journey.goal.from??(journey.stage==='river'?'Your wife':'Valka')
      write($('#storyNote small'),sender)
      speakerPortrait($('#storyNote img'),sender)
      write($('#storyNote div'),journey.goal.note??(journey.stage==='river'?
        '“There’s one roll in the red box here. Can you pick up the other at Kampa? I’d love to show the whole series.”':
        '“You found both rolls! Bring the prints to the café. I’ve saved space in the window.”'))
    }
    if(replay)label='Replay the screening'
    else if(ready)label=journey.goal.action
    else if(car.active&&journey.pin?.view?.approach&&stopped(car)&&distance(car,journey.pin)<13){
      label='Get out · Walk to pavilion'
    }
    else if(car.active&&stopped(car)&&!journey.race&&!assist.following&&
      (travelled>7||journey.stage==='roam'||matchMedia('(pointer:coarse)').matches)){
      label='Get out'
      subtle=true
    }else if(!car.active){
      if(journey.inRange(player))label=journey.goal.action
      else if(distance(player,car)<3.65&&journey.stage!=='delivery'){
        label='Enter GT'
        subtle=true
      }
    }
    $('#actions').hidden=!label
    $('#actions').classList.toggle('subtle',subtle)
    $('#quick').hidden=!(ready&&journey.stage==='river')
    write($('#action b'),label)
    const hint=!car.active?'foot':journey.mode==='trial'?'trial':'drive'
    $('#help').hidden=!!label||travelled>7||journey.started
    if(previousHint!==hint){
      previousHint=hint
      $('#help').replaceChildren(...keyHints[hint].map(([key,title])=>{
        const el=document.createElement('span'),kbd=document.createElement('kbd')
        kbd.textContent=key
        el.append(kbd,title)
        return el
      }))
    }
  }
  function render(state){
    const {camera,nav,journey,car,time,settings,split}=state
    document.body.classList.toggle('driving',car.active)
    document.body.classList.toggle('trial',journey.race)
    updateRace(state)
    const mode=modes[journey.mode]
    write($('h1'),mode.name)
    write($('#chapter'),mode.label)
    write($('#counter'),journey.mode==='free'?state.album.count+' / '+views.length:journey.counter)
    path('#modeIcon',journey.race?'flag':journey.mode==='free'?'car':'camera')
    const inPlace=atView(state.player,journey.pin?.view)
    $('#readyPhoto').hidden=!inPlace
    const line=inPlace?'Photograph '+journey.pin.view.name:
      nav.returnToCar?(journey.mode==='free'?'Your parked GT':'Return to your GT'):
      !car.active&&journey.pin?'Walk to '+nav.goal.name:journey.title||'Complete'
    const route=!inPlace&&nav.goal&&car.active&&!journey.race&&!journey.ready(car)?' · '+meters(nav.meters):''
    write($('#objective'),line+route)
    const [stage,total]=journey.mode==='free'?[state.album.count,views.length]:journey.counter.split(' / ').map(Number)
    $('#progress').style.width=(total?100*stage/total:0)+'%'
    $('#view').hidden=!car.active
    $('#dial').hidden=!car.active||state.inside
    $('#pedals').hidden=!car.active
    $('#dot').hidden=car.active
    if(car.active&&!state.inside)dial(car,settings.weather===2)
    const clock=$('#clock')
    clock.hidden=!journey.race&&journey.stage!=='delivery'
    if(!clock.hidden){
      const seconds=deadline-journey.mission.elapsed
      write($('#watch'),journey.race?'Time':'Café closes')
      write($('#clock b'),journey.race?formatTime(journey.elapsed):seconds.toFixed(1)+' s')
      write($('#split'),journey.race?split:'')
      clock.classList.toggle('urgent',!journey.race&&seconds<8)
    }
    $('#message').hidden=showUntil<=time
    const guide=$('#walkGuide')
    const screening=journey.stage==='audience'
    guide.hidden=(!screening&&journey.stage!=='delivery')||journey.inRange(state.player)
    if(!guide.hidden){
      const {x,z}=state.player
      const label=screening?(x>202.5?'Walk through the east gate':'Climb the bandstand steps'):
        state.waitForTram?'Wait for the tram to pass':
        nav.detourBehindGT?'Follow the map around your GT':
        x<5.7&&z>4?'Cross to the right pavement':
        z< -32?'Find the café door':'Hold Shift to sprint along the curb'
      write(guide,label)
      guide.classList.toggle('wait',state.waitForTram)
    }
    map.draw('mini',state)
    navigation(state)
    waypoint(state)
    actions(state)
    if(inPlace){
      $('#direction').hidden=$('#marker').hidden=$('#help').hidden=$('#actions').hidden=true
    }
    if(settings.fx)lighting(camera)
  }
  return {render,map,notify,lighting,clear(){showUntil=0;$('#message').hidden=true}}
}
