import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import { buildCoupe } from '../src/coupe.js'
import { buildCockpit } from '../src/cockpit.js'
import { buildTransit } from '../src/transit.js'
import { trafficFactory } from '../src/traffic-models.js'
import { vehicleSky } from '../src/vehicle-finish.js'
import { liveries } from '../src/liveries.js'
import { bladeAngle } from '../src/windscreen.js'
import { createStillReflection } from '../src/still-reflection.js'

// Exercise the actual geometries, animation and renderer state. Canvas
// painting and pixel output are checked separately in a WebGL browser.
function setup(t){
  const paint={
    fillRect(){},strokeRect(){},fillText(){},beginPath(){},arc(){},fill(){},
    createRadialGradient(){return {addColorStop(){}}},createLinearGradient(){return {addColorStop(){}}},
    createImageData(w,h){return {data:new Uint8ClampedArray(w*h*4)}},putImageData(){},
    save(){},translate(){},rotate(){},moveTo(){},lineTo(){},stroke(){},restore(){}
  }
  const original=globalThis.document
  globalThis.document={createElement:()=>({getContext:()=>paint})}
  t.after(()=>{
    if(original===undefined)delete globalThis.document
    else globalThis.document=original
  })
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(60,16/9,.05,480)
  scene.add(camera)
  const car={active:true,x:3,z:2,heading:0,steer:.22,speed:14,brake:false,rpm:3370,gear:3}
  return {scene,camera,car}
}

function count(model,shadow=false){
  let triangles=0
  model.traverseVisible(o=>{
    if(!o.isMesh||shadow&&!o.castShadow)return
    const n=o.geometry.index?.count||o.geometry.attributes.position.count
    triangles+=n/3*(o.count||1)
  })
  return triangles
}

function inspect(model){
  model.traverse(o=>{
    if(!o.isMesh)return
    const p=o.geometry.attributes.position
    assert.ok(p.count>0)
    assert.ok(p.array.every(Number.isFinite),o.name)
    if(o.geometry.index)assert.ok(o.geometry.index.array.every(i=>i<p.count),o.name)
  })
}

test('the GT lights, front steering and driver follow the physical vehicle',t=>{
  const {scene,car}=setup(t)
  const coupe=buildCoupe(scene,[{lamp:4,x:4,z:3}])
  const part=name=>coupe.root.getObjectByName(name)
  assert.equal(part('Driver').visible,false)
  coupe.setWeather(2)
  coupe.update(1/60,car,.16)
  const paint=part('paint').material
  const right=part('Front right wheel'),left=part('Front left wheel')
  assert.equal(part('Driver').visible,true)
  assert.ok(paint.userData.warmth>0)
  assert.equal(paint.userData.signal,1)
  assert.ok(right.rotation.y<left.rotation.y&&left.rotation.y<0)
  assert.ok(right.getObjectByName('Wheel rotation').rotation.x>left.getObjectByName('Wheel rotation').rotation.x)
  assert.ok(Math.abs(right.getObjectByName('Brake caliper').rotation.x)<1e-8)
  const shader={uniforms:{},vertexShader:'',fragmentShader:''}
  part('Light clusters').material.onBeforeCompile(shader)
  car.brake=car.reversing=true
  coupe.update(1/60,car,.21)
  assert.deepEqual(shader.uniforms.lighting.value.toArray(),[1,1,1,1])
  assert.equal(shader.uniforms.indicator.value,0)
  car.active=false
  coupe.update(1/60,car,.25)
  assert.equal(part('Driver').visible,false)
  assert.equal(shader.uniforms.lighting.value.x,0)
  inspect(coupe.root)
})

test('workshop reflections cover the unlockable paints and reuse uniform objects after switching back',t=>{
  const {scene}=setup(t)
  const coupe=buildCoupe(scene),texture=new T.CubeTexture()
  const paint=coupe.root.getObjectByName('paint').material
  const streetKey=paint.customProgramCacheKey()
  coupe.setStudio(texture)
  assert.notEqual(paint.customProgramCacheKey(),streetKey)
  for(const [name,kit] of Object.entries(liveries)){
    coupe.setColor(kit.color,name)
    assert.equal(paint.userData.edition,name)
    const visible=[]
    coupe.root.traverseVisible(o=>{if(o.name==='Coach lines')visible.push(o)})
    assert.equal(visible.length,1)
    assert.ok(visible[0].userData.cosmetic)
    for(const material of [paint,visible[0].material]){
      const shader={uniforms:{},vertexShader:'',fragmentShader:''}
      material.onBeforeCompile(shader)
      assert.equal(shader.uniforms.workshop.value,texture)
    }
  }
  coupe.setStudio(null)
  assert.equal(paint.customProgramCacheKey(),streetKey)
  const street={uniforms:{},vertexShader:'',fragmentShader:''}
  paint.onBeforeCompile(street)
  assert.equal(street.uniforms.workshop.value,null)
  assert.doesNotMatch(street.fragmentShader,/#define VEHICLE_STUDIO/)
  // Three reuses this uniform object when the studio variant is requested
  // again. Omitting it here aliases a cube and 2D sampler on texture unit 0.
  texture.userData.streetCentre=new T.Vector3(3.2,1.16,39)
  coupe.setStudio(texture)
  assert.equal(street.uniforms.workshop.value,texture)
  assert.deepEqual(street.uniforms.streetCentre.value,texture.userData.streetCentre)
  coupe.setStudio(null)
  assert.equal(street.uniforms.workshop.value,null)
  assert.deepEqual(street.uniforms.streetCentre.value,new T.Vector3())
})

test('orbit reflections cache six views per sky and restore the GT and render state after leaving or failing',t=>{
  const {scene}=setup(t)
  const coupe=buildCoupe(scene)
  const paint=coupe.root.getObjectByName('paint').material
  const streetKey=paint.customProgramCacheKey()
  const output={}
  let target=output,passes=0
  const renderer={
    coordinateSystem:T.WebGLCoordinateSystem,
    getRenderTarget:()=>target,getActiveCubeFace:()=>0,getActiveMipmapLevel:()=>0,
    setRenderTarget:value=>{target=value},xr:{enabled:true},
    shadowMap:{autoUpdate:true,needsUpdate:true},
    render(s,cam){
      assert.ok(cam.userData.vehicleReflection)
      assert.equal(s,scene)
      assert.equal(coupe.root.visible,false)
      assert.equal(renderer.shadowMap.autoUpdate,false)
      passes++
    }
  }
  const still=createStillReflection(scene,renderer,coupe)
  still.sample(0)
  assert.notEqual(paint.customProgramCacheKey(),streetKey)
  still.sample(0)
  assert.equal(passes,6)
  still.clear()
  assert.equal(paint.customProgramCacheKey(),streetKey)
  still.sample(0)
  still.sample(2)
  assert.equal(passes,18)
  renderer.render=()=>{throw Error('Render interrupted')}
  assert.throws(()=>still.sample(1),/Render interrupted/)
  assert.equal(paint.customProgramCacheKey(),streetKey)
  assert.ok(coupe.root.visible)
  assert.ok(renderer.xr.enabled)
  assert.deepEqual(renderer.shadowMap,{autoUpdate:true,needsUpdate:true})
  assert.equal(target,output)
})

test('cockpit sweep and wet glass stay in step with the exterior, including pause',t=>{
  const {scene,camera,car}=setup(t)
  const coupe=buildCoupe(scene)
  const cockpit=buildCockpit(scene,camera)
  const exterior=coupe.root.getObjectByName('Windscreen blades').geometry.attributes.position
  const parked=exterior.array.slice()
  const rain=camera.getObjectByName('Rain on the windscreen')
  const blade=camera.getObjectByName('Wiper')
  coupe.setWeather(2)
  coupe.update(.1,car,.78125)
  cockpit(true,car,2,.78125)
  assert.notDeepEqual(exterior.array,parked)
  assert.equal(blade.rotation.z,bladeAngle(.78125))
  assert.equal(rain.material.uniforms.seconds.value,.78125)
  assert.equal(rain.visible,true)
  const version=exterior.version
  coupe.update(0,car,.78125)
  cockpit(true,car,2,.78125)
  assert.equal(exterior.version,version)
  assert.ok(Math.abs(bladeAngle(1.87))<1e-8)
  coupe.setWeather(0)
  cockpit(true,car,0,.78125)
  assert.equal(rain.visible,false)
  assert.equal(blade.rotation.z,0)
  assert.deepEqual(exterior.array,parked)
  assert.ok(camera.layers.isEnabled(2))
  cockpit(false,car)
  assert.ok(!camera.layers.isEnabled(2))
})

test('the High rear camera recovers from context loss and restores the normal pass on failure',t=>{
  const {scene,camera,car}=setup(t)
  const cockpit=buildCockpit(scene,camera)
  const normal={}
  let target=normal,mirrorTarget,calls=0
  const renderer={
    extensions:{has:()=>false},
    properties:new WeakSet(),
    shadowMap:{autoUpdate:true,needsUpdate:true},
    getRenderTarget:()=>target,
    setRenderTarget(newTarget){
      this.properties.add(newTarget)
      target=newTarget
    },
    render(world,mirror){
      assert.equal(world,scene)
      assert.equal(mirror.layers.isEnabled(2),false)
      assert.ok(mirror.getWorldDirection(new T.Vector3()).z>.99)
      assert.ok(mirror.userData.vehicleReflection)
      assert.equal(this.shadowMap.autoUpdate,false)
      assert.equal(this.shadowMap.needsUpdate,false)
      assert.notEqual(target,normal)
      mirrorTarget=target
      calls++
    }
  }
  function frame(time,level){cockpit.rearView(renderer,scene,car,time,level)}
  frame(.9,'High')
  cockpit(true,car,0,1)
  frame(1,'Low')
  frame(1,'Medium')
  assert.equal(calls,0)
  frame(1,'High')
  frame(1,'High')
  frame(1.016,'High')
  assert.equal(calls,1)
  assert.ok(renderer.properties.has(mirrorTarget))
  // Context restoration rebuilds Three's GPU resources, while the mirror
  // and the paused simulation clock are unchanged. Repaint exactly once.
  renderer.properties=new WeakSet()
  frame(1.016,'High')
  assert.equal(calls,2)
  assert.ok(renderer.properties.has(mirrorTarget))
  frame(1.016,'High')
  frame(1.032,'High')
  assert.equal(calls,2)
  assert.equal(target,normal)
  assert.deepEqual(renderer.shadowMap,{autoUpdate:true,needsUpdate:true})
  renderer.render=()=>{throw new Error('test interruption')}
  assert.throws(()=>frame(1.5,'high'),/test interruption/)
  assert.equal(target,normal)
  assert.deepEqual(renderer.shadowMap,{autoUpdate:true,needsUpdate:true})
})

test('folding doors open inside the collision box and latch before line 22 moves',t=>{
  const {scene}=setup(t),solids=[]
  const advance=buildTransit(scene,solids)
  const tram=solids.at(-1),doors=scene.getObjectByName('Folding tram doors')
  assert.equal(tram.dwell,10)
  const closed=doors.instanceMatrix.array.slice()
  doors.geometry.computeBoundingBox()
  const matrix=new T.Matrix4(),bounds=new T.Box3()
  for(let i=0;i<80;i++){
    advance(i/8)
    for(let j=0;j<doors.count;j++){
      doors.getMatrixAt(j,matrix)
      bounds.copy(doors.geometry.boundingBox).applyMatrix4(matrix)
      assert.ok(bounds.max.x<=tram.hx&&bounds.min.x>=-tram.hx)
    }
    if(i===18){
      assert.equal(tram.speed,0)
      assert.notDeepEqual(doors.instanceMatrix.array,closed)
    }
    if(tram.dwell<1)assert.deepEqual(doors.instanceMatrix.array,closed)
  }
  advance(10)
  advance(10.2)
  assert.equal(tram.dwell,0)
  assert.ok(tram.speed>0&&tram.z>-1)
})

test('parked cars, the fleet, tram and GT use light geometry for distant and reflected views',t=>{
  const {scene,camera}=setup(t)
  buildTransit(scene,[])
  const traffic=trafficFactory()
  for(let i=0;i<8;i++){
    const {mesh,animate}=traffic(i,i%2?1:-1)
    animate(7,.052,true,true)
    scene.add(mesh)
  }
  const coupe=buildCoupe(scene)
  coupe.setQuality('high')
  const models=scene.children.filter(o=>o.isLOD)
  assert.equal(models.length,15)
  for(const model of models){
    inspect(model)
    model.updateMatrixWorld()
    const sample=(height,distance)=>{
      camera.position.copy(model.position).add(new T.Vector3(0,height,distance))
      camera.updateMatrixWorld()
      model.update(camera)
      return count(model)
    }
    const full=sample(1.1,3)
    assert.ok(count(model,true)<full*.3)
    const distant=sample(1.1,105)
    assert.ok(distant<full*.13)
    assert.equal(sample(-1.1,3),distant)
    assert.equal(sample(1.1,3),full)
    camera.userData.vehicleReflection=true
    assert.equal(sample(1.1,3),distant)
    camera.userData.vehicleReflection=false
  }
  const car=models.find(o=>o.name==='Parked saloon')
  const high=car.levels[1].distance
  coupe.setQuality('low')
  assert.ok(car.levels[1].distance<high)
})

test('the distant fleet keeps the same lettering and lamp state in one draw per car',t=>{
  const {scene}=setup(t)
  const create=trafficFactory()
  for(let index=0;index<8;index++){
    const side=index%2?1:-1
    const {mesh,animate}=create(index,side)
    scene.add(mesh)
    const [near,far]=mesh.levels.map(level=>level.object)
    assert.ok(far.isMesh&&!far.children.length&&!Array.isArray(far.material))
    assert.ok(far.geometry.index.count/3<=550)
    const shader={uniforms:{},vertexShader:'#include <project_vertex>',fragmentShader:'#include <opaque_fragment>'}
    far.material.onBeforeCompile(shader)
    const {fleetLights,fleetInk,fleetType,vehicleLight,fleetRoll}=shader.uniforms
    assert.equal(fleetLights.value,near.getObjectByName('Running lights').material.uniforms.lamps.value)
    assert.equal(fleetType.value.x,side)
    assert.ok(near.children.some(obj=>obj.material?.map===fleetInk.value))
    vehicleSky(scene,2,'high')
    animate(4,.15,true,true)
    assert.deepEqual(fleetLights.value.toArray(),[1,1,1,1])
    assert.deepEqual(vehicleLight.value.toArray(),[1,0,1])
    assert.notDeepEqual(fleetRoll.value.toArray(),[1,0])
    vehicleSky(scene,0,'low')
    animate(0,0,false,false)
    assert.deepEqual(fleetLights.value.toArray(),[0,1,0,0])
    assert.deepEqual(vehicleLight.value.toArray(),[0,0,0])
    assert.deepEqual(fleetRoll.value.toArray(),[1,0])
  }
})
