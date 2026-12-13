import test from 'node:test'
import assert from 'node:assert/strict'
import { Vehicle, exitSpot } from '../src/driving.js'
import { Journey, stops, directions } from '../src/journey.js'
import { views } from '../src/album.js'
import { crossingBlocked, deliveryRoute, walkingRoute } from '../src/walk.js'
import { summarize } from '../src/frame-stats.js'

test('the Kampa choice covers the extra two lengths of the park',()=>{
  const car=new Vehicle({...stops.river,heading:Math.PI})
  const game=new Journey()
  game.collect(car,false)
  const direct=directions(game,car,car).meters
  const detour=new Journey()
  detour.collect(car)
  const first=directions(detour,car,car).meters
  car.reset({...stops.park,heading:-Math.PI/2})
  detour.collect(car)
  assert.equal(first+directions(detour,car,car).meters-direct,272)
})

test('the park photo uses separate parking and framing positions and guides a return to the car',()=>{
  const view=views.find(v=>v.id==='pavilion')
  const car=new Vehicle()
  const game=new Journey('free')
  game.setPin(view)
  assert.equal(game.goal.z,78)
  assert.equal(directions(game,car,car).turn.type,'right')
  car.reset({x:159,z:81,heading:Math.PI/2})
  const spot=exitSpot(car,()=>true,view)
  assert.ok(spot.z>car.z)
  car.park()
  const path=directions(game,car,spot)
  assert.equal(path.goal,view)
  assert.ok(path.points.some(p=>p.x===159&&p.z>=88&&p.z<110))
  game.setPin(null)
  const back=directions(game,car,view)
  assert.ok(back.returnToCar)
  assert.equal(back.goal.name,'Your GT')
  assert.equal(walkingRoute(car,view).meters,back.meters)
  assert.ok(!directions(game,car,spot).goal)
})

test('the café route passes the parked car and warns until the rear of the tram clears',()=>{
  const start=stops.pickup
  for(let z=6;z<26;z++){
    const nav=deliveryRoute(start,stops.delivery,{x:3,z})
    assert.ok(Math.abs(nav.crossing-z)>3)
    const tram={z:nav.crossing+7,hz:7.23}
    assert.ok(crossingBlocked(start,tram,nav.crossing))
    assert.ok(!crossingBlocked({x:5.8,z:16},tram,nav.crossing))
    tram.z+=2
    assert.ok(!crossingBlocked(start,tram,nav.crossing))
    tram.z=-1
    tram.speed=0
    assert.ok(!crossingBlocked(start,tram,nav.crossing))
    tram.z=nav.crossing-4-tram.hz
    tram.speed=5
    assert.ok(crossingBlocked(start,tram,nav.crossing))
  }
})

test('displayed frame statistics include slow frames without changing their order',()=>{
  const samples=[...Array(18).fill(10),55,15]
  const {fps,p95}=summarize(samples)
  assert.equal(fps,80)
  assert.equal(p95,15)
  assert.equal(samples[18],55)
})
