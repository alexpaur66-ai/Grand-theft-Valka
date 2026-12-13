import test from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera, Raycaster, Scene, Vector3 } from 'three'
import { Batch } from '../src/landscape.js'
import { arboretum } from '../src/lindens.js'
import { buildPavilion } from '../src/pavilion.js'
import { centerX, centerZ, pavilionSteps } from '../src/park-walk.js'
import { buildRiver } from '../src/river.js'
import { bendNorth, bendSouth } from '../src/backdrop.js'
import { bank, level, quay } from '../src/quay.js'

// Only the paint operations are mocked. These tests use the exact game
// geometry, draw-index updates and animation uniforms, without a WebGL context.
function paintSurface(t) {
  const gradient=()=>({addColorStop(){}})
  const canvas=()=>{
    const surface={getContext:()=>context}
    const context={
      canvas:surface,save(){},restore(){},translate(){},rotate(){},scale(){},
      fillRect(){},strokeRect(){},fillText(){},beginPath(){},closePath(){},
      arc(){},ellipse(){},rect(){},clip(){},moveTo(){},lineTo(){},bezierCurveTo(){},
      quadraticCurveTo(){},stroke(){},fill(){},drawImage(){},
      getImageData:(x,y,w,h)=>({data:new Uint8ClampedArray(w*h*4)}),
      createRadialGradient:gradient,createLinearGradient:gradient
    }
    return surface
  }
  globalThis.document={createElement:canvas}
  globalThis.Path2D=class {moveTo(){}lineTo(){}bezierCurveTo(){}}
  t.after(()=>{
    delete globalThis.document
    delete globalThis.Path2D
  })
}

test('the actual stage and all four stair approaches follow the walking surface',t=>{
  paintSurface(t)
  const scene=new Scene()
  const glow=buildPavilion(scene,new Batch(),new Batch(),{value:0})
  scene.updateMatrixWorld()
  const ray=new Raycaster()
  for(const [dx,dz] of [[1,0],[0,1],[-1,0],[0,-1]]) {
    for(const [i,step] of pavilionSteps.entries()) {
      const inner=pavilionSteps[i+1]?.radius??0
      const r=(step.radius+inner)*.5*Math.cos(Math.PI/12)
      ray.set(new Vector3(centerX+dx*r,3.8,centerZ+dz*r),new Vector3(0,-1,0))
      const [hit]=ray.intersectObjects(scene.children)
      assert.ok(hit&&Math.abs(hit.point.y-step.top)<.001,'tread '+(i+1))
    }
  }
  const lamp=scene.getObjectByName('Kampa · lit globes').material
  glow(0)
  const day=lamp.color.r
  glow(1)
  assert.ok(lamp.color.r>day)
})

test('tree detail, culling and restoring a close view retain the original branch indices',t=>{
  paintSurface(t)
  const scene=new Scene()
  const update=arboretum(scene,[{x:0,z:0},{x:8,z:-12}],true)
  const camera=new PerspectiveCamera()
  const {geometry}=scene.getObjectByName('Lindens · canopy')
  const original=geometry.index.array.slice()
  function place(z,look) {
    camera.position.set(0,2,z)
    camera.lookAt(0,2,z+look)
    update(.26,0,camera,'high')
    return Math.min(geometry.drawRange.count,geometry.index.count)
  }
  const near=place(4,-1),middle=place(55,-1),far=place(133,-1)
  assert.ok(near>middle&&middle>far&&far>0)
  assert.equal(place(133,1),0)
  assert.equal(place(4,-1),near)
  assert.deepEqual(geometry.index.array,original)
})

test('the launch, wake and reflections stay aligned through both bridges and the concealed loop',t=>{
  paintSurface(t)
  const scene=new Scene(),camera=new PerspectiveCamera()
  const advance=buildRiver(scene)
  const ferry=scene.getObjectByName('River launch')
  const surface=scene.getObjectByName('Vltava · currents and reflections')
  const {boat,heading,night,clock}=surface.material.uniforms
  assert.equal(surface.position.y,level)
  camera.position.set(bank-1,2,47)
  camera.lookAt(quay,1,47)
  let previous=null,wraps=0
  for(let i=0;i<800;i++) {
    const time=i*.5,light=[0,.47,1][i%3]
    advance(time,light,camera,'medium')
    assert.equal(clock.value,time)
    assert.equal(night.value,light)
    assert.equal(boat.value.x,ferry.position.x)
    assert.equal(boat.value.y,ferry.position.z)
    assert.equal(boat.value.z,ferry.rotation.y)
    // In the wave shader the forward vector must land on the centreline
    // of the propeller wash, even as the launch changes course.
    const forwardX=Math.sin(ferry.rotation.y),forwardZ=Math.cos(ferry.rotation.y)
    const [a,b,c,d]=heading.value
    assert.ok(Math.abs(a*forwardX+c*forwardZ)<1e-6)
    assert.ok(Math.abs(b*forwardX+d*forwardZ-1)<1e-6)
    assert.ok(ferry.position.x>bank&&ferry.position.x<quay)
    assert.ok(Math.abs(ferry.position.y-level)<.061)
    if(previous!==null&&previous>ferry.position.z) {
      assert.ok(previous>bendSouth+7&&ferry.position.z<bendNorth-7)
      wraps++
    }
    previous=ferry.position.z
  }
  assert.ok(wraps>=2)
})

test('the embankment keeps nearby lamps, culls behind the viewer and restores a photo after turning',t=>{
  paintSurface(t)
  const scene=new Scene(),camera=new PerspectiveCamera(43,16/9,.065,430)
  const advance=buildRiver(scene)
  const rail=scene.getObjectByName('Riverfront · ironwork and candelabra')
  const {geometry}=rail
  const all=geometry.index.count
  function view(x,z,target) {
    camera.position.set(x,1.84,z)
    camera.lookAt(target,1.84,z)
    advance(1,1,camera,'high')
    return geometry.index.array.slice(0,Math.min(all,geometry.drawRange.count))
  }
  // This post is at the first bridge tripod, beside the camera.
  const close=view(bank-1.1,-37.4,quay)
  const positions=geometry.attributes.position
  assert.ok(rail.visible&&close.length>0&&close.length<all*.2)
  assert.ok(close.some(i=>Math.abs(positions.getZ(i)+38)<.3&&positions.getY(i)>1.05))
  view(bank-100,-37.4,0)
  assert.equal(rail.visible,false)
  camera.fov=65
  camera.updateProjectionMatrix()
  const wide=view(bank-202,51,quay)
  assert.ok(rail.visible&&wide.length>all*.9)
  camera.fov=43
  camera.updateProjectionMatrix()
  assert.deepEqual(view(bank-1.1,-37.4,quay),close)
})
