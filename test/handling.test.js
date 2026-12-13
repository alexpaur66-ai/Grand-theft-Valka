import test from 'node:test'
import assert from 'node:assert/strict'
import { PerspectiveCamera, Vector3 } from 'three'
import { Vehicle, isClear } from '../src/driving.js'
import { TurnAssist } from '../src/assist.js'
import { createChase } from '../src/chase.js'

test('a hard stop pitches the GT with its momentum and settles with the pedal held',()=>{
  for(const reverse of [false,true]){
    const car=new Vehicle({x:3.2,z:-79,heading:reverse?Math.PI:0})
    Object.assign(car,{speed:reverse?-6.7:22,gear:reverse?-1:4,throttle:1,reversing:reverse})
    const command=reverse?{stop:1}:{gas:1}
    for(let i=0;i<120&&car.speed;i++)car.update(1/120,command)
    assert.equal(car.speed,0)
    assert.ok(isClear(car,[])&&car.impact>.7)
    assert.equal(car.gear,reverse?-1:1)
    const change=car.acceleration*(reverse?1:-1)
    assert.ok(change>8&&change<15)
    for(let i=0;i<60;i++)car.update(1/60,command)
    assert.ok(Math.abs(car.acceleration)<.05)
    assert.equal(car.speed,0)
  }
})

test('the clutch briefly unloads on each upshift without cutting the pedal or losing pace',()=>{
  const car=new Vehicle({x:109,z:181,heading:0}),dt=1/120
  const pulls=[]
  let elapsed=0
  while(car.speed*3.6<80&&elapsed<10){
    const {gear,speed}=car
    car.update(dt,{gas:1})
    elapsed+=dt
    if(car.gear>gear)pulls.push([])
    if(pulls.length&&pulls.at(-1).length<24){
      assert.ok(car.throttle>.99)
      pulls.at(-1).push((car.speed-speed)/dt)
    }
  }
  assert.equal(pulls.length,3)
  for(const pull of pulls){
    assert.ok(pull[9]>0&&pull[9]<pull[0]*.85)
    assert.ok(pull[23]>pull[9]*1.15)
  }
  assert.ok(elapsed>8.3&&elapsed<8.7)
})

test('a braked right from Karmelitská onto Mostecká works with turn assist disabled',()=>{
  for(const hz of [15,30,60,120]){
    const car=new Vehicle({x:3.2,z:-66,heading:0}),assist=new TurnAssist()
    Object.assign(car,{speed:18,gear:3,throttle:1})
    for(let i=0;i<hz*6&&car.x<52;i++){
      const t=i/hz,steer=Number(t<1.6)
      assist.step(1/hz,car,{stop:Number(t<.63),gas:1-steer,steer},null,[],{enabled:false})
      assert.equal(car.impact,0)
    }
    assert.ok(car.x>=52&&Math.abs(car.z+78)<2)
    assert.ok(Math.abs(car.heading-Math.PI/2)<.1)
  }
})

// Check the actual image bounds for the roof and both bumpers. Each of
// these test drives faces north, so the anchor offsets are in road space.
function checkFraming(camera,car){
  camera.updateMatrixWorld()
  for(const [x,y,z] of [[0,1.32,0],[.79,.23,1.95],[-.79,.23,1.95],[.79,.23,-1.95],[-.79,.23,-1.95]]){
    const p=new Vector3(car.x+x,y,car.z+z).project(camera)
    assert.ok(Math.max(Math.abs(p.x),Math.abs(p.y),Math.abs(p.z))<=1)
  }
}

test('shop canopies and the south tram arch stay behind the chase camera',()=>{
  for(const mode of [0,1]){
    const camera=new PerspectiveCamera(64,16/9,.065,430)
    const chase=createChase(camera)
    const car=new Vehicle({x:3.2,z:-41,heading:0})
    chase.setView(mode)
    chase.orbit(-Math.PI/2,0)
    chase.frame(1/60,car,{})
    assert.ok(camera.position.x<6.75)
    checkFraming(camera,car)

    chase.reset()
    car.z=217.84
    chase.frame(1/60,car,{})
    assert.ok(camera.position.z<220.8)
    checkFraming(camera,car)
  }
})

test('the orbit anticipates a passing tram and keeps the coupe in frame through the squeeze',()=>{
  for(const mode of [0,1])for(const speed of [0,16,22]){
    const tram={x:0,z:0,hx:1.29,hz:7.23}
    const camera=new PerspectiveCamera(64,16/9,.065,430),previous=new Vector3()
    const chase=createChase(camera,tram),car=new Vehicle()
    chase.setView(mode)
    chase.orbit(1.35,0)
    car.speed=speed
    for(let i=0;i<240;i++){
      car.z=19-i*speed/60
      tram.z=5.3*i/60
      chase.frame(1/60,car,{looking:true})
      checkFraming(camera,car)
      if(i)assert.ok(camera.position.distanceTo(previous)<1.2)
      previous.copy(camera.position)
    }
  }
})

test('a fast quarter turn alongside a tram makes steady progress without a camera cut',()=>{
  const car=new Vehicle({x:2.31,z:15,heading:0})
  const camera=new PerspectiveCamera(64,16/9,.065,430)
  const chase=createChase(camera,{x:0,z:15,hx:1.29,hz:7.23})
  chase.setView(1)
  chase.orbit(0,-.17)
  chase.frame(1/60,car,{looking:true})
  chase.orbit(Math.PI/2,0)
  const previous=camera.position.clone()
  for(let i=0;i<60;i++){
    chase.frame(1/60,car,{looking:true})
    assert.ok(camera.position.distanceTo(previous)<1)
    checkFraming(camera,car)
    previous.copy(camera.position)
  }
  assert.ok(Math.abs(camera.position.z-car.z)<.01)
})

test('a single photo-mode drag clears the tram and frames the full boom without idle draws',()=>{
  const camera=new PerspectiveCamera(64,16/9,.065,430),car=new Vehicle()
  const chase=createChase(camera,{x:0,z:car.z,hx:1.29,hz:7.23})
  chase.orbit(Math.PI/2,0)
  chase.frame(1/60,car,{},true)
  assert.ok(camera.position.x>1.29&&camera.position.x<1.8)
  chase.orbit(-Math.PI/2,0)
  chase.frame(1/60,car,{},true)
  assert.ok(camera.position.z>car.z+6.5)
  const position=camera.position.clone(),fov=camera.fov
  chase.frame(0,car,{},true)
  assert.ok(camera.position.equals(position))
  assert.equal(camera.fov,fov)
})
