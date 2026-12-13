import * as T from 'three'
import { buildAvenueTrees } from './park.js'

const bank = 220.4, quay = 308, level = -3.8
const first = -220, last = 350
const iron = 0x243638, brass = 0xd4a445, stone = 0xc3ac8f, cream = 0xeee0bf
const dark = 0x222632, tile = 0xb54b2b, slate = 0x36434c

function paint(width, height) {
  const c = document.createElement('canvas')
  c.width = width
  c.height = height
  return c.getContext('2d')
}

function map(ctx, repeat = false) {
  const tex = new T.CanvasTexture(ctx.canvas)
  tex.colorSpace = T.SRGBColorSpace
  tex.anisotropy = 4
  if (repeat) tex.wrapS = tex.wrapT = T.RepeatWrapping
  return tex
}

// Collect the different sizes and finishes of a casting into one draw call.
function castings(group) {
  const batches = new Map()
  const cube = new T.BoxGeometry()
  const shaft = new T.CylinderGeometry(1, 1, 1, 8)
  const tip = new T.ConeGeometry(1, 1, 8)
  const ball = new T.IcosahedronGeometry(1,1)
  const disc = new T.CylinderGeometry(1,1,1,24).rotateZ(Math.PI/2)
  const ring = new T.TorusGeometry(1,.17,5,12).rotateY(Math.PI/2)
  const axis = new T.Euler(), matrix = new T.Matrix4(), scale = new T.Vector3()
  function place(shape, color, x, y, z, w, h, d, rx = 0, ry = 0, rz = 0) {
    matrix.makeRotationFromEuler(axis.set(rx, ry, rz, 'YXZ'))
    matrix.scale(scale.set(w, h, d))
    matrix.setPosition(x, y, z)
    if (!batches.has(shape)) batches.set(shape, [])
    batches.get(shape).push([matrix.clone(), new T.Color(color)])
  }
  const box = (...args) => place(cube, ...args)
  const post = (color,x,y,z,r,h) => place(shaft, color, x,y,z,r,h,r)
  const cone = (color,x,y,z,r,h) => place(tip, color, x,y,z,r,h,r)
  const globe = (color,x,y,z,r) => place(ball, color, x,y,z,r,r,r)
  const badge = (color,x,y,z,r) => place(disc, color, x,y,z,.12,r,r)
  const torus = (color,x,y,z,r) => place(ring, color, x,y,z,r,r,r)
  function finish(stoneMap) {
    const material = new T.MeshLambertMaterial()
    for (const [shape, parts] of batches) {
      const finish = stoneMap && shape===cube
        ? new T.MeshStandardMaterial({map:stoneMap, bumpMap:stoneMap, bumpScale:.005})
        : material
      const mesh = new T.InstancedMesh(shape, finish, parts.length)
      mesh.receiveShadow = !!stoneMap
      parts.forEach(([matrix, tint], i) => {
        mesh.setMatrixAt(i, matrix)
        mesh.setColorAt(i, tint)
      })
      group.add(mesh)
    }
  }
  return { box, post, cone, globe, badge, torus, finish }
}

// Indexed strips for the walls, arches, roof planes and hull.
function panels() {
  const vertices = [], uv = [], indices = []
  function quad(a, b, c, d, u0 = 0, u1 = 1, v0 = 0, v1 = 1, nextV = v0) {
    const i = vertices.length / 3
    vertices.push(...a, ...b, ...c, ...d)
    uv.push(u0,v0, u1,nextV, u1,v1, u0,v1)
    indices.push(i,i+1,i+2,i,i+2,i+3)
  }
  function finish(group, options) {
    const geo = new T.BufferGeometry()
    geo.setIndex(indices)
    geo.setAttribute('position', new T.Float32BufferAttribute(vertices,3))
    geo.setAttribute('uv', new T.Float32BufferAttribute(uv,2))
    geo.computeVertexNormals()
    const mesh = new T.Mesh(geo, new T.MeshLambertMaterial({side:T.DoubleSide, ...options}))
    mesh.receiveShadow=!!options.alphaTest
    group.add(mesh)
  }
  return { quad, finish }
}

function embankment(group, rand) {
  const { box, post, globe, cone, torus, finish } = castings(group)
  // The pierced ironwork uses an alpha-tested casting between solid steel rails.
  const art = paint(768, 224)
  const sheen = art.createLinearGradient(0,0,0,224)
  sheen.addColorStop(0, '#436364')
  sheen.addColorStop(.4, '#243337')
  sheen.addColorStop(1, '#162d2c')
  art.strokeStyle = sheen
  art.lineWidth = 9
  for (let i = 0; i < 6; i++) {
    const x = 64 + 128*i
    art.beginPath()
    art.moveTo(x-64,0)
    art.lineTo(x-64,224)
    art.moveTo(x,0)
    art.lineTo(x,224)
    art.stroke()
    for (const dir of [-1,1]) {
      art.beginPath()
      art.moveTo(x,6)
      art.bezierCurveTo(x,60,x+dir*60,65,x+dir*60,112)
      art.bezierCurveTo(x+dir*60,159,x,164,x,218)
      art.stroke()
      for (const y of [29,195]) {
        art.beginPath()
        art.arc(x+dir*42, y, 19, 0, Math.PI*2)
        art.stroke()
      }
    }
    art.beginPath()
    art.arc(x,112,29,0,Math.PI*2)
    art.stroke()
    art.fillStyle = '#bf8f4e'
    art.fillRect(x-8,103,16,18)
  }
  const panelsRail = panels()
  const x = bank + .15
  panelsRail.quad([x,.425,-155],[x,.425,295],[x,1.05,295],[x,1.05,-155],0,200)
  panelsRail.finish(group, { map:map(art,true), alphaTest:.5, alphaToCoverage:true })
  box(0x736962, bank+.21, -2.12, 70, .42, 4.65, 450)
  box(stone, x, .291, 70, .296, .21, 450)
  box(cream, x, .397, 70, .298, .063, 450)
  for (const y of [.44,1.052]) box(iron,x,y,70,.078,.054,450)
  box(0x455b53,x,1.089,70,.087,.026,450)
  for (let i = 0; i <= 100; i++) {
    const z = -155 + i * 4.5
    if (i%2) {
      box(iron,x,.752,z,.087,.69,.087)
      post(brass,x,1.115,z,.056,.055)
      continue
    }
    const p = bank + .247
    box(0xe4cba9,p,.64,z,.44,.966,.39)
    box(cream,p,.4,z,.47,.095,.46)
    box(0x987b62,p,1.047,z,.46,.081,.43)
    box(cream,p,1.123,z,.49,.108,.501)
    box(0xe2be90,p,.978,z,.472,.06,.465)
    box(0xf4debe,p,.706,z,.461,.42,.3)
    if (i%6) box(stone,p,1.194,z,.411,.042,.41)
    if (i%6) continue
    // Enamelled iron candelabra with twin opal lights.
    post(iron,p,1.35,z,.148,.388)
    post(iron,p,2.77,z,.064,2.65)
    for (const y of [1.54,1.71,3.55,3.72,4.07]) post(0x425554,p,y,z,.091,.073)
    for (const y of [1.27,1.497,3.761]) post(brass,p,y,z,y < 1.5 ? .15 : .09,.013)
    post(iron,p,1.731,z,.081,.31)
    cone(brass,p,4.32,z,.059,.42)
    for (const side of [-1,1]) {
      box(iron,p,3.41,z+side*.321,.06,.053,.889,-side*.73)
      box(iron,p,3.675,z+side*.326,.068,.071,.668)
      torus(iron,p,3.501,z+side*.235,.119)
      post(iron,p,3.765,z+side*.641,.086,.2)
      globe(0xfff7d6,p,4.043,z+side*.641,.215)
      cone(iron,p,4.29,z+side*.641,.135,.103)
      globe(brass,p,4.372,z+side*.641,.039)
    }
  }
  const granite = paint(192,192)
  const pixels = granite.createImageData(192,192)
  for(let i=0;i<pixels.data.length;i+=4){
    const grain = 250+67*(rand()-.5)-(rand()<.065?rand()*109:0)
    pixels.data[i]=pixels.data[i+1]=pixels.data[i+2]=grain
    pixels.data[i+3]=255
  }
  granite.putImageData(pixels,0,0)
  finish(map(granite))
}

function spires({box, post, cone, globe, badge}, x, z, y, size) {
  // Distinctive clustered, multi-tiered silhouette of the old town steeples.
  const roof = 0x202c38
  const h = size
  box(0xbca381,x,y/2,z,h*.93,y,h*.93)
  for (const side of [-1,1]) {
    for (const row of [y-4.9,y-12]) {
      box(cream,x-h*.467,row,z+side*h*.19,.095,4.53,h*.244)
      box(dark,x-h*.47,row,z+side*h*.19,.12,4.2,h*.2)
      box(cream,x-h*.49,row,z+side*h*.19,.11,4.3,.135)
      box(0x9b8669,x-h*.485,row-2.23,z+side*h*.19,.21,.23,h*.243)
      box(dark,x+side*h*.19,row,z+h*.47,h*.2,4.2,.12)
      box(dark,x+side*h*.19,row,z-h*.47,h*.2,4.2,.12)
    }
    box(cream,x-h*.471,y-8.3,z+side*h*.416,.45,16.3,.625)
    box(stone,x-h*.47,y-1.11,z+side*h*.19,.32,.7,.76)
  }
  for (const level of [y-15.35, y-8.45,y-.132]) {
    box(0x886b4c,x,level-.37,z,h*.98,.29,h*.98)
    box(cream,x,level,z,h,.5,h)
  }
  if(y<34) {
    box(0x76604a,x-h*.474,6.31,z,.88,12.6,h*.82)
    box(0x362b28,x-h*.494,5.08,z,1.02,10.22,h*.57)
    badge(0x362b28,x-h*.55,10.2,z,h*.284)
    badge(brass,x-h*.49,y-8.42,z,1.61)
    badge(dark,x-h*.5,y-8.42,z,1.35)
    box(cream,x-h*.51,y-7.94,z,.13,.97,.13)
    box(cream,x-h*.51,y-8.42,z-.4,.13,.13,.79)
  }
  cone(roof,x,y+1.25*h,z,h*.567,h*2.52)
  for (const dx of [-1,1]) for (const dz of [-1,1]) {
    const px=x+dx*h*.457, pz=z+dz*h*.457
    post(stone,px,y+.12*h,pz,.095*h,.34*h)
    cone(roof,px,y+.776*h,pz,.138*h,1.035*h)
    globe(brass,px,y+1.289*h,pz,.181)
    post(roof,x+dx*h*.223,y+h*1.146,z+dz*h*.223,.048*h,.52*h)
    cone(roof,x+dx*h*.223,y+h*1.675,z+dz*h*.223,h*.092,h*.61)
  }
  post(brass,x,y+h*2.51,z,.083,h*.25)
  globe(brass,x,y+h*2.48,z,.295)
  box(brass,x,y+h*2.583,z,.112,.123,.99)
}

function nave({box, cone, badge, torus}) {
  const x = 328.9, z = 42
  box(stone,x+9,15.2,z,18,30.4,11)
  box(slate,x+9.39,30.29,z,18,9.3,9.3,Math.PI/4)
  box(0xe7d2af,x+.52,30.29,z,.89,9.4,9.4,Math.PI/4)
  box(cream,x,28.37,z,.71,.36,9.47)
  badge(cream,x-.1,31.54,z,2.1)
  badge(dark,x-.19,31.54,z,1.76)
  torus(brass,x-.29,31.54,z,.94)
  for(let i=0;i<6;i++) box(cream,x-.31,31.54,z,.1,.132,3.54,Math.PI*i/6)
  for(const s of [-1,1]) {
    box(cream,x-.11,33.44,z+s*3.23,.57,.45,9.19,s*Math.PI/4)
    for(let i=1;i<=3;i++) {
      const a=i*1.6
      cone(0x877666,x-.33,38-a,z+s*a,.37,2.57)
    }
    box(cream,x-.12,25.9,z+s*2.12,.33,5.51,.39)
    box(dark,x-.13,24.36,z+s*1.08,.38,5.66,1.45)
  }
}

function masonry(tone, seam) {
  const stones = paint(512,256)
  for(let i=0;i<8;i++) for(let j=-1;j<8;j++){
    const b = tone(i)
    stones.fillStyle='rgb('+b+' '+(b*.93)+' '+(b*.85)+')'
    stones.fillRect(64*j+32*(i%2),i*32,64,32)
    stones.strokeStyle=seam
    stones.strokeRect(64*j+32*(i%2),i*32,64,32)
  }
  return map(stones,true)
}

function oppositeQuay(group, {box, post}, rand) {
  const facing=panels()
  const x=quay-.05
  facing.quad([x,level,first],[x,level,last],[x,.32,last],[x,.32,first],0,(last-first)/9)
  facing.finish(group,{map:masonry(i=>95+rand()*32-i*4,'#403830')})
  box(0x7d7572, quay+4.8, -2.1, 65, 9.6, 5, last-first)
  box(stone, quay+4.8, .36, 65, 9.82, .33, last-first)
  box(iron, quay+.23, 1.31, 65, .141,.162,last-first)
  for(let i=0;i<190;i++) {
    const z=first+i*3
    box(iron,quay+.23,.876,z,.13,.86,.135)
    if(i%5===0) {
      box(0x9c9081,quay-.22,-1.3,z,.74,4.79,1.55)
      box(stone,quay-.22,1.14,z,.847,.265,1.76)
      post(iron,quay-.22,2.75,z,.104,3.25)
      box(0xe3c691,quay-.22,4.73,z,.478,.74,.439)
      box(iron,quay-.22,5.12,z,.611,.163,.561)
    }
  }
  for(const z of [-20,154]) {
    box(0x6d6154,quay-1.42,-3.77,z,2.84,.93,34.67)
    for(let j=0;j<20;j++) {
      const h=(j+1)*.19
      box(0x9b9282,quay-1.42,-3.29+h*.5,z-12-.32*j,2.81,h,.33)
    }
    for(let j=0;j<7;j++)post(iron,quay-2.37,-3.13,z-11+4.46*j,.172,.72)
  }
}

// The far-bank row faces the water. A darker second tier recedes up the hill.
function town(group, parts, rand, skyline) {
  const {box} = parts
  const trees=[]
  const facade = panels(), roof = panels()
  const front = paint(4096,256)
  const palette = ['#d3a282','#c4c49e','#efdbb8','#e6bd77','#d59979','#eee0cd','#d8b179']
  const scale = 4096 / (last - first)
  front.scale(scale,8)
  front.translate(-first,0)
  oppositeQuay(group,parts,rand)
  const x = quay+8.8
  let i = 0
  for (let z=first; z<last;) {
    const w = last-z<31 ? last-z : 14+rand()*12
    const floors = 3 + Math.floor(rand()*3)
    const h = floors*3.43+1.2
    const color = palette[Math.floor(rand()*palette.length)]
    const windows = Math.max(1,Math.floor(w/2.63))
    const shade=front.createLinearGradient(0,32-h,0,32)
    shade.addColorStop(0,'#9b795a')
    shade.addColorStop(.065,color)
    shade.addColorStop(.55,color)
    shade.addColorStop(1,'#886d57')
    front.fillStyle=shade
    front.fillRect(z,0,w+.08,32)
    for(let j=0;j<floors;j++){
      const y=29.59-j*3.43
      front.fillStyle='#ffedcd'
      front.fillRect(z,y-1.42,w,.14)
      front.fillStyle='#8c765f'
      front.fillRect(z,y-1.32,w,.086)
      for(let k=0;k<windows;k++){
        const a=z+(k+.5)*w/windows
        front.fillStyle='#fff0cc'
        front.fillRect(a-.87,y-1.26,1.74,2.51)
        const glass=front.createLinearGradient(0,y-1.13,0,y+1.16)
        glass.addColorStop(0,'#2c3133')
        glass.addColorStop(.56,rand()<.11?'#e4b782':'#627077')
        glass.addColorStop(1,'#2a2a27')
        front.fillStyle=glass
        front.fillRect(a-.649,y-1.134,1.298,j===0?2.84:2.15)
        front.fillStyle='#b79877'
        front.fillRect(a-.058,y-1.03,.116,2.1)
        front.fillRect(a-.71,y-.52,1.42,.105)
        front.fillStyle='#69544e69'
        front.fillRect(a-.86,y+1.24,2.03,.164)
        if(i%2 && j===1){
          front.fillStyle='#5e4433'
          front.fillRect(a-1,y+.935,2.04,.18)
          for(let l=0;l<7;l++)front.fillRect(a-1+l*.32,y+.35,.1,.67)
          front.fillRect(a-1,y+.16,2.04,.18)
        }
      }
    }
    const u = v => (v-first)/(last-first)
    facade.quad([x,0,z],[x,0,z+w],[x,h,z+w],[x,h,z],u(z),u(z+w),0,h/32)
    const mid=z+w*.5
    const ridge=h+3+rand()*2.2
    box(cream,x,h-.14,mid,.76,.44,w)
    box(cream,x,3.74,mid,.58,.21,w)
    box(0x87664d,x,h-.48,mid,.36,.25,w)
    if(i%3)box(i%2?0x85352c:0x33564c,x-.583,3.16,mid,1.74,.242,w*.77,0,0,.3)
    box(cream,x,h*.5,z+.1,.44,h,.47)
    box(stone,x+4.31,h*.5,mid,8.52,h,w)
    roof.quad([x-.42,h,z],[x-.42,h,z+w],[x+4,ridge,z+w],[x+4,ridge,z],0,w/8)
    roof.quad([x+4,ridge,z],[x+4,ridge,z+w],[x+9,h,z+w],[x+9,h,z])
    for (const s of [-1,1]) {
      box(stone,x+4,ridge,z+w/2+s*w*.343,.74,2.66,.86)
      box(cream,x+.95,h+.917,mid+s*w*.186,1.7,1.82,1.51)
      box(dark,x+.042,h+1.05,mid+s*w*.186,.11,.866,.773)
      box(0x743627,x+.79,h+1.881,mid+s*w*.186,2.1,.195,1.81)
    }
    const back = 19+rand()*12
    facade.quad([350,back-h,z],[350,back-h,z+w],[350,back,z+w],[350,back,z],u(z),u(z+w),0,h/32)
    box(0xcebba8,358.3,back/2,mid,16,back,w)
    roof.quad([349.74,back,z],[349.74,back,z+w],[357,back+4.8,z+w],[357,back+4.8,z],0,w/8)
    box(0x9e5337,361.6,back+1.05,mid,9.24,2.31,w)
    box(0x64473b,353.43,back+1.84,mid,.66,4.52,.88)
    box(0xbd6337,359.51,back+2.35,mid,5.08,4.71,w-.21)
    skyline.fillStyle=color
    skyline.fillRect(z,0,w,h)
    skyline.fillStyle='#8c4930'
    skyline.fillRect(z,h,w,ridge-h)
    for (let j=0;j<windows;j++) {
      skyline.fillStyle='#83796b'
      skyline.fillRect(z+.8+j*w/windows,0,1.4,h-.6)
    }
    if (i++%4 !== 1 && Math.abs(mid+112)>9) {
      trees.push({x:quay+3.45,z:mid})
      skyline.fillStyle='#435628'
      skyline.fillRect(mid-3,3,6,7)
    }
    z+=w
  }
  const avenue = new T.Group()
  avenue.position.y=.375
  buildAvenueTrees(avenue,trees)
  // The opposite quay always lies beyond the moving shadow volume.
  avenue.children.forEach(mesh=>{mesh.castShadow=false;mesh.receiveShadow=false})
  group.add(avenue)
  facade.finish(group,{map:map(front)})
  const tiles = paint(256,192)
  for(let i=0;i<24;i++)for(let j=0;j<32;j++){
    tiles.fillStyle=rand()<.52?'#ffe9dc':'#fff9e6'
    tiles.fillRect(j*8,i*8,8,8)
    tiles.fillStyle='#4b2c293a'
    tiles.fillRect(j*8,i*8,2,8)
    tiles.fillRect(j*8,i*8,8,1)
  }
  roof.finish(group,{color:tile,map:map(tiles,true)})
  for (const dz of [-8,8]) {
    spires(parts,334,42+dz,42,9.25)
    skyline.fillStyle='#c2a884'
    skyline.fillRect(37.5+dz,5,9,37)
    skyline.fillStyle='#232b33'
    skyline.fillRect(39.5+dz,42,5,19)
  }
  nave(parts)
  spires(parts,344,188,34,8.36)
  spires(parts,313,-112,26.8,10)
  skyline.fillStyle='#494441'
  skyline.fillRect(first,0,last-first,.641)
}

// Five shallow masonry vaults, with wedge-shaped cutwaters and wooden ice guards.
function bridge(group, parts, rand, z) {
  const {box,post,cone,globe} = parts
  const north = z < 0
  const ashlar = masonry(()=>92+rand()*53+(north?0:31),'#756656')
  const span = 19, radius = 8.3, half = north ? 4.1 : 5
  const deck = north ? 2.26 : 2.56
  const vault = panels()
  const cap = north?0x9b8b76:0xc2aa99
  const point = (center,angle,r=0) => [
    center-(radius+r)*Math.cos(angle), -3.73+(deck+1.79+r)*Math.sin(angle)
  ]
  for (let i=0;i<5;i++) {
    const center=bank+span*(i+.5)
    for (let j=0;j<20;j++){
      const a=j*Math.PI/20, b=(j+1)*Math.PI/20
      const [x0,h0]=point(center,a), [x1,h1]=point(center,b)
      const [u0,v0]=point(center,a,.67), [u1,v1]=point(center,b,.67)
      vault.quad([x0,h0,z-half],[x0,h0,z+half],[x1,h1,z+half],[x1,h1,z-half],
        0,1.9,j/6,(j+1)/6)
      const width=Math.hypot(u1-u0,v1-v0)
      for (const s of [-1,1]) {
        const d=z+half*s
        vault.quad([x0,h0,d],[x1,h1,d],[x1,deck,d],[x0,deck,d],
          (x0-bank)/5,(x1-bank)/5,h0/2.5,deck/2.5,h1/2.5)
        const tint=(north?[0xa0907f,0x948679,0xa99e8d]:[0xbea38c,0xd1b7a3,0xc5ac90])[j%3]
        box(tint,(x0+x1+u0+u1)/4,(h0+h1+v0+v1)/4,d,
          width+.013,.71,.32,0,0,Math.atan2(v1-v0,u1-u0))
      }
    }
    const p = bank + span*(i+1)
    if(i===4) continue
    box(cap,p,deck*.5-2.22,z,2.4,deck+4.44,half*2)
    for(const s of [-1,1]){
      const near=z+s*half
      box(cap,p,-1.42,near,2.15,5.04,2.15,0,Math.PI/4)
      box(stone,p,1.115,near,2.26,.19,2.26,0,Math.PI/4)
      for (let j=-2;j<=2;j++){
        box(0x513b30,p+j*.49,-2.36,near+s*(3.52-.5*Math.abs(j)),.191,5.8,.218,-s*.75)
      }
      const d=near-s*.52
      box(cap,p,deck+.71,d,1.31,1.39,1.36)
      box(stone,p,deck+1.45,d,1.52,.23,1.62)
      if(north){
        // Bronze figures above each pier.
        cone(iron,p,deck+2.75,d,.625,2.6)
        post(iron,p,deck+3.46,d,.341,.94)
        globe(iron,p,deck+4.16,d,.293)
        box(iron,p+.36,deck+3.63,d,.25,1.07,.26,0,0,-.86)
        post(iron,p+.74,deck+3.77,d,.039,2.82)
        globe(brass,p+.74,deck+5.25,d,.089)
      } else {
        post(iron,p,deck+2.96,d,.085,2.91)
        globe(0xffedcb,p,deck+4.67,d,.367)
        cone(iron,p,deck+5.13,d,.263,.22)
      }
    }
  }
  vault.finish(group,{map:ashlar})
  for (const x of [bank+.61,bank+span*5-.61])
    box(cap,x,deck*.5-2,z,1.22,deck+4,half*2)
  box(cap,bank+span*2.5,deck,z,span*5,.371,half*2)
  for (const s of [-1,1]) {
    const d=z+s*(half-.19)
    box(cap,bank+span*2.5,deck+.67,d,span*5,1.1,.45)
    box(stone,bank+span*2.5,deck+1.16,d,span*5,.22,.59)
  }
  // Taper the approach down to the promenade beyond the playable area.
  const toward = north ? 1 : -1
  for(let j=0;j<20;j++){
    const y=deck-(deck-.16)*j/19
    const stop=z+toward*(half+.35+j*.69)
    box(cap,bank+1.62,y*.5-2,stop,3.24,y+4,.71)
    box(stone,bank+1.64,y+.056,stop,3.28,.116,.71)
    if(j%2===0) post(iron,bank+3.03,y+.59,stop,.058,1.15)
  }
  box(iron,bank+3.03,deck*.5+1.19,z+toward*(half+6.92),.082,.083,13.95,
    toward*Math.atan((deck-.16)/13.11))
}

function launch(group) {
  const ferry = new T.Group()
  ferry.name = 'River launch'
  const parts = castings(ferry)
  const {box,post,torus} = parts
  const navy = 0x163446, ivory = 0xfff3d9, red = 0xb23621
  box(navy,0,.24,-1.22,3.54,.95,10.36)
  const hull = panels()
  for(const s of [-1,1]){
    hull.quad([s*1.77,-.18,3.94],[0,.277,6.42],[0,.892,6.72],[s*1.77,.715,3.94])
    hull.quad([0,.715,3.94],[0,.892,6.72],[s*1.77,.715,3.94],[0,.715,3.94])
    box(cream,1.77*s,.649,-1.22,.059,.13,10.37)
    box(ivory,1.546*s,.84,-1.34,.08,.51,9.52)
    for (let i=0;i<7;i++) {
      box(ivory,1.45*s,1.775,-4.5+i*1.18,.091,1.73,.143)
      if(i%2)torus(red,1.714*s,1.26,-4.5+i*1.18,.278)
      box(0x52636c,1.455*s,2.11,-3.91+i*1.18,.012,.293,.946)
    }
    for(let i=0;i<9;i++)post(iron,1.644*s,.989,-5.64+i*1.16,.031,.74)
    box(iron,1.644*s,1.36,-1.02,.08,.07,9.44)
    box(0xdee6d9,1.13*s,1.79,3.41,.102,2.22,1.71)
    box(navy,1.19*s,2.11,3.41,.054,.79,1.21)
    for(let i=0;i<4;i++)torus(0x272623,1.821*s,.543,-5.27+i*2.82,.225)
    box(0xcfd4d9,.919*s,1.005,5.183,3.12,.042,.062,0,s*.922)
    post(iron,1.067*s,.861,4.97,.033,.44)
  }
  hull.finish(ferry,{color:navy})
  box(ivory,0,1,-1.02,3.18,.61,9.54)
  box(0x32424a,0,1.68,-1.02,2.89,1.311,7.77)
  box(ivory,0,2.401,-1.06,3.42,.176,8.31)
  box(red,0,2.535,-1.06,3.49,.143,8.47)
  box(ivory,0,1.81,3.42,2.28,2.02,1.61)
  box(navy,0,2.13,4.27,2.03,.754,.071)
  box(red,0,2.83,3.42,2.66,.196,1.82)
  post(navy,0,2.98,-3.93,.366,1.09)
  post(red,0,3.226,-3.93,.381,.36)
  post(brass,0,2.061,-6.21,.039,2.82)
  box(ivory,0,3.195,-6.78,.057,.379,1.14)
  box(red,0,2.834,-6.78,.057,.364,1.14)
  const pennant=panels()
  for(const s of [-1,1]){
    const x=s*.034
    pennant.quad([x,3.392,-6.21],[x,2.647,-6.21],[x,3.01,-6.83],[x,3.392,-6.21])
  }
  pennant.finish(ferry,{color:0x234f81})
  parts.finish()
  group.add(ferry)
  return ferry
}

// Black-tipped gulls bank above the water, alternating glides and short beats.
// Update the entire flock in one buffer to avoid per-wing draw calls.
function gulls(group) {
  const count=8, perBird=16
  const pos=new T.BufferAttribute(new Float32Array(count*perBird*3),3)
  pos.setUsage(T.DynamicDrawUsage)
  const geo=new T.BufferGeometry(), indices=[], colors=[]
  const feather=new T.Color(0xfaf6e6), tip=new T.Color(0x342f2b)
  for(let i=0;i<count;i++)for(let j=0;j<2;j++){
    const n=i*perBird+j*8
    indices.push(n,n+1,n+2, n,n+2,n+3, n+1,n+4,n+5, n+1,n+5,n+2, n+4,n+6,n+5, n+5,n+6,n+7)
    for(let k=0;k<8;k++)(k===7?tip:feather).toArray(colors,(n+k)*3)
  }
  geo.setAttribute('position',pos)
  geo.setAttribute('color',new T.Float32BufferAttribute(colors,3))
  geo.setIndex(indices)
  geo.boundingSphere=new T.Sphere(new T.Vector3(258,4,60),149)
  group.add(new T.Mesh(geo,new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide})))
  return t=>{
    for(let i=0;i<count;i++){
      const a=t*.073+.153*(i%4)+(i<4?-.24:Math.PI), r=26+5*Math.sin(i*9)
      const x=258+r*Math.cos(a), z=60+132*Math.sin(a), y=4+3.1*Math.sin(a*4+i*8)
      const heading=Math.atan2(-r*Math.sin(a),132*Math.cos(a))
      const dx=Math.sin(heading), dz=Math.cos(heading)
      const flap=Math.sin(20*t+i)*Math.max(0,Math.sin(1.43*t-i))
      let n=i*perBird
      function v(span, lift, reach){
        pos.setXYZ(n++,x+span*dz+reach*dx,y+lift,z-span*dx+reach*dz)
      }
      for (const s of [-1,1]){
        v(0,0,.32); v(s*.065,.028,.11); v(s*.059,0,-.116); v(0,.067,-.347)
        const h=.113+flap*.21+s*.057*Math.sin(a*3)
        v(s*.421,h,.16); v(s*.42,h,-.058)
        v(s*.697,h-.04+flap*.136,.024); v(s*.876,h-.12+flap*.18,-.204)
      }
    }
    pos.needsUpdate=true
  }
}

// A thin orthographic panorama of the far bank is sampled along the reflected
// view ray. No second scene render is needed for water or for its moving wake.
function water(group, panorama, rand) {
  const values = new Uint8Array(256*256*2)
  for(let i=0;i<values.length;i++) values[i]=rand()*256
  const waves=new T.DataTexture(values,256,256,T.RGFormat)
  waves.wrapS=waves.wrapT=T.RepeatWrapping
  waves.minFilter=T.LinearMipmapLinearFilter
  waves.magFilter=T.LinearFilter
  waves.generateMipmaps=true
  waves.needsUpdate=true
  const uniforms = {
    night:{value:0},waves:{value:waves}, skyline:{value:map(panorama)},
    boat:{value:new T.Vector2()}, clock:{value:0}
  }
  const mat = new T.ShaderMaterial({
    uniforms,
    vertexShader:`
      varying vec3 pos;
      void main() {
        vec4 p=modelMatrix*vec4(position,1.);
        pos=p.xyz;
        gl_Position=projectionMatrix*viewMatrix*p;
      }`,
    fragmentShader:`
      varying vec3 pos;
      uniform sampler2D waves,skyline;
      uniform vec2 boat;
      uniform float clock,night;
      void main(){
        vec3 ray=pos-cameraPosition;
        float dist=length(ray);
        ray/=dist;
        vec2 p=pos.xz;
        vec2 q=vec2(p.x+.32*p.y,p.y-.17*p.x);
        vec2 sw=texture2D(waves,(q*vec2(1.75,.56)+clock*vec2(.65,-.27))/256.).rg-.5;
        vec2 w=sw+(.76*texture2D(waves,(q*vec2(5.2,1.3)+clock*vec2(-1.3,.52))/256.).rg-.38);
        w+=.47*texture2D(waves,(q*vec2(14.,6.)+clock*vec2(1.,-.7))/256.).rg-.235;
        vec3 view=vec3(ray.x,-ray.y+.161*w.x,ray.z+.049*w.y);
        float t=(308.-p.x)/max(.001,view.x);
        float y=(t+4.8)*view.y-1.6+w.x*.94;
        vec2 uv=vec2((p.y+t*view.z+220.)/570.,clamp(y/75.,0.,1.));
        vec4 horizon=texture2D(skyline,uv);
        vec3 sky=mix(vec3(1.,.817,.54),vec3(.16,.42,.71),smoothstep(.0,.52,view.y));
        vec3 reflected=mix(sky,horizon.rgb,horizon.a);
        float bridge=view.z<0.?-112.:255.;
        float crossing=(bridge-p.y)/(abs(view.z)>.0001?view.z:.0001);
        if(crossing>=0. && crossing<t){
          float span=abs(mod(p.x+view.x*crossing-220.4,19.)-9.5)/8.3;
          float arch=4.2*sqrt(max(0.,1.-span*span));
          float rise=crossing*view.y;
          if(rise>arch && rise<7.3) reflected=vec3(.24,.171,.12);
        }
        vec2 wake=p-boat;
        float gap=abs(wake.x);
        float behind=max(0.,5.-wake.y);
        float foam=(1.-smoothstep(.06,.68,abs(gap-1.6-.158*behind+w.y*.72)))*
          smoothstep(-1.,1.,5.-wake.y)*(1.-smoothstep(3.,24.,behind));
        float spray=1.-smoothstep(.25,2.1,abs(gap-1.)+abs(wake.y+6.6)*.18);
        float mirror=(-1.81-wake.x)/max(.001,view.x);
        float height=view.y*mirror;
        float along=wake.y+view.z*mirror;
        if(mirror>0. && abs(along)<6.31 && height<2.58 && height>0.) {
          vec3 hull=height<.57?vec3(.009,.036,.058):vec3(.8,.7,.53);
          if(height>1.17 && height<2.3) hull=vec3(.05,.074,.11);
          if(height>2.31) hull=vec3(.49,.047,.018);
          reflected=mix(reflected,hull,.81);
        }
        float shade=smoothstep(.22,2.44,length(vec2(max(0.,gap-1.7),max(0.,abs(wake.y)-5.6))));
        vec3 water=mix(vec3(.018,.087,.108),vec3(.06,.175,.192),.48+w.x*.41);
        float fresnel=.22+.59*pow(1.-clamp(-ray.y,0.,1.),4.);
        vec3 color=mix(water,reflected*vec3(.81,.985,1.02),fresnel);
        color*=mix(.42,1.,smoothstep(0.,5.,min(p.x-220.4,308.-p.x)));
        color*=mix(.44,1.,smoothstep(3.,9.,min(abs(p.y+112.),abs(p.y-255.))));
        color*=.34+.66*shade;
        float flash=smoothstep(.49,.67,w.x)*smoothstep(.09,.56,w.y);
        color+=vec3(1.5,1.17,.83)*flash*.66;
        color+=vec3(.68,.76,.78)*max(foam*.92,spray*.68)*(.59+.73*w.x);
        color=mix(color,vec3(1.,.76,.56),1.-exp(-dist*dist*.000020));
        color *= mix(vec3(1.),vec3(.082,.124,.23),night);
        gl_FragColor=vec4(color,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  const surface=new T.Mesh(new T.PlaneGeometry(quay-bank,last-first),mat)
  surface.rotation.x=-Math.PI/2
  surface.position.set((quay+bank)/2,level,(first+last)/2)
  group.add(surface)
  return uniforms
}

export function buildRiver(scene) {
  const group = new T.Group()
  group.name = 'Vltava embankment'
  let seed = 1342
  const rand = () => (seed = Math.imul(1664525, seed) + 1013904223 >>> 0) / 4294967296
  const parts = castings(group)
  const panorama = paint(2048,256)
  panorama.translate(0,256)
  panorama.scale(2048/(last-first),-256/75)
  panorama.translate(-first,0)
  embankment(group,rand)
  town(group,parts,rand,panorama)
  bridge(group,parts,rand,-112)
  bridge(group,parts,rand,255)
  parts.finish()
  const ferry=launch(group)
  const fly=gulls(group)
  const uniforms=water(group,panorama,rand)
  scene.add(group)
  function animate(seconds,night=0) {
    uniforms.night.value=night
    fly(seconds)
    const z=(seconds*3.13+241)%524-197
    const x=bank+1.5*19+1.31*Math.sin(seconds*.08)
    ferry.position.set(x,level+.058*Math.sin(seconds*1.52),z)
    ferry.rotation.set(.014*Math.sin(seconds*1.7),.033*Math.cos(seconds*.08),.018*Math.cos(seconds*1.25))
    uniforms.clock.value=seconds
    uniforms.boat.value.set(x,z)
  }
  animate(0)
  return animate
}
