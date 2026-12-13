import test from 'node:test'
import assert from 'node:assert/strict'
import { Vehicle, startPose, contact, footprint, isClear, roadReset, exitSpot } from '../src/driving.js'
import { planRoute, nextTurn, nearestRoad, distance, nodes, segments, roadLimits, wrap } from '../src/city.js'
import { lanes } from '../src/traffic.js'
import { boomLimit, createChase } from '../src/chase.js'
import { PerspectiveCamera } from 'three'
import { TurnAssist, bendDirection } from '../src/assist.js'
import { Journey, directions, stops } from '../src/journey.js'

function run(car,seconds,input,solids=[]){
  for(let i=0;i<Math.round(60*seconds);i++)car.update(1/60,input,solids)
}
const near=(x,y,tol=1e-5)=>assert.ok(Math.abs(x-y)<tol,'Expected '+x+' near '+y)

test('routing stays on streets for every pair of grid junctions',()=>{
  for(const a of nodes)for(const b of nodes){
    const route=planRoute(a,b)
    near(route.meters,Math.abs(a.x-b.x)+Math.abs(a.z-b.z))
    for(let i=1;i<route.points.length;i++){
      const p=route.points[i-1],q=route.points[i]
      assert.ok(p.x===q.x||p.z===q.z)
      near(0,nearestRoad({x:(p.x+q.x)/2,z:(p.z+q.z)/2}).distance)
    }
  }
  assert.equal(segments.length,12)
  assert.equal(segments.reduce((n,s)=>n+s.length,0),1512)
})
test('the first route keeps its second right turn across the middle intersection',()=>{
  const first=planRoute(startPose,stops.river,0)
  assert.equal(first.meters,369)
  assert.deepEqual(nextTurn(first,0),{type:'right',distance:117})
  for(let x=98;x<=114;x+=.25){
    const h=Math.PI/2,turn=nextTurn(planRoute({x,z:-74.8},stops.river,h),h)
    assert.equal(turn.type,'right')
    near(turn.distance,212-x)
  }
  assert.equal(nextTurn(planRoute(startPose,{x:0,z:58},0),0).type,'return')
})
test('vehicle accelerates through four gears, brakes, then selects reverse',()=>{
  const car=new Vehicle({x:109,z:190,heading:0})
  const gears=new Set()
  for(let i=0;i<540;i++){
    car.update(1/60,{gas:1})
    gears.add(car.gear)
    assert.ok(car.rpm>=900&&car.rpm<=6800)
  }
  assert.deepEqual([...gears],[1,2,3,4])
  assert.ok(car.speed>22&&car.speed<=24.5)
  while(car.speed>.001)car.update(1/60,{stop:1})
  assert.equal(car.gear,1)
  run(car,.12,{stop:1})
  assert.equal(car.speed,0)
  run(car,1,{stop:1})
  assert.ok(car.speed<0&&car.gear===-1)
  run(car,2,{gas:1})
  assert.ok(car.speed>0&&car.gear===1)
  run(car,2,{handbrake:true})
  near(car.speed,0)
  car.park()
  const z=car.z
  run(car,3,{gas:1})
  assert.equal(z,car.z)
})
test('coarse frames cannot tunnel through a stopped traffic car or the outer curb',()=>{
  const car=new Vehicle()
  const obstacle={x:3,z:-35,hx:.98,hz:2.22,traffic:true}
  for(let i=0;i<70;i++){
    car.update(.25,{gas:1},[obstacle])
    assert.equal(contact(car,obstacle),null)
    assert.ok(car.z>=-35+2.22+2.12)
  }
  near(car.speed,0)
  for(let i=0;i<70;i++)car.update(.25,{gas:1})
  assert.ok(car.z>=-84+2.12)
  assert.ok(isClear(car,[]))
})
test('rotated car, walking clearance, safe road reset and parking use the same dimensions',()=>{
  const p={x:106,z:78,heading:Math.PI/4}
  const aabb=footprint(p)
  near(aabb.hx,aabb.hz)
  assert.equal(contact(p,{x:108,z:80,hx:.04,hz:.04}),null)
  assert.ok(contact(p,{x:107,z:77,hx:.04,hz:.04}))
  const spot=exitSpot(startPose,q=>q.x>startPose.x)
  assert.ok(spot.x>startPose.x)
  assert.equal(exitSpot(startPose,()=>false),undefined)
  const solids=[footprint(startPose)]
  const q=roadReset(startPose,solids)
  assert.ok(isClear(q,solids)&&distance(q,startPose)>4)
})
test('both traffic paths are clear of curbs and keep their heading through lap wrap',()=>{
  for(const lane of lanes){
    for(let t=0;t<lane.length;t+=.25){
      const p=lane.pose(t)
      for(const b of roadLimits)assert.equal(contact({...p,heading:p.h},b),null)
    }
    const a=lane.pose(lane.length-.001),b=lane.pose(.001)
    assert.ok(distance(a,b)<.003&&Math.abs(wrap(a.h-b.h))<.001)
  }
})
test('camera boom shortens before a wall or a passing tram in all views',()=>{
  const tram={x:0,z:39,hx:1.29,hz:7.23}
  const pose={...startPose}
  assert.ok(boomLimit(pose,-8,0,[tram])<.25)
  assert.ok(boomLimit(pose,8,0)<.62)
  assert.equal(boomLimit(pose,0,6),1)
  const camera=new PerspectiveCamera(60,1.77,.05,490)
  const car=new Vehicle()
  const chase=createChase(camera,tram)
  for(const mode of [0,1,2,3]){
    chase.setView(mode)
    for(let frame=0;frame<60;frame++){
      chase.orbit(.15,.004)
      chase.frame(1/60,car,{rear:frame%3===0})
      assert.ok(camera.position.y>.8)
      assert.ok(camera.position.toArray().every(Number.isFinite))
      assert.ok(camera.position.x<8.15)
    }
  }
})

test('assisted steering queues a single tap, permits countersteer and never applies gas',()=>{
  const game=new Journey()
  const car=new Vehicle({x:3,z:-54,heading:0})
  const assist=new TurnAssist()
  const nav=directions(game,car,car)
  assist.step(.02,car,{steer:1},nav,[])
  assert.ok(assist.turn)
  assist.step(.2,car,{steer:0},nav,[])
  assert.equal(car.speed,0)
  assist.step(.02,car,{steer:-1},nav,[])
  assert.equal(assist.turn,null)
  assist.step(.02,car,{steer:1},nav,[],{enabled:false})
  assert.equal(assist.turn,null)
})
test('a left turn finishes in the correct lane and a custom map pin clears on arrival',()=>{
  const car=new Vehicle({x:109.15,z:164,heading:0})
  const game=new Journey('free')
  game.setPin({x:45,z:84})
  const assist=new TurnAssist()
  for(let i=0;i<60*20&&game.goal;i++){
    const nav=directions(game,car,car)
    const steer=!assist.turn&&nav.turn.distance<26?bendDirection(nav.turn.type):0
    assist.step(1/60,car,{steer,gas:1},nav,[])
    game.tick(1/60,car,true)
    assert.equal(car.impact,0)
  }
  assert.equal(game.goal,null)
  near(car.z,75,.5)
})
