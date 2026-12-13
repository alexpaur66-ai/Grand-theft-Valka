import * as T from 'three'
import { Batch, landscapeTexture as texture, randomLandscape as random } from './landscape.js'
import { arboretum } from './lindens.js'
import { gardenFloor, roseBeds, plantBorders } from './park-flora.js'
import { buildPavilion, gateFinish } from './pavilion.js'
import { buildPromenade } from './boulevard.js'
import {
  centerX, centerZ, lawn, gateHalf, parkSides, parkTrees, parkLamps, parkBenches
} from './park-walk.js'

const { PI, sin, cos } = Math
const tau = PI * 2
const stone = 0xc3ac8b, ivory = 0xe7d2ac, brass = 0xddad57, iron = 0x203533
const quad = new T.PlaneGeometry()
const ball = new T.IcosahedronGeometry(1)
export function buildAvenueTrees(scene,locations) {
  return arboretum(scene,locations)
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

function gardenWall(scene,structure,lights,twilight) {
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
  wall.build(scene,'Kampa · sandstone piers',gateFinish(new T.MeshLambertMaterial({map:blocks,vertexColors:true}),twilight))
  function finish(batch,map,name,side=T.DoubleSide) {
    batch.build(scene,name,gateFinish(new T.MeshLambertMaterial({
      map,vertexColors:true,side,alphaTest:.37,alphaToCoverage:true
    }),twilight))
  }
  finish(rails,texture(512,212,fencePattern),'Kampa · wrought iron')
  finish(gates,texture(1024,640,gatePattern),'Kampa · gates')
  finish(headers,texture(1024,256,gateCrest),'Kampa · park signs',T.FrontSide)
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
      const strip=[wood,0x864723,0x92502a][k]
      add(0,.596,.17*k-.17,2,.079,.153,strip)
      add(0,.814+.13*k,-.234-.024*k,2,.107,.067,strip,-.16)
      for(const s of [-1,1]) {
        add(s*.76,.82+.13*k,-.198-.024*k,.029,.028,.012,brass,-.16)
      }
    }
  }
  for(const {x,z} of parkLamps)lamp(x,z)
  for(const {x,z,yaw} of parkBenches)bench(x,z,yaw)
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
      for(const s of [-1,1]) {
        p.save()
        p.translate(32,57)
        p.scale(s,1)
        p.beginPath()
        p.moveTo(0,-4)
        for(const [x,y] of [[15,-1],[12,-11],[29,-18],[21,-21],[24,-34],[10,-28],[11,-43],[5,-38],[0,-55]]) {
          p.lineTo(x,y)
        }
        p.fill()
        p.restore()
        p.fillStyle='#bc8c5c'
      }
      p.fillRect(31,17,2,47)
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
  const twilight={value:0}
  const beds=roseBeds()
  gardenFloor(scene,beds,twilight)
  gardenWall(scene,structure,lights,twilight)
  furniture(structure,lights)
  const glow=buildPavilion(scene,structure,lights,twilight)
  const wind=arboretum(scene,parkTrees,true)
  const flowers=plantBorders(scene,beds,twilight)
  const walk=buildPromenade(scene)
  const drift=fallingLeaves(scene,parkTrees)
  drift(0)
  return (time,night,camera,quality,player)=>{
    twilight.value=night??0
    glow(twilight.value)
    flowers(time,camera,quality)
    wind(time,night,camera,quality)
    walk(time,player??camera?.position,camera,quality,night)
    drift(time)
  }
}
