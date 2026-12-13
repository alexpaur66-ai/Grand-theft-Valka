import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spindle, pivot, atRest, dialAngle, minutes, rotationPeriod, stylusAngle } from '../src/stereo/mechanics.js'

function stylus(angle){
  const theta=angle*Math.PI/180
  return Math.hypot(pivot.x-512*Math.sin(theta)-spindle.x,pivot.y+512*Math.cos(theta)-spindle.y)
}
test('the stylus stays on the grooves at 33⅓ RPM and parks clear of the disc',()=>{
  assert.ok(stylus(atRest)>304)
  assert.equal(60/rotationPeriod,100/3)
  for(let tick=0;tick<=100;tick++){
    const progress=tick/100
    assert.ok(Math.abs(stylus(stylusAngle(progress))-(276-158*progress))<.000001)
  }
  assert.equal(stylusAngle(-.5),stylusAngle(0))
  assert.equal(stylusAngle(1.15),stylusAngle(1))
})
test('audio needles stop within the printed scale and track time crosses minutes cleanly',()=>{
  assert.equal(dialAngle(0),-35)
  assert.equal(dialAngle(.5),0)
  assert.equal(dialAngle(1),35)
  assert.equal(dialAngle(-1),-35)
  assert.equal(dialAngle(5),35)
  assert.equal(minutes(59.999),'0:59')
  assert.equal(minutes(60),'1:00')
  assert.equal(minutes(123.91),'2:03')
})
