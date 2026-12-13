import test from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera, Scene, Vector3 } from 'three'
import { boulevardCrowd, positionWalker } from '../src/boulevard.js'
import { buildCitizen, streetCrowd } from '../src/people.js'
import { inBox, onPavement, walkLimits, walls } from '../src/city.js'
import { coverage } from '../src/citizens/cast.js'
import { costume, equipment, umbrella } from '../src/citizens/figure.js'
import { passViewer } from '../src/citizens/passing.js'
import { makePortrait } from '../src/citizens/portrait.js'
import { dress, styles } from '../src/citizens/profiles.js'
import { bind, createRig, footfall, limbs } from '../src/citizens/rig.js'

function close(a,b,tolerance=1e-8) {
  assert.ok(Math.abs(a-b)<tolerance,`${a} vs ${b}`)
}

test('heel and toe stay on their planted contact points throughout stance',()=>{
  const rig=createRig()
  const p=dress({x:1,y:.15,z:14,path:true,stride:1.415,heading:.431})
  for(const s of [-1,1]) {
    const j=limbs[s===1?1:0]+3
    for(let i=0;i<1000;i++) {
      const t=i*.001
      p.beat=(t+(s<0?.5:0))%1
      const {pitch,y,z}=footfall(p,p.beat,s,{})
      const pivot=pitch>0?.166:-.066
      const gap=y-.086*Math.cos(pitch)-pivot*Math.sin(pitch)
      if(t<=.57) {
        close(gap,0)
        close(z-.086*Math.sin(pitch)+pivot*Math.cos(pitch)+p.stride*t,.285*p.stride+pivot)
      } else assert.ok(gap>=-1e-12)
      const pose=rig.solve(p,t)
      const [hip,knee,ankle]=pose.slice(j,j+3).map(m=>new Vector3().setFromMatrixPosition(m))
      close(hip.distanceTo(knee),.432)
      close(knee.distanceTo(ankle),.432)
    }
  }
})

test('the 10 minute crowd loop keeps companions separate, on pavement and outside walls',()=>{
  const people=[...streetCrowd(),...boulevardCrowd()].map(dress)
  const {minX,maxX,minZ,maxZ}=walkLimits
  const byX=[...people]
  for(let t=0;t<600;t+=.67) {
    for(const p of people) {
      if(p.path)positionWalker(p,t)
      assert.ok(p.x>minX&&p.x<maxX&&p.z>minZ&&p.z<maxZ)
      assert.ok(onPavement(p))
      assert.ok(!walls.some(b=>inBox(p,b,.28)))
      if(p.bounds)assert.ok(p.bounds(p))
    }
    byX.sort((a,b)=>a.x-b.x)
    for(let i=0;i<byX.length;i++) {
      const p=byX[i]
      for(let j=i+1;j<byX.length;j++) {
        const q=byX[j]
        if(q.x-p.x>.5)break
        assert.ok((q.z-p.z)**2+(q.x-p.x)**2>.5**2)
      }
    }
  }
})

test('all cuts and details have finite vertex data, valid joint references and matching dyes',()=>{
  const assets=new Set()
  for(const level of [0,1,2,3]) {
    assets.add(umbrella(level))
    for(let style=0;style<styles.length;style++)assets.add(costume({style},level))
    if(level>1)for(const bag of ['pack','satchel','tote','photo','guidebook'])assets.add(equipment({bag},level))
  }
  const dyes=dress({}).colors.length
  for(const asset of assets) {
    const {position,cut}=asset.attributes
    for(const a of Object.values(asset.attributes)) {
      assert.equal(a.count,position.count)
      assert.ok(a.array.every(Number.isFinite),asset.name)
    }
    assert.ok(asset.index.array.every(v=>v<position.count))
    for(let i=0;i<cut.count;i++) {
      const a=cut.getX(i),b=cut.getY(i),w=cut.getZ(i),d=cut.getW(i)
      assert.ok(bind[a]&&bind[b]&&w>=0&&w<=1&&d>=0&&d<dyes)
    }
  }
  for(const detail of [true,false]) {
    const {geometry}=makePortrait(2,detail)
    geometry.computeBoundingBox()
    const {min,max}=geometry.boundingBox
    assert.ok(min.y<-.095&&max.y>.11&&max.z>.098)
    assert.equal(geometry.attributes.cut,undefined)
  }
})

test('passers-by fade through a low car orbit, and remain below an overhead view',()=>{
  const p=dress({x:0,z:2})
  const car={x:0,z:0}
  assert.equal(coverage(p,{x:0,y:1.6,z:4},car),0)
  assert.equal(coverage(p,{x:0,y:7,z:4},car),1)
  assert.equal(coverage(p,{x:0,y:1.72,z:2},p),0)
  assert.equal(coverage(p,{x:0,y:1.72,z:2.7},p),1)
})

test('a scripted photographic print reaches, transfers, resets and follows world heading',()=>{
  const scene=new Scene(),camera=new PerspectiveCamera(65,1,.05,110)
  const give=buildCitizen(scene,{x:1,z:2,y:.15,action:'print',heading:Math.PI/2})
  camera.position.set(3.2,1.71,2)
  camera.lookAt(1,1.38,2)
  const print=scene.getObjectByName('Fotografie · hand print')
  const frame=pose=>give(1,camera.position,camera,'high',pose)
  frame({attention:1})
  assert.ok(print.visible)
  const rest=print.matrix.clone()
  frame({attention:1,extend:1})
  assert.ok(print.matrix.elements.every(Number.isFinite))
  assert.ok(print.matrix.elements[12]>rest.elements[12]+.2)
  frame({hidePrint:true})
  assert.equal(print.visible,false)
  frame({hidden:true})
  assert.ok(scene.children.every(item=>!item.visible))
  frame({attention:1})
  assert.ok(print.visible&&rest.equals(print.matrix))
})

test('pedestrian shadow silhouette survives detail and frustum transitions without a second body',()=>{
  const scene=new Scene(),camera=new PerspectiveCamera(60,1,.05,140)
  const update=buildCitizen(scene,{x:0,z:0})
  const shadow=scene.getObjectByName('Prague · pedestrian shadows')
  for(const [x,z,count] of [[0,2,1],[0,9,1],[0,20,1],[18,25,1],[0,50,0]]) {
    camera.position.set(x,1.68,z)
    camera.lookAt(x,1.68,0)
    update(.381,camera.position,camera,'high')
    assert.equal(shadow.visible,count>0)
    shadow.onBeforeShadow()
    assert.equal(shadow.geometry.instanceCount,count)
    shadow.onAfterShadow()
    assert.equal(shadow.geometry.instanceCount,0)
  }
})

test('a walker picks a clear side and turns smoothly around a pedestrian on the tram street',()=>{
  const p=dress(streetCrowd()[0])
  positionWalker(p,4)
  const viewer={x:p.x,z:p.z}
  for(const fps of [15,30,60]) {
    let last=null
    for(let frame=0;frame<8*fps;frame++) {
      const t=frame/fps
      positionWalker(p,t)
      passViewer(p,t,viewer,[p])
      assert.ok(p.bounds(p))
      assert.ok(Math.hypot(viewer.x-p.x,viewer.z-p.z)>.53)
      if(last)assert.ok(Math.hypot(last.x-p.x,last.z-p.z)*fps<2.1)
      last={x:p.x,z:p.z}
    }
    assert.equal(p.offsetStep,0)
  }
})

test('rain cover is optional and cannot displace a camera or a print',()=>{
  const camera=new PerspectiveCamera(65,1,.05,110)
  camera.position.set(0,1.67,3)
  camera.lookAt(0,1.27,0)
  for(const action of ['wait','photo','print']) {
    const scene=new Scene()
    const update=buildCitizen(scene,{action,style:1})
    const showing=()=>scene.children.some(m=>m.visible&&m.name.endsWith('umbrella'))
    update(1,camera.position,camera,'high',{umbrella:true,night:1})
    assert.equal(showing(),action==='wait')
    update(2,camera.position,camera,'high',{night:0})
    assert.equal(showing(),false)
  }
})

test('spectators can wave with either hand while keeping a low flyby detail cap',()=>{
  const camera=new PerspectiveCamera(65,1.78,.05,110)
  const rig=createRig()
  camera.position.set(0,1.68,2)
  camera.lookAt(0,1.37,0)
  for(const side of [-1,1]) {
    const scene=new Scene(),i=side===1?1:0
    const opts={style:0,x:0,z:0,action:'cheer',side,maxDetail:2}
    const update=buildCitizen(scene,opts)
    update(1,camera.position,camera,'high')
    const body=scene.children.find(m=>m.visible&&m.name.startsWith('Prague · citizens'))
    assert.equal(body.geometry.index,costume(opts,2).index)
    let nearest=1,furthest=0
    for(let t=0;t<4;t+=.065) {
      const joints=rig.solve(dress(opts),t)
      const hand=joints[limbs[i]+2].elements
      const support=joints[limbs[1-i]+2].elements
      assert.ok(hand[13]>1.742&&support[13]<1.397)
      nearest=Math.min(nearest,side*hand[12])
      furthest=Math.max(furthest,side*hand[12])
    }
    assert.ok(furthest-nearest>.136)
  }
})
