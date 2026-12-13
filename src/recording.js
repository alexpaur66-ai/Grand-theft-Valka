import { clamp, wrap } from './city.js'

// Memory-only motion recording. This is separate from the small, persistent
// time-trial ghost. Never simulate a fresh opponent for a recorded pass.
const values=['x','z','speed','wheelTravel','rpm','throttle','steer','acceleration','lateral','yawRate','slip','drift','phase','shifting','impact']
const discrete=['gear','brake','reversing','active']
const blend=(a,b,t)=>a+(b-a)*t
function vehicle(source){
  const pose={heading:source.heading}
  for(const name of values)pose[name]=source[name]??0
  for(const name of discrete)pose[name]=source[name]
  return pose
}
function mix(a,b,t){
  const pose={heading:wrap(a.heading+wrap(b.heading-a.heading)*t)}
  for(const name of values)pose[name]=blend(a[name],b[name],t)
  for(const name of discrete)pose[name]=(t<.5?a:b)[name]
  return pose
}
const step=1/30
const capacity=7200
export class LapFilm{
  constructor(){this.reset()}
  reset(){
    this.frames=[]
    this.cut=0
    this.trimmed=false
  }
  restart(){this.cut++}
  get duration(){
    const frames=this.frames
    return frames.length<2?0:frames.at(-1).time-frames[0].time
  }
  get available(){return this.duration>1}
  capture(journey,car,rival,tram,time){
    const last=this.frames.at(-1)
    const before=!journey.started&&(!journey.duel||journey.grid.countdown>1)
    if(before)this.frames.length=0
    else if(last&&time-last.time<step-1e-6&&last.cut===this.cut&&!journey.finished)return
    const instant={
      time,elapsed:journey.elapsed,index:journey.index,cut:this.cut,
      car:vehicle(car),rival:rival?.active?vehicle(rival):null,
      tram:{x:tram.x,z:tram.z,speed:tram.speed,dwell:tram.dwell}
    }
    if(this.frames.at(-1)?.time===time)this.frames.pop()
    this.frames.push(instant)
    // Retain the final two to four minutes even if a player parks on track.
    if(this.frames.length>capacity){
      this.frames.splice(0,600)
      this.trimmed=true
    }
  }
  at(seconds){
    const data=this.frames
    if(!data.length)return null
    const time=clamp(data[0].time+seconds,data[0].time,data.at(-1).time)
    let lo=0,hi=data.length-1
    while(hi-lo>1){
      const i=(lo+hi)>>1
      if(data[i].time>time)hi=i
      else lo=i
    }
    const a=data[lo],b=data[hi]
    if(a===b||time===a.time)return a
    if(time>=b.time)return b
    const f=(time-a.time)/(b.time-a.time)
    // A recovery is a cut. The line 22 car only wraps out of sight behind
    // the two arches. Neither vehicle may sweep across the whole city.
    const jump=a.cut!==b.cut
    const tram=Math.abs(b.tram.z-a.tram.z)>20?a.tram:{
      x:a.tram.x,z:blend(a.tram.z,b.tram.z,f),speed:blend(a.tram.speed,b.tram.speed,f),
      dwell:blend(a.tram.dwell,b.tram.dwell,f)
    }
    return {
      time,index:a.index,cut:a.cut,elapsed:jump?a.elapsed:blend(a.elapsed,b.elapsed,f),tram,
      car:jump?a.car:mix(a.car,b.car,f),
      rival:a.rival&&b.rival?mix(a.rival,b.rival,f):null
    }
  }
}
