import test from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera } from 'three'
import { createControls } from '../src/controls.js'
import { walls, roadLimits, inBox } from '../src/city.js'
import {
  parkHeight, parkBarriers, parkSides, parkTrees, parkLamps, parkBenches, pavilionPosts
} from '../src/park-walk.js'

const solids = [...walls,...parkBarriers()]
const center = { x:159, z:146 }
function blocked({x,z}) {
  return solids.some(b=>{
    const dx=Math.max(0,Math.abs(b.x-x)-b.hx)
    const dz=Math.max(0,Math.abs(b.z-z)-b.hz)
    return dx*dx+dz*dz < .29**2
  })
}

test('each gate opens onto a clear gravel walk and eight shallow steps to the stage',()=>{
  assert.equal(parkSides.length,4)
  assert.equal(parkHeight(center),1.54)
  assert.ok(roadLimits.some(b=>inBox(center,b)), 'Cars must stay outside the park')
  for(const {at} of parkSides) {
    assert.equal(parkHeight(at(0,-1)),null)
    assert.equal(parkHeight(at(0,1)),.16)
    const entry=at(0)
    const distance=Math.hypot(entry.x-center.x,entry.z-center.z)
    for(const lane of [-1,0,1]) {
      let last=.16,steps=0
      for(let d=-1;d<distance;d+=.08) {
        const point=at(lane,d)
        assert.ok(!blocked(point),'Blocked approach at '+JSON.stringify(point))
        const h=parkHeight(point)??.16
        assert.ok(h>=last && h-last<.18)
        if(h>last)steps++
        last=h
      }
      assert.equal(steps,8)
      assert.equal(last,1.54)
    }
  }
})

test('the entire rounded promenade clears park furniture and tree trunks',()=>{
  for(const sx of [-1,1]) for(const sz of [-1,1]) {
    function clear(u,v) {
      const point={x:center.x+sx*u,z:center.z+sz*v}
      assert.equal(parkHeight(point),.16)
      assert.ok(!blocked(point),'Blocked promenade at '+JSON.stringify(point))
    }
    for(const lane of [-.55,0,.55]) {
      for(let v=0;v<=36;v+=.1) clear(33+lane,v)
      for(let u=0;u<=21;u+=.1) clear(u,48+lane)
      for(let a=0;a<Math.PI/2;a+=.01)
        clear(21+(12+lane)*Math.cos(a),36+(12+lane)*Math.sin(a))
    }
  }
})

test('barriers cover both gate leaves, the perimeter, benches, lamps, trees and rail spans',()=>{
  for(const {at,half,leaves} of parkSides) {
    assert.equal(leaves.length,2)
    for(const {side,hinge,tip} of leaves) {
      for(let s=3;s<=half;s+=.07) assert.ok(blocked(at(side*s)))
      for(let f=0;f<=1;f+=.05) {
        assert.ok(blocked({x:hinge.x+(tip.x-hinge.x)*f,z:hinge.z+(tip.z-hinge.z)*f}))
      }
    }
  }
  assert.ok(parkTrees.length && parkLamps.length && parkBenches.length)
  for(const p of [...parkTrees,...parkLamps,...parkBenches,...pavilionPosts]) assert.ok(blocked(p))
  for(let i=0;i<12;i++) {
    const a=pavilionPosts[i], b=pavilionPosts[(i+1)%12]
    for(let f=.2;f<=.8;f+=.05) {
      const point={x:a.x+(b.x-a.x)*f,z:a.z+(b.z-a.z)*f}
      assert.equal(blocked(point),i%3!==2)
    }
  }
})

test('sprint controls can cross the pavilion in both directions but stop at a closed fence',t=>{
  globalThis.window=new EventTarget()
  globalThis.document={createElement:()=>({style:{},append(){}})}
  t.after(()=>{delete globalThis.window;delete globalThis.document})
  const camera=new PerspectiveCamera()
  const canvas=Object.assign(new EventTarget(),{style:{}})
  const controls=createControls(camera,canvas,solids,{district:true,unlockAudio(){}})
  function sprint(from,heading,distance) {
    controls.startWalking(from,heading)
    for(const code of ['KeyW','ShiftLeft'])window.dispatchEvent(Object.assign(new Event('keydown'),{code}))
    for(let i=0;i<Math.ceil(distance/1.65);i++) controls.update(.25)
    return camera.position
  }
  for(const {at,yaw} of parkSides) {
    const start=at(0,-1)
    const width=Math.hypot(start.x-center.x,start.z-center.z)*2
    const stage=sprint(start,-yaw,width/2)
    assert.equal(parkHeight(stage),1.54)
    assert.ok(Math.abs(stage.y-3.21)<.025)
    const end=sprint(start,-yaw,width)
    assert.ok(Math.hypot(end.x-start.x,end.z-start.z)>width-.6)
    assert.equal(parkHeight(end),null)
    assert.ok(Math.abs(end.y-1.82)<.025)
    const fence=sprint(at(12,-1),-yaw,5)
    assert.equal(parkHeight(fence),null)
  }
})
