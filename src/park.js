import * as T from 'three'
import {
  centerX, centerZ, lawn, gateHalf, parkSides, parkTrees, parkLamps, parkBenches,
  pavilionSteps, pavilionPosts
} from './park-walk.js'

const { PI, sin, cos } = Math
const tau = PI * 2
const up = new T.Vector3(0, 1, 0)
const stone = 0xc3ac8b, ivory = 0xe7d2ac, brass = 0xddad57, iron = 0x203533
const cube = new T.BoxGeometry()
const quad = new T.PlaneGeometry()
const ball = new T.IcosahedronGeometry(1)
const rods = new Map()
const random = seed => () => (seed = Math.imul(seed, 1664525) + 1013904223 >>> 0) / 4294967296

function texture(w,h,paint) {
  const c = document.createElement('canvas')
  c.width=w
  c.height=h
  paint(c.getContext('2d'))
  const map = new T.CanvasTexture(c)
  map.colorSpace = T.SRGBColorSpace
  map.anisotropy = 4
  return map
}

// Combine even the tapered, oblique pieces into a single static mesh per material.
class Batch {
  constructor() {
    this.points=[]
    this.normals=[]
    this.colors=[]
    this.uv=[]
    this.faces=[]
    this.item=new T.Object3D()
    this.normalMatrix=new T.Matrix3()
    this.v=new T.Vector3()
    this.tint=new T.Color()
  }
  add(geo,color,x,y,z,w=1,h=1,d=1,yaw=0,pitch=0,roll=0) {
    const {item,normalMatrix,v,tint} = this
    const base = this.points.length/3
    item.position.set(x,y,z)
    item.scale.set(w,h,d)
    if (yaw.isQuaternion) item.quaternion.copy(yaw)
    else item.rotation.set(pitch,yaw,roll,'YXZ')
    item.updateMatrix()
    normalMatrix.getNormalMatrix(item.matrix)
    tint.set(color)
    const {position,normal,uv} = geo.attributes
    for (let i=0;i<position.count;i++) {
      v.fromBufferAttribute(position,i).applyMatrix4(item.matrix)
      this.points.push(v.x,v.y,v.z)
      v.fromBufferAttribute(normal,i).applyNormalMatrix(normalMatrix)
      this.normals.push(v.x,v.y,v.z)
      this.colors.push(tint.r,tint.g,tint.b)
      this.uv.push(uv.getX(i),uv.getY(i))
    }
    if (geo.index) for (const i of geo.index.array) this.faces.push(base+i)
    else for (let i=0;i<position.count;i++) this.faces.push(base+i)
  }
  box(...args) { this.add(cube,...args) }
  rod(a,b,r,color,taper=1,n=6) {
    const key = taper+'-'+n
    if (!rods.has(key)) rods.set(key,new T.CylinderGeometry(taper,1,1,n,1,true))
    const offset=new T.Vector3(b[0]-a[0],b[1]-a[1],b[2]-a[2])
    const h=offset.length()
    const rotation=new T.Quaternion().setFromUnitVectors(up,offset.normalize())
    this.add(rods.get(key),color,(a[0]+b[0])/2,(a[1]+b[1])/2,(a[2]+b[2])/2,r,h,r,rotation)
  }
  build(scene,name,material,cast=true) {
    if (!this.faces.length) return
    const geo=new T.BufferGeometry()
    geo.setIndex(this.faces)
    geo.setAttribute('position',new T.Float32BufferAttribute(this.points,3))
    geo.setAttribute('normal',new T.Float32BufferAttribute(this.normals,3))
    geo.setAttribute('color',new T.Float32BufferAttribute(this.colors,3))
    geo.setAttribute('uv',new T.Float32BufferAttribute(this.uv,2))
    const mesh=new T.Mesh(geo,material)
    mesh.name=name
    mesh.castShadow=cast
    mesh.receiveShadow=true
    scene.add(mesh)
    return mesh
  }
}

function paintedBark(p) {
  const rand = random(356)
  p.fillStyle='#9f8b70'
  p.fillRect(0,0,256,512)
  for(let i=0;i<2400;i++) {
    const x=rand()*256,y=rand()*550
    p.lineWidth=rand()**3*9+.6
    p.strokeStyle=rand()<.51?'#f1deb341':'#24150f67'
    p.beginPath()
    p.moveTo(x,y)
    p.quadraticCurveTo(x+rand()*12-5,y-12,x+rand()*7-3,y-rand()*91)
    p.stroke()
  }
}

// A branch silhouette carries small forked twigs and individually lit leaves.
// Project it on crossing, tilted planes at each branch tip, never onto the whole tree.
function paintedSpray(p) {
  const rand=random(4567)
  const half=new Path2D()
  half.moveTo(0,0)
  half.lineTo(0,-19)
  half.lineTo(3,-14)
  half.lineTo(5,-16)
  half.lineTo(4,-11)
  half.lineTo(8,-13)
  half.lineTo(6,-7)
  half.quadraticCurveTo(8,-3,0,0)
  // Paint from sheltered, dark lower twigs to the sunlit outer ones.
  function twig(x,y,angle,length,level,light) {
    const dx=x+length*sin(angle), dy=y-length*cos(angle)
    p.strokeStyle='#514232'
    p.lineWidth=.85+level*.81
    p.beginPath()
    p.moveTo(x,y)
    p.lineTo(dx,dy)
    p.stroke()
    if (level>0) {
      for(let i=-1;i<=1;i++) {
        const a=angle+i*(.62+rand()*.45)+rand()*.48-.24
        twig(dx,dy,a,length*(.59+rand()*.2),level-1,light*1.065)
      }
    } else {
      for(let i=0;i<17;i++) {
        const a=rand()*tau, r=Math.sqrt(rand())*29
        const hue=43+rand()*36, value=(32+rand()*53)*light
        const s=.45+rand()*.74
        p.save()
        p.translate(dx+r*sin(a),dy+r*cos(a))
        p.rotate(a+rand()-.5)
        p.scale(s,s)
        p.fillStyle='hsl('+hue+', 23%, '+value+'%)'
        p.fill(half)
        p.scale(-1,1)
        p.fillStyle='hsl('+hue+', 27%, '+value*.74+'%)'
        p.fill(half)
        p.restore()
      }
    }
  }
  for(const a of [-1.77,1.58,-.91,.77,-.18,.18]) twig(256,324,a,78,3,1-.167*Math.abs(a))
}

function paintedShade(p) {
  const g=p.createRadialGradient(64,64,0,64,64,64)
  g.addColorStop(0,'#1c130bdf')
  g.addColorStop(.26,'#1c130baa')
  g.addColorStop(.62,'#19170c79')
  g.addColorStop(1,'#15100600')
  p.fillStyle=g
  p.fillRect(0,0,128,128)
}

let barkMaterial, crownMaterial, shadeMaterial
function arboretum(scene,locations,park) {
  if (!locations.length) return
  const rand=random(park?3214:8175)
  const trunks=new Batch(), leaves=new Batch(), shadows=new Batch()
  const colors=[0x8caa4c,0x7d9440,0x607e4a,0x739045,0x93af4a,0xadad47,0xe6a13a,0xd8853f,0x6a9758,0xb96d3c]
  for(const {x,z} of locations) {
    const floor=park?lawn:.15
    const base=park?1.95+rand()*1.25:4.22+rand()*.35
    const breadth=(park?1.12:.9)*(.84+rand()*.43)
    const length=1.03+.22*sin(x/2.5+z*.91)
    const height=base+3.1*breadth*length
    const hue=new T.Color(colors[Math.floor(rand()*colors.length)])
    const heart=[x+rand()*.48-.24,height,z+rand()*.5-.25]
    const first=[heart[0],base,heart[2]]
    const brown=rand()<.52?0xb6ac9c:0x9b866f
    trunks.rod([x,floor,z],[x,floor+.46,z],.38*breadth,brown,.64,9)
    trunks.rod([x,floor+.31,z],[heart[0],base+.16,heart[2]],.244*breadth,brown,.8,9)
    trunks.rod(first,heart,.193*breadth,brown,.49,7)
    for(let i=0;i<9;i++) {
      const a=i*2.39+rand()*.45
      const f=i/9
      const radius=breadth*(2.51-1.46*f+rand()*.91)
      const point=(rad,y)=>[heart[0]+sin(a)*rad,y,heart[2]+cos(a)*rad]
      const fork=point(radius*.47,base+(.72+f*3.1)*breadth*length)
      fork[2]+=.34*cos(i*3.9)
      const tip=point(radius,base+(2.19+f*3.62+rand()*.75)*breadth*length)
      trunks.rod(point(0,base+2.6*f*breadth*length),fork,.118*breadth,brown,.67,5)
      const start=fork.map((v,j)=>v+.035*(v-tip[j]))
      trunks.rod(start,tip,.079*breadth,brown,.18,5)
      if(i%2===0) {
        const spur=point(radius*1.14,tip[1]-.54*breadth)
        spur[0]+=.73*cos(a)
        spur[2]-=.73*sin(a)
        trunks.rod(fork,spur,.056*breadth,brown,.16,4)
      }
      for(let k=0;k<6;k++) {
        const direction=a+k*2.4
        const reach=(k===0?0:rand()*.96)*breadth
        const cx=tip[0]+reach*cos(direction),cz=tip[2]+reach*sin(direction)
        const layer=rand()-.41
        const size=(2.69+rand()*1.79)*breadth
        const light=.31+.44*f+.42*rand()-.09*sin(a)-.2*cos(a)+.21*layer
        const tint=hue.clone().multiplyScalar(Math.max(.12,light)*1.62)
        const pitch=rand()*1.86-.93,roll=rand()*1.3-.65
        const extent=.5*size*cos(pitch)*(cos(roll)+Math.abs(sin(roll)))
        const cy=Math.max(tip[1]+layer*breadth,(park ? 2.14 : 4.22)+extent)
        leaves.add(quad,tint,cx,cy,cz,size,size,1,direction,pitch,roll)
      }
    }
    shadows.add(quad,0xffffff,x,floor+(park ? .007 : .022),z,1.99,2.1,1,0,-PI/2)
    if (park) shadows.add(quad,0xbcc4a1,x+1.5,floor+.006,z+2.1,10*breadth,12*breadth,1,-.4,-PI/2)
  }
  barkMaterial ??= new T.MeshLambertMaterial({map:texture(256,512,paintedBark),vertexColors:true})
  crownMaterial ??= new T.MeshBasicMaterial({
    map:texture(512,512,paintedSpray),vertexColors:true,side:T.DoubleSide,alphaTest:.39,alphaToCoverage:true
  })
  shadeMaterial ??= new T.MeshBasicMaterial({
    map:texture(128,128,paintedShade),vertexColors:true,transparent:true,opacity:.76,depthWrite:false
  })
  trunks.build(scene,'Lindens · trunks',barkMaterial)
  leaves.build(scene,'Lindens · crowns',crownMaterial)
  shadows.build(scene,'Lindens · contact',shadeMaterial,false)
}

export function buildAvenueTrees(scene,locations) {
  arboretum(scene,locations,false)
}

// A single overhead painting keeps all the intersections in the gravel paths
// flush and bakes the shade at the feet of the walls and the pavilion.
function gardenFloor(scene) {
  const rand=random(132)
  const map=texture(1536,2048,p=>{
    p.fillStyle='#80913e'
    p.fillRect(0,0,1536,2048)
    for (let i=0;i<1300;i++) {
      const x=rand()*1536, y=rand()*2048, radius=rand()*150+10
      const g=p.createRadialGradient(x,y,0,x,y,radius)
      g.addColorStop(0,rand()<.48?'#eed07c34':'#173e2257')
      g.addColorStop(1,'#61511800')
      p.fillStyle=g
      p.fillRect(x-radius,y-radius,radius*2,radius*2)
    }
    for (let i=0;i<47000;i++) {
      p.fillStyle=rand()<.47?'#ffeb733e':'#0e351b40'
      p.fillRect(rand()*1536,rand()*2048,rand()*4+1,rand()*5+1)
    }
    p.save()
    p.setTransform(1536/87,0,0,2048/117,768,1024)
    for (const [width,color] of [[4.83,'#535838'],[4.64,'#c7bd98'],[4.29,'#c39d70'],[3.86,'#e1c298']]) {
      p.lineWidth=width
      p.strokeStyle=color
      p.beginPath()
      p.moveTo(-44,0)
      p.lineTo(44,0)
      p.moveTo(0,-59)
      p.lineTo(0,59)
      p.stroke()
      p.beginPath()
      p.roundRect(-33,-48,66,96,12)
      p.lineWidth=width-1.11
      p.stroke()
      p.beginPath()
      p.arc(0,0,14.4,0,tau)
      p.stroke()
      p.fillStyle=color
      p.fill()
    }
    const shade=p.createRadialGradient(0,0,6.6,0,0,11)
    shade.addColorStop(0,'#1d1207dc')
    shade.addColorStop(.46,'#38230e3f')
    shade.addColorStop(1,'#2a170400')
    p.fillStyle=shade
    p.fillRect(-11,-11,22,22)
    p.restore()
    for (let i=0;i<16;i++) {
      p.lineWidth=5
      p.strokeStyle='#241f0a14'
      p.strokeRect(i*4,i*4,1536-i*8,2048-i*8)
    }
    const pixels=p.getImageData(0,0,1536,2048)
    const rgb=pixels.data
    for (let i=0;i<rgb.length;i+=4) {
      const n=(rand()-.5)*53
      rgb[i]+=n
      rgb[i+1]+=n
      rgb[i+2]+=n
    }
    p.putImageData(pixels,0,0)
    for (let i=0;i<8000;i++) {
      p.fillStyle=rand()<.5?'#c96621ae':'#ebc055cc'
      p.fillRect(rand()*1536,rand()*2048,rand()*3+1,rand()*2+1)
    }
  })
  map.anisotropy=8
  const mesh=new T.Mesh(new T.PlaneGeometry(87,117),new T.MeshLambertMaterial({map}))
  mesh.name='Kampa · lawn and crushed gravel'
  mesh.rotation.x=-PI/2
  mesh.position.set(centerX,lawn,centerZ)
  mesh.receiveShadow=true
  scene.add(mesh)
}

function fencePattern(p) {
  p.fillStyle='#142121'
  p.fillRect(0,194,512,10)
  p.fillRect(0,38,512,9)
  p.fillRect(0,4,512,9)
  for(let i=0;i<12;i++) {
    const x=(i+.5)*512/12
    p.fillRect(x-3.5,0,7,212)
    p.fillStyle='#546259'
    p.fillRect(x-2,0,1.8,212)
    p.fillStyle='#142121'
    p.beginPath()
    p.moveTo(x,29)
    p.lineTo(x-15,44)
    p.lineTo(x,64)
    p.lineTo(x+15,44)
    p.fill()
    p.strokeStyle='#172628'
    p.lineWidth=5
    p.beginPath()
    p.arc(x+256/12,24,16,0,tau)
    p.stroke()
    p.beginPath()
    p.moveTo(x,109)
    p.bezierCurveTo(x+1,71,x+35,81,x+20,97)
    p.moveTo(x,109)
    p.bezierCurveTo(x-1,71,x-35,81,x-20,97)
    p.stroke()
    p.fillStyle='#a4824d'
    p.fillRect(x-4,38,8,7)
    p.fillStyle='#142121'
  }
}

function gatePattern(p) {
  p.fillStyle='#172422'
  for (let i=0;i<=36;i++) {
    const x=i*1024/36, y=151+92*((x-512)/512)**2
    p.fillRect(x-3,y,6,640-y)
    p.strokeStyle='#1f2c26'
    p.lineWidth=4
    p.beginPath()
    p.arc(x+14,528,12,0,tau)
    p.stroke()
    p.beginPath()
    p.arc(x+14,y+54,12,0,tau)
    p.stroke()
    p.fillStyle='#c69c58'
    p.beginPath()
    p.moveTo(x,y-38)
    p.quadraticCurveTo(x-19,y-5,x,y)
    p.quadraticCurveTo(x+19,y-5,x,y-38)
    p.fill()
    p.fillStyle='#172422'
  }
  for(const y of [145,174,217]) {
    p.lineWidth=13
    p.beginPath()
    p.moveTo(0,y+92)
    p.quadraticCurveTo(512,y-92,1024,y+92)
    p.stroke()
  }
  p.fillRect(500,168,24,470)
  p.fillRect(0,507,1024,10)
  p.fillRect(0,538,1024,92)
  p.fillStyle='#9e7940'
  p.fillRect(0,556,1024,4)
  p.fillRect(0,613,1024,4)
  for (const sign of [-1,1]) {
    p.save()
    p.translate(512,0)
    p.scale(sign,1)
    p.strokeStyle='#273c37'
    p.lineWidth=8
    for (let i=0; i<3; i++) {
      p.beginPath()
      p.moveTo(16,310+i*30)
      p.bezierCurveTo(170,443,258,172,140,105+i*25)
      p.bezierCurveTo(104,93,123,181,165,164)
      p.stroke()
    }
    p.beginPath()
    p.moveTo(16,475)
    p.bezierCurveTo(199,501,220,256,387,301)
    p.bezierCurveTo(476,351,308,451,316,358)
    p.stroke()
    p.beginPath()
    p.moveTo(478,481)
    p.bezierCurveTo(243,463,277,286,129,304)
    p.bezierCurveTo(27,319,126,444,152,371)
    p.stroke()
    p.restore()
  }
  for(const x of [256,768]) {
    p.fillStyle='#b88d4b'
    p.beginPath()
    p.arc(x,387,61,0,tau)
    p.fill()
    p.fillStyle='#193832'
    p.beginPath()
    p.arc(x,387,55,0,tau)
    p.fill()
    p.fillStyle='#e7c888'
    p.textAlign='center'
    p.font='italic bold 78px serif'
    p.fillText('K',x-3,412)
  }
}

// The enamel plaque stays on a fixed iron arch above the two open leaves.
function gateCrest(p) {
  p.strokeStyle='#182320'
  p.lineWidth=10
  for(const height of [200,235]) {
    p.beginPath()
    p.moveTo(0,height)
    p.quadraticCurveTo(512,height-174,1024,height)
    p.stroke()
  }
  p.lineWidth=5
  for(let i=0;i<32;i++) {
    const t=(i+.5)/32
    p.beginPath()
    p.arc(1024*t,217.5-348*t*(1-t),13,0,tau)
    p.stroke()
  }
  for(const sign of [-1,1]) {
    p.save()
    p.translate(512,0)
    p.scale(sign,1)
    p.beginPath()
    p.moveTo(498,188)
    p.bezierCurveTo(409,37,310,64,351,150)
    p.bezierCurveTo(425,148,411,93,371,117)
    p.stroke()
    p.restore()
  }
  const enamel=p.createLinearGradient(0,49,0,176)
  enamel.addColorStop(0,'#38615b')
  enamel.addColorStop(.52,'#172d2a')
  enamel.addColorStop(1,'#0d1d1b')
  p.fillStyle=enamel
  p.strokeStyle='#efc367'
  p.lineWidth=6
  p.beginPath()
  p.roundRect(174,49,676,127,33)
  p.fill()
  p.stroke()
  p.lineWidth=2
  p.beginPath()
  p.roundRect(185,60,654,105,24)
  p.stroke()
  p.fillStyle='#ffe3ab'
  p.font='bold 61px serif'
  p.textAlign='center'
  p.fillText('SADY NA KAMPĚ',512,133,623)
}

function sandstone(p) {
  const rand=random(981)
  p.fillStyle='#efe6d9'
  p.fillRect(0,0,512,512)
  for(let i=0;i<1640;i++) {
    const x=rand()*512,y=rand()*512,r=rand()**3*40+2
    const g=p.createRadialGradient(x,y,0,x,y,r)
    g.addColorStop(0,rand()<.52?'#67451e31':'#ffffff81')
    g.addColorStop(1,'#88684700')
    p.fillStyle=g
    p.fillRect(x-r,y-r,2*r,2*r)
  }
  for(let row=0;row<4;row++) {
    for(let i=-1;i<2;i++) {
      const x=i*256+(row%2)*128, y=row*128
      p.fillStyle='#52372163'
      p.fillRect(x,y,256,2)
      p.fillRect(x,y,2,128)
      p.fillStyle='#ffffff86'
      p.fillRect(x+2,y+2,252,4)
      p.fillRect(x+2,y+2,4,126)
    }
  }
  const pixels=p.getImageData(0,0,512,512)
  const rgb=pixels.data
  for(let i=0;i<rgb.length;i+=4) {
    const grit=rand()*34-17-(rand()<.017?rand()*80:0)
    rgb[i]+=grit
    rgb[i+1]+=grit
    rgb[i+2]+=grit
  }
  p.putImageData(pixels,0,0)
}

function gardenWall(scene,structure,lights) {
  const rails=new Batch(),gates=new Batch(),headers=new Batch(),wall=new Batch()
  const panels=parkSides[0].leaves.map(({side})=>{
    const panel=quad.clone()
    const uv=panel.attributes.uv
    for(let i=0;i<uv.count;i++) uv.setX(i,uv.getX(i)*.5+(side<0 ? .5 : 0))
    return panel
  })
  function pier(x,z,gate) {
    const w=gate ? .82 : .421,h=gate ? 2.54 : 1.04
    wall.box(stone,x,lawn+h/2,z,w,h,w)
    wall.box(0x9e896f,x,lawn+.14,z,w+.14,.28,w+.14)
    structure.box(ivory,x,lawn+h+.06,z,w+.154,.12,w+.154)
    if (gate) {
      structure.box(stone,x,lawn+h+.172,z,w+.041,.13,w+.041)
      structure.box(0x957957,x,.636,z,w+.062,.38,w+.062)
      structure.box(ivory,x,.847,z,w+.124,.084,w+.124)
      structure.box(0xb09572,x,2.526,z,w+.077,.076,w+.077)
      structure.box(0x846d56,x,2.659,z,w+.147,.078,w+.147)
      structure.rod([x,2.911,z],[x,3.131,z],.314,iron,.46,8)
      lights.add(ball,0xffe6a3,x,3.335,z,.256,.269,.256)
      for (let j=0;j<6;j++) {
        const a=PI*j/3
        const base=[x+.145*sin(a),3.12,z+.145*cos(a)]
        const rim=[x+.267*sin(a),3.359,z+.267*cos(a)]
        const top=[x+.203*sin(a),3.541,z+.203*cos(a)]
        structure.rod(base,rim,.016,iron,1,4)
        structure.rod(rim,top,.016,iron,1,4)
      }
      structure.rod([x,3.523,z],[x,3.72,z],.236,iron,.081,8)
      structure.add(ball,brass,x,3.734,z,.039,.079,.039)
    }
  }
  for(const {yaw,half,at,leaves} of parkSides) {
    const point=(s,h,depth=0)=>{
      const {x,z}=at(s,depth)
      return [x,h,z]
    }
    const count=half>50 ? 9 : 7
    const section=(half-gateHalf)/count
    for(const sign of [-1,1]) {
      const mid=sign*(gateHalf+count*section/2)
      wall.box(0x9a866d,...point(mid,.305),count*section,.29,.326,yaw)
      structure.box(ivory,...point(mid,.465),count*section,.084,.367,yaw)
      structure.box(iron,...point(mid,1.35),count*section,.056,.076,yaw)
      for(let j=0;j<count;j++) {
        const a=sign*(gateHalf+j*section)
        const [px,,pz]=point(a,0)
        pier(px,pz,j===0)
        for(let l=0;l<3;l++) {
          const s=a+sign*(l+.5)*section/3
          rails.add(quad,0xffffff,...point(s,.915),section/3,.88,1,yaw)
        }
      }
    }
    const corner=at(half)
    pier(corner.x,corner.z,false)
    headers.add(quad,0xffffff,...point(0,3.239,-.031),6.49,1.52,1,yaw)
    headers.add(quad,0xffffff,...point(0,3.239,.031),6.49,1.52,1,yaw+PI)
    leaves.forEach(({hinge,tip,width,yaw:angle},index)=>{
      const x=(hinge.x+tip.x)/2, z=(hinge.z+tip.z)/2
      gates.add(panels[index],0xffffff,x,2.016,z,width,3.8,1,angle)
      structure.box(iron,x,.248,z,width,.125,.11,angle)
      for(const post of [hinge,tip]) {
        const h=post===hinge ? 2.369 : 2.94
        structure.box(iron,post.x,.19+h/2,post.z,.108,h,.11,angle)
        structure.add(ball,brass,post.x,.253+h,post.z,.083,.124,.083)
      }
    })
  }
  // A world-aligned texture keeps the ashlar joints horizontal across the piers.
  for(let i=0;i<wall.points.length/3;i++) {
    const [x,y,z]=wall.points.slice(i*3,i*3+3)
    const horizontal=Math.abs(wall.normals[i*3+1])>.5
    wall.uv[i*2]=(Math.abs(wall.normals[i*3])>.5 ? z : x)/2.61
    wall.uv[i*2+1]=horizontal?z/2.61:(y-.15)/1.608
    const shade=Math.min(1,.54+(y-.15)*1.59)
    for(let c=0;c<3;c++) wall.colors[3*i+c]*=shade
  }
  const blocks=texture(512,512,sandstone)
  blocks.wrapS=blocks.wrapT=T.RepeatWrapping
  wall.build(scene,'Kampa · sandstone piers',new T.MeshLambertMaterial({map:blocks,vertexColors:true}))
  function finish(batch,map,name,side=T.DoubleSide) {
    batch.build(scene,name,new T.MeshLambertMaterial({
      map,vertexColors:true,side,alphaTest:.37,alphaToCoverage:true
    }))
  }
  finish(rails,texture(512,212,fencePattern),'Kampa · wrought iron')
  finish(gates,texture(1024,640,gatePattern),'Kampa · gates')
  finish(headers,texture(1024,256,gateCrest),'Kampa · park signs',T.FrontSide)
}

// Rose beds sit behind the wall. A few intersecting sprays give parallax at
// street level without one draw call (or one textured billboard) per flower.
function roseGardens(scene) {
  const rand=random(8981278)
  const flowers=texture(512,256,p=>{
    for (let i=0;i<94;i++) {
      const t=rand(),x=24+t*464,y=159-113*sin(PI*t)+rand()*89
      const angle=Math.atan2(240-x,235-y)
      const dx=x+99*sin(angle)
      p.beginPath()
      p.moveTo(dx,256)
      p.quadraticCurveTo(dx,y,x,y)
      p.strokeStyle='#403626'
      p.lineWidth=2.3
      p.stroke()
      for (let j=0;j<68;j++) {
        const a=rand()*tau
        const progress=rand()
        const ox=dx+(x-dx)*progress+13*sin(a)
        const oy=248+(y-248)*progress+13*cos(a)
        const light=13+rand()*12+(1-oy/256)*28
        p.fillStyle='hsl('+(64+rand()*40)+',42%,'+light+'%)'
        p.beginPath()
        p.ellipse(ox,oy,4+rand()*3,7+rand()*5,a,0,tau)
        p.fill()
      }
    }
    for (let i=0;i<37;i++) {
      const t=rand(),x=37+t*438,y=180-104*sin(PI*t)+rand()*88
      const hue=rand()<.37?24:347
      for (let j=0;j<19;j++) {
        const a=rand()*tau,r=rand()*13
        p.fillStyle='hsl('+(hue+rand()*14)+',81%,'+(34+rand()*44)+'%)'
        p.beginPath()
        p.ellipse(x+r*sin(a),y+r*cos(a),3+rand()*2,3+rand()*3,a,0,tau)
        p.fill()
      }
    }
  })
  const beds=new Batch(), contact=new Batch()
  function shrub(x,z,a,h) {
    for(let i=0;i<4;i++) {
      const angle=a+i*PI*.264
      const scale=h*(.84+rand()*.32)
      const tint=new T.Color(0xffffff).multiplyScalar(.41+rand()*.57)
      beds.add(quad,tint,x+rand()*.4-.2,lawn+.467*scale,z+rand()*.4-.2,
        h*1.73,scale,1,angle,rand()*.42-.21)
    }
    contact.add(quad,0xffffff,x,lawn+.009,z,3.54*h,2.38*h,1,a,-PI/2)
  }
  for(const s of [-1,1]) {
    for(const dir of [-1,1]) {
      for (const t of [5,6.6,8.2,9.7,16,17.4,23.1,24.5,26,34,35.6,37.1,38.5]) {
        const height=1.16+rand()*.61
        const ox=dir*(t+rand()*.31)
        shrub(centerX+ox,centerZ+(55.9+rand()*.33)*s,0,height)
        shrub(centerX+(41.1+rand()*.33)*s,centerZ+ox,PI/2,height)
      }
      for(const t of [45,46.6,48.2,49.8,51.4,53]) {
        shrub(centerX+(40.9+rand()*.42)*s,centerZ+t*dir,PI/2,1.3+rand()*.31)
      }
      for(let j=0;j<12;j++) {
        const a=.33+j*.08
        shrub(centerX+sin(a)*17.65*s,centerZ+cos(a)*17.65*dir,a,.92+rand()*.36)
      }
    }
  }
  beds.build(scene,'Kampa · rose gardens',new T.MeshBasicMaterial({
    map:flowers,vertexColors:true,side:T.DoubleSide,alphaTest:.39,alphaToCoverage:true
  }))
  contact.build(scene,'Kampa · shade beneath roses',shadeMaterial,false)
}

// At walking distance the stage shows the joints between the oak boards
// and the brass inlay at the edge, so the final riser is easy to see.
function stageFloor(scene) {
  const {radius,top}=pavilionSteps.at(-1)
  const rand=random(750)
  const map=texture(1024,1024,p=>{
    p.fillStyle='#422815'
    p.fillRect(0,0,1024,1024)
    for(let row=0; row<64; row++) {
      const y=row*16
      for(let x=-Math.floor(rand()*234);x<1024;x+=256) {
        p.fillStyle=['#a56739','#935932','#aa7448','#95623c','#b57f50'][Math.floor(rand()*5)]
        p.fillRect(x,y,255,15)
        for(let i=0;i<42;i++) {
          p.fillStyle=rand()<.4?'#4b231a2d':'#fff0c51e'
          p.fillRect(x+rand()*172,y+rand()*14,8+rand()*72,.81)
        }
        p.fillStyle='#372418c7'
        for(const pin of [4,248]) p.fillRect(x+pin,y+7,2,2)
      }
    }
    const edge=p.createRadialGradient(512,512,277,512,512,512)
    edge.addColorStop(0,'#2c140800')
    edge.addColorStop(1,'#2c140870')
    p.fillStyle=edge
    p.fillRect(0,0,1024,1024)
    for(const [r,w,color] of [[478,31,'#64311a'],[465,3,'#daac66'],[492,3,'#c39652']]) {
      p.strokeStyle=color
      p.lineWidth=w
      p.beginPath()
      for(let i=0;i<12;i++){
        const a=PI/12+i*PI/6
        p.lineTo(512+r*sin(a),512+r*cos(a))
      }
      p.closePath()
      p.stroke()
    }
  })
  const boards=new T.MeshLambertMaterial({map,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1})
  const floor=new T.Mesh(new T.CircleGeometry(radius,12,PI/12),boards)
  floor.name='Kampa · oak stage'
  floor.rotation.x=-PI/2
  floor.position.set(centerX,top,centerZ)
  floor.receiveShadow=true
  scene.add(floor)
}

// Twelve-bay cast-iron music pavilion. Each roof seam follows the same profile
// as its adjacent copper sheet, from the rolled eave to the brass finial.
function bandstand(structure,lights) {
  function drum(radius,top,y,h,color,n=12) {
    const shape=new T.CylinderGeometry(top,radius,h,n)
    structure.add(shape,color,centerX,y+h/2,centerZ,1,1,1,PI/n)
  }
  for (const [i,{radius,top}] of pavilionSteps.entries()) {
    const bottom=i ? pavilionSteps[i-1].top : lawn
    const last=i===pavilionSteps.length-1
    drum(radius,radius,bottom,top-bottom,last ? 0x976a41 : i%2 ? ivory : stone)
  }
  const roof=[
    [7.77,6.02,0x244237], [7.81,6.14,0xb58a44],
    [7.85,6.23,0x2a463f], [7.09,6.43,0x36645b], [5.45,7.16,0x438075],
    [5.26,7.27,0xd1a85d], [5.11,7.45,0x2b4d48], [5.07,7.8,0x488878],
    [4.88,8.35,0x518875], [4.47,8.9,0x52877d], [3.84,9.44,0x619883],
    [2.77,9.98,0x659683], [1.32,10.43,0x5d927d], [.87,10.76,0x36554a],
    [.89,10.97,brass], [.95,11.06,0x36554a]
  ]
  for (let i=1;i<roof.length;i++) {
    const [r1,h1]=roof[i-1],[r2,h2,color]=roof[i]
    drum(r1,r2,h1,h2-h1,color)
  }
  const point=(a,r,y)=>[centerX+r*sin(a),y,centerZ+r*cos(a)]
  for(const [i,{angle:a,opening}] of pavilionPosts.entries()) {
    const post=(y,r,h,c,taper=1)=>structure.rod(point(a,6.28,y),point(a,6.28,y+h),r,c,taper,8)
    post(1.48,.204,.45,iron,.91)
    post(1.93,.19,.61,0x496456,.86)
    post(2.54,.19,.115,brass)
    post(2.655,.134,2.658,ivory,.861)
    post(5.313,.156,.085,brass)
    post(5.398,.131,.35,iron,1.8)
    post(5.748,.253,.34,0x688172)
    for (let j=3;j<roof.length;j++) {
      const [r1,h1]=roof[j-1],[r2,h2]=roof[j]
      structure.rod(point(a,r1,h1+.035),point(a,r2,h2+.035),.044,0x365f51,1,4)
    }
    const b=a+PI/6
    const mid=a+PI/12
    const rail=(h,r,c)=>structure.rod(point(a,6.28,h),point(b,6.28,h),r,c,1,5)
    rail(5.64,.114,iron)
    rail(5.91,.14,ivory)
    for (const aa of [a,b]) {
      structure.rod(point(aa,6.28,4.59),point(mid,6.06,5.67),.076,0x425d50)
      structure.add(ball,brass,...point((aa+mid)/2,6.116,5.425),.125,.125,.125)
    }
    if(!opening) {
      rail(2.49,.062,brass)
      rail(1.67,.058,iron)
      structure.rod(point(a,6.28,1.64),point(b,6.28,2.49),.046,iron)
      structure.rod(point(b,6.28,1.64),point(a,6.28,2.49),.046,iron)
      structure.add(ball,brass,...point(mid,6.066,2.08),.132,.132,.132)
    }
    if (i%2===1) {
      structure.rod(point(a,6.96,5.59),point(a,6.96,6.11),.038,iron)
      lights.add(ball,0xffd98b,...point(a,6.96,5.439),.192,.234,.192)
    }
  }
  drum(.56,.36,11.06,.55,iron)
  structure.add(ball,brass,centerX,11.77,centerZ,.409,.458,.409)
  drum(.146,.012,12.12,1.73,brass)
}

function furniture(structure,lights) {
  const globe = new T.SphereGeometry(.203,7,4)
  function lamp(x,z) {
    const pole=(y,r,h,taper=1,c=iron)=>structure.rod([x,y,z],[x,y+h,z],r,c,taper,8)
    pole(lawn,.19,.32,.71)
    pole(.48,.131,.63,.74)
    pole(1.11,.121,.092,1,brass)
    pole(1.202,.078,2.52,.71)
    pole(3.722,.061,.274,2.82)
    pole(3.996,.222,.08)
    lights.add(globe,0xffe6aa,x,4.28,z,1.13,1.28,1.13)
    pole(4.434,.192,.212,.12)
  }
  function bench(x,z,yaw) {
    const wood=0x9a5d32
    function add(u,h,v,w,t,d,c,pitch=0) {
      structure.box(c,x+u*cos(yaw)+v*sin(yaw),h,z+v*cos(yaw)-u*sin(yaw),w,t,d,yaw,pitch)
    }
    for (const s of [-1,1]) {
      add(s*.76,.365,0,.098,.42,.409,iron)
      add(s*.76,.809,-.253,.069,.612,.069,iron,-.16)
      add(s*.91,.758,0,.064,.272,.062,iron)
      add(s*.91,.871,0,.071,.061,.487,iron)
    }
    for (let k=0;k<3;k++) {
      add(0,.596,.17*k-.17,2,.079,.153,wood)
      add(0,.814+.13*k,-.234-.024*k,2,.107,.067,wood,-.16)
    }
  }
  for(const {x,z} of parkLamps)lamp(x,z)
  for(const {x,z,yaw} of parkBenches)bench(x,z,yaw)
}

function promenade(scene) {
  // Walk the same rounded-rectangle centreline as the gravel promenade.
  const path = new T.Path()
  path.moveTo(-21,-48)
  path.lineTo(21,-48)
  path.absarc(21,-36,12,-PI/2,0)
  path.lineTo(33,36)
  path.absarc(21,36,12,0,PI/2)
  path.lineTo(-21,48)
  path.absarc(-21,36,12,PI/2,PI)
  path.lineTo(-33,-36)
  path.absarc(-21,-36,12,PI,1.5*PI)
  const length=path.getLength()
  const rand=random(587)
  const coats=[0xa64a32,0xc28b46,0x304349,0x6a4836,0x583346,0x29443b,0x504233,0x715741]
  const walkers=Array.from({length:16},(_,i)=>({
    start:i/16+.032*rand(),speed:i%2 ? 1.074 : 1.257,dir:i%2?1:-1,
    size:.914+.133*rand(),coat:coats[Math.floor(rand()*coats.length)],
    hair:rand()<.4?0xbb935c:0x382a23,skin:rand()<.72?0xebbc98:0xad7550
  }))
  const mesh=new T.InstancedMesh(new T.CylinderGeometry(.73,1,1,5),new T.MeshLambertMaterial(),14*walkers.length)
  mesh.name='Kampa · promenade'
  mesh.boundingSphere=new T.Sphere(new T.Vector3(centerX,1,centerZ),61)
  mesh.castShadow=mesh.receiveShadow=true
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage)
  scene.add(mesh)
  const item=new T.Object3D(), root=new T.Matrix4(), tint=new T.Color()
  let colors=true
  function pose(color,x,y,z,w,h,d,pitch=0) {
    item.position.set(x,y,z)
    item.rotation.set(pitch,0,0)
    item.scale.set(w,h,d)
    item.updateMatrix()
    if (colors) mesh.setColorAt(mesh.count,tint.setHex(color))
    mesh.setMatrixAt(mesh.count++,item.matrix.premultiply(root))
  }
  function update(time) {
    mesh.count=0
    for(const {start,speed,dir,size,coat,hair,skin} of walkers) {
      const distance=start*length+time*speed*dir
      const t=((distance%length)+length)%length/length
      const point=path.getPointAt(t), tangent=path.getTangentAt(t)
      const beat=tau*distance/(size*1.41)
      const hip=.894+.023*sin(2*beat)
      root.makeRotationY(Math.atan2(tangent.x*dir,tangent.y*dir))
      root.setPosition(centerX+point.x+.55*dir*tangent.y,lawn,centerZ+point.y-.55*dir*tangent.x)
      root.scale(item.scale.setScalar(size))
      pose(coat,0,hip+.216,0,.222,.65,.153)
      pose(skin,0,hip+.691,.026,.097,.238,.117)
      pose(hair,0,hip+.772,.009,.114,.118,.123)
      pose(0x443832,0,hip+.533,.012,.124,.092,.121)
      for (const side of [-1,1]) {
        const a=.39*cos(beat)*side
        const b=a-.1-.32*Math.max(0,side*sin(beat))
        const x=side*.09
        const z=sin(a)*.415
        pose(0x2e3336,x,hip-.204*cos(a),z*.5,.087,.443,.103,-a)
        pose(0x303436,x,hip-.412*cos(a)-.204*cos(b),z+.21*sin(b),.073,.448,.078,-b)
        pose(0x2e2219,x,hip-.406*cos(a)-.413*cos(b),z+.423*sin(b)+.05,.074,.092,.152)
        pose(coat,side*.174,hip+.334,-.15*sin(a),.079,.382,.078,a)
        pose(coat,side*.194,hip+.052,-.45*sin(a)+.045,.061,.303,.063,a-.28)
      }
    }
    mesh.instanceMatrix.needsUpdate=true
    colors=false
  }
  update(0)
  return update
}

function fallingLeaves(scene,trees) {
  // A slow tumble with a short rest on the ground. Each leaf returns to its
  // own crown between cycles, hidden briefly while it shrinks and unfurls.
  const rand=random(7206)
  const count=trees.length*3
  const mesh=new T.InstancedMesh(quad,new T.MeshBasicMaterial({
    side:T.DoubleSide,alphaTest:.5,
    map:texture(64,64,p=>{
      p.fillStyle='#ffedcd'
      p.beginPath()
      for(let j=0;j<20;j++) {
        const a=j*PI/10,r=j%2?18:30
        p.lineTo(32+r*sin(a),32+r*cos(a))
      }
      p.fill()
    })
  }),count)
  const item=new T.Object3D()
  const colors=[0xe29d39,0xc86a2f,0xcca341,0xf0cd48,0xb6aa3a]
  const leaves=Array.from({length:count},(_,i)=>{
    const {x,z}=trees[i%trees.length]
    mesh.setColorAt(i,new T.Color(colors[Math.floor(rand()*colors.length)]))
    return {x,z,phase:rand(),size:.073+rand()*.082,period:8+rand()*9}
  })
  mesh.name='Kampa · leaf fall'
  mesh.boundingSphere=new T.Sphere(new T.Vector3(centerX,3,centerZ),79)
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage)
  scene.add(mesh)
  return time=>{
    leaves.forEach(({x,z,phase,size,period},i)=>{
      const u=(time/period+phase)%1
      const t=Math.min(1,u/.62)
      const beat=t*13+phase*tau
      const resting=T.MathUtils.smoothstep(t,.931,1)
      const radius=size*Math.min(1,21*u,17*(1-u))
      const h=lawn+.009+(1-t)*(4.67+.34*cos(beat))
      item.position.set(x+1.6*sin(i)+.52*cos(beat),h,z+1.4*cos(i)+.74*sin(beat*.66)+t)
      item.rotation.set(PI/2+(1-resting)*.79*cos(beat*2),0,beat)
      item.scale.set(radius*.79,radius,1)
      item.updateMatrix()
      mesh.setMatrixAt(i,item.matrix)
    })
    mesh.instanceMatrix.needsUpdate=true
  }
}

export function buildPark(scene) {
  const structure=new Batch(), lights=new Batch()
  gardenFloor(scene)
  gardenWall(scene,structure,lights)
  bandstand(structure,lights)
  stageFloor(scene)
  furniture(structure,lights)
  structure.build(scene,'Kampa · stonework, lamps and pavilion',new T.MeshLambertMaterial({vertexColors:true}))
  lights.build(scene,'Kampa · lit globes',new T.MeshBasicMaterial({vertexColors:true,toneMapped:false}),false)
  arboretum(scene,parkTrees,true)
  roseGardens(scene)
  const walk=promenade(scene)
  const drift=fallingLeaves(scene,parkTrees)
  drift(0)
  return time=>{
    walk(time)
    drift(time)
  }
}
