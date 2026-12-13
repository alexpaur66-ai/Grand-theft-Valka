import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import { TurnAssist, bendDirection } from '../src/assist.js'
import { distance, roadLimits } from '../src/city.js'
import { Vehicle, contact, footprint, startPose } from '../src/driving.js'
import { createDuel } from '../src/duel.js'
import { clearance } from '../src/duel/tactics.js'
import { circuit, directions, Journey } from '../src/journey.js'
import { buildTransit } from '../src/transit.js'

// Only substitute the paint surface. Geometry, LOD, driver rig, lamps and
// the tram controller below are the same ones used by the WebGL renderer.
function canvas(t){
  const ctx={
    fillRect(){},strokeRect(){},fillText(){},beginPath(){},arc(){},fill(){},
    createRadialGradient(){return {addColorStop(){}}},createLinearGradient(){return {addColorStop(){}}},
    createImageData(w,h){return {data:new Uint8ClampedArray(w*h*4)}},putImageData(){},
    save(){},translate(){},rotate(){},moveTo(){},lineTo(){},stroke(){},restore(){}
  }
  const original=globalThis.document
  globalThis.document={createElement:()=>({getContext:()=>ctx})}
  t.after(()=>{
    if(original===undefined)delete globalThis.document
    else globalThis.document=original
  })
}

test('the Radlice takes each gate on the road at a consistent pace, then brakes beyond the line',()=>{
  const race=createDuel(null)
  const r=race.rival
  const finishes=[]
  for(const hz of [4,24,60,90,144]){
    race.reset(true)
    assert.equal(race.rival,r)
    assert.equal(r.index,0)
    assert.equal(r.finishTime,null)
    assert.ok(r.brake,'brake lamps stay lit on the grid')
    assert.ok(distance(r,startPose)>5)
    const dt=1/hz
    for(let i=0;i<hz*78;i++){
      const old={x:r.x,z:r.z,index:r.index}
      race.step(dt,null,(i+1)*dt)
      assert.ok(distance(r,old)<20.7*dt,'unphysical jump')
      assert.ok(r.throttle>=0&&r.throttle<=1&&r.rpm>=900&&r.rpm<=6500)
      assert.ok(r.slip>=0&&r.slip<=1&&r.gear>=1&&r.gear<=4)
      assert.ok(!roadLimits.some(box=>contact(r,box)))
      if(old.index!==r.index){
        assert.equal(r.index,old.index+1)
        assert.ok(distance(r,circuit[old.index])<8)
        const split=r.splits[old.index]
        assert.ok(split>=i*dt-1e-7&&split<=(i+1)*dt+1e-7)
      }
    }
    assert.equal(r.index,circuit.length)
    assert.equal(r.splits.length,circuit.length)
    assert.equal(r.splits.at(-1),r.finishTime)
    assert.ok(r.finishTime>65&&r.finishTime<68)
    assert.ok(r.z<startPose.z-20&&r.speed<.01&&r.brake)
    finishes.push(r.finishTime)
  }
  assert.ok(Math.max(...finishes)-Math.min(...finishes)<.01)
})

test('a sudden turn into the RS uses the non-blocking outline on the exact frame of contact',()=>{
  const race=createDuel(null),r=race.rival,dt=1/120
  race.reset(true)
  const player={x:r.x-2.9,z:r.z,heading:0,speed:0}
  race.step(dt,player)
  assert.equal(r.phase,0)
  player.heading=Math.PI/3
  race.step(dt,player)
  assert.ok(clearance(r,player)<0)
  assert.equal(r.phase,1)
  for(let i=0;i<120;i++)race.step(dt,null)
  assert.equal(r.phase,0)
})

test('an occupied tram lane briefly shows an outline without moving the blocked GT',()=>{
  const tram=Object.freeze({x:0,z:-1,hx:1.29,hz:7.23,speed:0,dwell:10})
  const player=Object.freeze({x:3.2,z:13,heading:0,speed:0})
  const race=createDuel(null,Object.freeze([tram]))
  const r=race.rival
  for(const hz of [4,30,120]){
    race.reset(true)
    let waited=false,passed=false
    for(let i=0;i<75*hz&&!r.finishTime;i++){
      race.step(1/hz,player)
      if(r.blocked>1)waited=true
      if(clearance(r,player)<0){
        assert.ok(waited)
        assert.equal(r.phase,1)
        passed=true
      }
      assert.ok(!contact(r,tram))
    }
    assert.ok(passed&&r.finishTime>66&&r.finishTime<72)
    assert.equal(r.phase,0)
  }
})

function turn(dt,car,assist,game,solids){
  const {turn}=directions(game,car,car)
  const steer=!assist.turn&&turn?.distance<26?bendDirection(turn.type):0
  const n=Math.ceil(dt*60)
  for(let i=0;i<n;i++){
    assist.step(dt/n,car,{gas:1,steer},directions(game,car,car),solids,{passThrough:game.race})
  }
}

test('both assisted entries leave clearance for the oncoming tram and the narrow pavement',()=>{
  for(const z of [78,214])for(const hz of [4,30,60,90,120]){
    const car=new Vehicle({x:45.5,z:z-3.26,heading:-Math.PI/2})
    car.speed=22
    const assist=new TurnAssist(),game=new Journey('free')
    game.setPin({x:0,z:z-55})
    const tram={x:0,z:z-7,hx:1.29,hz:7.23,speed:0,dwell:1}
    let closest=Infinity
    for(let i=0;i<hz*11&&car.z>z-25;i++){
      turn(1/hz,car,assist,game,[tram])
      assert.equal(car.impact,0)
      const box=footprint(car)
      if(Math.abs(box.z-tram.z)<box.hz+tram.hz)closest=Math.min(closest,box.x-box.hx-tram.hx)
    }
    assert.ok(car.z<=z-25&&car.x<4)
    assert.ok(closest>.19&&closest<.8)
  }
})

test('trial and duel share a clean assisted line through live tram phases and all ten gates',t=>{
  canvas(t)
  const scene=new T.Scene(),solids=[]
  const transit=buildTransit(scene,solids)
  const race=createDuel(null,solids)
  let now=0
  transit(now)
  for(const hz of [4,24,60,120]){
    for(const mode of ['duel','trial']){
      const game=new Journey(mode),car=new Vehicle(),assist=new TurnAssist()
      const dt=1/hz,duel=game.duel,r=race.rival
      race.reset(duel)
      game.grid?.advance(3)
      let clock=0
      for(let i=0;i<75*hz;i++){
        const before=game.finished?0:distance(car,game.goal)
        if(!game.finished)turn(dt,car,assist,game,solids)
        const gt=game.finished?null:car
        transit(now+=dt,null,gt&&footprint(gt))
        race.step(dt,gt,clock+=dt)
        if(gt)game.tick(dt,gt,true,before)
        assert.equal(car.impact,0)
        if(duel){
          assert.ok(!solids.some(b=>contact(r,b)))
          assert.ok(!gt||clearance(r,gt)>0)
          assert.equal(r.phase,0)
          assert.ok(Math.abs(r.lateral)<11.7)
        }
        if(game.finished&&(!duel||r.finishTime))break
      }
      assert.equal(game.index,circuit.length)
      assert.ok(game.elapsed<63)
      if(duel)assert.ok(r.finishTime>65&&r.finishTime<68)
      else assert.equal(r.index,0)
    }
  }
})

test('the RS is built once, reflects with a smaller model and leaves no collision body or scene node behind',t=>{
  canvas(t)
  const scene=new T.Scene(),solids=[]
  const race=createDuel(scene,solids)
  const r=race.rival
  assert.equal(scene.children.length,0)
  race.reset(true)
  race.step(.2,null,.2)
  race.draw(.2,1,'high')
  const root=scene.getObjectByName('Radlice RS · 1976')
  assert.ok(root.getObjectByName('Irena Černá'))
  assert.ok(root.getObjectByName('No. 22 · I. Černá'))
  assert.equal(root.getObjectByName('Magnesium wheels').count,4)
  const blade=root.getObjectByName('Windscreen blades').geometry.attributes.position
  const rim=root.getObjectByName('Steering wheel and gloves')
  const rig=root.getObjectByName('Racing suit').instanceMatrix
  const sweep=blade.version,poseVersion=rig.version
  race.draw(.64,1,'high',{...r,steer:.34})
  assert.ok(blade.version>sweep)
  assert.ok(rim.rotation.z<0&&rig.version>poseVersion)
  assert.ok(rig.array.every(Number.isFinite))
  assert.equal(root.position.z,r.z)
  const camera=new T.PerspectiveCamera(60)
  const lod=root.children.find(o=>o.isLOD)
  root.updateMatrixWorld()
  function cost(y){
    camera.position.set(r.x,y,r.z+7)
    camera.updateMatrixWorld()
    lod.update(camera)
    let triangles=0
    root.traverseVisible(o=>{
      if(o.isMesh)triangles+=(o.geometry.index?.count||o.geometry.attributes.position.count)*(o.count||1)/3
    })
    return triangles
  }
  const near=cost(2),reflected=cost(-2)
  assert.ok(near>10000&&near<43000)
  assert.ok(reflected>50&&reflected<1500)
  r.phase=1
  race.draw(.3,.47,'medium')
  assert.ok(root.getObjectByName('Passing outline').visible&&!lod.visible)
  race.reset(false)
  assert.equal(r.active,false)
  assert.equal(solids.length,0)
  assert.equal(scene.children.length,0)
  race.reset(true)
  assert.equal(scene.getObjectByName(root.name),root)
  assert.equal(r.phase,0)
  assert.ok(lod.visible)
  assert.equal(r.speed,0)
  const pose={active:true,x:4,z:32,heading:0,speed:15}
  race.draw(15,1,'high',pose,true)
  race.draw(15.1,1,'high',{...pose,z:30.5})
  assert.equal(root.position.z,30.5)
  assert.notEqual(r.z,30.5)
  const effects=scene.getObjectByName('Tyre contact effects').children
  assert.ok(effects.some(o=>o.visible))
  race.draw(12,1,'high',pose,true)
  assert.ok(effects.every(o=>!o.visible),'a replay seek must clear the wake')
  race.draw(14,1,'high',null)
  assert.equal(scene.children.length,0)
})
