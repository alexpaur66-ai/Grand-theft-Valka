import test from 'node:test'
import assert from 'node:assert/strict'
import { distance, inBox } from '../src/city.js'
import { Vehicle, footprint } from '../src/driving.js'
import { Journey, directions, stops } from '../src/journey.js'
import { crossingBlocked, deliveryRoute } from '../src/walk.js'

test('the café route passes a GT holding the tram on the tracks',()=>{
  const car=new Vehicle({...stops.river,heading:0})
  const story=new Journey()
  story.collect(car,false)
  car.reset({x:0,z:16,heading:0})
  story.collect(car)
  car.park()
  assert.ok(story.handoff(stops.pickup))
  // Line 22 stops 97 cm short of the parked GT and stays there.
  const tram={x:0,z:5.68,hx:1.29,hz:7.23,speed:0}
  const curbside=deliveryRoute(stops.pickup,stops.delivery,{x:3.2,z:16})
  assert.equal(curbside.detourBehindGT,false)
  assert.equal(curbside.crossing,10.15)
  assert.ok(crossingBlocked(stops.pickup,tram,curbside.crossing))
  const nav=directions(story,car,stops.pickup)
  assert.ok(nav.detourBehindGT)
  assert.ok(nav.crossing>car.z+3)
  assert.ok(!crossingBlocked(stops.pickup,tram,nav.crossing))
  const turn=nav.points.find(p=>p.x<0&&p.z===nav.crossing)
  assert.ok(turn)
  assert.equal(directions(story,car,turn).detourBehindGT,false)
  assert.equal(directions(story,car,{x:6,z:16}).detourBehindGT,false)
})

test('angled parking and either edge of the pickup area leave a clear path past the posts',()=>{
  const obstacles=[
    {x:-7.77,z:19.31,hx:.28,hz:.28},
    {x:-7.77,z:12.69,hx:.28,hz:.28}
  ]
  for(const x of [-5.35,5.35])for(const z of [12,20,24,28,32]){
    const half=z===24?.15:.084
    obstacles.push({x,z,hx:half,hz:half})
  }
  for(const heading of [0,.35])for(const z of [13.5,16,19,24.5]){
    const car={x:2.7,z,heading}
    for(const from of [{x:-5.26,z:16},{x:-7.85,z:13.6},{x:-7.85,z:18.4}]){
      const nav=deliveryRoute(from,stops.delivery,car)
      assert.equal(nav.crossing>car.z,heading!==0)
      const boxes=[...obstacles,footprint(car)]
      for(let i=1;i<nav.points.length;i++){
        const a=nav.points[i-1],b=nav.points[i],steps=Math.ceil(distance(a,b)*10)
        for(let j=0;j<=steps;j++){
          const p={x:a.x+(b.x-a.x)*j/steps,z:a.z+(b.z-a.z)*j/steps}
          assert.ok(!boxes.some(box=>inBox(p,box,.29)))
        }
      }
    }
  }
})
