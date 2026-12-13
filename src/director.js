import { clamp, distance, wrap } from './city.js'
import { boomLimit } from './chase.js'

const {sin,cos,PI,hypot}=Math
const ease=t=>t*t*(3-2*t)
const path=['pursuit','tele','rise','pass','front','runner','high','tele','sweep','pass','runner','rise']
export const lenses=['Director','Trackside','Chase','Front','Crane','Wheels']
const locked=['auto','pass','pursuit','front','high','runner']

// Local camera dolly coordinates use metres, forward and right. All moving
// lenses aim at the actual car. The stationary roadside shot chooses its
// location from a later recorded sample, including on slow or reversed laps.
function dolly(subject,forward,side,height,angle=subject.heading){
  return [subject.x+sin(angle)*forward+cos(angle)*side,height,subject.z-cos(angle)*forward+sin(angle)*side]
}
function rollOff(tape,seconds,subject,cut){
  if(!tape)return subject.heading
  const old=tape.at(seconds-.21)
  return old.cut===cut?subject.heading+.68*wrap(old.car.heading-subject.heading):subject.heading
}
function sidewalk(car){
  const {heading:h}=car
  const vertical=Math.abs(cos(h))>.707
  const x=vertical?car.x:car.z
  const center=vertical?(x<53?0:x<159?106:212):(x<0?-78:x<146?78:214)
  const nearX=vertical&&center===0
  // Stay off the tram line and above the parked cars. Elsewhere anchor
  // just inside the edge of the tarmac, beyond the racing line.
  let border=center+(x>center?-5.2:5.2)
  if(nearX)border=-5.6
  return vertical?[border,nearX?3.8:1.56,car.z]:[car.x,1.45,border]
}
function cover(car,tram,pos){
  // A soft lateral move keeps a low tracking camera clear of the tram.
  // At a corner shorten the boom and ease upward to clear the bodywork.
  const [x,y,z]=pos
  const dx=x-car.x,dz=z-car.z
  const limit=boomLimit(car,dx,dz)
  const tx=car.x+dx*limit,tz=car.z+dz*limit
  const hd=y+Math.min(6,(1-limit)*8)
  const lateral=tx-tram.x
  const weight=ease(clamp((21-Math.abs(tz-tram.z))/13,0,1))
  const nearRail=clamp((5-hd)/1.7,0,1)
  if(weight>0&&nearRail>0&&Math.abs(lateral)<4.15){
    const side=car.x>=tram.x?1:-1
    const target=Math.max(2.18,side*lateral)
    const across=ease(clamp((4.15-Math.abs(lateral))/1.95,0,1))
    const blend=weight*nearRail*across
    return [tx+(target*side-lateral)*blend,hd+blend*.16,tz]
  }
  return [tx,hd,tz]
}

// Compute a minimum lens angle from the projected car envelope. This keeps
// the GT's roof and tyres in frame when a camera has to dodge a tram or a
// façade, especially in portrait and on tight, fast changes of heading.
export function framingAngle(car,at,aim,aspect){
  const x=aim[0]-at[0],y=aim[1]-at[1],z=aim[2]-at[2]
  const len=hypot(x,y,z)||1,flat=hypot(x,z)||1
  const rightX=-z/flat,rightZ=x/flat
  const s=sin(car.heading),c=cos(car.heading)
  let span=0
  for(let j=0;j<8;j++){
    const along=j&1?2.15:-2.15,side=j&2?.933:-.933
    const dx=car.x+s*along+c*side-at[0],dz=car.z-c*along+s*side-at[2]
    const dy=(j&4?.028:1.36)-at[1]
    const near=Math.max(.08,(x*dx+y*dy+z*dz)/len)
    const across=rightX*dx+rightZ*dz,up=(dy*flat-y*(x*dx+z*dz)/flat)/len
    span=Math.max(span,Math.abs(across)/aspect/near,Math.abs(up)/near)
  }
  return 360/PI*Math.atan(span/.9)
}
export function directLens(frame,seconds,aspect,view=0,tape=null){
  const {car,tram,rival}=frame
  const length=4.35
  const index=Math.floor(seconds/length)
  const t=seconds/length-index
  const u=view===0?ease(t):.5-.5*cos(seconds*.53)
  const type=locked[view]==='auto'?path[index%path.length]:locked[view]
  const h=rollOff(tape,seconds,car,frame.cut)
  let at,aim=dolly(car,.15,0,.81),fov=42,roll=0
  if(type==='pass'){
    const chosen=tape?.at(length*(index+.56))
    const anchor=chosen?.cut===frame.cut?chosen.car:car
    at=sidewalk(anchor)
    const d=distance({x:at[0],z:at[2]},car)
    at[1]+=4*ease(clamp((d-34)/8,0,1))+3*ease(clamp((5.2-d)/3,0,1))
    fov=clamp(112*Math.atan(3.5/Math.max(4.8,d)),15,54)
  }else if(type==='tele'){
    at=dolly(car,15-6*u,-3.35,1.12+.48*u,h)
    fov=23+10*u
  }else if(type==='rise'){
    at=dolly(car,-9+3*u,-4.1+5*u,2.55+10*u,h)
    aim=dolly(car,1.4,0,.64)
    fov=44+4*u
  }else if(type==='high'){
    const angle=h-.4+.72*u
    at=dolly(car,-8.4,-1.1,13.5,angle)
    aim=dolly(car,1.4,0,.42)
    fov=41
  }else if(type==='runner'){
    at=dolly(car,-2.9-.52*u,-2.34-.45*u,.47+.22*u)
    aim=dolly(car,.11,-.44,.76)
    fov=56
  }else if(type==='sweep'){
    const angle=h+.57-1.4*u
    at=dolly(car,6.44,0,1.09+.37*sin(t*PI),angle)
    fov=39
  }else if(type==='front'){
    at=dolly(car,7.42,-2.15+.8*u,1.34,h)
    fov=36
  }else{
    at=dolly(car,-6.93,-2.36+1.21*u,1.44+.54*u,h)
    aim=dolly(car,.94,0,1.01)
    fov=41
  }
  // In a close duel use the space between the two cars. A front boom
  // aimed at the GT alone can otherwise run into the leader on the pass.
  // Keep the wheel close-up and the fixed roadside camera independent.
  const pair=rival?.active&&type!=='runner'&&type!=='pass'?
    ease(clamp((14-distance(car,rival))/6,0,1)):0
  if(pair){
    const dx=rival.x-car.x,dz=rival.z-car.z
    const ax=at[0]-car.x,az=at[2]-car.z,span=hypot(ax,az)||1
    const depth=(dx*ax+dz*az)/span
    const width=Math.abs((dx*az-dz*ax)/span)
    const retreat=pair*(.5*Math.abs(depth)+.44*width)
    at[0]+=pair*dx*.46+retreat*ax/span
    at[2]+=pair*dz*.46+retreat*az/span
    aim[0]+=pair*dx*.46
    aim[2]+=pair*dz*.46
    at[1]+=pair*.48
  }
  if(aspect<1){
    const retreat=1+.6*clamp(1/aspect-1,0,1.5)
    at=[car.x+(at[0]-car.x)*retreat,at[1]*retreat,car.z+(at[2]-car.z)*retreat]
    fov=360/PI*Math.atan(Math.tan(fov*PI/360)/retreat)
  }
  at=cover(car,tram,at)
  // A tall, narrow viewport can put a longer front boom on the far side
  // of the tracks while the car rounds the southwest corner.
  const aboveRail=clamp((4.7-Math.abs(at[0]-tram.x))/3,0,1)
  const alongRail=clamp((15-Math.abs(at[2]-tram.z))/7,0,1)
  const crossing=ease(clamp((Math.abs(car.x-tram.x)-4)*.24,0,1))
  at[1]+=ease(aboveRail)*ease(alongRail)*crossing*Math.max(0,6.6-at[1])
  if(rival?.active){
    const d=hypot(rival.x-at[0],rival.z-at[2])
    if(d<7&&at[1]<6)at[1]+=ease(clamp((7-d)/5,0,1))*Math.min(4.4,6-at[1])
  }
  if(type!=='pass'&&type!=='high')roll=clamp(-car.lateral*.0024,-.023,.023)
  const span=hypot(at[0]-car.x,at[1]-.84,at[2]-car.z)
  fov=Math.max(fov,104*Math.atan(2.35/Math.max(2,span)))
  if(aspect<1.5)fov=360/PI*Math.atan(Math.tan(fov*PI/360)*1.5/aspect)
  fov=Math.max(fov,framingAngle(car,at,aim,aspect))
  if(pair){
    const x=aim[0]-at[0],y=aim[1]-at[1],z=aim[2]-at[2]
    const depth=(x*(rival.x-at[0])+y*(.77-at[1])+z*(rival.z-at[2]))/(hypot(x,y,z)||1)
    const weight=pair*ease(clamp((depth-2.5)/3,0,1))
    const both=framingAngle(rival,at,aim,aspect)
    fov+=weight*clamp(both-fov,0,20)
  }
  return {at,target:aim,fov:clamp(fov,10,125),roll,type}
}
export function setLensPose(camera,lens){
  camera.position.fromArray(lens.at)
  camera.lookAt(...lens.target)
  if(lens.roll)camera.rotateZ(lens.roll)
  if(camera.fov!==lens.fov){
    camera.fov=lens.fov
    camera.updateProjectionMatrix()
  }
  camera.updateMatrixWorld()
}
