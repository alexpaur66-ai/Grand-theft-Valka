import * as T from 'three'
import { fittings } from './workshop/kit.js'
import { finishes } from './workshop/finishes.js'
import { buildHall } from './workshop/hall.js'
import { storeRoom } from './workshop/equipment.js'
import { serviceDetails } from './workshop/service.js'
import { reception } from './workshop/office.js'
import { machines } from './workshop/machinery.js'
import { lightField, lightSurfaces } from './workshop/light-field.js'
import { workshopFloor } from './workshop/floor.js'

function practicals(scene, group) {
  const sun=new T.DirectionalLight(0xffd69f,2.78)
  sun.position.set(-29,11.38,-7.12)
  sun.target.position.set(0,.52,0)
  sun.castShadow=true
  sun.shadow.mapSize.set(2048,2048)
  // The car, lights and room stay still while the inspection camera moves.
  sun.shadow.autoUpdate=false
  sun.shadow.needsUpdate=true
  Object.assign(sun.shadow.camera,{left:-16,right:16,top:12,bottom:-11,near:1,far:62})
  sun.shadow.bias=-.00019
  sun.shadow.normalBias=.018
  scene.userData.workshopSun=sun
  const ambient=new T.HemisphereLight(0xb6cff2,0x948474,1.1)
  const fill=new T.DirectionalLight(0xc0e4ff,.688)
  fill.position.set(4,8,-3)
  const rim=new T.PointLight(0xffd5a5,65,11.5,2)
  rim.position.set(2.4,4.35,4.9)
  const officeLight=new T.PointLight(0xffd099,11.4,4.9,2)
  group.add(sun,sun.target,ambient,fill,rim,officeLight)
  return officeLight
}

function reflections(scene, group, {mesh,uniforms}) {
  const {shadow}=scene.userData.workshopSun
  const mirror=new T.PerspectiveCamera()
  const view=new T.Vector3(), up=new T.Vector3(0,1,0)
  let probe, target, previousCar

  function capture(renderer, settings) {
    // Capture static indoor lighting once, leaving the GT out of its own
    // reflection. The car shader expects radiance in a raw mipmapped cube.
    const cube=new T.WebGLCubeRenderTarget(256,{
      ...settings,
      // RGBA8 also keeps all cube mip levels filterable on software WebGL.
      type:T.UnsignedByteType
    })
    const camera=new T.CubeCamera(.08,64,cube)
    camera.position.set(0,1.19,0)
    const excluded=scene.children.filter(o=>o!==group&&o.visible&&!o.isLight)
    try {
      for(const o of excluded) o.visible=false
      renderer.shadowMap.needsUpdate=shadow.needsUpdate=true
      camera.update(renderer,scene)
    } finally {
      for(const o of excluded) o.visible=true
    }
    probe=cube
    scene.userData.workshopCube=cube.texture
  }

  return function prepare(renderer,camera,quality,time,coupe) {
    if(probe&&!renderer.properties.has(probe)){
      // The canvas came back after a GPU reset. Its render targets did not.
      probe=previousCar=null
      shadow.needsUpdate=true
    }
    const reflect=quality==='high'
    uniforms.reflectReady.value=reflect ? 1 : 0
    if(probe && previousCar===coupe && !reflect) return
    const saved=renderer.getRenderTarget()
    const face=renderer.getActiveCubeFace(), mip=renderer.getActiveMipmapLevel()
    const {autoUpdate,needsUpdate}=renderer.shadowMap
    const refreshShadow=shadow.needsUpdate || !probe || coupe!==previousCar
    const xr=renderer.xr.enabled, clear=renderer.autoClear
    const floorVisible=mesh.visible
    try {
      renderer.xr.enabled=false
      renderer.autoClear=true
      renderer.shadowMap.autoUpdate=false
      const settings={
        type:renderer.extensions.has('EXT_color_buffer_float') ? T.HalfFloatType : T.UnsignedByteType,
        generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter
      }
      if(!probe) {
        uniforms.reflectReady.value=0
        capture(renderer,settings)
      }
      if(coupe && coupe!==previousCar) {
        coupe.setStudio(probe.texture)
        previousCar=coupe
      }
      if(!reflect) return
      target??=new T.WebGLRenderTarget(576,324,settings)
      uniforms.floorReflection.value=target.texture
      uniforms.reflectReady.value=1
      // The orbit uses setViewOffset to leave room for the controls. Keep the
      // same off-axis projection and mirror the vertical camera basis.
      camera.updateMatrixWorld()
      camera.getWorldPosition(mirror.position).reflect(up)
      camera.getWorldDirection(view).reflect(up).add(mirror.position)
      mirror.up.setFromMatrixColumn(camera.matrixWorld,1).reflect(up).negate()
      mirror.lookAt(view)
      mirror.projectionMatrix.copy(camera.projectionMatrix)
      mirror.projectionMatrixInverse.copy(camera.projectionMatrixInverse)
      mirror.layers.mask=camera.layers.mask
      mirror.updateMatrixWorld()
      uniforms.reflectionVP.value.multiplyMatrices(mirror.projectionMatrix,mirror.matrixWorldInverse)
      mesh.visible=false
      renderer.shadowMap.needsUpdate=shadow.needsUpdate=refreshShadow
      renderer.setRenderTarget(target)
      renderer.render(scene,mirror)
    } finally {
      mesh.visible=floorVisible
      renderer.setRenderTarget(saved,face,mip)
      renderer.shadowMap.autoUpdate=autoUpdate
      renderer.shadowMap.needsUpdate=needsUpdate
      // The mirror uses a simpler GT. Cache only the main view's full shadow.
      shadow.needsUpdate=refreshShadow
      renderer.xr.enabled=xr
      renderer.autoClear=clear
    }
  }
}

export function buildWorkshop(scene) {
  const group=new T.Group()
  group.name='Autoopravna · Praha'
  scene.add(group)
  scene.background=new T.Color(0x768996)
  scene.fog=new T.FogExp2(0x839296,.014)
  const office=practicals(scene, group)
  const floor=workshopFloor(group)
  const {tiles,materials}=finishes()
  const world=fittings(tiles,materials)
  const walls=buildHall(world)
  storeRoom(walls)
  office.position.set(...reception(walls.east))
  machines(world,walls)
  serviceDetails(walls)
  world.finish(group)
  lightSurfaces(group,lightField())
  return reflections(scene,group,floor)
}
