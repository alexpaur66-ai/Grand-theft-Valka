import test from 'node:test'
import assert from 'node:assert/strict'
import { directions, Journey } from '../src/journey.js'
import { silverRoute, views } from '../src/landmarks.js'
import { parkHeight, parkBarriers } from '../src/park-walk.js'
import { inBox } from '../src/city.js'
import { createLens, framing } from '../src/album.js'
import { PerspectiveCamera } from 'three'

const player={x:3.2,z:39,active:true,heading:0,speed:0}
const pose=i=>({...silverRoute[i],active:true,heading:Math.PI,speed:0})
test('new photo story requires two different slides from the correct stops and a visit on foot',()=>{
  const journey=new Journey('silver')
  assert.equal(journey.stage,'bridge')
  assert.equal(journey.view,views[2])
  assert.equal(journey.counter,'1 / 4')
  assert.ok(directions(journey,player,player).meters>360)
  assert.equal(journey.mountSlide(player,'bridge','img'),false)
  for(const [i,id] of ['bridge','spires'].entries()){
    const car=pose(i)
    assert.equal(journey.collect(car),false)
    assert.equal(journey.mountSlide({...car,speed:.9},id,'img'),false)
    assert.equal(journey.mountSlide({...car,active:false},id,'img'),false)
    assert.equal(journey.mountSlide(car,'tower','img'),false)
    assert.equal(journey.mountSlide(car,id,''),false)
    assert.equal(journey.mountSlide(car,id,id+'.jpg'),true)
    assert.equal(journey.mountSlide(car,id,'repeat'),false)
    assert.equal(journey.index,i+1)
  }
  assert.deepEqual(journey.slides,['bridge.jpg','spires.jpg'])
  assert.equal(journey.stage,'eastGate')
  const car=pose(2)
  assert.ok(journey.collect(car))
  car.active=false
  assert.ok(journey.foot)
  assert.equal(journey.stage,'audience')
  for(let n=0;n<2000;n++)journey.tick(.25,car)
  assert.equal(journey.stage,'audience')
  assert.ok(!journey.handoff(car))
  assert.equal(journey.counter,'4 / 4')
  assert.equal(directions(journey,car,car).goal.name,'Kampa pavilion')
  const position=pose(3)
  assert.equal(parkHeight(position),1.54)
  assert.ok(journey.handoff(position))
  assert.ok(journey.finished)
  assert.equal(journey.stage,'screened')
  assert.equal(journey.handoff(position),false)
})
test('straight access from the east gate to the projector has shoulder clearance',()=>{
  const obstacles=parkBarriers()
  for(let x=208;x>=162.2;x-=.04){
    assert.ok(!obstacles.some(box=>inBox({x,z:146},box,.32)))
  }
})
test('the initial rooftop composition includes both targets on wide and vertical screens',()=>{
  for(const aspect of [2.4,16/9,1,.46]){
    const camera=new PerspectiveCamera(65,aspect,.065,430)
    camera.rotation.order='YXZ'
    const lens=createLens()
    for(let i=0;i<2;i++){
      const car=pose(i),view=car.view
      lens.select(true,car)
      lens.face(car,view.subject)
      lens.position(camera,car)
      camera.updateMatrixWorld()
      assert.equal(framing(camera,car,view).ready,true)
    }
  }
})
