import { MathUtils } from 'three'
import { distance, wrap } from '../city.js'
import { pickup, delivery } from '../mission.js'

const { PI, sin, cos, atan2, max, min }=Math
const { clamp, smoothstep, lerp }=MathUtils

// Keep the doors and the wall-mounted prints accessible. Only the café
// attendant crosses the doorway, while walking to the window after a win.
export const counter={x:-7.762,z:pickup.z-1.128,heading:PI/2}
export const welcome={x:7.689,z:delivery.z-2.513,heading:-PI/2}
export const gallery={x:7.72,z:delivery.z+1.462,heading:-.315}
const mounted={x:7.934,y:1.744,z:-33.775}
const frame={x:7.958,z:-33.8,radius:.642}
const series={x:7.958,z:-33.076,radius:1.396}
const ramp=.374, duration=(gallery.z-welcome.z)/1.326+ramp
const ease=t=>t*t*t*(1-.5*t)

// Forward displacement integrates the same smooth speed curve used to
// blend the walk cycle. A pose sampled during pause is exactly repeatable.
function cross(time) {
  const t=clamp(time,0,duration)
  const speed=smoothstep(min(t,duration-t),0,ramp)
  const travel=t<ramp?ramp*ease(t/ramp):t>duration-ramp?
    duration-ramp-ramp*ease((duration-t)/ramp):t-.5*ramp
  return {speed,progress:travel/(duration-ramp)}
}

function approach(home,goal,player) {
  const dx=player.x-home.x,dz=player.z-home.z
  const gap=distance(player,home)
  const forward=dx*Math.sign(home.heading)
  const attention=(1-smoothstep(gap,4.37,10.36))*smoothstep(forward,-.36,.231)
  const angle=clamp(wrap(atan2(dx,dz)-home.heading),-1.237,1.102)
  const atDoor=distance(player,goal)
  // Open the hand a moment before reaching. Giving both gestures their
  // own approach distance keeps the wrists smooth even during a sprint.
  const invitation=attention*(1-smoothstep(atDoor,2.514,7.64))*smoothstep(gap,.421,1.02)
  const reach=attention*(1-smoothstep(atDoor,2.235,4.96))*smoothstep(gap,.51,1.18)
  const close=attention*(1-smoothstep(gap,1.183,3.107))
  return {
    heading:home.heading+angle*attention*(.904+.077*close)+.143*reach*(1-.564*close),
    extend:reach,close,invitation,step:reach*(.926-.743*close),attention:.949*attention
  }
}

function place(home,pose) {
  pose.x=home.x+sin(pose.heading)*.103*pose.step
  pose.z=home.z+cos(pose.heading)*.103*pose.step
  pose.hidden=false
  return pose
}

function nod(age) {
  const t=smoothstep(age,.057,.669)
  return .164*sin(PI*t)-.028*sin(2*PI*t)
}

function withdraw(age,start) {
  return place(counter,{
    heading:lerp(start.heading,counter.heading,smoothstep(age,.343,1.342)),
    extend:start.extend*(1-smoothstep(age,.043,.561)),
    step:start.step*(1-smoothstep(age,.19,.766)),
    attention:.94*(1-smoothstep(age,.363,2.1)),
    close:start.close*(1-smoothstep(age,0,.62)),
    hidePrint:true,hold:1-smoothstep(age,.263,.891),nod:nod(age)
  })
}

function hangPrint(age,start,printCount) {
  const pivot=smoothstep(age,.325,.995)
  const {speed,progress}=cross(age-.829)
  const finish=smoothstep(age,duration+.486,duration+1.399)
  const pose=place(welcome,{
    heading:lerp(start.heading,0,pivot)+finish*gallery.heading,
    invitation:(start.invitation??1)*(1-smoothstep(age,.298,1.022)),
    extend:start.extend*(1-smoothstep(age,.066,.722)),
    step:start.step*(1-smoothstep(age,.19,.695)),
    close:start.close*(1-smoothstep(age,0,.623)),
    receive:1-smoothstep(age,.013,.26),printCount,
    attention:.864-.741*pivot+.618*finish,nod:nod(age),
    lookAt:age<.941?null:mounted,
    walk:speed,beat:(.205+progress*(gallery.z-welcome.z)/1.179)%1
  })
  pose.x=lerp(pose.x,gallery.x,progress)
  pose.z=lerp(pose.z,gallery.z,progress)
  return pose
}

const hidden={hidden:true}
const lowered={extend:0,step:0,close:0}

// Stage changes drive the two hand gestures. No events, save writes,
// collision bodies or mission transitions originate in this timeline.
export function createEncounterScript() {
  let previous,lastTime=-Infinity
  let collected=-Infinity,delivered=-Infinity
  let greeted=-Infinity
  let offer={...counter,...lowered},accept={...welcome,...lowered}
  let prints=0
  function greet(home,goal,player,time) {
    const pose=approach(home,goal,player)
    if(pose.attention<.47)greeted=-Infinity
    if(pose.attention>.61&&greeted===-Infinity)greeted=time
    // Recognition precedes the offered hand and settles into eye contact.
    const age=time-greeted
    pose.notice=smoothstep(age,0,.277)*(1-smoothstep(age,.381,1.273))
    return pose
  }
  return function sample(time,player,journey,exhibition) {
    const {mode,stage,secondRoll}=journey
    const story=mode==='story'||mode==='run'
    if(time<lastTime) {
      previous=undefined
      prints=0
      collected=delivered=-Infinity
    }
    const change=stage!==previous
    if(change&&!(stage==='pickup'&&previous==='studio'))greeted=-Infinity
    if(change&&stage==='delivery')collected=previous==='pickup'?time:-Infinity
    if(story&&stage==='won') {
      if(change)delivered=time
      prints=secondRoll?3:1
    } else if(stage==='roam') {
      // The results overlay can replace the last simulation frame.
      // Continuing then goes directly from delivery to free exploration.
      if(change&&previous!=='won')delivered=previous==='delivery'&&exhibition>0?time:-Infinity
      if(exhibition!==undefined)prints=exhibition
    } else prints=0
    previous=stage
    lastTime=time
    let clerk=hidden,attendant=hidden,focus=null
    if(story&&(stage==='studio'||stage==='pickup')) {
      offer=greet(counter,pickup,player,time)
      clerk=place(counter,{...offer,printCount:secondRoll?3:1})
      if(stage==='pickup')focus=counter
    } else if(story&&stage==='delivery') {
      clerk=withdraw(time-collected,offer)
      focus=welcome
      accept=greet(welcome,delivery,player,time)
      attendant=place(welcome,{...accept,hidePrint:true,receive:1,hold:accept.invitation})
    } else if(prints>0) {
      attendant=hangPrint(time-delivered,accept,prints)
      focus=prints===3?series:frame
    }
    return {clerk,attendant,focus}
  }
}
