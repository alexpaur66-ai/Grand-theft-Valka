// Test the *published* artefacts in isolation from the source generators and
// Unity. The loader deliberately reads the written pack and texture files.
import * as T from 'three'
import {parcels} from './street.mjs'
const base='/unity/Assets/PragueDrive/Resources/'
let scene,eye,renderer,objects=[],landmark

export async function inspect(pack) {
  landmark=pack==='Andel'
  const packed=await fetch(base+'Architecture/'+pack+'.bytes')
  const stream=packed.body.pipeThrough(new DecompressionStream('gzip'))
  const raw=await new Response(stream).arrayBuffer()
  if(new TextDecoder().decode(raw.slice(0,4))!=='PD01')throw Error('Incorrect header')
  let pos=8+new DataView(raw).getUint32(4,true)
  const {batches}=JSON.parse(new TextDecoder().decode(raw.slice(8,pos)))
  const read=(Type,n)=>{
    const start=pos
    pos+=n*Type.BYTES_PER_ELEMENT
    return new Type(raw.slice(start,pos))
  }
  const sources=new Map()
  const loader=new T.TextureLoader()
  const maps=new Set(batches.map(b=>b.texture).filter(Boolean))
  await Promise.all([...maps].map(async name=>{
    const texture=await loader.loadAsync(base+name+(name.includes('Elevations')?'.png':'.jpg'))
    texture.colorSpace=T.SRGBColorSpace
    texture.wrapS=texture.wrapT=T.RepeatWrapping
    texture.anisotropy=8
    sources.set(name,texture)
  }))
  scene=new T.Scene()
  const stats={}
  const bounds=new T.Box3()
  const position=new T.Vector3(),a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3(),n=new T.Vector3()
  let zero=0,reversed=0
  for(const item of batches){
    const {name,part,mode,nv,ni,doubleSided,texture,smoothness,metallic}=item
    const points=read(Float32Array,nv*3),normals=read(Float32Array,nv*3)
    const uvs=item.hasUV?read(Float32Array,nv*2):null
    const colors=item.hasColor?read(Uint8Array,nv*4):null
    const index=read(Uint32Array,ni)
    // The packed data uses Unity's clockwise front winding. Undo the
    // writer's swap as we mirror Z for a Three.js inspection scene.
    for(let i=0;i<ni;i+=3){
      const temp=index[i+1]
      index[i+1]=index[i+2]
      index[i+2]=temp
    }
    const g=new T.BufferGeometry()
    const rgb=new Float32Array(nv*4)
    const parcel=parcels.find(b=>b.part===part)
    const info=stats[part]??={lo:Infinity,hi:-Infinity,clear:Infinity,tris:0}
    const tone=new T.Color()
    for(let i=0;i<nv;i++){
      const n=i*3,c=i*4
      const x=points[n],y=points[n+1],z=points[n+2]
      bounds.expandByPoint(position.set(x,y,z))
      info.lo=Math.min(info.lo,z)
      info.hi=Math.max(info.hi,z)
      if(y<2.1)info.clear=Math.min(Math.abs(x),info.clear)
      if(!Number.isFinite(x+y+z)||!Number.isFinite(normals[n]+normals[n+1]+normals[n+2]))throw Error('Invalid vertex on '+name)
      const length=Math.hypot(normals[n],normals[n+1],normals[n+2])
      if(Math.abs(length-1)>.001)throw Error('Bad normal on '+name)
      if(parcel&&x*parcel.side<5)throw Error('Off parcel X on '+name)
      points[n+2]*=-1
      normals[n+2]*=-1
      tone.setRGB(...colors.subarray(c,c+3)).multiplyScalar(1/255).convertSRGBToLinear().toArray(rgb,c)
      rgb[c+3]=colors[c+3]/255
    }
    info.tris+=ni/3
    if(index.some(i=>i>=nv))throw Error('Bad index on '+name)
    for(let j=0;j<ni;j+=3){
      a.fromArray(points,3*index[j])
      b.fromArray(points,3*index[j+1]).sub(a)
      c.fromArray(points,3*index[j+2]).sub(a)
      n.fromArray(normals,3*index[j])
      const prod=b.cross(c).dot(n)
      if(Math.abs(prod)<1e-12)zero++
      if(prod<0)reversed++
    }
    g.setAttribute('position',new T.BufferAttribute(points,3))
    g.setAttribute('normal',new T.BufferAttribute(normals,3))
    g.setAttribute('color',new T.BufferAttribute(rgb,4))
    if(uvs)g.setAttribute('uv',new T.BufferAttribute(uvs,2))
    g.setIndex(new T.BufferAttribute(index,1))
    const material={map:sources.get(texture)??null,vertexColors:true,
      transparent:mode==='glass',depthWrite:mode!=='glass',alphaTest:mode==='cutout'?.47:0,
      side:doubleSided?T.DoubleSide:T.FrontSide}
    const mesh=new T.Mesh(g,mode==='unlit'?new T.MeshBasicMaterial(material):
      new T.MeshStandardMaterial({...material,roughness:1-smoothness,metalness:metallic}))
    mesh.castShadow=mode!=='glass'
    mesh.receiveShadow=true
    mesh.userData.part=part
    mesh.name=name
    scene.add(mesh)
    objects.push(mesh)
  }
  if(pos!==raw.byteLength)throw Error('Trailing data')
  if(zero||reversed)throw Error('Incorrect winding: '+JSON.stringify({zero,reversed}))
  if(landmark) {
    if(Object.keys(stats).length!==1||!stats.static||stats.static.tris<18000||
       bounds.max.y<26||bounds.min.z>-183||bounds.min.x>-35||bounds.max.x<51||
       bounds.max.z<-15||bounds.max.z>-13)
      throw Error('Bad landmark extent '+JSON.stringify(bounds))
    return {bounds,tris:stats.static.tris,batches:batches.length,zero,reversed}
  }
  for(const p of parcels){
    const s=stats[p.part]
    if(!s||s.clear<8.03||s.tris<500||s.lo>p.start+.02||s.hi<p.end-.02||s.lo<p.start-.25||s.hi>p.end+.25)
      throw Error(p.part+' extent '+JSON.stringify(s))
  }
  if(stats.wires?.lo!==-65||stats.wires?.hi!==65||!stats.plaque?.tris)throw Error('Missing hardware')
  for(const data of Object.values(stats))if(!Number.isFinite(data.clear))delete data.clear
  return stats
}

export function preview(){
  const W=1200,H=720
  renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true})
  renderer.setSize(W,H)
  renderer.toneMapping=T.ACESFilmicToneMapping
  renderer.toneMappingExposure=1.02
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFSoftShadowMap
  scene.background=new T.Color('#c1d9e8')
  scene.fog=new T.FogExp2('#fae3c2',.0053)
  eye=new T.PerspectiveCamera(54,W/H,.05,landmark?365:190)
  const sun=new T.DirectionalLight('#ffe3b5',2.45)
  sun.position.set(17,55,-51)
  Object.assign(sun.shadow.camera,{top:52,bottom:-52,left:-31,right:31,near:.1,far:188})
  sun.shadow.mapSize.set(2048,2048)
  sun.shadow.normalBias=.018
  sun.shadow.bias=-.00014
  sun.castShadow=true
  if(landmark){
    sun.position.set(45,76,-16)
    sun.target.position.set(0,0,33)
    scene.add(sun.target)
    Object.assign(sun.shadow.camera,{top:80,bottom:-80,left:-70,right:70,far:240})
  }
  scene.add(sun,new T.HemisphereLight('#fff8eb','#d8bc99',1.64))
  const floor=new T.Mesh(new T.BoxGeometry(130,.4,170),new T.MeshLambertMaterial({color:'#726760'}))
  floor.position.y=-.2
  floor.receiveShadow=true
  scene.add(floor)
  if(landmark){
    floor.scale.set(3.2,1.0,2.4)
    floor.rotation.x=-.003
    floor.position.z=75
    floor.position.y=.165
  }
  if(!landmark)for(const s of [-1,1]){
    const side=new T.Mesh(new T.BoxGeometry(3.5,.14,130),new T.MeshLambertMaterial({color:'#a29c96'}))
    side.position.set(s*6.75,.07,0)
    side.receiveShadow=true
    scene.add(side)
  }
  document.body.style.margin=0
  document.body.append(renderer.domElement)
}

const cameras={
  corner:[[6,2.2,-4],[-8,10,22],62],
  departure:[[5.7,2.8,-1],[-29,3.8,7],70],
  plaza:[[-39,2,1],[-5,11,23],53],
  east:[[25,4,26],[-3,12,22],61],
  high:[[-33,31,-16],[-6,11,26],58],
  tower:[[-55,84,-10],[-3,10,72],69],
  metro:[[26,1.93,85],[16,2.6,85.8],50],
  arcade:[[19,1.86,85.86],[5,2.6,85.7],68],
  // Paired views of the same targets: a pedestrian eye 1.6 m above the
  // kerb and the GT driver's eye (0.361 m left of the car's centre line,
  // 1.085 m above the road, 68 degree vertical field of view). Ground
  // heights come from Smichov/Ground.bytes at each position.
  'plzenska-curb':[[6,1.79,6.3],[-12,2.4,17],68],
  'plzenska-gt':[[8,1.09,-2.64],[-12,2.4,17],68],
  'corner-curb':[[-6,1.79,6.3],[1,2.2,17.5],68],
  'corner-gt':[[-6,1.2,-3.64],[1,2.2,17.5],68],
  'nadrazni-curb':[[27.5,1.9,60],[4,2.4,55],68],
  'nadrazni-gt':[[31.64,1.25,60],[4,2.4,55],68],
  'e6-curb':[[27.5,1.9,75],[16,2.2,85.6],68],
  'e6-gt':[[31.64,1.25,75],[16,2.2,85.6],68],
  signs:[[-8,2.4,10],[-8,3.2,17],40],
  drugstore:[[18,2.2,47],[3,3.0,47],40],
  bakery:[[-6.3,1.9,8.7],[-8.1,2.2,15],54],
  fascia:[[-18,1.95,6],[-18,3.3,17],54],
  base:[[12,2.1,73],[2.5,2.6,46],57],
  row:[[2,1.9,39],[-5,4,1],61],
  photo:[[-.1,1.8,16],[-8,2.4,16],55],
  cafe:[[1.6,1.7,-36],[8.4,2.1,-36],55],
  oblique:[[-4.2,1.82,24],[-8.23,1.94,15],59],
  plaque:[[-6.58,3.8,.4],[-8.36,3.96,0],34],
  rear:[[-21,3,33],[-10,7,17],68,'west04'],
  westend:[[-1,4,75],[-13,9,65],67],
  eastend:[[3,3,-78],[12,7,-65],65],
  west:[[2,4,3],[-8,6,3],74],
  across:[[5,2,-14],[-7,6,9],67]
}

// An approximation of the Unity shader at blue hour: AndelShops interiors
// add warm light (2.76 above V 0.367, 0.93 below) and warm unlit fittings
// are boosted. Three.js lighting differs from URP; use for exposure only.
export function night(){
  scene.background=new T.Color('#1b2536')
  scene.fog=new T.FogExp2('#202a3a',.006)
  scene.traverse(o=>{
    if(o.isLight)o.intensity*=o.isHemisphereLight?.09:.02
    if(!o.isMesh)return
    const m=o.material
    if(m.isMeshBasicMaterial&&!m.map)m.onBeforeCompile=s=>{
      s.fragmentShader=s.fragmentShader.replace('#include <color_fragment>',
        '#include <color_fragment>\nif(diffuseColor.r>.9&&diffuseColor.g>.38&&diffuseColor.b>.13)diffuseColor.rgb*=vec3(5.8,2.33,.73);')
    }
    else if(m.map&&/AndelShops/.test(m.map.image?.src??'')&&!m.isMeshBasicMaterial)m.onBeforeCompile=s=>{
      s.fragmentShader=s.fragmentShader.replace('#include <emissivemap_fragment>',
        '#include <emissivemap_fragment>\ntotalEmissiveRadiance+=diffuseColor.rgb*vec3(1.,.61,.295)*(vMapUv.y>.367?2.76:.93);')
    }
    m.needsUpdate=true
  })
}

export function shot(key){
  const [from,to,fov,part]=cameras[key]
  for(const o of objects)o.visible=!part||o.userData.part===part
  eye.position.fromArray(from)
  eye.lookAt(...to)
  eye.fov=fov
  eye.updateProjectionMatrix()
  renderer.render(scene,eye)
}
