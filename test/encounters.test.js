import test from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera, Scene, Vector3 } from 'three'
import { Journey, stops } from '../src/journey.js'
import { buildCitizen, streetCrowd } from '../src/people.js'
import { positionWalker } from '../src/boulevard.js'
import { dress } from '../src/citizens/profiles.js'
import { createRig, head, prop } from '../src/citizens/rig.js'
import { createCast, sightline, throughCrowd } from '../src/citizens/cast.js'
import { createEncounterScript, counter, gallery, welcome } from '../src/citizens/encounter-script.js'

const player={x:-5.62,y:1.82,z:16.51}
const cafe={x:6.13,y:1.82,z:-34.93}

test('the clerk offers the correct series and the café only receives it after a valid delivery',()=>{
  for(const detour of [false,true]) {
    const sample=createEncounterScript()
    const journey=new Journey()
    const stopsAt=goal=>journey.collect({...goal,active:true,speed:0},detour)
    assert.ok(sample(0,player,journey).clerk.hidden)
    assert.ok(stopsAt(stops.river))
    if(detour)assert.ok(stopsAt(stops.park))
    assert.ok(!sample(1,stops.studio,journey).clerk.hidden)
    assert.ok(stopsAt(stops.studio))
    const {clerk}=sample(2,player,journey)
    assert.ok(clerk.extend>.88&&!clerk.hidePrint)
    assert.equal(clerk.printCount,detour?3:1)
    assert.ok(journey.handoff(player))
    assert.ok(sample(2,player,journey).clerk.hidePrint)
    assert.ok(sample(3,player,journey).clerk.hold===0)
    const waiting=sample(14,cafe,journey)
    assert.ok(waiting.attendant.hidePrint&&waiting.attendant.hold>.92)
    assert.ok(!journey.handoff(stops.pickup))
    assert.ok(sample(14,cafe,journey).attendant.hidePrint)
    assert.ok(journey.handoff(cafe))
    const won=sample(14,cafe,journey)
    assert.ok(!won.attendant.hidePrint)
    assert.equal(won.attendant.printCount,clerk.printCount)
    assert.deepEqual(won,sample(14,cafe,journey))
    const free=new Journey('free')
    const arrival=sample(19,cafe,free)
    assert.ok(!arrival.attendant.hidden)
    assert.ok(Math.abs(arrival.attendant.z-gallery.z)<.001)
    assert.equal(arrival.attendant.walk,0)
    const reset=sample(0,cafe,free)
    assert.ok(reset.clerk.hidden&&reset.attendant.hidden)
  }
})

test('continuing from results, restoring an exhibit, retrying and racing keep the actors consistent',()=>{
  const sample=createEncounterScript()
  const run=new Journey('run')
  const free=new Journey('free')
  assert.ok(sample(0,cafe,free,0).attendant.hidden)
  assert.equal(sample(1,cafe,free,3).attendant.printCount,3)
  assert.ok(sample(2,cafe,new Journey('trial'),3).attendant.hidden)
  assert.equal(sample(3,player,run,3).clerk.printCount,1)
  assert.ok(run.handoff(player))
  assert.ok(sample(4,cafe,run,3).attendant.hidePrint)
  run.tick(30,cafe)
  assert.ok(sample(34,cafe,run,3).attendant.hidden)
  assert.ok(run.retry())
  assert.ok(!sample(35,player,run,3).clerk.hidePrint)
  assert.ok(run.handoff(player))
  assert.ok(sample(36,cafe,run,3).attendant.hidePrint)
  assert.ok(run.handoff(cafe))
  // Results may cover the canvas before a frame of stage 'won' is drawn.
  const start=sample(37,cafe,free,1).attendant
  assert.ok(Math.abs(start.z-welcome.z)<.13)
  assert.equal(start.printCount,1)
  let last=start.z
  for(let i=1;i<=300;i++) {
    const pose=sample(37+i/60,cafe,free,1).attendant
    assert.ok(Number.isFinite(pose.z)&&pose.z>=last-.01&&pose.z<=last+.026)
    assert.deepEqual(pose,sample(37+i/60,cafe,free,1).attendant)
    last=pose.z
  }
  assert.ok(Math.abs(last-gallery.z)<.001)
})

test('photo cards stay in frame at the retry spawn and leave the shop doors clear',()=>{
  const sample=createEncounterScript()
  const retry={x:-7.42,y:1.82,z:16}
  const camera=new PerspectiveCamera(64,16/9,.065,430)
  camera.position.copy(retry)
  camera.rotation.x=.015
  camera.updateMatrixWorld()
  const {clerk}=sample(10,retry,new Journey('run'))
  const p=dress({...clerk,style:2,y:.15,action:'print'})
  const pose=createRig().solve(p,10)
  for(const x of [-.075,.075])for(const y of [-.094,.094]) {
    const v=new Vector3(x,y,0).applyMatrix4(pose[prop]).project(camera)
    assert.ok(Math.abs(v.x)<.94&&Math.abs(v.y)<.8&&v.z<1)
  }
  assert.ok(Math.abs(clerk.z-stops.pickup.z)>.85)
  assert.ok(Math.abs(welcome.z-stops.delivery.z)>.85)
})

test('the three physical cards retract together, leaving no loose artwork',()=>{
  const scene=new Scene(),camera=new PerspectiveCamera(64,1,.05,110)
  camera.position.set(1,1.71,2)
  camera.lookAt(0,1.38,0)
  const update=buildCitizen(scene,{action:'print',style:9,uniform:'cafe'})
  for(const [printCount,hidePrint,expected] of [[1,false,1],[3,false,3],[3,true,0],[1,false,1]]) {
    update(1,camera.position,camera,'high',{printCount,hidePrint})
    let shown=0
    scene.traverseVisible(node=>{if(node.name.startsWith('Exposure '))shown++})
    assert.equal(shown,expected)
  }
})

test('the new sidewalk bend clears both workers, while the gallery stays visible',()=>{
  const eye={x:5.98,y:1.82,z:-33.076}
  const focus=createEncounterScript()(0,eye,new Journey('free'),3).focus
  const forward={x:1,z:0}
  const line=sightline(eye,forward,focus)
  const people=streetCrowd().map(dress).filter(p=>p.path)
  let crossed=0
  for(let i=0;i<1000;i++)for(const p of people) {
    positionWalker(p,i*.39)
    for(const home of [counter,welcome,gallery]) {
      assert.ok(Math.hypot(p.x-home.x,p.z-home.z)>1.24)
    }
    const front=p.x-eye.x
    if(front>0&&front<1.6&&Math.abs(p.z-eye.z)<.306+.697*front) {
      crossed++
      assert.equal(throughCrowd(p,eye,line),0)
    }
  }
  assert.ok(crossed>0)
})

test('seated viewers look up at the park screen without conversational head turns',()=>{
  const rig=createRig()
  const p=dress({style:4,x:159,z:146,y:1.54,seat:2.02,audience:true,action:'sit'})
  for(let t=0;t<42;t+=.166) {
    const pose=rig.solve(p,t)
    const gaze=new Vector3(0,0,1).transformDirection(pose[head])
    const pitch=Math.asin(gaze.y)
    assert.ok(pitch>.24&&pitch<.334)
    assert.ok(Math.abs(gaze.x)<.13)
  }
})

test('projector light follows the slide and close reaction shots use more detail than rear silhouettes',()=>{
  const scene=new Scene()
  const camera=new PerspectiveCamera(35,1.77,.05,110)
  const projection={x:156,y:3.9,z:146,power:0}
  const guest=dress({style:4,x:159,z:146,y:1.54,seat:2.02,heading:-Math.PI/2,
    action:'sit',audience:true,projection})
  const cast=createCast(scene,[guest])
  function show(x) {
    camera.position.set(x,2.77,146)
    camera.lookAt(guest.x,2.77,guest.z)
    cast([guest],3,camera.position,camera)
    return scene.children.find(m=>m.visible&&m.geometry?.instanceCount>0)
  }
  const front=show(156)
  const shader={uniforms:{},vertexShader:'',fragmentShader:''}
  front.material.onBeforeCompile(shader)
  const poses=shader.uniforms.castPose.value.image.data
  const dark=poses.slice()
  projection.power=1
  assert.equal(show(156),front)
  assert.ok(poses.every(Number.isFinite))
  assert.ok(poses.some((v,i)=>Math.abs(v-dark[i])>.15))
  projection.power=0
  show(156)
  assert.deepEqual(poses,dark)
  assert.ok(show(162).geometry.index.count<front.geometry.index.count*.25)
})
