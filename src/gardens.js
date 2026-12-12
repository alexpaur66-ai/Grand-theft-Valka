import * as THREE from 'three'

const { PI, sin, cos } = Math
export const terraces = [27, -31]

// Build each parasol in eight gores with a curved valance and a sewn stripe.
function canopy() {
  const pos = [], colors = [], indices = []
  for (let panel = 0; panel < 8; panel++) {
    const cream = new THREE.Color(panel % 2 ? 0xf3daaa : 0xffedc4)
    const piping = new THREE.Color(0x955532)
    for (let s = 0; s <= 12; s++) {
      const t = s / 12, sag = sin(t * PI)
      const theta = (panel + .5) * PI / 4
      const u = (2 * t - 1) * Math.tan(PI / 8)
      const a = pos.length / 3
      const sections = [[0, 2.544], [.49, 2.424 - sag * .019], [1, 2.253 - sag * .027],
        [1.01, 2.174 - sag * .061], [1.011, 2.155 - sag * .061], [1.012, 2.137 - sag * .061]]
      sections.forEach(([r, h], j) => {
        pos.push(r * (cos(theta) - u * sin(theta)), h, r * (sin(theta) + u * cos(theta)))
        colors.push(...(j === 4 ? piping : cream).toArray())
        if (s && j) indices.push(a + j - 7, a + j - 1, a + j, a + j - 7, a + j, a + j - 6)
      })
    }
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

export function buildGardens(scene, solids) {
  let seed = 4983
  const rand = () => (seed = Math.imul(seed, 1664525) + 1013904223 >>> 0) / 4294967296
  const choose = list => list[Math.floor(rand() * list.length)]
  const batches = new Map(), item = new THREE.Object3D()
  const m = new THREE.MeshLambertMaterial()
  function place(geo, color, x, y, z, w = 1, h = 1, d = 1, pitch = 0, yaw = 0, roll = 0) {
    item.position.set(x, y, z)
    item.rotation.set(pitch, yaw, roll, 'YXZ')
    item.scale.set(w, h, d)
    item.updateMatrix()
    if (!batches.has(geo)) batches.set(geo, [])
    batches.get(geo).push([item.matrix.clone(), new THREE.Color(color)])
  }
  const round = new THREE.CylinderGeometry(1, 1, 1, 24)
  const rod = new THREE.CylinderGeometry(1, 1, 1, 7)
  const pearl = new THREE.IcosahedronGeometry(1)
  const ring = new THREE.TorusGeometry(1, .063, 5, 28)
  const cloth = canopy()
  const surfaces = new Map()
  function paint(width, height, render) {
    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    render(canvas.getContext('2d'))
    const texture = new THREE.CanvasTexture(canvas)
    texture.colorSpace = THREE.SRGBColorSpace
    texture.anisotropy = 4
    return texture
  }

  // Turned clay with wheel lines, calcium blooms and dirt beneath the rolled lip.
  const profile = [
    [.164,0,.24], [.172,.012,.53], [.172,.032,.94], [.166,.038,.37],
    [.181,.056,.65], [.204,.112,1], [.228,.229,.96], [.243,.351,.83],
    [.242,.361,.34], [.249,.365,.7], [.25,.374,1], [.243,.379,.44],
    [.24,.386,.76], [.243,.409,.41], [.26,.415,.56], [.266,.423,1],
    [.266,.458,.87], [.261,.468,1], [.233,.468,.62], [.227,.455,.36], [.226,.422,.14]
  ]
  const pot = new THREE.LatheGeometry(profile.map(([r,y]) => new THREE.Vector2(r,y)), 32)
  const shades = []
  for (let i = 0; i < pot.attributes.position.count; i++) {
    const [,y,c] = profile[i % profile.length]
    shades.push(c,c,c)
    pot.attributes.uv.setY(i, y / .468)
  }
  pot.setAttribute('color', new THREE.Float32BufferAttribute(shades, 3))
  const clay = paint(768, 256, ctx => {
    ctx.fillStyle = '#c77551'
    ctx.fillRect(0,0,768,256)
    for (let i=0; i<1800; i++) {
      const x = rand()*768, y = rand()*256, r = 1+rand()**3*37
      const stain = ctx.createRadialGradient(x,y,0,x,y,r)
      stain.addColorStop(0,choose(['#f8e5c54c','#49240f33','#9d451c40']))
      stain.addColorStop(1,'#eed0ab00')
      ctx.fillStyle=stain
      ctx.fillRect(x-r,y-r,r*2,r*2)
    }
    const pixels = ctx.getImageData(0,0,768,256)
    for (let y=0; y<256; y++) {
      const line = rand()*9 + 1.8*sin(y*1.16)
      for (let x=0; x<768; x++) {
        const grit = line + rand()*29 - 18 + (rand()<.025 ? rand()*160-80 : 0)
        for(let c=0; c<3; c++) pixels.data[(y*768+x)*4+c]+=grit
      }
    }
    ctx.putImageData(pixels,0,0)
  })
  surfaces.set(pot, new THREE.MeshStandardMaterial({map:clay, bumpMap:clay, bumpScale:.007, roughness:.88, vertexColors:true}))
  const contact = new THREE.PlaneGeometry(1,1)
  const shadow = paint(128,128, ctx => {
    const g=ctx.createRadialGradient(64,64,13,64,64,64)
    g.addColorStop(0,'#1b0e05cc')
    g.addColorStop(.21,'#26170977')
    g.addColorStop(.53,'#39231838')
    g.addColorStop(1,'#3a2a1c00')
    ctx.fillStyle=g
    ctx.fillRect(0,0,128,128)
  })
  surfaces.set(contact, new THREE.MeshBasicMaterial({map:shadow, transparent:true, depthWrite:false}))

  // Curled sprigs and geranium heads use cutout silhouettes for fine detail.
  const sprig = new THREE.PlaneGeometry(1,1,1,2).translate(0,.5,0).rotateX(PI/2)
  for (const i of [2,3]) sprig.attributes.position.setY(i,.119)
  sprig.computeVertexNormals()
  const bloom = new THREE.PlaneGeometry(1,1)
  const foliage = paint(160,224, ctx => {
    ctx.fillStyle='#a79660'
    ctx.fillRect(78,36,4,188)
    for (let i=0; i<7; i++) {
      const s=i%2 ? 1 : -1
      ctx.save()
      ctx.translate(80, 214-22*i)
      ctx.rotate(i===6 ? 0 : s*(.9-.045*i))
      ctx.scale(.77+rand()*.28,.83+rand()*.15)
      const g = ctx.createLinearGradient(0,0,0,-94)
      g.addColorStop(0,'#536647')
      g.addColorStop(.42,'#dbedc1')
      g.addColorStop(1,'#ffffc8')
      ctx.fillStyle=g
      ctx.beginPath()
      ctx.moveTo(0,0)
      ctx.bezierCurveTo(-40,-39,-18,-73,0,-91)
      ctx.bezierCurveTo(32,-46,17,-29,0,0)
      ctx.fill()
      ctx.strokeStyle='#ffffbe9c'
      ctx.lineWidth=1.6
      ctx.beginPath()
      ctx.moveTo(0,0)
      ctx.lineTo(0,-83)
      for (let j=0;j<5;j++) {
        ctx.moveTo(0,-13-11*j)
        ctx.lineTo(-14,-29-10*j)
        ctx.moveTo(0,-13-11*j)
        ctx.lineTo(13,-27-10*j)
      }
      ctx.stroke()
      ctx.restore()
    }
  })
  const petals=paint(160,160, ctx=>{
    for (let i=23; i>=0; i--) {
      const a=i*2.4, r=Math.sqrt(i)*12
      const x=80+r*sin(a), y=80+r*cos(a)
      ctx.save()
      ctx.translate(x,y)
      ctx.rotate(a)
      for (let j=0;j<5;j++) {
        ctx.rotate(PI*2/5)
        const g=ctx.createLinearGradient(0,-1,0,19)
        g.addColorStop(0,'#863961')
        g.addColorStop(1,choose(['#fff9ec','#ffd4c5','#ffc3d5']))
        ctx.fillStyle=g
        ctx.beginPath()
        ctx.ellipse(0,11,7,9,0,0,2*PI)
        ctx.fill()
      }
      ctx.fillStyle='#ffdc73'
      ctx.fillRect(-2,-2,4,4)
      ctx.restore()
    }
  })
  for(const [geo,map] of [[sprig,foliage],[bloom,petals]]) {
    surfaces.set(geo, new THREE.MeshLambertMaterial({map, side:THREE.DoubleSide, alphaTest:.37, alphaToCoverage:true}))
  }
  const greens = [0x658442,0x899f52,0xa0ae5b,0x89ae68,0x94a152,0x7d9555]
  const blooms = [[0xfc4a33,0xff8167,0xff494a], [0xffc7cf,0xff77ac,0xffecdf], [0xffedb6,0xfffbdf,0xffdf8f]]
  const woodStem = new THREE.CylinderGeometry(.56,1,1,6,1,true)
  const up = new THREE.Vector3(0,1,0)
  function branch(start,end,r,c) {
    const offset=end.clone().sub(start)
    const rot=new THREE.Euler().setFromQuaternion(new THREE.Quaternion().setFromUnitVectors(up,offset.clone().normalize()),'YXZ')
    place(woodStem,c,...start.clone().lerp(end,.5).toArray(),r,offset.length(),r,rot.x,rot.y,rot.z)
  }

  function planter(side,z,tall,palette) {
    const x=side*7.77
    solids.push({x,z,hx:.28,hz:.28})
    place(pot, choose([0xffe6c6,0xf2dad1,0xe3cdab,0xfff9f4]), x,.15,z,1,1,1,0,rand()*PI)
    place(round,0x37291b,x,.579,z,.227,.024,.227)
    place(contact,0xffffff,x,.154,z,1.19,1.19,1,-PI/2)
    const root=new THREE.Vector3(x,.585,z)
    if(tall) {
      const fork=root.clone().add(new THREE.Vector3(rand()*.06-.03,.407,rand()*.06-.03))
      branch(root,fork,.034,0x75563a)
      for(let i=0;i<13;i++) {
        const a=i*2.39996, h=.11+.49*(i/13), radius=.176*(1.17-.59*i/13)
        const tip=fork.clone().add(new THREE.Vector3(sin(a)*radius,h,cos(a)*radius))
        const joint=fork.clone().lerp(tip,.54)
        joint.y -= .051
        branch(fork,joint,.013,0x744525)
        branch(joint,tip,.008,0x757340)
        for(let k=0;k<15;k++) {
          const yaw=a+rand()*4-2, length=.112+rand()*.123
          const p=joint.clone().lerp(tip,rand())
          const tint=new THREE.Color(choose(greens)).multiplyScalar(.64+.46*i/13)
          place(sprig,tint,p.x,p.y,p.z,.125,.141,length,
            -.94+rand()*1.7-.41*i/13,yaw,rand()*PI)
        }
      }
    }
    for (let i=0;i<93;i++) {
      const a=i*2.39996,r=Math.sqrt(rand())*.19
      place(sprig,choose(greens),x+sin(a)*r,.6+rand()*.066,z+cos(a)*r,
        .15,.149,.124+rand()*.112,8.4*r-1.42+rand()-.56,a+rand()-.5,rand()*2)
    }
    for (let i=0;i<(tall?9:13);i++) {
      const a=i*2.39996,r=tall ? .19 : Math.sqrt(i/13)*.276
      const px=x+sin(a)*r,py=.862-r*.38+rand()*.082,pz=z+cos(a)*r
      branch(root.clone().lerp(new THREE.Vector3(px,.58,pz),.53),new THREE.Vector3(px,py,pz),.007,0x607a36)
      const tint=choose(blooms[palette])
      for(let k=0;k<3;k++) {
        place(bloom,tint,px,py,pz,.128,.128,.128,k===2?-PI/2:.23,a+PI*k/2,rand()*PI)
      }
    }
  }
  for (const [side, centers] of [[-1, [-45.5, -20.5, 16, 29]], [1, [-36, -10, 17.5, 30.5, 58.5]]]) {
    for (const z of centers) {
      const color = z === 16 ? 1 : choose([0, 0, 1, 1, 2])
      const tall = z === 16 || rand() > .52
      for (const s of [-1, 1]) {
        const where = z + 3.31 * s
        if (side > 0 && terraces.some(t => Math.abs(t - where) < 2)) continue
        planter(side, where, tall, color)
      }
    }
  }

  const copper = 0xae763d, wood = 0x663817, iron = 0x343032
  const back = new THREE.TorusGeometry(.181, .016, 7, 20, PI)
  for (const z of terraces) {
    const x = 7.16
    solids.push({x, z, hx: .432, hz: .92})
    place(round, iron, x, .174, z, .262, .048, .262)
    place(round, iron, x, .533, z, .056, .689, .056)
    place(round, wood, x, .876, z, .401, .048, .401)
    place(round, 0xf3dfbc, x, .902, z, .388, .013, .388)
    place(ring, copper, x, .877, z, .396, .396, .336, PI / 2)
    place(round, wood, x, 1.732, z, .022, 1.697, .022)
    place(cloth, 0xffffff, x, 0, z)
    place(pearl, copper, x, 2.559, z, .052, .038, .052)
    for (let i = 0; i < 8; i++) {
      const a = i * PI / 4
      place(rod, wood, x + .541 * sin(a), 2.391, z + .541 * cos(a), .009, 1.119, .009, 1.835, a)
      place(rod, copper, x + .263 * sin(a), 2.236, z + .263 * cos(a), .007, .631, .007, 1.005, a)
    }
    for (const s of [-1, 1]) {
      const cz = z + s * .623
      // Bentwood bistro chairs and porcelain cups.
      for (const i of [-1, 1]) {
        for (const j of [-1, 1]) {
          place(rod, wood, x + i * .146, .378, cz + j * .146, .014, .46, .014, -.104 * j, 0, .104 * i)
        }
        place(rod, copper, x + i * .18, .732, cz + s * .166, .016, .337, .016, .18 * s)
      }
      place(round, copper, x, .596, cz, .217, .033, .217)
      place(round, 0x492323, x, .618, cz, .203, .023, .203)
      place(ring, wood, x, .383, cz, .211, .211, .211, PI / 2)
      place(back, copper, x, .892, cz + s * .194, 1, 1, 1, .18 * s)
      place(ring, wood, x, .864, cz + s * .187, .12, .188, .13, .18 * s)
      place(rod, wood, x, .649, cz + s * .148, .012, .089, .012, .18 * s)
      const cup = z + s * .25
      place(round, 0xffedcd, x - .046, .917, cup, .085, .011, .085)
      place(round, 0xfff8ec, x - .046, .96, cup, .048, .083, .048)
      place(round, 0x502f18, x - .046, 1.002, cup, .041, .003, .041)
      place(ring, 0xfff8ec, x - .102, .964, cup, .026, .026, .07)
    }
  }
  for (const [geometry, parts] of batches) {
    const material = surfaces.get(geometry) ?? (geometry === cloth
      ? new THREE.MeshLambertMaterial({side: THREE.DoubleSide, vertexColors:true}) : m)
    const mesh = new THREE.InstancedMesh(geometry, material, parts.length)
    mesh.name = 'Café terraces and planters'
    parts.forEach(([matrix, tint], i) => { mesh.setMatrixAt(i, matrix); mesh.setColorAt(i, tint) })
    mesh.castShadow = mesh.receiveShadow = geometry !== contact
    scene.add(mesh)
  }
}
