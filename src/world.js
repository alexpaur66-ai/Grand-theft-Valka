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
  const mesh = new T.Mesh(new T.SphereGeometry(260, 32, 24), new T.ShaderMaterial({
    side: T.BackSide, depthWrite:false,
    vertexShader: `varying vec3 dir;
      void main(){dir=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:`varying vec3 dir;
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
        gl_FragColor=vec4(blue+glow*vec3(.63,.39,.2),1.);
        #include <colorspace_fragment>
      }`
  }))
  mesh.renderOrder=-2
  scene.add(mesh)
  return mesh
}

export function createWorld(canvas) {
  const renderer = new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance'})
  renderer.toneMapping=T.ACESFilmicToneMapping
  renderer.toneMappingExposure=1.05
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFSoftShadowMap
  const scene=new T.Scene()
  const camera=new T.PerspectiveCamera(64,1,.045,340)
  camera.rotation.order='YXZ'
  camera.position.set(-2.2,1.67,38)
  camera.rotation.x=.075
  function resize(){
    camera.aspect=innerWidth/innerHeight
    camera.fov=camera.aspect<1 ? 80 : 64
    camera.updateProjectionMatrix()
    renderer.setPixelRatio(Math.min(1.6,devicePixelRatio,Math.sqrt(2350000/(innerWidth*innerHeight))))
    renderer.setSize(innerWidth,innerHeight,false)
  }
  resize()
  window.addEventListener('resize',resize)
  const dome=sky(scene)
  scene.fog=new T.FogExp2(0xffe2c6,.0057)
  const sun=new T.DirectionalLight(0xffdda6,2.45)
  sun.position.set(-30,60,-78)
  sun.shadow.mapSize.set(2048,4096)
  Object.assign(sun.shadow.camera,{left:-38,right:38,top:58,bottom:-58,near:1,far:205})
  sun.shadow.bias=-.00015
  sun.shadow.normalBias=.026
  sun.castShadow=true
  scene.add(new T.HemisphereLight(0xfff8f1,0xd6b7a5,1.65),sun,sun.target)
  const solids=[]
  buildPaving(scene)
  buildFacades(scene)
  const reflect=finishShop(scene)
  let cinematic=true
  const updateTram=buildTransit(scene,solids)
  const tram=solids.at(-1)
  const walk=buildPeople(scene)
  buildStreet(scene,solids)
  buildGardens(scene,solids)
  buildSkyline(scene)
  function draw(time){
    dome.position.copy(camera.position)
    updateTram(time,camera.position)
    walk(time,camera.position)
    reflect(renderer,scene,camera,time,cinematic)
    renderer.render(scene,camera)
  }
  function setLighting(on){
    cinematic=on
    if(on) camera.layers.enable(1)
    else camera.layers.disable(1)
    scene.children.find(obj=>obj.isHemisphereLight).color.set(on?0xcde3ff:0xfff8f1)
    scene.fog.density=on?.0059:.0057
    sun.color.set(on?0xffdb9f:0xffdda6)
    sun.intensity=on?3.05:2.45
  }
  return {draw,solids,tram,camera,setLighting}
}
