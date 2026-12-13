import test from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera } from 'three'
import { createControls } from '../src/controls.js'

function setup(t, solids = []) {
  globalThis.window = new EventTarget()
  globalThis.document = { createElement: () => ({ style: {}, append() {} }) }
  t.after(() => {
    delete globalThis.window
    delete globalThis.document
  })
  const camera = new PerspectiveCamera()
  const canvas = Object.assign(new EventTarget(), { style: {} })
  const calls = []
  const actions = Object.fromEntries(['unlockAudio', 'pause', 'interact', 'restart']
    .map(name => [name, () => calls.push(name)]))
  const controls = createControls(camera, canvas, solids, actions)
  const press = code => window.dispatchEvent(Object.assign(new Event('keydown'), { code }))
  return { controls, camera, calls, press }
}

test('sprint slides along a vehicle and stops at the sidewalk edge', t => {
  const { camera, controls, press } = setup(t, [{ x: -2, z: 5, hx: 1.29, hz: 7.23 }])
  press('KeyW')
  press('ShiftLeft')
  for (let i = 0; i < 20; i++) controls.update(.25)
  assert.ok(Math.abs(camera.position.z - 12.52) < 1e-6)
  press('KeyA')
  for (let i = 0; i < 8; i++) controls.update(.25)
  assert.equal(camera.position.x, -7.8)
  assert.ok(camera.position.z < 6)
  assert.ok(Math.abs(camera.position.y - 1.82) < .025)
})

test('reset and pause clear movement, first input unlocks audio only once', t => {
  const { camera, controls, calls, press } = setup(t)
  press('KeyW')
  window.dispatchEvent(new Event('pointerdown'))
  assert.ok(controls.update(.1) > 0)
  controls.setActive(false)
  press('KeyE')
  assert.equal(controls.update(.1), 0)
  controls.setActive(true)
  assert.equal(controls.update(.1), 0)
  press('Space')
  press('Escape')
  press('KeyR')
  assert.deepEqual(calls, ['unlockAudio', 'interact', 'pause', 'restart'])
  controls.reset()
  assert.deepEqual(camera.position.toArray(), [-2.2, 1.67, 38])
  assert.equal(camera.rotation.x, .075)
})

test('driving retains a quick turn tap for one update, then clears keyboard state when switching', t => {
  const { controls,press,camera }=setup(t)
  controls.setDriving(true)
  press('KeyD')
  window.dispatchEvent(Object.assign(new Event('keyup'),{code:'KeyD'}))
  assert.equal(controls.command(true).steer,1)
  assert.equal(controls.command(true).steer,0)
  press('KeyW')
  press('Space')
  assert.equal(controls.command().gas,1)
  assert.ok(controls.command().handbrake)
  assert.equal(controls.update(.15),0)
  controls.startWalking({x:1.55,z:39},0)
  assert.equal(controls.command().gas,0)
  assert.equal(controls.command().handbrake,false)
  assert.equal(controls.update(.15),0)
  assert.equal(camera.position.z,39)
})

test('horn catches one tap, holds a note and releases on pause', t => {
  const {controls,press}=setup(t)
  controls.setDriving(true)
  press('KeyG')
  window.dispatchEvent(Object.assign(new Event('keyup'),{code:'KeyG'}))
  assert.equal(controls.command().horn,true)
  assert.equal(controls.command(true).horn,true)
  assert.equal(controls.command(true).horn,false)
  press('KeyG')
  for(let i=0;i<5;i++)assert.equal(controls.command(true).horn,true)
  controls.setActive(false)
  assert.equal(controls.command().horn,false)
})

test('assisted gate approach aligns a walk through the east opening at varied parking positions', async t=>{
  const {parkBarriers}=await import('../src/park-walk.js')
  const {headingTo,distance}=await import('../src/city.js')
  globalThis.window=new EventTarget()
  globalThis.document={createElement:()=>({style:{},append(){}})}
  t.after(()=>{delete globalThis.window;delete globalThis.document})
  const camera=new PerspectiveCamera()
  const canvas=Object.assign(new EventTarget(),{style:{}})
  const controls=createControls(camera,canvas,parkBarriers(),{district:true,unlockAudio(){}})
  const press=code=>window.dispatchEvent(Object.assign(new Event('keydown'),{code}))
  const from={x:204.65,z:146}, to={x:162.2,z:146}
  for(const fps of [4,8,15,30])for(const x of [205.3,207.3,209.6,213.6])for(const dz of [-9,-6,-2,-1,0,1,2,6,9]){
    const pos={x,z:146+dz}
    controls.startWalking(pos,headingTo(pos,from),{from,to})
    press('KeyW')
    press('ShiftLeft')
    for(let i=0;i<fps*11&&distance(camera.position,to)>1.65;i++)controls.update(1/fps)
    assert.ok(distance(camera.position,to)<1.75,JSON.stringify({fps,x,dz,at:camera.position}))
  }
})
