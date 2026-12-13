import test from 'node:test'
import assert from 'node:assert/strict'
import { Journey, circuit } from '../src/journey.js'
import { StartingGrid, standing, splitGap, classify, crossingTime } from '../src/race-control.js'
import { createDuel } from '../src/duel.js'
import { startPose } from '../src/driving.js'

test('three lamps step in order and the exact part of the frame on green is drivable',()=>{
  const grid=new StartingGrid()
  assert.equal(grid.lights,1)
  grid.freeze()
  assert.equal(grid.hold,0)
  assert.deepEqual(grid.advance(1),{drive:0,race:0})
  assert.equal(grid.lights,2)
  grid.advance(1.875)
  assert.equal(grid.lights,3)
  assert.deepEqual(grid.advance(.25),{drive:.125,race:.125})
  assert.equal(grid.lights,0)
  grid.freeze()
  assert.deepEqual(grid.advance(4.875),{drive:0,race:4.875})
  grid.freeze()
  assert.deepEqual(grid.advance(.25),{drive:.125,race:.25})
  assert.equal(grid.hold,0)
})
test('duel waits on red and both clocks advance on green even with no throttle',()=>{
  for(const fps of [4,10,15,20,37,60,144]){
    const lap=new Journey('duel')
    const duel=createDuel(null)
    duel.reset(true)
    const car={...startPose,active:true,speed:0}
    assert.deepEqual(lap.goal,circuit[0])
    assert.equal(standing(lap,car,duel.rival).ahead,false)
    for(let i=0;i<fps*3;i++){
      const {race}=lap.grid.advance(1/fps)
      lap.tick(race,car,i%2===0)
      duel.step(race,car,lap.elapsed)
    }
    assert.ok(lap.elapsed<1e-8)
    assert.equal(duel.rival.speed,0)
    assert.equal(lap.grid.lights,0)
    for(let i=0;i<fps;i++){
      const {race}=lap.grid.advance(1/fps)
      lap.tick(race,car)
      duel.step(race,car,lap.elapsed)
    }
    assert.ok(lap.started)
    assert.ok(duel.rival.speed>3)
    const elapsed=lap.elapsed
    lap.recover()
    assert.equal(lap.grid.hold,5)
    assert.equal(lap.elapsed,elapsed)
    for(let i=0;i<fps*5;i++){
      const {race,drive}=lap.grid.advance(1/fps)
      assert.ok(drive<1e-8)
      lap.tick(race,car)
      duel.step(race,car,lap.elapsed)
    }
    assert.equal(lap.grid.hold,0)
    assert.ok(Math.abs(lap.elapsed-6)<1e-7)
    assert.equal(lap.index,0)
    assert.ok(duel.rival.index>=1)
    assert.equal(duel.rival.finishTime,null)
    assert.equal(splitGap(lap,duel.rival),null)
    assert.equal(lap.trace.length,0)
  }
})
test('race control interpolates crossings and judges close finishes to the displayed hundredth',()=>{
  assert.equal(crossingTime(9,5,45,.2),45.05)
  const lap=new Journey('duel')
  lap.grid.advance(3)
  for(const gate of circuit)lap.tick(6.5,{...gate,x:gate.x+7},true,13)
  assert.equal(lap.stage,'finish')
  assert.equal(lap.splits.at(-1),lap.elapsed)
  assert.ok(lap.elapsed<65)
  assert.equal(classify(lap,{finishTime:null}),'win')
  const ms=Math.round(lap.elapsed*100)/100
  assert.equal(classify(lap,{finishTime:ms+.004}),'tie')
  assert.equal(classify(lap,{finishTime:ms-.009}),'loss')
  assert.equal(classify(lap,{finishTime:ms+.01}),'win')
  assert.equal(splitGap(lap,{index:1,splits:[lap.splits[0]-.05]}),.05)
  assert.equal(splitGap(lap,{index:2,splits:[0,lap.splits[1]+.01]}),-.01)
})
test('exiting the GT at Kampa can be reversed without losing a single slide',()=>{
  const journey=new Journey('silver')
  const pose=()=>({...journey.goal,speed:0,active:true})
  journey.mountSlide(pose(),'bridge','bridge.jpg')
  journey.mountSlide(pose(),'spires','spires.jpg')
  journey.collect(pose())
  assert.equal(journey.stage,'audience')
  journey.reboard()
  assert.equal(journey.stage,'eastGate')
  journey.collect(pose())
  assert.equal(journey.stage,'audience')
  assert.deepEqual(journey.slides,['bridge.jpg','spires.jpg'])
})
