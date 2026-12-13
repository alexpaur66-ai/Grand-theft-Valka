import test from 'node:test'
import assert from 'node:assert/strict'
import { distance } from '../src/city.js'
import { Vehicle } from '../src/driving.js'
import { TurnAssist,bendDirection } from '../src/assist.js'
import { Journey, directions, circuit, stops, ghostAt, formatTime, medal } from '../src/journey.js'

function play(mode,detour,rate) {
  const car=new Vehicle(),game=new Journey(mode),assist=new TurnAssist()
  const dt=1/rate
  let turns=0
  for(let i=0;i<rate*110&&!game.finished&&!game.foot;i++){
    const nav=directions(game,car,car)
    const steer=!assist.turn&&nav.turn.distance<26?bendDirection(nav.turn.type):0
    if(steer)turns++
    const stop=!game.race&&distance(car,game.goal)<=6
    assist.step(dt,car,{gas:+!stop,stop:+stop,steer},nav,[],{passThrough:game.race})
    assert.equal(car.impact,0,'unexpected collision near '+car.x+', '+car.z)
    game.tick(dt,car,true)
    if(game.ready(car)){
      for(let j=0;j<rate;j++)assist.step(dt,car,{stop:1,steer:0},nav,[])
      assert.equal(car.speed,0,'brake holds at the stop')
      assert.equal(game.collect(car,detour),true)
      car.park()
      car.active=true
      assist.reset()
    }
  }
  assert.equal(turns,4)
  return game
}
test('story drive completes every turn at high and low input rates, via either branch',()=>{
  for(const rate of [15,30,60,120])for(const detour of [false,true]){
    const game=play('story',detour,rate)
    assert.equal(game.stage,'pickup')
    assert.equal(game.secondRoll,detour)
    assert.equal(game.handoff(stops.delivery),false)
    assert.equal(game.handoff(stops.pickup),true)
    game.tick(14,stops.pickup)
    assert.equal(game.handoff(stops.delivery),true)
    assert.equal(game.stage,'won')
    assert.equal(game.mission.elapsed,14)
  }
})
test('story rejects drive-by collections, skipping a stage and delivery after closing',()=>{
  const game=new Journey()
  const car=new Vehicle()
  assert.equal(game.collect(car),false)
  car.reset({...stops.river,heading:Math.PI})
  car.speed=3
  assert.equal(game.collect(car),false)
  car.speed=0
  assert.ok(game.collect(car))
  car.reset({...stops.studio,heading:0})
  assert.equal(game.collect(car),false)
  car.reset({...stops.park,heading:-Math.PI/2})
  assert.ok(game.collect(car))
  car.reset({...stops.studio,heading:0})
  assert.ok(game.collect(car))
  assert.ok(game.handoff(stops.pickup))
  game.tick(30,stops.pickup)
  assert.equal(game.handoff(stops.delivery),false)
  assert.equal(game.stage,'lost')
  assert.ok(game.retry())
  assert.ok(game.secondRoll)
  assert.equal(game.mission.elapsed,0)
  assert.ok(game.handoff(stops.pickup))
  assert.ok(game.handoff(stops.delivery))
  assert.equal(game.retry(),false)
})
test('time trial starts on motion, enforces order and charges recovery time',()=>{
  const game=new Journey('trial')
  game.tick(18,circuit[0])
  assert.equal(game.elapsed,0)
  const car=new Vehicle()
  game.tick(1,{...car,...circuit[1]},true)
  assert.equal(game.index,0)
  game.recover()
  assert.equal(game.elapsed,6)
  assert.equal(game.penalty,5)
  assert.equal(game.tick(.2,{...car,...circuit[0]}),'gate')
  assert.equal(game.index,1)
  assert.equal(ghostAt(game.trace,2),undefined)
})
test('all ten gates can be completed in order and leave an interpolated best-lap trace',()=>{
  const game=play('trial',false,60)
  assert.equal(game.stage,'finish')
  assert.equal(game.splits.length,circuit.length)
  assert.ok(game.elapsed>55&&game.elapsed<66)
  assert.equal(medal(game.elapsed),'Gold')
  assert.equal(formatTime(59.998),'1:00.00')
  const pose=ghostAt(game.trace,4.655)
  assert.ok(Number.isFinite(pose.x)&&Number.isFinite(pose.z)&&pose.index>0)
  assert.ok(Math.abs(ghostAt([[0,0,0,3100],[10,10,10,-3100]],.05).heading)>3)
  assert.equal(ghostAt(game.trace,game.elapsed+1),undefined)
})
test('walking away from a drive shows the parked GT and free exploration permits pins',()=>{
  const car=new Vehicle(),game=new Journey()
  car.park()
  const nav=directions(game,car,{x:-5,z:20})
  assert.equal(nav.returnToCar,true)
  assert.equal(nav.goal.name,'Your GT')
  assert.equal(game.setPin(stops.park),false)
  const free=new Journey('free')
  assert.ok(free.setPin({x:137,z:126}))
  assert.equal(free.goal.x,106)
  assert.ok(free.setPin(null))
  assert.equal(free.goal,null)
})
