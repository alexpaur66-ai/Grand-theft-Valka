import assert from 'node:assert/strict'
import test from 'node:test'
import { createFrameStats } from '../src/frame-stats.js'

function meter(){
  const element={hidden:true,textContent:''}
  const render={calls:0,triangles:0}
  const api=createFrameStats(element,{domElement:{width:1440,height:810},info:{render}})
  function draw(time,draws,triangles){
    render.calls=draws
    render.triangles=triangles
    api.frame(time)
  }
  return {element,api,draw}
}

test('measured geometry averages all passes, including intermittent mirrors and shadows',()=>{
  const {element,api,draw}=meter()
  api.toggle()
  draw(0,280,530000)
  for(let i=1;i<=12;i++)draw(i*100,i%3===0?370:280,i%3===0?680000:530000)
  assert.match(element.textContent,/10\.0 fps.*p95 100\.0 ms/)
  assert.match(element.textContent,/1440 × 810.*310 draws.*580k triangles/)
  for(let i=13;i<=24;i++)draw(i*100,195,340000)
  assert.match(element.textContent,/195 draws.*340k triangles/)
})

test('pause clears partial cost totals and a hidden counter ignores frames',()=>{
  const {element,api,draw}=meter()
  draw(0,960,2000000)
  assert.equal(element.textContent,'')
  api.toggle()
  draw(100,700,780000)
  draw(200,700,780000)
  api.reset()
  draw(5000,130,270000)
  for(let i=1;i<=24;i++)draw(5000+50*i,130,270000)
  assert.match(element.textContent,/20\.0 fps.*p95 50\.0 ms/)
  assert.match(element.textContent,/130 draws.*270k triangles/)
  api.toggle()
  assert.equal(element.hidden,true)
})
