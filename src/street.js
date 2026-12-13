import * as THREE from 'three'
import { footings } from './paving-fixtures.js'
import { pavingRandom, tileTexture } from './paving-materials.js'
import { streetSign, crossingSign } from './street-signs.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

const iron = 0x343936
const edge = 0x655f56
const brass = 0xb79057
const black = 0x222629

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

// A single lit pane, repeated around a lens. Dust collects in the lower
// frame and its exposed edge catches a thin glint. The later frosted bowls
// have pressed ribs, while the older gaslights have clear glass.
function lens(frosted) {
  const rand = pavingRandom(frosted ? 761 : 200)
  const w = 96, h = 144, pixels = new Uint8ClampedArray(w*h*4)
  for(let y=0;y<h;y++) for(let x=0;x<w;x++) {
    const p=(x+y*w)*4, v=(y+.5)/h
    const edge=Math.min(x,w-1-x)
    const dirt=(rand()+rand()-1)*(1+Math.exp(-v*8)*3)
    const rim=Math.max(0,1-Math.min(edge,y,h-1-y)*.15)
    const rib=frosted ? 6*Math.sin(x*Math.PI/6) : 0
    const shine=Math.max(0,1-Math.abs(x-12+v*5)*.24)
    const value=(frosted?243:186)+dirt*12+rib-rim*39+shine*52
    pixels[p]=value+7
    pixels[p+1]=value+3
    pixels[p+2]=value-4
    pixels[p+3]=frosted ? 255 : 93+dirt*22+rim*100+shine*121
  }
  const map=tileTexture(pixels,w,h,true)
  map.repeat.x=frosted?8:6
  return map
}

function casting(group) {
  // Make a single mesh per repeated casting, then place identical copies by matrix.
  let parts = []
  function piece(geo,tint,x=0,y=0,z=0) {
    const g = geo
    g.deleteAttribute('uv')
    const {position, normal} = g.attributes
    if (!g.index) g.setIndex(Array.from({length:position.count}, (_,i) => i))
    const rgb = new Float32Array(position.count * 3)
    const col = new THREE.Color(tint)
    // Worn enamel brightens along the rims. The lower faces stay cool
    // and sooty even in soft light; avoid a uniformly black silhouette.
    for (let i=0; i<position.count; i++) {
      const px=position.getX(i)+x, py=position.getY(i)+y, pz=position.getZ(i)+z
      const rim = Math.max(0,normal.getY(i))
      const age = Math.sin(91*px+6*py+21*pz)*.12 + Math.sin(29*py-58*pz)*.07
      const light = 1.12 + age + .38 * normal.getY(i)
      const glint = rim * rim * .041
      rgb[3*i] = col.r * light + glint
      rgb[3*i+1] = col.g * light + .88 * glint
      rgb[3*i+2] = col.b * light + .68 * glint
    }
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
    mesh.userData.streetDetail=true
    mesh.castShadow = shadow
    mesh.receiveShadow = shadow
    group.add(mesh)
    return mesh
  }
  // [elevation, radius] points trace the section of a cast iron post.
  function turned(tint,profile,n=8){
    piece(new THREE.LatheGeometry(profile.map(([y,r])=>new THREE.Vector2(r,y)),n),tint)
  }
  function rod(a,b,r,tint=iron,n=4) {
    const from = new THREE.Vector3(...a), to = new THREE.Vector3(...b)
    const g = new THREE.CylinderGeometry(r,r,from.distanceTo(to),n,1,true)
    const mid = from.clone().lerp(to,.5)
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(
      new THREE.Vector3(0,1,0),to.sub(from).normalize()))
    piece(g,tint,mid.x,mid.y,mid.z)
  }
  return {piece, bake, place, turned, rod}
}

export function buildStreet(scene,solids) {
  const group = new THREE.Group()
  group.name = 'Street lamps, enamel plaques and catenary'
  scene.add(group)
  const metal = new THREE.MeshStandardMaterial({vertexColors:true,metalness:.28,roughness:.43})
  const glass = new THREE.MeshPhongMaterial({
    map:lens(false),color:0xffe9ca,transparent:true,opacity:.61,shininess:68,depthWrite:false
  })
  const mantle = new THREE.MeshBasicMaterial({color:0xffedbf,toneMapped:false})
  const plaque = new THREE.MeshStandardMaterial({map:streetSign(),roughness:.31,metalness:.1})

  const {piece, bake, place, turned, rod} = casting(group)
  const mantleHeight=.37
  const posts=[], lanterns=[], bollards=[], brackets=[], plaques=[]
  const wallLamps = group.userData.wallLamps = []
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
      wallLamps.push({ x: 7.48 * side, z, lamp: 3.39 + mantleHeight })
    }
    const signZ = side===-1 ? [-63.42,7.89,37.75] : [-63.62,-27.89,50.32]
    for(const z of signZ) plaques.push([8.344*side,3.966,z,-side*Math.PI/2])
  }

  turned(iron,[
    [0,.163],[.067,.163],[.084,.13],[.146,.126],[.184,.114],[.235,.108],
    [.784,.094],[.795,.104],[.844,.104],[.87,.078],[.94,.063],[1.04,.061],
    [1.078,.075],[1.126,.062],[3.16,.038],[3.21,.055],[3.25,.049],[3.31,.062],[3.39,.075]
  ],10)
  for(let i=0;i<8;i++) {
    const a=2*Math.PI*i/8
    rod([.105*Math.sin(a),.214,.105*Math.cos(a)],[.093*Math.sin(a),.788,.093*Math.cos(a)],.009,edge)
  }
  turned(brass,[[.8,.108],[.821,.108]],10)
  turned(edge,[[3.266,.049],[3.307,.09],[3.33,.092],[3.38,.059]])
  place(bake(),metal,posts).name = 'Gaslight · cast columns'

  turned(iron,[
    [0,.088],[.036,.088],[.048,.076],[.19,.069],[.204,.075],[.221,.063],
    [.686,.048],[.707,.059],[.74,.06],[.753,.042],[.778,.036],
    [.802,.056],[.84,.063],[.878,.046],[.892,.025],[.9,0]
  ])
  turned(brass,[[.702,.064],[.716,.064]])
  turned(edge,[[.201,.077],[.208,.077]])
  place(bake(),metal,bollards).name = 'Karmelitská · bollards'
  footings(group, [...posts.map(([x,,z]) => [x, z, .71]), ...bollards.map(([x,,z]) => [x, z, .52])])

  // A six-sided lantern with a ventilated hood, gas mantle and crown finial.
  turned(iron,[[-.033,.059],[.02,.08],[.046,.071],[.108,.049],[.17,.029],[.235,.029]])
  turned(black,[[.187,0],[.187,.182],[.211,.191],[.228,.157]],6)
  turned(brass,[[.228,.054],[.246,.056],[.278,.037]],6)
  turned(0xaf9e7a,[[.772,0],[.786,.246]],6)
  turned(iron,[[.783,.239],[.787,.306],[.816,.31],[.974,.107]],6)
  turned(edge,[[.812,.314],[.831,.312],[.838,.273]],6)
  turned(black,[[.94,.152],[.97,.112],[1.03,.099],[1.053,.124],[1.109,.031],[1.19,0]],6)
  turned(brass,[[1.093,.036],[1.119,.035],[1.134,.024]])
  for(let i=0;i<6;i++) {
    const a=Math.PI*i/3
    const v=(r,h)=>[r*Math.sin(a),h,r*Math.cos(a)]
    rod(v(.052,.031),v(.149,.198),.012)
    rod(v(.171,.216),v(.284,.809),.013,black)
    rod(v(.306,.82),v(.123,.963),.01,edge)
    piece(new THREE.OctahedronGeometry(.028),iron,...v(.302,.848))
  }
  place(bake(),metal,lanterns).name = 'Gaslight · lanterns'
  place(new THREE.CylinderGeometry(.276,.159,.568,6,1,true).translate(0,.505,0),glass,lanterns,false)
  place(new THREE.SphereGeometry(.055,6,4).scale(1,1.88,1).translate(0,mantleHeight,0),mantle,lanterns,false).name = 'Gaslight · mantles'
  // Glare is batched for both freestanding and bracket lamps in weather.js.

  // Wall mounted scroll brackets. Local +X faces out into the street.
  piece(new THREE.BoxGeometry(.185,.53,.105),black,.078,-.163,0)
  rod([.07,0,0],[.941,0,0],.029,iron,8)
  const curve = new THREE.CatmullRomCurve3([
    [.139,-.358],[.326,-.332],[.456,-.266],[.632,-.114],[.759,-.05],[.91,0]
  ].map(([x,y])=>new THREE.Vector3(x,y,0)))
  piece(new THREE.TubeGeometry(curve,7,.021,4,false),iron)
  for(const [x,y,r] of [[.301,-.161,.133],[.494,-.092,.07],[.616,-.049,.03]]){
    piece(new THREE.TorusGeometry(r,.013,4,10),iron,x,y,0)
    piece(new THREE.OctahedronGeometry(r*.39),edge,x,y,0)
    rod([x-r,y,0],[x+r,y,0],.009)
    rod([x,y-r,0],[x,y+r,0],.009)
  }
  place(bake(),metal,brackets,false).name = 'Gaslight · brackets'
  piece(new THREE.BoxGeometry(1.084,.369,.062),0x6a2a19,0,0,-.034)
  place(bake(),metal,plaques,false)
  place(new THREE.PlaneGeometry(1.08,.36),plaque,plaques,false)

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
      piece(new THREE.TorusGeometry(.087,.018,4,8),edge,(reach-.239)*side,6.29,z)
    }
  }
  place(bake(),metal,[[0,0,0]],false).name = 'Tram · wires and ceramic insulators'
}

// The wider boulevards have later electric lamps. Keep the frosted bowls
// separate from the metal to avoid sending the luminous glass to the shadow map.
export function avenueLamps(scene,bases,signs) {
  const {bake, place, turned, rod} = casting(scene)
  const metal = new THREE.MeshStandardMaterial({vertexColors:true,metalness:.31,roughness:.48})
  const glass = new THREE.MeshBasicMaterial({map:lens(true),vertexColors:true,toneMapped:false})
  const positions = bases.map(([x,z]) => [x,0,z])
  turned(iron,[
    [.14,.158],[.22,.16],[.27,.123],[.74,.116],[.79,.139],[.835,.136],
    [.91,.075],[4.12,.048],[4.24,.104],[4.27,.091],[4.36,.184],[4.39,.18]
  ])
  turned(brass,[[.80,.14],[.817,.14]])
  turned(0x384442,[
    [4.946,.22],[4.946,.331],[4.99,.324],[5.104,.068],[5.17,.055],[5.196,0]
  ])
  for (const sign of [-1,1]) {
    rod([sign*.171,4.36,0],[sign*.302,4.985,0],.014)
    rod([0,4.36,sign*.171],[0,4.985,sign*.302],.014)
  }
  place(bake(),metal,positions).name = 'District · electric lamp standards'
  const profile = [[4.37,.153,0xb07c49],[4.43,.178,0xfacb77],
    [4.66,.225,0xffefd0],[4.91,.276,0xffda8c],[4.95,.265,0xc8893f]]
  const bowl = new THREE.LatheGeometry(profile.map(([y,r])=>new THREE.Vector2(r,y)),8)
  const colors = new Float32Array(bowl.attributes.position.count * 3)
  for(let i=0;i<colors.length/3;i++) {
    new THREE.Color(profile[i%profile.length][2]).toArray(colors,i*3)
  }
  bowl.setAttribute('color',new THREE.BufferAttribute(colors,3))
  place(bowl,glass,positions,false).name = 'District · frosted glass'
  footings(scene,bases)

  const plate = new THREE.BoxGeometry(.61,.61,.039)
  const {position, normal, uv} = plate.attributes
  for(let i=0;i<position.count;i++) {
    // Only the face towards the approaching traffic bears the symbol.
    const u = uv.getX(i)
    uv.setX(i,(normal.getZ(i)>.99 ? .003 : .503) + u*.494)
  }
  const enamel = new THREE.MeshStandardMaterial({map:crossingSign(),metalness:.14,roughness:.37})
  plate.translate(0,0,.076)
  place(plate,enamel,signs,false).name = 'District · pedestrian crossing signs'
}
