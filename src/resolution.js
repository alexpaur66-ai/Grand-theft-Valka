// Only lower the drawing buffer during play. Take the median of a sustained
// window, so an isolated GC stall, a camera cut or shader compilation cannot
// lower the resolution. Rebuild targets infrequently and recover more slowly.
const scales=[1,.86,.74,.64]

export class AdaptiveResolution{
  constructor(){
    this.reset()
  }
  get scale(){return scales[this.index]}
  reset(){
    this.index=0
    this.interrupt()
  }
  interrupt(){
    this.last=undefined
    this.window=[]
    this.ms=0
    this.cooldown=700
    this.quick=0
  }
  observe(now){
    const dt=now-this.last
    this.last=now
    if(!(dt>0)||dt>500){
      this.interrupt()
      this.last=now
      return this.scale
    }
    if(this.cooldown>0){
      this.cooldown-=dt
      return this.scale
    }
    this.window.push(dt)
    this.ms+=dt
    if(this.ms<1700||this.window.length<12)return this.scale
    const times=this.window.sort((a,b)=>a-b)
    const median=times[Math.floor(times.length*.5)]
    const busy=times[Math.floor(times.length*.8)]
    this.window=[]
    this.ms=0
    this.quick=median<21&&busy<25?this.quick+1:0
    const slow=median>37||(median>30&&busy>46)
    const down=slow&&this.index<scales.length-1
    const up=this.quick>=3&&this.index>0
    if(down||up){
      this.index+=down?1:-1
      this.quick=0
      this.cooldown=down?1100:2400
    }
    return this.scale
  }
}

// Respect pixel limits even on a large or high-DPI monitor. Avoid reducing
// an already tiny viewport, and never supersample when scaling for speed.
export function density(quality,width,height,ratio,scale=1){
  const pixels=quality==='high'?2350000:quality==='medium'?1350000:620000
  const area=Math.max(1,width*height)
  const full=Math.min(1.6,ratio,Math.sqrt(pixels/area))
  return Math.min(full,Math.max(Math.sqrt(410000/area),full*scale))
}
