import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import { clipDetail } from '../src/detail.js'

function hunk(){
  const scene=new T.Scene(),lens=new T.PerspectiveCamera(60,1,.1,65)
  const sun=new T.DirectionalLight()
  const origin=new T.Group()
  const blocks=new T.InstancedMesh(new T.BoxGeometry(),new T.MeshBasicMaterial(),6)
  blocks.castShadow=true
  blocks.userData.streetDetail=true
  const offsets=[-15,-10,-5,5,10,15]
  for(const [i,x] of offsets.entries()){
    blocks.setMatrixAt(i,new T.Matrix4().makeTranslation(x,0,0))
    blocks.setColorAt(i,new T.Color(i/10,.6,.7))
  }
  origin.position.x=2
  origin.add(blocks)
  sun.position.set(0,20,20)
  Object.assign(sun.shadow.camera,{left:-25,right:25,top:25,bottom:-25})
  sun.shadow.camera.updateProjectionMatrix()
  sun.castShadow=true
  scene.add(origin,lens,sun,sun.target)
  clipDetail(scene,lens,sun,()=> 'high')
  const map=()=>{
    const indices=[]
    for(let i=0;i<blocks.count;i++){
      const index=Math.round(blocks.instanceColor.getX(i)*10)
      const m=new T.Matrix4()
      blocks.getMatrixAt(i,m)
      assert.equal(m.elements[12],offsets[index],'matrix and tint stay together')
      indices.push(index)
    }
    return indices
  }
  const draw=(direction,other=false,shadow=false)=>{
    sun.shadow.needsUpdate=shadow
    const cam=other?lens.clone():lens
    cam.lookAt(...direction)
    cam.updateMatrixWorld()
    scene.onBeforeRender({domElement:{height:700}},scene,cam,null)
    return map()
  }
  return {draw,blocks}
}

test('static street batches stay intact across opposing lenses, empty and shadow passes',()=>{
  const {draw,blocks}=hunk()
  assert.deepEqual(draw([-1,0,0]),[0,1,2])
  const unchanged=blocks.instanceMatrix.version
  assert.deepEqual(draw([-1,0,0]),[0,1,2])
  assert.equal(unchanged,blocks.instanceMatrix.version)
  assert.deepEqual(draw([1,0,0],true),[3,4,5])
  assert.deepEqual(draw([0,0,1]),[])
  assert.deepEqual(draw([1,0,0],false,true),[0,1,2,3,4,5])
  assert.deepEqual(draw([-1,0,0],true,true),[0,1,2])
  assert.deepEqual(draw([1,0,0]),[3,4,5])
})
