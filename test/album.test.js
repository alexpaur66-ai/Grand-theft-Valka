import test from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera } from 'three'
import { Album, views, atView, createLens, framing } from '../src/album.js'
import { Journey } from '../src/journey.js'
import { preferences, lapRecord } from '../src/storage.js'
import { Vehicle } from '../src/driving.js'

test('all five district subjects can be framed at their map pins, looking away fails',()=>{
  const camera=new PerspectiveCamera(58,16/9,.065,430)
  camera.rotation.order='YXZ'
  const game=new Journey('free')
  for(const view of views){
    assert.ok(game.setPin(view))
    game.tick(1,view)
    assert.equal(game.pin.view,view)
    camera.position.set(view.x,1.78,view.z)
    camera.lookAt(...view.subject)
    camera.updateMatrixWorld()
    assert.ok(framing(camera,view,view).ready,view.name)
    camera.rotation.y+=Math.PI
    camera.updateMatrixWorld()
    assert.ok(!framing(camera,view,view).ready,view.name)
    const far={x:view.x+100,z:view.z+50}
    assert.ok(!atView(far,view))
    assert.ok(!framing(camera,far,view).ready)
  }
})
test('roof camera frames the clock tower at spawn and limits zoom',()=>{
  const camera=new PerspectiveCamera(55,16/9,.065,430)
  const car=new Vehicle()
  const lens=createLens()
  lens.select(true,car)
  lens.position(camera,car)
  camera.updateMatrixWorld()
  assert.ok(framing(camera,car,views[0]).ready)
  lens.zoom(-5000)
  lens.position(camera,car)
  assert.equal(camera.fov,25)
  lens.zoom(5000)
  lens.position(camera,car)
  assert.equal(camera.fov,82)
  car.park()
  lens.select(true,car)
  assert.equal(lens.free,false)
})
test('storage is optional and malformed records cannot break the driving session',t=>{
  const noStorage=new Album()
  assert.equal(noStorage.count,0)
  globalThis.localStorage={getItem:()=>JSON.stringify({weather:4,quality:'huge',paint:42,time:3,trace:'unreadable'})}
  t.after(()=>delete globalThis.localStorage)
  assert.equal(preferences().paint,0)
  assert.equal(preferences().weather,0)
  assert.equal(preferences().quality,'High')
  assert.equal(lapRecord(),null)
  assert.equal(new Album().count,0)
  globalThis.localStorage={getItem:()=>'{broken'}
  assert.equal(lapRecord(),null)
  assert.equal(preferences().assist,true)
})
