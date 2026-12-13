import assert from 'node:assert/strict'
import test from 'node:test'
import { AdaptiveResolution, density } from '../src/resolution.js'
import { preferences } from '../src/storage.js'

function clock(){
  const control=new AdaptiveResolution()
  let now=0
  control.observe(0)
  function feed(delta,count=1){
    for(let i=0;i<count;i++)control.observe(now+=delta)
    return control.scale
  }
  return {control,feed}
}
test('isolated long frames, pause, and a stable 30 fps never drop the picture size',()=>{
  const {feed,control}=clock()
  for(let i=0;i<30;i++){
    feed(1000/30,38)
    assert.equal(feed(310),1)
  }
  control.interrupt()
  feed(90,22)
  feed(15_000)
  assert.equal(feed(16.667,320),1)
})
test('sustained pressure scales down in steps and waits for spare capacity to recover',()=>{
  const {feed,control}=clock()
  assert.equal(feed(50,47),1)
  assert.equal(feed(50,1),.86)
  assert.equal(feed(50,56),.74)
  assert.equal(feed(50,56),.64)
  assert.equal(feed(50,200),.64)
  control.interrupt()
  assert.equal(feed(1000/30,200),.64)
  assert.equal(feed(1000/60,200),.64)
  assert.equal(feed(1000/60,201),.74)
  assert.equal(feed(1000/60,1100),1)
  feed(75,200)
  control.reset()
  assert.equal(control.scale,1)
})
test('high DPI, tiny screens and large monitors obey the quality limits with or without adaptation',()=>{
  for(const [tier,budget] of [['high',2350000],['medium',1350000],['low',620000]]){
    const full=density(tier,3840,2160,2)
    assert.ok(Math.abs(full**2*3840*2160-budget)<1)
    const scaled=density(tier,3840,2160,2,.64)
    assert.ok(scaled<full&&scaled**2*3840*2160>=409999)
    assert.equal(density(tier,480,320,1,.64),1)
    assert.equal(density(tier,440,260,3,1),1.6)
    assert.ok(Number.isFinite(density(tier,0,0,2,.64)))
  }
  assert.equal(preferences({}).adaptive,false)
  assert.equal(preferences({adaptive:'true'}).adaptive,false)
  assert.equal(preferences({adaptive:true}).adaptive,true)
})
