import test from 'node:test'
import assert from 'node:assert/strict'
import { Vehicle, footprint, contact } from '../src/driving.js'
import { TurnAssist, bendDirection } from '../src/assist.js'
import { Journey, directions } from '../src/journey.js'
import { buildTraffic } from '../src/traffic.js'
import { distance } from '../src/city.js'

// Substitute only the meshes, so the real lanes, braking, re-entry and
// forecast geometry run under node:test without Canvas or WebGL.
function traffic(){
  const solids=[]
  const create=()=>({mesh:{position:{set(){}},rotation:{}},animate(){}})
  const advance=buildTraffic({add(){}},solids,create)
  return {advance,solids}
}

test('returning from a trial cannot bring a hidden car back on top of the player',()=>{
  const {solids,advance}=traffic()
  assert.equal(solids.length,8)
  for(let i=0;i<32;i++){
    const current=solids[i%8]
    const p={x:current.x,z:current.z,hx:1.04,hz:2.34}
    advance(0,p,p,false)
    assert.ok(solids.every(b=>b.x>9000))
    advance(0,p,p,true)
    assert.ok(solids.every(b=>distance(b,p)>11.9))
    advance(.75)
  }
})
test('vehicles wait for a pedestrian and move off when the lane is clear',()=>{
  const {solids,advance}=traffic()
  const b=solids[0]
  const person={x:b.x+24,z:b.z}
  const dt=1/30
  for(let i=0;i<15/dt;i++)advance(dt,person)
  const gap=person.x-.3-b.x-b.hx
  assert.ok(gap>=1.44&&gap<1.6)
  assert.ok(b.speed<.01)
  const x=b.x
  for(let i=0;i<2/dt;i++)advance(dt)
  assert.ok(b.x>x+2)
})

test('the driving aid safely handles traffic turning across Mostecká and cars slowing on the bend',()=>{
  // Phases include opposing vehicles crossing the eastbound lane and
  // a slower vehicle sharing the second right turn near the river.
  for(const phase of [0,2,3,7,12,17,30,31,42,58,60,67,76,82]){
    const {solids,advance}=traffic()
    const car=new Vehicle(), game=new Journey(), assist=new TurnAssist()
    const dt=1/30
    advance(phase*2.39)
    for(let i=0;i<120/dt&&!game.foot;i++){
      const nav=directions(game,car,car)
      const steer=nav.turn.distance<26&&!assist.turn?bendDirection(nav.turn.type):0
      const stop=distance(car,game.goal)<=6
      assist.step(dt,car,{gas:+!stop,stop:+stop,steer},nav,solids)
      const bounds=footprint(car)
      advance(dt,bounds,bounds)
      assert.ok(car.impact<.01,'contact at traffic phase '+phase)
      assert.ok(solids.every(s=>!contact(car,s)))
      if(game.ready(car)){
        car.park()
        car.active=true
        assist.reset()
        game.collect(car,phase%2===0)
        advance(1+phase%7,bounds,bounds)
      }
    }
    assert.ok(game.foot,'blocked at traffic phase '+phase)
  }
})

test('a left turn into Kampa gives way and resumes after the whole queue passes',()=>{
  for(const phase of [0,45,166,184,253]){
    const {solids,advance}=traffic()
    const car=new Vehicle(), game=new Journey('free'), assist=new TurnAssist()
    game.setPin({x:159,z:78})
    const dt=1/30
    advance(phase*2.39)
    let arrived=false,waited=false
    for(let i=0;i<90/dt;i++){
      const nav=directions(game,car,car)
      const steer=nav.turn.distance<26&&!assist.turn?bendDirection(nav.turn.type):0
      const stop=distance(car,game.goal)<=5
      assist.step(dt,car,{gas:+!stop,stop:+stop,steer},nav,solids)
      const box=footprint(car)
      advance(dt,box,box)
      if(assist.following&&assist.turn?.dir===-1)waited=true
      assert.equal(car.impact,0)
      assert.ok(solids.every(s=>!contact(car,s)))
      if(stop&&car.speed<.74){arrived=true;break}
    }
    assert.ok(arrived,'never reached the park at phase '+phase)
    if([45,184].includes(phase))assert.ok(waited)
  }
})
