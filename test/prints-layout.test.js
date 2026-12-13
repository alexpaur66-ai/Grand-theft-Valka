import test from 'node:test'
import assert from 'node:assert/strict'
import { createExhibit, fit, postcard } from '../src/prints-layout.js'

function surface(){
  const images=[]
  const tools={
    drawImage(image,...box){images.push([image,...box])},
    save(){},restore(){},translate(){},transform(){},fillRect(){},strokeRect(){},fillText(){}
  }
  return {images,getContext:()=>tools}
}

test('contact prints keep the whole frame and the correct aspect on both axes',()=>{
  for(const [w,h] of [[768,432],[400,960],[640,640],[2304,700]]){
    for(const [left,top,fw,fh] of [[22,12,324,340],[36,36,1340,883],[32,10,800,1348]]){
      const [x,y,width,height]=fit(w,h,left,top,fw,fh)
      assert.ok(x>=left-.01&&y>=top-.01)
      assert.ok(x+width<=left+fw+.01&&y+height<=top+fh+.01)
      assert.ok(Math.abs(w/h-width/height)<1e-7)
      assert.ok(Math.abs(width-fw)<.01||Math.abs(height-fh)<.01)
    }
    const c=postcard(surface(),{width:w,height:h},4)
    assert.equal(c.width*c.height,1_500_000)
    assert.equal(c.width>c.height,w>=h)
    assert.equal(c.images.length,1)
    const [,x,y,dw,dh]=c.images[0]
    assert.ok(x>=34.99&&y>=34.99&&x+dw<=c.width-34.99&&y+dh<=c.height-181.99)
  }
})

test('a retake replaces the correct mount even if an older photo loads later',async()=>{
  const stock={width:1536,height:1024},old={width:452,height:768},recent={width:768,height:432}
  let develop
  const slow=new Promise(resolve=>{develop=()=>resolve(old)})
  const map={image:surface(),needsUpdate:false}
  const hang=createExhibit(map,Promise.resolve(stock),src=>{
    if(src==='old')return slow
    if(src==='unreadable')return Promise.reject(new Error())
    return Promise.resolve(recent)
  })
  const before=hang({bridge:'old'})
  await hang({tower:'unreadable',bridge:'new'})
  develop()
  await before
  assert.ok(map.needsUpdate)
  assert.deepEqual(map.image.images.map(([photo])=>photo),[stock,stock,recent,stock,stock,stock])
  map.image.images.length=0
  await hang({})
  assert.deepEqual(map.image.images.map(([photo])=>photo),Array(6).fill(stock))
})
