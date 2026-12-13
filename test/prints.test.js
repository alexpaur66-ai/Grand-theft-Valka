import test from 'node:test'
import assert from 'node:assert/strict'
import { printDimensions,createPrintCamera } from '../src/prints.js'

test('large PNGs retain the composition within device and four megapixel limits',()=>{
  for(const [width,height] of [[820,525],[1080,1920],[1920,1080],[803,800],[428,1248],[375,667],[2345,852],[1600,900]]){
    for(const maximum of [2048,2560]){
      const p=printDimensions(width,height,maximum)
      assert.ok(p.width>=width&&p.height>=height)
      assert.ok(Math.max(p.width,p.height)<=Math.max(width,height,maximum))
      assert.ok(p.width*p.height<4_003_000)
      assert.ok(Math.abs(p.width/p.height-width/height)<.003)
    }
  }
  assert.deepEqual(printDimensions(1920,1080),{width:2560,height:1440})
  assert.deepEqual(printDimensions(3840,900),{width:3840,height:900})
})

function simulatedRenderer(){
  const canvas={width:1200,height:675}
  return {
    domElement:canvas,
    getContext:()=>({getParameter:()=>8192}),
    capabilities:{maxTextureSize:8192},
    getSize:vec=>vec.set(800,450),
    getPixelRatio:()=>1.5,
    setDrawingBufferSize(w,h,ratio){canvas.width=w*ratio;canvas.height=h*ratio}
  }
}

test('a print repaints at the original density even if the image could not be copied',()=>{
  const renderer=simulatedRenderer()
  const camera=createPrintCamera(renderer)
  const draws=[]
  const draw=()=>draws.push(renderer.domElement.width)
  const copy=canvas=>[canvas.width,canvas.height]
  assert.deepEqual(camera.capture(false,draw,copy),[1200,675])
  assert.deepEqual(camera.capture(true,draw,copy),[2560,1440])
  assert.throws(()=>camera.capture(true,draw,()=>{throw Error('Abort copy')}),/Abort copy/)
  assert.deepEqual(draws,[1200,2560,1200,2560,1200])
  assert.deepEqual(camera.size(false),{width:1200,height:675})
})
