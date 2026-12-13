import { avenues, streets, clamp, wrap } from '../city.js'
import { startPose } from '../driving.js'

// A lap is measured on the road centre line. The four circular fillets
// share tangents with the straights. A positive offset is always to the
// driver's right, so an inside line travels fewer metres through a bend.
const { PI,cos,sin,atan2 }=Math
const quarter=PI*.5
export const radius=9.35
const left=avenues[0],right=avenues.at(-1),top=streets[0],bottom=streets.at(-1)
const sections=[]
let x=left,z=startPose.z,s=0,h=0
function straight(length){
  const fx=sin(h),fz=-cos(h)
  sections.push({x,z,s,h,fx,fz,length,curve:false})
  x+=fx*length
  z+=fz*length
  s+=length
}
function bend(){
  const cx=x+radius*cos(h),cz=z+radius*sin(h),length=quarter*radius
  sections.push({x:cx,z:cz,s,h,length,curve:true})
  h+=quarter
  x=cx-radius*cos(h)
  z=cz-radius*sin(h)
  s+=length
}
straight(z-top-radius)
bend()
straight(right-left-2*radius)
bend()
straight(bottom-top-2*radius)
bend()
straight(right-left-2*radius)
bend()
straight(z-startPose.z)
export const lapLength=s
export const westEnd=sections[1].s
export const westEntry=sections[7].s

export function roadAt(progress){
  const u=progress>=lapLength?progress-lapLength:progress
  let i=0
  while(i+1<sections.length&&sections[i+1].s<=u)i++
  const piece=sections[i],along=u-piece.s
  const heading=piece.h+(piece.curve?along/radius:0)
  const nx=cos(heading),nz=sin(heading)
  return {
    x:piece.x+(piece.curve?-radius*nx:along*nz),
    z:piece.z+(piece.curve?-radius*nz:-along*nx),
    nx,nz,heading:wrap(heading),curve:piece.curve,
    toBend:piece.curve?0:piece.length-along+(i===8?westEnd:0),
    along,exit:piece.length-along
  }
}

// Project the GT onto the same smooth route. The signed difference wraps
// at the finish so a car just over the line is still visible to the driver.
export function relativeCar(player,progress){
  let nearest=100,result=null
  for(const p of sections){
    const dx=player.x-p.x,dz=player.z-p.z
    let along,h=p.h
    if(p.curve){
      const theta=wrap(atan2(-dz,-dx)-h)
      if(theta<0||theta>quarter)continue
      h+=theta
      along=theta*radius
    }else{
      along=clamp(dx*p.fx+dz*p.fz,0,p.length)
    }
    const nx=cos(h),nz=sin(h)
    const lateral=dx*nx+dz*nz+(p.curve?radius:0)
    const lead=p.curve?0:dx*nz-dz*nx-along
    const d2=lateral*lateral+lead*lead
    if(d2>=nearest)continue
    nearest=d2
    const angle=(player.heading||0)-h,c=cos(angle),s=sin(angle)
    const speed=player.speed||0
    const delta=p.s+along-progress
    result={
      gap:delta-Math.round(delta/lapLength)*lapLength,
      lateral,forward:speed*c,side:speed*s,
      width:.915*Math.abs(c)+2.12*Math.abs(s),
      length:.915*Math.abs(s)+2.12*Math.abs(c)
    }
  }
  return result
}
