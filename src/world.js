import { createTyreEffects } from './tyres.js'
import { createWeather } from './weather.js'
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

function sky(scene) {
  const mesh = new T.Mesh(new T.SphereGeometry(388, 32, 24), new T.ShaderMaterial({
    side: T.BackSide, depthWrite:false, uniforms:{night:{value:0}},
    vertexShader: `varying vec3 dir;
      void main(){dir=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:`varying vec3 dir;
      uniform float night;
      float hash(vec2 p) {return fract(sin(dot(p,vec2(36.73,78.13)))*1531.75);}
      float noise(vec2 p) {
        vec2 i=floor(p), u=fract(p);u*=u*(3.-2.*u);
        return mix(mix(hash(i),hash(i+vec2(1,0)),u.x),mix(hash(i+vec2(0,1)),hash(i+1.),u.x),u.y);
      }
      void main(){
        vec3 n=normalize(dir);
        float y=max(n.y,0.);
        vec3 blue=mix(vec3(1.,.865,.704),vec3(.11,.40,.77),smoothstep(.0,.68,y));
        vec2 uv=2.3*n.xz/(y+.04);
        float cloud=noise(uv)*.6+noise(uv*2.7)*.25+noise(uv*6.)*.11+noise(uv*15.)*.04;
        blue=mix(blue,vec3(1.,.95,.87),smoothstep(.51,.8,cloud)*.72);
        float glow=pow(max(0.,dot(n,normalize(vec3(-.26,.55,-1.)))),12.);
        vec3 dusk=mix(vec3(.115,.155,.235),vec3(.011,.026,.072),smoothstep(.0,.53,y));
        dusk+=vec3(.06,.068,.084)*smoothstep(.46,.79,cloud);
        vec3 amber=mix(vec3(1.,.51,.226),vec3(.087,.174,.322),smoothstep(.0,.48,y));
        amber=mix(amber,vec3(.82,.59,.51),.64*smoothstep(.33,.77,cloud));
        vec3 lit=mix(blue+glow*vec3(.63,.39,.2),amber,smoothstep(.0,.47,night));
        gl_FragColor=vec4(mix(lit,dusk,smoothstep(.47,1.,night)),1.);
        #include <colorspace_fragment>
      }`
  }))
  mesh.renderOrder=-2
  scene.add(mesh)
  return mesh
}

export function createWorld(canvas) {
  const renderer=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance'})
  renderer.info.autoReset=false
  renderer.toneMapping=T.ACESFilmicToneMapping
  renderer.toneMappingExposure=1.05
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFSoftShadowMap
  const scene=new T.Scene()
  const camera=new T.PerspectiveCamera(64,1,.065,430)
  camera.rotation.order='YXZ'
  camera.position.set(-2.2,1.67,38)
  camera.rotation.x=.075
  let quality='high',cinematic=true
  function resize(){
    camera.aspect=innerWidth/innerHeight
    camera.fov=camera.aspect<1?80:64
    camera.updateProjectionMatrix()
    const pixels=quality==='high'?2350000:quality==='medium'?1350000:620000
    renderer.setPixelRatio(Math.min(1.6,devicePixelRatio,Math.sqrt(pixels/(innerWidth*innerHeight))))
    renderer.setSize(innerWidth,innerHeight,false)
  }
  resize()
  window.addEventListener('resize',resize)
  const dome=sky(scene)
  scene.fog=new T.FogExp2(0xffe2c6,.0048)
  const sun=new T.DirectionalLight(0xffdda6,2.45)
  const hemi=new T.HemisphereLight(0xfff8f1,0xd6b7a5,1.65)
  const axis=new T.Vector3(-39,78,-101)
  sun.position.copy(axis)
  sun.shadow.mapSize.set(2048,2048)
  Object.assign(sun.shadow.camera,{left:-47,right:47,top:48,bottom:-48,near:1,far:258})
  sun.shadow.bias=-.00014
  sun.shadow.normalBias=.027
  sun.castShadow=true
  scene.add(hemi,sun,sun.target)
  const solids=[]
  buildPaving(scene)
  const townLights=buildFacades(scene)
  const reflect=finishShop(scene)
  const oldTown=scene.getObjectByName('Malá Strana – townhouses')
  const updateTram=buildTransit(scene,solids)
  const tram=solids.at(-1)
  const crowd=new T.Group()
  scene.add(crowd)
  const walk=buildPeople(crowd)
  buildStreet(scene,solids)
  const gardens=new T.Group()
  scene.add(gardens)
  buildGardens(gardens,solids)
  const belfry=buildSkyline(scene)
  const trees=buildRoads(scene,solids)
  const avenueLights=buildDistrict(scene)
  const park=new T.Group(),river=new T.Group()
  scene.add(park,river)
  const parkTime=buildPark(park)
  const pedestrians=buildBoulevard(scene)
  const avenueTrees=buildAvenueTrees(scene,trees)
  const ferry=buildRiver(river)
  const traffic=buildTraffic(scene,solids)
  const coupe=buildCoupe(scene,solids)
  coupe.root.visible=false
  const weather=createWeather(scene,renderer,solids)
  const tracks=createTyreEffects(scene)
  const reflectors=new Map(),greenery=new Set()
  scene.traverse(child=>{
    const mat=child.material
    if(mat?.envMap)reflectors.set(mat,mat.envMapIntensity)
    if(mat?.isMeshBasicMaterial&&/crowns|rose gardens|leaf fall/.test(child.name))greenery.add(mat)
  })

  function advance(time,dt,player,car,streetTraffic=true){
    const bounds=car?footprint(car):null
    updateTram(time,car?.active?null:player,bounds)
    traffic(dt,car?.active?bounds:player,bounds,streetTraffic)
    if(car){
      coupe.root.visible=true
      coupe.root.position.set(car.x,0,car.z)
      coupe.root.rotation.y=-car.heading
      coupe.update(dt,car)
      weather.drive(car)
      tracks.frame(time,dt,car,weather.night>0)
    }
  }
  const view=new T.Vector3(),lightCenter=new T.Vector3()
  let lastShadow=-Infinity
  function draw(time,player=camera.position){
    // Count shadow and reflection passes as well as the main camera.
    renderer.info.reset()
    dome.position.copy(camera.position)
    const {x,z}=player
    const inOldTown=x<60 && Math.abs(z)<160
    oldTown.visible=inOldTown
    gardens.visible=inOldTown
    crowd.visible=x<64&&Math.abs(z)<129
    park.visible=x>45||z>47
    river.visible=x>35
    if(crowd.visible)walk(time,player,camera,quality)
    pedestrians(time,player,camera,quality)
    avenueTrees?.(time,weather.night,camera,quality)
    if(park.visible)parkTime(time,weather.night,camera,quality,player)
    if(river.visible)ferry(time,weather.night,camera,quality)
    // Keep the high-resolution shadow volume around the player, with a bias
    // towards the view ahead. Snap its centre to reduce texture shimmer.
    camera.getWorldDirection(view)
    lightCenter.set(Math.round(x+view.x*13),0,Math.round(z+view.z*13))
    if(sun.target.position.distanceToSquared(lightCenter)>9||time-lastShadow>=(quality==='low'?.22:quality==='medium'?.065:0)){
      sun.position.copy(lightCenter).add(axis)
      sun.target.position.copy(lightCenter)
      sun.shadow.needsUpdate=true
      lastShadow=time
    }
    sun.shadow.autoUpdate=false
    if(oldTown.visible)reflect(renderer,scene,camera,time,cinematic&&quality!=='low')
    weather.draw(camera,time,quality)
    renderer.render(scene,camera)
  }
  function setLighting(on){
    cinematic=on
    if(on)camera.layers.enable(1)
    else camera.layers.disable(1)
    hemi.color.set(on?0xcde3ff:0xfff8f1)
    scene.fog.density=on?.00485:.0046
    sun.color.set(on?0xffdb9f:0xffdda6)
    sun.intensity=on?3.05:2.45
    hemi.groundColor.set(0xd6b7a5)
    hemi.intensity=1.65
    scene.fog.color.set(0xffe2c6)
    if(weather.night===1){
      hemi.color.set(0xc0d8ff)
      hemi.groundColor.set(0x877b93)
      hemi.intensity=.84
      sun.color.set(0x82a8ff)
      sun.intensity=.48
      scene.fog.color.set(0x536681)
      scene.fog.density=.0074
    }else if(weather.night>0){
      hemi.color.set(0xc2deff)
      hemi.intensity=1.26
      sun.color.set(0xffb76a)
      sun.intensity=on?2.45:1.75
      scene.fog.color.set(0xf8c7a8)
      scene.fog.density=.006
    }
    dome.material.uniforms.night.value=weather.night
    sun.shadow.needsUpdate=true
  }
  function setWeather(index){
    weather.select(index)
    coupe.setWeather?.(index)
    const n=weather.night
    belfry(n)
    townLights?.(n)
    avenueLights?.(n)
    for(const [mat,base] of reflectors)mat.envMapIntensity=base*(1-.82*n*n)
    for(const mat of greenery)mat.color.setRGB(1-.8*n,1-.75*n,1-.59*n)
    setLighting(cinematic)
  }
  function setQuality(value){
    quality=value
    coupe.setQuality?.(value)
    const size=value==='high'?2048:value==='medium'?1536:1024
    if(sun.shadow.mapSize.x!==size){
      sun.shadow.mapSize.set(size,size)
      sun.shadow.map?.dispose()
      sun.shadow.map=null
      sun.shadow.needsUpdate=true
    }
    resize()
  }
  return {draw,advance,tracks,solids,tram,camera,setLighting,setWeather,setQuality,coupe,scene,renderer}
}
