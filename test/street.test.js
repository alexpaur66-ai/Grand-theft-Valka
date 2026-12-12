import test from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera, Scene } from 'three'
import { buildTransit } from '../src/transit.js'
import { buildStreet } from '../src/street.js'
import { buildGardens } from '../src/gardens.js'
import { createControls } from '../src/controls.js'
import { Mission } from '../src/mission.js'

// The collision data is generated alongside the models. Stub only the DOM
// drawing surface so the tests use the same positions and braking as the game.
function street(t) {
  globalThis.window = new EventTarget()
  const paint = {
    fillRect(){}, strokeRect(){}, fillText(){}, beginPath(){}, arc(){}, fill(){},
    createRadialGradient(){return {addColorStop(){}}}, createLinearGradient(){return {addColorStop(){}}},
    getImageData(x,y,w,h){return {data:new Uint8ClampedArray(w*h*4)}},putImageData(){},
    save(){},translate(){},rotate(){},scale(){},moveTo(){},bezierCurveTo(){},lineTo(){},stroke(){},restore(){},ellipse(){}
  }
  globalThis.document = {createElement:()=>({getContext:()=>paint,style:{},append(){}})}
  t.after(()=>{delete globalThis.window;delete globalThis.document})
  const scene = new Scene()
  const solids = []
  const advance = buildTransit(scene,solids)
  const tram = solids.at(-1)
  buildStreet(scene,solids)
  buildGardens(scene,solids)
  const camera = new PerspectiveCamera()
  const controls = createControls(camera,Object.assign(new EventTarget(),{style:{}}),solids,{unlockAudio(){}})
  const key = (code,down)=>window.dispatchEvent(Object.assign(new Event(down?'keydown':'keyup'),{code}))
  advance(0,camera.position)
  return {advance,tram,controls,key,player:camera.position}
}

test('tram yields to a player in front, then clears the player at the doors',t=>{
  const {tram,advance}=street(t)
  for(let i=1;i<=1200;i++)advance(i/60,{x:0,z:13})
  assert.ok(Math.abs(tram.z+tram.hz-12.03)<.01)
  const start=tram.z
  for(let i=1201;i<=1380;i++)advance(i/60,{x:1.58,z:start+6})
  assert.ok(tram.z>start+6)
})

test('keyboard playthrough including pause and resuming sprint at the photo shop',t=>{
  const {advance,controls,key,player}=street(t)
  const mission=new Mission()
  let time=0
  function go(code,seconds) {
    if(code)key(code,true)
    for(let i=0;i<Math.round(seconds*60);i++) {
      controls.update(1/60)
      advance(time+=1/60,player)
      mission.tick(1/60)
    }
    if(code)key(code,false)
  }
  key('ShiftLeft',true)
  go('KeyW',3.25)
  go('KeyA',.75)
  go(null,.25)
  assert.ok(mission.interact(player))
  controls.setActive(false)
  key('ShiftLeft',false)
  controls.setActive(true)
  key('ShiftLeft',true)
  go('KeyD',2)
  go('KeyW',7.75)
  go(null,.25)
  assert.ok(mission.interact(player),JSON.stringify(player))
  assert.equal(mission.stage,'won')
})
