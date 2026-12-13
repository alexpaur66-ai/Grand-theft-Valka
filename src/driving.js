import { clamp, headingVector, nearestRoad, roadLimits, wrap } from './city.js'

const { abs, sin, cos, tan, min, max, sign, exp, PI }=Math
const wheelbase=2.48
const width=.915, length=2.12
const shiftDuration=.16
const torque=[0,1.016,1.011,1.006,1]
const band=[0,295,205,158,129]
export const startPose={x:3.2,z:39,heading:0}
const approach=(a,b,rate,dt)=>b+(a-b)*exp(-rate*dt)
const quarter=PI/2
export const cardinal=angle=>Math.round(angle/quarter)*quarter

// A four-axis separating-axis test between a rotated car and a box. World
// axes cover curbs, the car's own axes handle angled approaches to corners.
// Return the normal pointing out of the obstacle and minimum penetration.
export function contact(car,box) {
  const x=car.x-box.x, z=car.z-box.z
  const w=box.hx, h=box.hz
  if(abs(x)>w+2.32 || abs(z)>h+2.32)return null
  const s=sin(car.heading), c=cos(car.heading)
  const a=abs(c), b=abs(s)
  let depth=w+a*width+b*length-abs(x)
  if(depth<=0)return null
  let nx=sign(x)||1,nz=0
  const dz=h+a*length+b*width-abs(z)
  if(dz<=0)return null
  if(dz<depth){depth=dz; nx=0; nz=sign(z)||1}
  const rx=c*x+s*z, dr=width+a*w+b*h-abs(rx)
  if(dr<=0)return null
  if(dr<depth){depth=dr;nx=c*sign(rx);nz=s*sign(rx)}
  const f=s*x-c*z, df=length+b*w+a*h-abs(f)
  if(df<=0)return null
  if(df<depth){depth=df;nx=s*sign(f);nz=-c*sign(f)}
  return {depth,nx,nz}
}

export function footprint(car){
  const c=abs(cos(car.heading)),s=abs(sin(car.heading))
  return {x:car.x,z:car.z,hx:c*width+s*length,hz:c*length+s*width}
}
export const isClear=(pose,solids)=>!roadLimits.some(b=>contact(pose,b))&&!solids.some(b=>contact(pose,b))

// Find a legal rejoin without moving a car through a tram, parked car or
// lamppost. Test the facing lane first and avoid intersections if possible.
export function roadReset(pose,solids){
  const {road:s,x,z}=nearestRoad(pose)
  const forward=s.v?(cos(pose.heading)>0?-1:1):(sin(pose.heading)>0?1:-1)
  const heading=s.v?(forward===1?PI:0):forward*quarter
  const along=s.v?z:x
  const lo=(s.v?s.a.z:s.a.x)+11, hi=(s.v?s.b.z:s.b.x)-11
  for(const lane of [3.15,-3.15,0]){
    for(const offset of [0,-5,5,-11,11,-17,17,-24,24,-33,33,-47,47]){
      const p=clamp(along+offset,lo,hi)
      const candidate={x:s.v?x-forward*lane:p,z:s.v?p:z+forward*lane,heading}
      if(isClear(candidate,solids))return candidate
    }
  }
  return {...startPose}
}

export class Vehicle {
  constructor(pose=startPose){
    this.reset(pose)
  }
  reset({x,z,heading},preserveTrip=false){
    Object.assign(this,{x,z,heading,speed:0,steer:0,throttle:0,brake:false,gear:1,
      acceleration:0,lateral:0,rpm:900,slip:0,impact:0,reversing:false,
      wheelTravel:preserveTrip?this.wheelTravel:0,yawRate:0,reverseHold:0,shifting:0,drift:0,active:true})
  }
  park(){
    this.reset(this,true)
    this.active=false
  }
  update(dt,input,solids=[],turn){
    if(!this.active||dt<=0)return
    const n=Math.ceil(dt*120)
    for(let i=0;i<n;i++)this.step(dt/n,input,solids,turn)
  }
  step(dt,input,solids,turn){
    const gas=clamp(input.gas||0,0,1)
    const stop=clamp(input.stop||0,0,1)
    const steer=clamp(input.steer||0,-1,1)
    const hand=input.handbrake===true
    this.impact*=exp(-dt*5)
    this.shifting=max(0,this.shifting-dt)
    const old=this.speed, speed=abs(old)
    // S brakes first. Hold briefly once stopped to select reverse.
    if(stop && !gas && speed<.24 && !hand)this.reverseHold+=dt
    else this.reverseHold=0
    if(stop && this.reverseHold>=.34)this.reversing=true
    if(gas && old>-.24)this.reversing=false
    const pedal=this.reversing?stop:gas
    const brake=this.reversing?gas:stop
    let assist=0
    if(turn && !this.reversing && turn.type!=='return'){
      const limit=turn.type==='arrive'?2.9:6.7
      const safe=Math.sqrt(limit**2+12*max(0,turn.distance-9))
      assist=clamp((speed-safe)*1.6,0,1)
    }
    const slowing=max(brake,assist)
    this.brake=hand||slowing>.06
    const targetThrottle=hand||slowing>.05?0:pedal
    this.throttle=approach(this.throttle,targetThrottle,13,dt)
    const limit=this.reversing?7:24.5
    // Let the engine unload briefly as the clutch changes gear. Keep the
    // pedal independent for the engine sound, and restore full drive gently.
    // The shorter gears have a little extra pull between changes.
    const clutch=this.shifting>0&&this.gear>1?1-.24*sin(PI*this.shifting/shiftDuration)**2:1
    const pull=this.reversing?-3.8:5.7*torque[max(1,this.gear)]*clutch
    const drive=pull*this.throttle*(1-.66*(speed/limit)**2)
    const drag=.32+.054*speed+.0011*speed*speed
    const resistance=drag+max(hand?7.3:0,slowing*9.6)
    const projected=old+(this.brake?0:drive)*dt
    this.speed=sign(projected)*max(0,abs(projected)-dt*resistance)
    this.speed=clamp(this.speed,-7,24.5)
    if(!pedal && abs(this.speed)<.04)this.speed=0

    // The handbrake cuts drive and increases the yaw limit, leaving
    // counter-steering available while the rear wheels slide.
    const lock=.616/(1+.00245*speed**2)
    this.steer=approach(this.steer,steer*lock,steer?10:17,dt)
    const intended=this.speed*tan(this.steer)/wheelbase
    const maxRate=min(1.95,(hand?19:11.2)/max(1,speed))
    const rate=clamp(intended*(hand?1.32:1),-maxRate,maxRate)
    this.yawRate=approach(this.yawRate,rate,hand?7:16,dt)
    const slide=clamp((abs(intended)*speed-11)/30,0,.4)
    this.slip=approach(this.slip,hand?clamp(speed/7,0,1):slide,8,dt)
    this.drift=approach(this.drift,this.slip*this.yawRate*.21,hand?6:9,dt)
    this.lateral=approach(this.lateral,rate*this.speed,10,dt)
    const change=this.yawRate*dt
    const travel=this.speed*dt
    // Midpoint translation accounts for the vehicle centre being half a
    // wheelbase ahead of the rear axle, which follows the tighter arc.
    const a=this.heading+change*.5-this.drift
    this.x+=sin(a)*travel+cos(a)*change*wheelbase*.5
    this.z+=-cos(a)*travel+sin(a)*change*wheelbase*.5
    this.heading=wrap(this.heading+change)
    if(!steer && !hand && speed>1 && abs(this.steer)<.09 && input.align!==false){
      const straight=cardinal(this.heading)
      if(abs(straight-this.heading)<.24)this.heading=approach(this.heading,straight,9,dt)
    }

    let hit=0
    for(let pass=0;pass<4;pass++){
      let total=0
      for(const boxes of [roadLimits,solids]){
        for(const box of boxes){
          const c=contact(this,box)
          if(!c)continue
          this.x+=c.nx*(c.depth+.00001)
          this.z+=c.nz*(c.depth+.00001)
          total+=c.depth
          const inward=-(sin(this.heading)*c.nx-cos(this.heading)*c.nz)*sign(this.speed)
          hit=max(hit,inward)
        }
      }
      if(total<.00001)break
    }
    if(hit>0){
      this.impact=max(this.impact,min(1,hit*speed/9))
      if(hit>.71)this.speed=0
      else this.speed*=max(.05,1-hit**2*.65)
      this.drift*=.86
    }
    // Pitch and cockpit dip depend on the motion *after* collision
    // response. Bound the impulse so an abrupt stop settles naturally.
    this.acceleration=clamp(approach(this.acceleration,(this.speed-old)/dt,8,dt),-14.5,14.5)
    this.wheelTravel+=abs(this.speed)*dt
    const rolling=hit>0?abs(this.speed):speed
    const prevGear=this.gear
    if(this.reversing)this.gear=-1
    else if(rolling<.24)this.gear=1
    else {
      this.gear=max(1,this.gear)
      if(this.gear<4 && rolling>[0,8.5,14.4,19.5][this.gear])this.gear++
      else if(this.gear>1 && rolling<[0,0,6.8,11.8,16.9][this.gear])this.gear--
    }
    if(prevGear!==this.gear)this.shifting=shiftDuration
    const rpm=900+rolling*(this.reversing?430:band[this.gear])+this.throttle*550
    this.rpm=approach(this.rpm,min(6800,rpm),this.shifting>0?16:9,dt)
  }
}

// Test both doors, then the front and back before letting the player out.
// The player can enter from either side. An empty exit is required.
export function exitSpot(car,clear,target){
  const f=headingVector(car.heading)
  let nearest,score=Infinity
  for(const [side,along] of [[-1.6,0],[1.6,0],[-1.6,-1.2],[1.6,-1.2],[0,-2.95],[0,2.95]]){
    const spot={x:car.x-f.z*side+f.x*along,z:car.z+f.x*side+f.z*along}
    if(!clear(spot))continue
    if(!target)return spot
    const d=Math.hypot(target.x-spot.x,target.z-spot.z)
    if(d<score){nearest=spot;score=d}
  }
  return nearest
}
