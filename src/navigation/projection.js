import { planRoute } from '../city.js'
import { circuit } from '../journey.js'

// Artwork and pointer events use these logical dimensions even when the
// atlas is drawn in a narrow pause panel or on a high-density screen.
export const sheet={width:750,height:900,x:106,z:68,scale:2.45}
export const radarSize=400

export function mapPoint(event,canvas){
  const bounds=canvas.getBoundingClientRect()
  const bx=canvas.clientLeft||0,by=canvas.clientTop||0
  const u=(event.clientX-bounds.left-bx)/(bounds.width-2*bx)-.5
  const v=(event.clientY-bounds.top-by)/(bounds.height-2*by)-.5
  return {x:sheet.x+u*sheet.width/sheet.scale,z:sheet.z+v*sheet.height/sheet.scale}
}

export function mapView(full,{car,player,heading}){
  const scale=full?sheet.scale:car.active?2.45-Math.min(.67,Math.abs(car.speed)*.034):5.7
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
    const radius=144
    if(distance<=radius)return mark
    return {x:cx+radius*dx/distance,y:cy+radius*dy/distance,edge:Math.atan2(dx,-dy)}
  }
  return {full,scale,bearing,project,world,pin}
}

// A straight segment between gates would put the race in people's houses.
// Use the same junctions and shortest street paths as the route planner.
export const circuitLegs=circuit.map((p,i)=>planRoute(p,circuit[(i+1)%circuit.length]).points)
