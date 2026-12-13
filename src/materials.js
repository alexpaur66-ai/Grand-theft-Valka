import * as T from 'three'
import { patinaMap } from './facade-wear.js'
import woodUrl from './assets/mahogany.webp'
import printUrl from './assets/prague.webp'

// A single picture sheet supplies all six prints. Keep the borders, captions
// and paper shadows of the original procedurally drawn mounts.
function mountPrints(map) {
  new T.ImageLoader().load(printUrl,image=>{
    const w=image.width/3,h=image.height/2
    const ctx=map.image.getContext('2d')
    for(let i=0;i<6;i++){
      const u=i%3,v=Math.floor(i/3)
      ctx.drawImage(image,u*w+30,v*h+4,w-60,h-8,u*400+22,v*508+22,356,408)
    }
    map.needsUpdate=true
  })
}

// A tiny latitude-longitude light probe gives polished details highlights from
// the sky, dark street, opposite windows, and warm lights above the displays.
function shopProbe(){
  const c=document.createElement('canvas')
  c.width=256
  c.height=128
  const ctx=c.getContext('2d')
  const sky=ctx.createLinearGradient(0,0,0,128)
  for(const [offset,color] of [[0,'#83b1e0'],[.29,'#fff9e0'],[.3,'#9b7955'],
    [.5,'#433329'],[.51,'#847365'],[1,'#231b19']])sky.addColorStop(offset,color)
  ctx.fillStyle=sky
  ctx.fillRect(0,0,256,128)
  for(let i=0;i<32;i++){
    ctx.fillStyle=i%3?'#1e1b19':'#fff4d7'
    ctx.fillRect(i*8,43,4,16)
  }
  ctx.fillStyle='#ffdb9a'
  ctx.fillRect(108,20,40,9)
  const map=new T.CanvasTexture(c)
  map.mapping=T.EquirectangularReflectionMapping
  map.colorSpace=T.SRGBColorSpace
  return map
}

function finishes() {
  const wood=new T.TextureLoader().load(woodUrl)
  wood.wrapS=wood.wrapT=T.MirroredRepeatWrapping
  wood.anisotropy=4
  const envMap=shopProbe()
  const common={envMap,envMapIntensity:1.55}
  const brass=new T.MeshStandardMaterial({...common,metalness:.77,roughness:.27})
  const metal=new T.MeshStandardMaterial({...common,metalness:.56,roughness:.33})
  // The cut of the wood runs along each rail. A second coordinate in
  // metres gives edge chipping a consistent size on both panels and trim.
  function board(painted){
    const material=new T.MeshStandardMaterial({
      ...common,roughness:painted?.54:.45,bumpMap:wood,bumpScale:painted?.0011:.0017,map:wood
    })
    material.customProgramCacheKey=()=>painted?'weathered-lacquer':'walnut'
    material.onBeforeCompile=shader=>{
      shader.uniforms.patina={value:patinaMap()}
      shader.vertexShader=`
        varying vec2 extent;
      `+shader.vertexShader.replace('#include <uv_vertex>',`
        #include <uv_vertex>
        vec3 size=vec3(length(instanceMatrix[0].xyz),length(instanceMatrix[1].xyz),length(instanceMatrix[2].xyz));
        extent=abs(normal.x)>.6?size.zy:(abs(normal.y)>.6?size.xz:size.xy);
        vec2 cut=extent*uv;
        vMapUv=(extent.x>extent.y?cut:cut.yx)*vec2(.72,1.3)+instanceMatrix[3].zy*.43;
        vBumpMapUv=vMapUv;`)
      shader.fragmentShader=`
        uniform sampler2D patina;
        varying vec2 extent;
      `+shader.fragmentShader.replace('#include <map_fragment>','').replace('#include <color_fragment>',`
        #include <color_fragment>
        float timberValue=texture2D(map,vMapUv).r;
        vec3 fleck=texture2D(patina,vMapUv*vec2(.83,1.039)).rgb;
        float veneer=clamp(.17+timberValue*3.1,.42,2.1);
        ${painted?`
          vec2 sides=extent*min(vUv,1.-vUv);
          float edge=1.-smoothstep(.001,.019,min(sides.x,sides.y));
          float abrasion=dot(fleck,vec3(.39,.45,.16))+.099*veneer+edge*.204;
          float bare=smoothstep(.945,1.027,abrasion);
          vec3 walnut=vec3(.27,.152,.074)*veneer;
          vec3 lacquer=diffuseColor.rgb*(.37+.31*veneer+.52*fleck.g+.14*fleck.b);
          lacquer+=vec3(.046,.029,.017)*smoothstep(.89,.99,abrasion);
          diffuseColor.rgb=mix(lacquer,walnut,bare);
        `:`
          diffuseColor.rgb*=veneer*(.88+.24*fleck.g);
        `}`)
    }
    // Corner distances are measured in the original [0,1] face UVs.
    if(painted)material.defines.USE_UV=''
    return material
  }
  const stone=new T.MeshStandardMaterial({roughness:.93,bumpMap:patinaMap(),bumpScale:.001})
  return {wood:board(false),lacquer:board(true),stone,brass,metal}
}

// A single off-axis camera behind the windows covers the entire photo shop.
// Its near plane coincides with the glass. This clips the shop interior and
// projects the reflected street onto all panes, including moving pedestrians.
function windowView(pane) {
  const original=pane.material
  const mirror=new T.PerspectiveCamera()
  mirror.rotation.y=-Math.PI/2
  const target=new T.WebGLRenderTarget(768,192)
  const surface=new T.ShaderMaterial({
    transparent:true,depthWrite:false,
    uniforms:{street:{value:target.texture}},
    vertexShader:`
      varying vec3 point;
      varying vec2 pane;
      void main(){
        pane=uv;
        point=(modelMatrix*vec4(position,1.)).xyz;
        gl_Position=projectionMatrix*viewMatrix*vec4(point,1.);
      }`,
    fragmentShader:`
      varying vec3 point;
      varying vec2 pane;
      uniform sampler2D street;
      void main(){
        vec2 uv=vec2((point.z-10.)/12.,(point.y-.5)/3.);
        uv.x+=.0006*sin(25.*point.z+2.2*point.y);
        float angle=abs(normalize(point-cameraPosition).x);
        float film=.17+.47*pow(1.-angle,3.);
        vec2 d=min(pane,1.-pane);
        film+=.09*exp(-min(d.x,d.y)*160.);
        vec3 reflection=texture2D(street,uv).rgb;
        gl_FragColor=vec4(reflection*vec3(.79,.94,1.04)+vec3(.008,.015,.019),film);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  const frustum=new T.Frustum(), matrix=new T.Matrix4()
  const bounds=new T.Box3(new T.Vector3(-8.4,.5,10),new T.Vector3(-8.32,3.5,22))
  const planeX=pane.position.x
  const previousEye=new T.Vector3()
  let last=-Infinity, active=false, lastNight=-1
  return (renderer,scene,camera,t,enabled)=>{
    const {x,y,z}=camera.position
    camera.updateMatrixWorld()
    frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse))
    const visible=enabled && x>planeX+.04 && Math.hypot(x-planeX,z-16)<14 && frustum.intersectsBox(bounds)
    if(visible!==active){
      pane.material=visible?surface:original
      active=visible
      last=-Infinity
    }
    if(!visible)return
    // Keep a frozen photo responsive to orbiting and changes in weather.
    // The game clock also jumps back when restarting a mission.
    const night=original.uniforms.night.value
    if(t>=last && t-last<1/30 && night===lastNight && (t!==last||previousEye.equals(camera.position)))return
    last=t
    lastNight=night
    previousEye.copy(camera.position)
    mirror.position.set(2*planeX-x,y,z)
    mirror.near=x-planeX
    mirror.far=170
    mirror.projectionMatrix.makePerspective(10-z,22-z,3.5-y,.5-y,mirror.near,mirror.far)
    mirror.projectionMatrixInverse.copy(mirror.projectionMatrix).invert()
    const auto=renderer.shadowMap.autoUpdate
    const previous=renderer.getRenderTarget()
    pane.visible=false
    renderer.shadowMap.autoUpdate=false
    try{
      renderer.setRenderTarget(target)
      renderer.render(scene,mirror)
    }finally{
      renderer.setRenderTarget(previous)
      renderer.shadowMap.autoUpdate=auto
      pane.visible=true
    }
  }
}

export function finishShop(scene){
  const group=scene.getObjectByName('Malá Strana – townhouses')
  const materials=finishes()
  let pane
  group.traverse(mesh=>{
    if(!mesh.isMesh)return
    if(mesh.userData.printSheet)mountPrints(mesh.material.map)
    const replacement=materials[mesh.material.userData.finish]
    if(replacement)mesh.material=replacement
    if(mesh.userData.mirror)pane=mesh
  })
  return windowView(pane)
}
