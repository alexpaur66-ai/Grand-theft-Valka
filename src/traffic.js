import { trafficFactory } from './traffic-models.js'
import { clamp } from './city.js'

const { abs, sin, cos, PI, min, max }=Math
const HALF_WIDTH=.97, HALF_LENGTH=2.22
const LOOK_AHEAD=26, STOP_GAP=1.45, FOLLOW_GAP=6.7

// Arc-length parameterized lanes, travelling in opposite directions around
// the two riverside blocks. Turns share centres so the oncoming lane stays
// six metres to the left even in the middle of a bend.
function ring(outside){
  const r=outside?12:6
  const w=88,h=274,arc=r*PI*.5,length=2*(w+h)+4*arc
  const corners=[[115,-69,w],[203,-69,h],[203,205,w],[115,205,h]]
  function pose(d){
    let u=((d%length)+length)%length
    if(outside)u=length-u
    const reverse=outside?PI:0
    // Starting at the first northern tangent, clockwise in plan view.
    for(let i=0;i<4;i++){
      const [x,z,len]=corners[i]
      const a=i*PI/2,c=cos(a),s=sin(a)
      if(u<=len)return {x:x+s*r+c*u,z:z-c*r+s*u,h:a+PI/2+reverse,bend:outside?u:len-u}
      u-=len
      if(u<=arc || i===3){
        const p=a+u/r
        return {x:x+c*len+sin(p)*r,z:z+s*len-cos(p)*r,h:p+PI/2+reverse,bend:0}
      }
      u-=arc
    }
  }
  return {pose,length,radius:r,turnSide:outside?1:-1}
}
export const lanes=[ring(false),ring(true)]

function place(solid,{x,z,h}){
  const sx=abs(sin(h)),sz=abs(cos(h))
  solid.hx=sx*HALF_LENGTH+sz*HALF_WIDTH
  solid.hz=sz*HALF_LENGTH+sx*HALF_WIDTH
  solid.x=x
  solid.z=z
}

function clearance(car,start,other){
  if(!other)return Infinity
  const dx=other.x-start.x,dz=other.z-start.z
  if(dx*dx+dz*dz>34**2)return Infinity
  const w=other.hx ?? .3,d=other.hz ?? .3
  const s=sin(start.h),c=cos(start.h)
  if(start.bend>LOOK_AHEAD){
    // Exact straight-line gap. A pedestrian beside the doors or behind
    // the car can let it pass without holding it in place.
    const along=dx*s-dz*c
    const across=abs(dx*c+dz*s)
    if(along<=0||across>=HALF_WIDTH+abs(c)*w+abs(s)*d)return Infinity
    return max(0,along-HALF_LENGTH-abs(s)*w-abs(c)*d-STOP_GAP)
  }
  // At junctions follow the actual turning path. Refine the first occupied
  // point so the braking distance doesn't jump in half-metre steps.
  const box={}
  function blocked(ahead){
    place(box,car.lane.pose(car.distance+ahead))
    return abs(box.x-other.x)<w+box.hx && abs(box.z-other.z)<d+box.hz
  }
  for(let n=0;n<=LOOK_AHEAD;n+=.5){
    if(!blocked(n))continue
    let lo=max(0,n-.5),hi=n
    for(let i=0;i<7;i++){
      const mid=(lo+hi)/2
      if(blocked(mid))hi=mid
      else lo=mid
    }
    return max(0,lo-STOP_GAP)
  }
  return Infinity
}

function laneGap(car,other,distance){
  const length=car.lane.length
  return (other.distance-distance+length)%length
}

// The timed trial removes traffic. If a car's old position is occupied on
// return, rejoin behind the player at a clear point on the very same lane.
function rejoin(cars,player,vehicle){
  for(const car of cars){
    const {lane}=car
    for(let back=0;back<lane.length;back+=16){
      const distance=(car.distance-back+lane.length)%lane.length
      const {x,z}=lane.pose(distance)
      const occupied=p=>p&&Math.hypot(p.x-x,p.z-z)<12
      if(occupied(player)||occupied(vehicle))continue
      if(back && cars.some(other=>{
        if(car===other||lane!==other.lane)return false
        const gap=laneGap(car,other,distance)
        return min(gap,lane.length-gap)<13
      }))continue
      car.distance=distance
      break
    }
  }
}

export function buildTraffic(scene,solids,create=trafficFactory()){
  const cars=[]
  for(let i=0;i<8;i++){
    const lane=lanes[i%2]
    const {mesh,animate}=create(i,lane.turnSide)
    const solid={x:0,z:0,hx:HALF_WIDTH,hz:HALF_LENGTH,traffic:true}
    const distance=(Math.floor(i/2)+.18+(i%2 ? .32 : 0))*lane.length/4
    scene.add(mesh)
    solids.push(solid)
    cars.push({lane,mesh,solid,animate,distance,speed:5,maxSpeed:7.3+sin(i*1.65),
      brake:0,steer:0,phase:i*.091,travel:0})
    const car=cars.at(-1)
    // The driving aid can look around the same curve as the AI. A linear
    // extrapolation would miss a car turning across the player's lane.
    solid.ahead=seconds=>lane.pose(car.distance+car.speed*seconds)
  }
  let paused=false
  function move(dt,player,vehicle){
    for(const car of cars){
      const {lane}=car
      const pose=lane.pose(car.distance)
      let free=clearance(car,pose,player)
      if(vehicle!==player)free=min(free,clearance(car,pose,vehicle))
      for(const other of cars){
        if(car===other||lane!==other.lane)continue
        free=min(free,max(0,laneGap(car,other,car.distance)-FOLLOW_GAP))
      }
      // Plan for a comfortable 2 m/s² stop. Integrate the average speed
      // over the step and cap travel if a blocker enters at close range.
      const stoppingSpeed=max(0,Math.sqrt(4*free)-2*dt)
      const cornerSpeed=Math.sqrt(4.15**2+3.1*pose.bend)
      const target=min(car.maxSpeed,stoppingSpeed,cornerSpeed)
      const previous=car.speed
      const speed=clamp(target,max(0,previous-6*dt),previous+1.6*dt)
      const step=min(free,(previous+speed)*.5*dt)
      car.speed=step>=free ? 0 : speed
      const braking=car.speed<.06 || previous-car.speed>.35*dt
      car.brake=braking ? .36 : max(0,car.brake-dt)
      car.distance=(car.distance+step)%lane.length
      car.travel+=step
      car.phase=(car.phase+dt)%.76
      const steer=pose.bend<.32?lane.turnSide*Math.atan(2.724/lane.radius):0
      car.steer+=(steer-car.steer)*(1-Math.exp(-dt*12))
    }
  }
  function update(dt,player,vehicle,enabled=true){
    if(!enabled){
      if(!paused)for(const car of cars){
        car.mesh.visible=false
        car.solid.x=1e4
      }
      paused=true
      return
    }
    if(paused)rejoin(cars,player,vehicle)
    paused=false
    const count=Math.ceil(dt/.1)
    for(let i=0;i<count;i++)move(dt/count,player,vehicle)
    for(const car of cars){
      const {lane,mesh,solid}=car
      const next=lane.pose(car.distance)
      place(solid,next)
      solid.speed=car.speed
      mesh.position.set(next.x,0,next.z)
      mesh.rotation.y=PI-next.h
      mesh.visible=!player || Math.hypot(player.x-next.x,player.z-next.z)<148
      if(mesh.visible)car.animate(car.travel,car.steer,car.brake>0,next.bend<12&&car.phase<.38)
    }
  }
  update(0)
  return update
}
