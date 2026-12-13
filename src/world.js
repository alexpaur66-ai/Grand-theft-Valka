import { clipDetail } from './detail.js'
import { createTyreEffects } from './tyres.js'
import { createWeather } from './weather.js'
import { createStillReflection } from './still-reflection.js'
import { density } from './resolution.js'
import { buildBoulevard } from './boulevard.js'
import { buildCoupe } from './coupe.js'
import { buildDistrict } from './district.js'
import { buildRoads } from './roads.js'
import { buildPark, buildAvenueTrees } from './park.js'
import { buildTraffic } from './traffic.js'
import { buildRiver } from './river.js'
import { footprint } from './driving.js'
import { finishShop } from './materials'
import { buildStreet } from './street'
import { buildGardens } from './gardens'
import { buildSkyline } from './skyline'
import * as T from 'three'
import { buildPaving } from './paving'
import { buildFacades } from './facades'
import { buildPeople } from './people'
import { buildTransit } from './transit'
import { createPost } from './post.js'
import { createSky } from './sky.js'

// Consumers that render a single scene can build synchronously. The game
// yields between the same construction stages so the browser can paint.
export function createWorld(canvas) {
  const stages=assembleWorld(canvas)
  let next
  do next=stages.next()
  while(!next.done)
  return next.value
}

export function* assembleWorld(canvas) {
  yield ['Sky and lighting',.07]
  const renderer=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance'})
  renderer.info.autoReset=false
  renderer.toneMapping=T.ACESFilmicToneMapping
  renderer.toneMappingExposure=1.05
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFSoftShadowMap
  const post=createPost(renderer)
  const scene=new T.Scene()
  const camera=new T.PerspectiveCamera(64,1,.065,430)
  camera.rotation.order='YXZ'
  camera.position.set(-2.2,1.67,38)
  camera.rotation.x=.075
  let quality='high',cinematic=true,scale=1
  function updateBuffer(){
    const ratio=density(quality,innerWidth,innerHeight,devicePixelRatio,scale)
    renderer.setDrawingBufferSize(innerWidth,innerHeight,ratio)
  }
  function setScale(value){
    if(scale===value)return
    scale=value
    // Changing the pixel budget must not reset the lens or its projection.
    updateBuffer()
  }
  function resize(){
    camera.aspect=innerWidth/innerHeight
    camera.fov=camera.aspect<1?80:64
    camera.updateProjectionMatrix()
    updateBuffer()
  }
  resize()
  window.addEventListener('resize',resize)
  const dome=createSky(scene)
  scene.fog=new T.FogExp2(0xffe2c6,.0048)
  const sun=new T.DirectionalLight(0xffdda6,2.45)
  const hemi=new T.HemisphereLight(0xfff8f1,0xd6b7a5,1.65)
  const axis=dome.direction.clone().multiplyScalar(134)
  sun.position.copy(axis)
  sun.shadow.mapSize.set(2048,2048)
  Object.assign(sun.shadow.camera,{left:-47,right:47,top:48,bottom:-48,near:1,far:258})
  sun.shadow.bias=-.00014
  sun.shadow.normalBias=.027
  sun.castShadow=true
  scene.add(hemi,sun,sun.target)
  const solids=[]
  yield ['Streets and tram lines',.16]
  buildPaving(scene)
  const townLights=buildFacades(scene)
  const {reflect,exhibit}=finishShop(scene)
  const oldTown=scene.getObjectByName('Malá Strana – townhouses')
  const updateTram=buildTransit(scene,solids)
  const tram=solids.at(-1)
  yield ['Malá Strana',.31]
  const crowd=new T.Group()
  scene.add(crowd)
  const walk=buildPeople(crowd)
  buildStreet(scene,solids)
  const gardens=new T.Group()
  scene.add(gardens)
  const gardenLights=buildGardens(gardens,solids)
  const belfry=buildSkyline(scene)
  const trees=buildRoads(scene,solids)
  yield ['Shopfronts',.45]
  const avenueLights=buildDistrict(scene)
  yield ['Kampa and the river',.57]
  const park=new T.Group(),river=new T.Group()
  scene.add(park,river)
  const parkTime=buildPark(park)
  const pedestrians=buildBoulevard(scene)
  const avenueTrees=buildAvenueTrees(scene,trees)
  const ferry=buildRiver(river)
  yield ['Traffic and weather',.68]
  const traffic=buildTraffic(scene,solids)
  const coupe=buildCoupe(scene,solids)
  const still=createStillReflection(scene,renderer,coupe)
  coupe.root.visible=false
  const weather=createWeather(scene,renderer,solids,tram)
  const tracks=createTyreEffects(scene)
  clipDetail(scene,camera,sun,()=>quality)
  const reflectors=new Map(),greenery=new Set()
  scene.traverse(child=>{
    const mat=child.material
    if(mat?.envMap)reflectors.set(mat,mat.envMapIntensity)
    if(mat?.isMeshBasicMaterial&&/crowns|rose gardens|leaf fall/.test(child.name))greenery.add(mat)
  })

  function advance(time,dt,player,car,streetTraffic=true,rival=null){
    const bounds=car?footprint(car):null
    updateTram(time,car?.active?null:player,bounds)
    traffic(dt,car?.active?bounds:player,bounds,streetTraffic)
    if(car)placeCar(time,dt,car,rival,tram)
  }
  function placeCar(time,dt,car,rival,rail){
    coupe.root.visible=true
    coupe.root.position.set(car.x,0,car.z)
    coupe.root.rotation.y=-car.heading
    coupe.update(dt,car,time)
    weather.drive(car,rival,rail)
    tracks.frame(time,dt,car,weather.night>0)
  }
  function playback(frame,dt,cut){
    if(cut)tracks.reset()
    updateTram(frame.time,null,null,frame.tram)
    placeCar(frame.time,dt,frame.car,frame.rival,frame.tram)
  }
  const view=new T.Vector3(),lightCenter=new T.Vector3()
  const lightRight=new T.Vector3(),lightUp=new T.Vector3()
  function lockTexel(vector,width){
    const along=lightCenter.dot(vector)
    lightCenter.addScaledVector(vector,Math.round(along/width)*width-along)
  }
  sun.shadow.autoUpdate=false
  let lastShadow=-Infinity
  function draw(time,player=camera.position,stillKey=null,mirror=null){
    // Reset before the first pass, including frames with a mirror update.
    renderer.info.reset()
    mirror?.()
    const localGlass=stillKey!==null&&quality==='high'&&post.supported
    if(!localGlass)still.clear()
    dome.advance(camera,time)
    const {x,z}=player
    const inOldTown=x<60 && Math.abs(z)<160
    oldTown.visible=inOldTown
    gardens.visible=inOldTown
    crowd.visible=x<64&&Math.abs(z)<129
    park.visible=x>45||z>47
    river.visible=x>35
    if(crowd.visible)walk(time,player,camera,quality,weather.night)
    pedestrians(time,player,camera,quality,weather.night)
    avenueTrees?.(time,weather.night,camera,quality)
    if(park.visible)parkTime(time,weather.night,camera,quality,player)
    if(river.visible)ferry(time,weather.night,camera,quality)
    // Keep the resolution and orientation of the shadow grid fixed to the
    // buildings. Rounding the aim along world X/Z instead gives a very
    // visible ripple on railings, even when the camera travels straight.
    camera.getWorldDirection(view)
    lightCenter.set(x+view.x*13,0,z+view.z*13)
    const interval=quality==='low'?.19:quality==='medium'?1/24:1/60
    if(sun.target.position.distanceToSquared(lightCenter)>9||time<lastShadow||time-lastShadow>=interval-.0001){
      const {camera:frustum,mapSize}=sun.shadow
      lockTexel(lightRight,(frustum.right-frustum.left)/mapSize.x)
      lockTexel(lightUp,(frustum.top-frustum.bottom)/mapSize.y)
      sun.position.copy(lightCenter).add(axis)
      sun.target.position.copy(lightCenter)
      sun.shadow.needsUpdate=true
      lastShadow=time
    }
    if(oldTown.visible)reflect(renderer,scene,camera,time,cinematic&&quality!=='low')
    weather.draw(camera,time,quality)
    if(localGlass)still.sample(stillKey)
    post.draw(scene,camera,quality,cinematic,weather.night,dome.direction,time,sun.shadow,weather.fields)
  }
  function setLighting(on){
    cinematic=on
    if(on)camera.layers.enable(1)
    else camera.layers.disable(1)
    hemi.color.set(on?0xcde2f9:0xfff8f1)
    scene.fog.density=on?.00322:.00395
    sun.color.set(on?0xffdb9f:0xffdda6)
    sun.intensity=on?3.05:2.45
    hemi.groundColor.set(0xd6b7a5)
    hemi.intensity=1.71
    scene.fog.color.set(0xf8debc)
    if(weather.night===1){
      hemi.color.set(0xc0d8ff)
      hemi.groundColor.set(0x877b93)
      hemi.intensity=.84
      sun.color.set(0x82a8ff)
      sun.intensity=.48
      scene.fog.color.set(0x536681)
      scene.fog.density=.00635
    }else if(weather.night>0){
      hemi.color.set(0xc2deff)
      hemi.intensity=1.26
      sun.color.set(0xffb76a)
      sun.intensity=on?2.45:1.75
      scene.fog.color.set(0xf3b995)
      scene.fog.density=.00395
    }
    axis.copy(dome.direction).multiplyScalar(134)
    lightRight.crossVectors(sun.shadow.camera.up,dome.direction).normalize()
    lightUp.crossVectors(dome.direction,lightRight)
    lastShadow=-Infinity
    sun.shadow.needsUpdate=true
  }
  function setWeather(index){
    weather.select(index)
    dome.setWeather(index)
    coupe.setWeather?.(index)
    const n=weather.night
    belfry(n)
    gardenLights?.(n)
    townLights?.(n)
    avenueLights?.(n)
    for(const [mat,base] of reflectors)mat.envMapIntensity=base*(1-.82*n*n)
    for(const mat of greenery)mat.color.setRGB(1-.8*n,1-.75*n,1-.59*n)
    setLighting(cinematic)
  }
  function setQuality(value){
    quality=value
    if(value==='low')post.release()
    coupe.setQuality?.(value)
    const size=value==='high'?2048:value==='medium'?1536:1024
    if(sun.shadow.mapSize.x!==size){
      sun.shadow.mapSize.set(size,size)
      sun.shadow.map?.dispose()
      sun.shadow.map=null
      sun.shadow.needsUpdate=true
      lastShadow=-Infinity
    }
    resize()
  }
  const source=new T.Vector3()
  function interior(room,lens,time){
    renderer.info.reset()
    const light=room.userData.workshopSun
    if(!light?.castShadow)return renderer.render(room,lens)
    source.subVectors(light.position,light.target.position).normalize()
    post.draw(room,lens,quality,cinematic,0,source,time,light.shadow,weather.fields)
  }
  function restoreDisplay(){
    // Force a new still probe and shadow pass even on a frozen frame.
    lastShadow=-Infinity
    sun.shadow.needsUpdate=true
    still.clear()
    updateBuffer()
  }
  return {draw,exhibit,interior,advance,playback,post,get night(){return weather.night},tracks,solids,tram,camera,setLighting,setWeather,setQuality,setScale,restoreDisplay,coupe,scene,renderer}
}
