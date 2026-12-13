import { pathLength, planRoute } from './city.js'
import { footprint } from './driving.js'

// The café tables start at x=6.73. The lamps end at 5.50. Keep a shoulder's
// width on either side while passing them and cross away from the parked GT.
const curb=6.13
const crossing=[16,10.15,18.55,5.9]
// Southbound trams stop short of a GT left on the rails. Cross beyond the
// car in a gap between posts so waiting for that tram can never be required.
const bypasses=[18,22,26,30,34,39]
function railBypass(car,normal){
  if(car.z<=normal)return
  const hx=car.hx??footprint({heading:car.heading??0}).hx
  // The saloon's half-width and side clearance match buildTransit.
  if(Math.abs(car.x)<1.29+hx+.24)return bypasses.find(at=>at-car.z>=3.5)
}
export function deliveryRoute(start,goal,car){
  const normal=crossing.find(at=>Math.abs(at-car.z)>3)??16
  const bypass=railBypass(car,normal)
  const z=bypass??normal
  const detourBehindGT=bypass!==undefined&&start.x<Math.max(0,car.x)&&start.z>4&&start.z<z-.35
  const points=[start]
  if(start.x<curb-.5&&start.z>4){
    if(detourBehindGT||start.x< -5&&Math.abs(start.z-z)>.35){
      // Join the clear strip first. A diagonal from the edge of pickup
      // range can cut through the planter or the next bollard.
      if(Math.abs(start.x+curb)>.25)points.push({x:-curb,z:start.z})
      points.push({x:-curb,z})
    }
    points.push({x:curb,z})
  }
  if(start.z>goal.z+2.25)points.push({x:curb,z:goal.z})
  points.push(goal)
  return {points,meters:pathLength(points),crossing:z,detourBehindGT}
}

const gates=[
  [{x:159,z:78},{x:159,z:98}],
  [{x:212,z:146},{x:192,z:146}],
  [{x:159,z:214},{x:159,z:194}],
  [{x:106,z:146},{x:126,z:146}]
]
export const inPark=p=>Math.abs(p.x-159)<43.15&&Math.abs(p.z-146)<58.15
const segment=(...points)=>({points,meters:pathLength(points)})
// Foot navigation connects the road map to four open gates. An interior
// waypoint or a parked car is reachable without walking through a fence.
export function walkingRoute(from,to){
  if(inPark(from)&&inPark(to))return segment(from,to)
  if(inPark(from)){
    const route=walkingRoute(to,from)
    return {...route,points:route.points.reverse()}
  }
  if(inPark(to)){
    let best
    for(const [road,inside] of gates){
      const onRoad=planRoute(from,road)
      const route=segment(from,...onRoad.points,inside,to)
      if(!best||route.meters<best.meters)best=route
    }
    return best
  }
  if(Math.abs(from.x-to.x)<22&&Math.abs(from.z-to.z)<128){
    return segment(from,to)
  }
  return segment(from,...planRoute(from,to).points,to)
}

// A tram moving south can occupy the crossing even after the player has
// collected the envelope. Read its full body, not just its centre.
export function crossingBlocked(player,tram,z){
  const approach=1.25+(tram.speed??0)*1.15
  return player.x< -1.3&&player.z>4&&tram.z-tram.hz<z+1.25&&tram.z+tram.hz>z-approach
}
