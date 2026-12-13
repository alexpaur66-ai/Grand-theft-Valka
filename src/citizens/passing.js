import { MathUtils } from 'three'
import { inBox, roadLimits, walls, walkLimits, wrap } from '../city.js'

const { abs, sin, cos, min, max, sign, exp, atan2, hypot }=Math
const { smoothstep, clamp }=MathUtils

export function lookAt(p,viewer,eyeHeight,attention) {
  p.attention=attention
  if(!attention)return
  const dx=viewer.x-p.x,dz=viewer.z-p.z
  const y=p.action==='sit'?p.seat+.752*p.size:p.y+1.59*p.size
  p.lookYaw=wrap(atan2(dx,dz)-p.heading)
  p.lookPitch=atan2(y-eyeHeight,max(.55,hypot(dx,dz)))
}

// Keep a shoulder's clearance from the building and from other walkers.
// Street café tables and the quay use their own tighter walking limits.
function clear(p,point,nearby) {
  if(p.bounds) {
    if(!p.bounds(point))return false
  } else if(p.bank) {
    if(point.x<218.43||point.x>219.4)return false
  } else {
    if(point.x<walkLimits.minX+.28||point.x>walkLimits.maxX-.28||
       point.z<walkLimits.minZ+.28||point.z>walkLimits.maxZ-.28)return false
    if(!roadLimits.some(b=>inBox(point,b,-1.519)))return false
    if(walls.some(b=>inBox(point,b,.589)))return false
  }
  for(const q of nearby) {
    if(p!==q&&(point.x-q.x)**2+(point.z-q.z)**2<.501**2)return false
  }
  return true
}

function space(p,rx,rz,desired,nearby) {
  const point={x:p.x+rx*desired,z:p.z+rz*desired}
  if(clear(p,point,nearby))return desired
  // A partial step is still useful at the kerb or beside a companion.
  let lo=0,hi=desired
  for(let i=0;i<6;i++) {
    const t=.5*(lo+hi)
    point.x=p.x+rx*t
    point.z=p.z+rz*t
    if(clear(p,point,nearby))lo=t
    else hi=t
  }
  return lo
}

function sidestep(p,time,viewer,nearby) {
  const rx=cos(p.heading),rz=-sin(p.heading)
  const along=(p.x-viewer.x)*rz-(p.z-viewer.z)*rx
  const across=(p.x-viewer.x)*rx+(p.z-viewer.z)*rz
  const dt=time-p.passTime
  const continuous=dt>=0&&dt<.5
  const prior=continuous?p.offsetStep:0
  p.passTime=time
  let target=0
  if(abs(along)<2.33&&abs(across)<.76) {
    // Commit to one side while passing even when the viewer steps across
    // the centreline. A fresh query after a seek starts independently.
    const side=abs(prior)>.067&&sign(prior)*across>-.227?sign(prior):Math.sign(across)||1
    const weight=1-smoothstep(abs(along),.332,2.33)
    const desired=clamp(.579-across*side,0,.734)*weight
    if(desired>0)target=space(p,rx,rz,desired*side,nearby)
    if(abs(across+target)<.505*weight&&abs(across)<.27) {
      const other=space(p,rx,rz,-side*min(.741,.584+across*side)*weight,nearby)
      if(abs(across+other)>abs(across+target)+.029)target=other
    }
  }
  const step=continuous?clamp((target-prior)*(1-exp(-14*dt)),-1.77*dt,1.77*dt):target
  let offset=continuous?prior+step:target
  if(abs(offset)<.00025)offset=0
  else if(abs(offset)>abs(target))offset=space(p,rx,rz,offset,nearby)
  if(continuous&&dt>0) {
    const yaw=.57*atan2((offset-prior)/dt,abs(p.speed))
    p.turn+=(clamp(yaw,-.45,.45)-p.turn)*(1-exp(-12*dt))
  } else if(!continuous)p.turn=0
  p.offsetStep=offset
  p.x+=rx*offset
  p.z+=rz*offset
  p.heading+=p.turn
}

export function passViewer(p,time,viewer,nearby) {
  if(p.path)sidestep(p,time,viewer,nearby)
  if(p.action==='photo'||p.action==='guidebook'||p.audience)return
  // Make brief eye contact only inside a plausible forward field of view.
  // Seated guests pay more attention to their partner than to passers-by.
  const dx=viewer.x-p.x,dz=viewer.z-p.z,d=max(.01,hypot(dx,dz))
  const forward=(dx*sin(p.heading)+dz*cos(p.heading))/d
  const interest=p.path?.68:p.action==='wait'?.55:p.action==='view'?.31:.21
  const glance=interest*(.74+.26*sin(2.57*time+7*p.phase))
  const weight=glance*(1-smoothstep(d,.841,3.58))*smoothstep(forward,-.265,.556)
  lookAt(p,viewer,viewer.active?1.26:1.75,weight)
}
