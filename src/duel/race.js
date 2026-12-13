import { clamp, distance, wrap } from '../city.js'
import { startPose } from '../driving.js'
import { circuit } from '../journey.js'
import { crossingTime } from '../race-control.js'
import { radius, relativeCar, roadAt, westEnd } from './line.js'
import { clearance, closePass, tactics } from './tactics.js'

const { abs,min,max,sqrt }=Math
const start=8.05
const approach=(x,target,rate,dt)=>target+(x-target)*Math.exp(-rate*dt)
const move=(x,target,by)=>x+clamp(target-x,-by,by)
const blend=(a,b,t)=>a+(b-a)*t

function runEngine(r,dt,limit){
  const v=r.speed
  const drag=.32+.054*v+.0011*v*v
  const push=(r.progress<westEnd?6.16:5.78)*(1-.66*(v/24.5)**2)
  const accel=clamp((limit-v)*5.5,-8.84,push-drag)
  r.speed=max(0,v+dt*accel)
  r.throttle=approach(r.throttle,clamp((accel+drag)/push,0,1),12,dt)
  r.acceleration=approach(r.acceleration,accel,8,dt)
  r.brake=r.acceleration< -1.23||limit<.34&&r.speed<.68
  const previous=r.gear
  if(r.gear<4&&v>[0,8.05,13.21,17.41][r.gear])r.gear++
  else if(r.gear>1&&v<[0,0,6.47,11.69,15.44][r.gear])r.gear--
  r.shifting=r.gear!==previous?.15:max(0,r.shifting-dt)
  const rpm=950+v*[0,469,320,267,223][r.gear]+r.throttle*574
  r.rpm=approach(r.rpm,min(6500,rpm),r.shifting?18:9,dt)
  return .5*(v+r.speed)
}

function moveCar(r,road,target,travel,dt){
  const oldHeading=r.heading
  const difference=target-r.offset
  const cap=min(3.42,.321*travel,sqrt(8.42*abs(difference)))
  // A bend already uses some of the tyres' lateral grip. Ease into an
  // inside pass instead of adding a straight-road lane change on top.
  const targetSide=clamp(2.84*difference,-cap,cap)
  const lateralLoad=road.curve?travel*travel/(radius-r.offset):0
  const rate=targetSide>r.sideSpeed?clamp(11.1-lateralLoad,1.7,5.08):5.08
  const lateral=move(r.sideSpeed,targetSide,rate*dt)
  r.sideSpeed=clamp(lateral,-.36*travel,.36*travel)
  r.offset+=r.sideSpeed*dt
  const forward=sqrt(max(0,travel*travel-r.sideSpeed*r.sideSpeed))
  const ratio=road.curve?1-r.offset/radius:1
  r.progress+=dt*forward/ratio
  const next=roadAt(r.progress)
  r.x=next.x+next.nx*r.offset
  r.z=next.z+next.nz*r.offset
  r.heading=wrap(next.heading+Math.atan2(r.sideSpeed,max(forward,.87)))
  r.yawRate=approach(r.yawRate,wrap(r.heading-oldHeading)/dt,13,dt)
  r.steer=approach(r.steer,Math.atan2(2.38*r.yawRate,max(1.7,r.speed)),14,dt)
  r.lateral=approach(r.lateral,r.speed*r.yawRate,11,dt)
  r.slip=clamp((abs(r.lateral)-6.7)/10,0,.52)
  r.wheelTravel+=travel*dt
}

// Record the instant of crossing the same eight-metre gate as the player,
// using a fractional step so identical runs agree at different frame rates.
function checkpoint(r,before,time,dt){
  if(r.finishTime!==null)return
  const after=distance(r,circuit[r.index])
  if(after>=8)return
  const crossing=crossingTime(before,after,time,dt)
  r.splits.push(crossing)
  r.index++
  if(r.index===circuit.length)r.finishTime=crossing
}

export function createRival(solids=[]){
  const tram=solids.find(b=>b.dwell!==undefined)||
    solids.find(b=>abs(b.x)<.01&&b.hz>6.98&&b.hz<7.49)
  const rival={splits:[]}
  let clock,lastElapsed,lastPlayer
  function reset(enabled){
    clock=lastElapsed=0
    lastPlayer=null
    rival.splits.length=0
    Object.assign(rival,{
      active:!!enabled,x:3.11,z:startPose.z-start,heading:startPose.heading,progress:start,offset:3.11,
      speed:0,sideSpeed:0,acceleration:0,yawRate:0,lateral:0,throttle:0,brake:!!enabled,
      steer:0,slip:0,wheelTravel:0,gear:1,rpm:950,shifting:0,
      index:0,finishTime:null,passing:false,blockedPass:false,phase:0,blocked:0,clearTime:0,impact:0
    })
  }
  reset(false)
  function drive(dt,player){
    const r=rival
    const road=roadAt(r.progress)
    const peer=player?relativeCar(player,r.progress):null
    closePass(r,player,peer,dt)
    const {target,limit}=tactics(road,r,tram,peer)
    const speed=runEngine(r,dt,clock<.088?0:limit)
    const before=r.finishTime===null?distance(r,circuit[r.index]):0
    moveCar(r,road,target,speed,dt)
    checkpoint(r,before,clock,dt)
    clock+=dt
  }
  function step(dt,player,elapsed=lastElapsed+dt){
    if(!rival.active)return
    const span=clamp(elapsed-lastElapsed,0,max(0,dt))
    lastElapsed=elapsed
    const next=player&&player.active!==false?{
      x:player.x,z:player.z,heading:player.heading||0,speed:player.speed||0
    }:null
    // Interpolate normal driving between input frames. A recovery is a
    // discontinuity and must not sweep the player across other streets.
    const prev=next&&lastPlayer&&distance(next,lastPlayer)<27*span+.42?lastPlayer:next
    const n=Math.ceil(span*120-1e-8)
    for(let i=0;i<n;i++){
      const u=(i+.5)/n
      const position=next&&{
        x:blend(prev.x,next.x,u),z:blend(prev.z,next.z,u),
        heading:prev.heading+wrap(next.heading-prev.heading)*u,
        speed:blend(prev.speed,next.speed,u)
      }
      drive(span/n,position)
    }
    // The substeps sample the GT at their midpoints. Check the exact pose
    // that will be drawn as well, including a sudden rejoin or spin.
    if(next&&abs(rival.x-next.x)<5&&abs(rival.z-next.z)<5&&clearance(rival,next)<.04){
      rival.passing=true
      rival.phase=1
      rival.clearTime=0
    }
    lastPlayer=next
  }
  return {rival,reset,step}
}
