import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

const iron = 0x2c3030
const edge = 0x55514b
const brass = 0xb79057
const black = 0x171c1e

// Camera layer 1 adds a small halo around each light source. Keep the opaque
// lamps on layer 0 so their geometry and shadows stay the same either way.
let haloMap
export function warmHaloMaterial(opacity) {
  if (!haloMap) {
    const size = 96
    const pixels = new Uint8Array(size*size*4).fill(255)
    for (let y=0;y<size;y++) for (let x=0;x<size;x++) {
      const r = Math.hypot((2*x+1)/size-1,(2*y+1)/size-1)
      const alpha = .59*Math.exp(-32*r*r)+.41*Math.exp(-5*r*r)
      pixels[(y*size+x)*4+3] = Math.round(255*alpha*Math.max(0,1-r*r))
    }
    haloMap = new THREE.DataTexture(pixels,size,size)
    haloMap.minFilter = haloMap.magFilter = THREE.LinearFilter
    haloMap.needsUpdate = true
  }
  return new THREE.SpriteMaterial({
    map:haloMap, color:0xffae51, transparent:true, opacity,
    toneMapped:false, blending:THREE.AdditiveBlending, depthTest:true, depthWrite:false
  })
}

export function addHalo(group,material,x,y,z,size) {
  const sprite = new THREE.Sprite(material)
  sprite.position.set(x,y,z)
  sprite.scale.set(size,size,1)
  sprite.layers.set(1)
  group.add(sprite)
}

function streetSign() {
  const c = document.createElement('canvas')
  c.width = 768
  c.height = 256
  const p = c.getContext('2d')
  p.fillStyle = '#99261e'
  p.fillRect(0,0,c.width,c.height)
  p.fillStyle = p.strokeStyle = '#fff9e6'
  p.lineWidth = 6
  p.strokeRect(12,12,744,232)
  p.lineWidth = 2
  p.strokeRect(23,23,722,210)
  p.textAlign = 'center'
  p.font = 'bold 88px serif'
  p.fillText('KARMELITSKÁ',384,132,664)
  p.font = 'bold 42px serif'
  p.fillText('MALÁ STRANA  •  PRAHA 1',384,202)
  for(const x of [38,730]) for(const y of [40,216]) {
    p.fillStyle = '#5c4a3e'
    p.beginPath()
    p.arc(x,y,6,0,Math.PI*2)
    p.fill()
  }
  const map = new THREE.CanvasTexture(c)
  map.colorSpace = THREE.SRGBColorSpace
  map.anisotropy = 8
  return map
}

export function buildStreet(scene,solids) {
  const group = new THREE.Group()
  group.name = 'Street lamps, enamel plaques and catenary'
  scene.add(group)
  const metal = new THREE.MeshStandardMaterial({vertexColors:true,metalness:.28,roughness:.43})
  const glass = new THREE.MeshPhongMaterial({
    color:0xffe6be,transparent:true,opacity:.26,shininess:30,depthWrite:false
  })
  const mantle = new THREE.MeshBasicMaterial({color:0xffedbf,toneMapped:false})
  const plaque = new THREE.MeshStandardMaterial({map:streetSign(),roughness:.41})

  // Make a single mesh per repeated casting, then place identical copies by matrix.
  let parts = []
  function piece(geo,tint,x=0,y=0,z=0) {
    const g = geo.index ? geo.toNonIndexed() : geo
    g.deleteAttribute('uv')
    const rgb = new Float32Array(g.attributes.position.count * 3)
    const col = new THREE.Color(tint)
    for (let i=0;i<rgb.length;i+=3) col.toArray(rgb,i)
    g.setAttribute('color',new THREE.BufferAttribute(rgb,3))
    parts.push(g.translate(x,y,z))
  }
  function bake() {
    const g = mergeGeometries(parts)
    parts = []
    return g
  }
  function place(geometry,material,points,shadow=true) {
    const mesh = new THREE.InstancedMesh(geometry,material,points.length)
    points.forEach(([x,y,z,ry=0],i) =>
      mesh.setMatrixAt(i,new THREE.Matrix4().makeRotationY(ry).setPosition(x,y,z)))
    mesh.castShadow = shadow
    mesh.receiveShadow = shadow
    group.add(mesh)
  }
  // [elevation, radius] points trace the section of a cast iron post.
  function turned(tint,profile,n=10){
    piece(new THREE.LatheGeometry(profile.map(([y,r])=>new THREE.Vector2(r,y)),n),tint)
  }
  function rod(a,b,r,tint=iron,n=5) {
    const from = new THREE.Vector3(...a), to = new THREE.Vector3(...b)
    const g = new THREE.CylinderGeometry(r,r,from.distanceTo(to),n,1,true)
    const mid = from.clone().lerp(to,.5)
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(
      new THREE.Vector3(0,1,0),to.sub(from).normalize()))
    piece(g,tint,mid.x,mid.y,mid.z)
  }

  const posts=[], lanterns=[], bollards=[], brackets=[], plaques=[]
  for(const side of [-1,1]) {
    const x=5.35*side
    for(const z of [-59,-43,-26,-9,8,24,41,58]) {
      posts.push([x,.15,z])
      lanterns.push([x,3.54,z])
      solids.push({x,z,hx:.15,hz:.15,lamp:3.91})
    }
    for(const z of [-55,-51,-47,-39,-33,-29,-14,-4,1,12,20,28,32,36,46,54]) {
      bollards.push([x,.15,z])
      solids.push({x,z,hx:.084,hz:.084})
    }
    const wallLights = side===-1 ? [-51.42,-25.34,9.51,35.45,49.71] : [-53.29,-29.3,10.31,37.72,51.25]
    for(const z of wallLights) {
      brackets.push([8.4*side,3.39,z,side===1 ? Math.PI : 0])
      lanterns.push([7.48*side,3.39,z])
    }
    const signZ = side===-1 ? [-63.42,7.89,37.75] : [-63.62,-27.89,50.32]
    for(const z of signZ) plaques.push([8.344*side,3.966,z,-side*Math.PI/2])
  }

  turned(iron,[
    [0,.163],[.067,.163],[.084,.13],[.146,.126],[.184,.114],[.235,.108],
    [.784,.094],[.795,.104],[.844,.104],[.87,.078],[.94,.063],[1.04,.061],
    [1.078,.075],[1.126,.062],[3.16,.038],[3.21,.055],[3.25,.049],[3.31,.062],[3.39,.075]
  ],12)
  for(let i=0;i<10;i++) {
    const a=2*Math.PI*i/10
    rod([.105*Math.sin(a),.214,.105*Math.cos(a)],[.093*Math.sin(a),.788,.093*Math.cos(a)],.009,edge)
  }
  turned(brass,[[.8,.106],[.815,.106]])
  turned(edge,[[3.266,.049],[3.307,.09],[3.33,.092],[3.38,.059]])
  place(bake(),metal,posts)

  turned(iron,[
    [0,.088],[.036,.088],[.048,.076],[.19,.069],[.204,.075],[.221,.063],
    [.686,.048],[.707,.059],[.74,.06],[.753,.042],[.778,.036],
    [.802,.056],[.84,.063],[.878,.046],[.892,.025],[.9,0]
  ])
  turned(brass,[[.702,.064],[.716,.064]])
  turned(edge,[[.201,.077],[.208,.077]])
  place(bake(),metal,bollards)

  // A six-sided lantern with a ventilated hood, gas mantle and crown finial.
  turned(iron,[[-.033,.059],[.02,.08],[.046,.071],[.108,.049],[.17,.029],[.235,.029]])
  turned(black,[[.187,0],[.187,.182],[.211,.191],[.228,.157]],6)
  turned(iron,[[.787,0],[.787,.306],[.816,.31],[.953,.119],[.978,.096]],6)
  turned(edge,[[.812,.314],[.831,.312],[.838,.273]],6)
  turned(black,[[.928,.157],[.953,.136],[.97,.112],[1.03,.099],[1.053,.124],[1.109,.031],[1.173,.011],[1.19,0]],6)
  turned(brass,[[1.093,.036],[1.119,.035],[1.134,.024]])
  for(let i=0;i<6;i++) {
    const a=Math.PI*i/3
    const v=(r,h)=>[r*Math.sin(a),h,r*Math.cos(a)]
    rod(v(.052,.031),v(.149,.198),.012)
    rod(v(.171,.216),v(.284,.809),.013,black)
    rod(v(.306,.82),v(.123,.963),.01,edge)
    piece(new THREE.OctahedronGeometry(.028),iron,...v(.302,.848))
  }
  place(bake(),metal,lanterns)
  place(new THREE.CylinderGeometry(.276,.159,.568,6,1,true).translate(0,.505,0),glass,lanterns,false)
  place(new THREE.SphereGeometry(.055,8,6).scale(1,1.88,1).translate(0,.339,0),mantle,lanterns,false)
  const glow = warmHaloMaterial(.63)
  for (const [x,y,z] of lanterns) addHalo(group,glow,x,y+.368,z,1.22)

  // Wall mounted scroll brackets. Local +X faces out into the street.
  piece(new THREE.BoxGeometry(.185,.53,.105),black,.078,-.163,0)
  rod([.07,0,0],[.941,0,0],.029,iron,8)
  const curve = new THREE.CatmullRomCurve3([
    [.139,-.358],[.326,-.332],[.456,-.266],[.632,-.114],[.759,-.05],[.91,0]
  ].map(([x,y])=>new THREE.Vector3(x,y,0)))
  piece(new THREE.TubeGeometry(curve,10,.021,5,false),iron)
  for(const [x,y,r] of [[.301,-.161,.133],[.494,-.092,.07],[.616,-.049,.03]]){
    piece(new THREE.TorusGeometry(r,.013,5,14),iron,x,y,0)
    piece(new THREE.OctahedronGeometry(r*.39),edge,x,y,0)
    rod([x-r,y,0],[x+r,y,0],.009)
    rod([x,y-r,0],[x,y+r,0],.009)
  }
  place(bake(),metal,brackets)
  piece(new THREE.BoxGeometry(1.084,.369,.062),0x6a2a19,0,0,-.034)
  place(bake(),metal,plaques)
  place(new THREE.PlaneGeometry(1.08,.36),plaque,plaques)

  // Keep the contact wire level at the tram shoe. Side cables sag and rise
  // into wall-mounted anchors, with ceramic insulators either side of the clamp.
  rod([0,5.7,-96],[0,5.7,225],.015,0x443630,6)
  for(const z of [-62,-45,-28,-11,6,23,40,57,90,110,130,150,170,190,207]) {
    piece(new THREE.BoxGeometry(.109,.092,.334),iron,0,5.758,z)
    for(const side of [-1,1]){
      const reach=z>65 ? 9.42 : 8.32
      const pt=t=>[reach*t*side,5.785+.142*t+.372*t*t,z]
      for(let j=0;j<4;j++) rod(pt(j/4),pt((j+1)/4),.012,black)
      rod(pt(.295),pt(.337),.038,iron)
      for(let j=0;j<4;j++) rod(pt(.30+j*.009),pt(.304+j*.009),.057,0x815b42)
      piece(new THREE.BoxGeometry(.356,.232,.169),iron,(reach-.03)*side,6.295,z)
      piece(new THREE.TorusGeometry(.087,.018,5,10),edge,(reach-.239)*side,6.29,z)
    }
  }
  place(bake(),metal,[[0,0,0]],false)
}
