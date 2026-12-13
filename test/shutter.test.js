import {test} from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera, Vector3 } from 'three'
import { createShutter } from '../src/shutter.js'
import { preferences } from '../src/storage.js'

test('each image projects scenery into the exact preceding camera with a fixed exposure time',()=>{
  for(const hz of [25,30,60,120]){
    const camera=new PerspectiveCamera(55,16/9,.05,250)
    const scene={},film=createShutter()
    const lamp=new Vector3(3,2,-15)
    camera.position.set(2,1,2)
    camera.lookAt(2.1,1,-6)
    camera.updateMatrixWorld(true)
    assert.equal(film.sample(scene,camera,0,20,true),0)
    const before=lamp.clone().project(camera)
    camera.position.z-=20/hz
    camera.rotateY(.031)
    camera.updateMatrixWorld(true)
    const bias=film.sample(scene,camera,1/hz,20,true)
    assert.equal(bias,Math.min(.0125*hz,1))
    const reconstructed=lamp.applyMatrix4(camera.matrixWorldInverse).applyMatrix4(film.toPrevious)
    assert.ok(before.distanceTo(reconstructed)<1e-8)
  }
})

test('shutter skips a cut, pause, camera change, low speed, stationary shot and every shot when disabled',()=>{
  const camera=new PerspectiveCamera(),scene={},other={}
  const {sample}=createShutter()
  function move(t,speed=21,active=true,set=scene){
    camera.position.z-=.22
    camera.updateMatrixWorld(true)
    return sample(set,camera,t/60,speed,active)
  }
  assert.equal(move(0),0)
  assert.ok(move(1)>0)
  assert.equal(move(2,21,false),0)
  assert.equal(move(3),0)
  assert.equal(move(4,0),0)
  assert.equal(move(4),0)
  assert.equal(move(5,4),0)
  assert.ok(move(6,-12)>0)
  assert.equal(move(21),0)
  camera.position.x=30
  assert.equal(move(22),0)
  camera.rotateY(.43)
  assert.equal(move(23),0)
  assert.equal(move(24,21,true,other),0)
  assert.ok(move(25,21,true,other)>0)
})

test('players can override the default chosen from their reduced motion setting',t=>{
  globalThis.matchMedia=()=>({matches:true})
  t.after(()=>delete globalThis.matchMedia)
  assert.equal(preferences({}).motion,false)
  assert.equal(preferences({motion:true}).motion,true)
  globalThis.matchMedia=()=>({matches:false})
  assert.equal(preferences({}).motion,true)
  assert.equal(preferences({motion:false}).motion,false)
})
