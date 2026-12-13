import { planRoute } from '../city.js'
import { circuit } from '../journey.js'

// Artwork and pointer events use these logical dimensions even when the
// atlas is drawn in a narrow pause panel or on a high-density screen.
export const sheet={width:750,height:900,x:106,z:68,scale:2.45}
export const radarSize=400

function pointer(event,canvas){
  const bounds=canvas.getBoundingClientRect()
  const bx=canvas.clientLeft||0,by=canvas.clientTop||0
  const x=(event.clientX-bounds.left-bx)*sheet.width/(bounds.width-2*bx)
  const y=(event.clientY-bounds.top-by)*sheet.height/(bounds.height-2*by)
  return {x,y}
}
function unproject({x,y}){
  return {x:sheet.x+(x-.5*sheet.width)/sheet.scale,z:sheet.z+(y-.5*sheet.height)/sheet.scale}
}
export function mapPoint(event,canvas){
  return unproject(pointer(event,canvas))
}

// Photo labels are in nearby courtyards and seals can move clear of cars.
// Hit-test the printed positions, then give Journey the original landmark
// (including its optional parking approach). A street click stays exact.
export function destination(event,canvas,targets){
  const p=pointer(event,canvas)
  let nearest,limit=19
  for(const {seal,label,place} of targets){
    if(Math.abs(p.x-label.x)<=label.width/2+2&&Math.abs(p.y-label.y)<=label.height/2+2)return place
    const d=Math.hypot(p.x-seal.x,p.y-seal.y)
    if(d<limit){nearest=place;limit=d}
  }
  return nearest??unproject(p)
}

export function mapView(full,{car,player,heading}){
  const scale=full?sheet.scale:car.active?2.45-Math.min(.67,Math.abs(car.speed??0)*.034):5.7
  const cx=(full?sheet.width:radarSize)/2,cy=(full?sheet.height:radarSize)/2
  const origin=full?sheet:player
  const bearing=full?0:heading
  const sn=Math.sin(bearing),cs=Math.cos(bearing)
  function project(p){
    const dx=p.x-origin.x,dz=p.z-origin.z
    return {x:cx+scale*(dx*cs+dz*sn),y:cy+scale*(dz*cs-dx*sn)}
  }
  function world(ctx){
    ctx.translate(cx,cy)
    ctx.rotate(-bearing)
    ctx.scale(scale,scale)
    ctx.translate(-origin.x,-origin.z)
  }
  function pin(p){
    const mark=project(p)
    if(full)return mark
    const dx=mark.x-cx,dy=mark.y-cy
    const distance=Math.hypot(dx,dy)
    // Leave room between the bearing pointer and the north letter.
    const north=-(dx*sn+dy*cs)/(distance||1)
    const radius=148-29*Math.max(0,(north-.895)/.105)
    if(distance<=radius)return mark
    return {x:cx+radius*dx/distance,y:cy+radius*dy/distance,edge:Math.atan2(dx,-dy)}
  }
  return {full,scale,bearing,project,world,pin}
}

// A straight segment between gates would put the race in people's houses.
// Use the same junctions and shortest street paths as the route planner.
export const circuitLegs=circuit.map((p,i)=>planRoute(p,circuit[(i+1)%circuit.length]).points)
