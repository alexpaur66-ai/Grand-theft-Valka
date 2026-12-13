import assert from 'node:assert/strict'
import { test } from 'node:test'
import { photoType, people, portraitKey, localThumb, cropSquare } from '../src/portrait-photos.js'
import { importSave, exportSave } from '../src/save-file.js'

test('the family editor fits every crop within the source and retains the centre across zooms',()=>{
  for(const [width,height] of [[1,1],[512,768],[4608,2160],[90,5234]]){
    const image={width,height}
    for(let i=-3;i<13;i++){
      const area=cropSquare(image,i/9,1-i/9,1+i/3)
      const {left,top,size}=area
      assert.ok(left>=0&&top>=0&&left+size<=width+.001&&top+size<=height+.001)
      assert.ok(size>=Math.min(width,height)/4&&size<=Math.min(width,height))
      const zoom=cropSquare(image,area.x,area.y,4)
      assert.ok(Math.abs(area.x-zoom.x)+Math.abs(area.y-zoom.y)<1e-6)
    }
  }
})

test('portrait uploads use a raster signature, and saved thumbnails cannot reference other URLs',()=>{
  assert.equal(photoType([255,216,255]),'image/jpeg')
  assert.equal(photoType([137,80,78,71,13,10,26,10]),'image/png')
  assert.equal(photoType([82,73,70,70,0,0,0,0,87,69,66,80]),'image/webp')
  assert.equal(photoType(new TextEncoder().encode('<svg></svg>')),null)
  for(const bad of ['file:///home/a.jpg','https://example.org/a.jpg','data:image/svg+xml;base64,','data:image/jpeg;base64,/9j/AAAA',null]){
    assert.equal(localThumb(bad),false)
  }
})

test('export and import never transfer local family portraits',t=>{
  const privateFiles=new Map(people.map((_,i)=>[portraitKey(i),'"demo-photo-asset"']))
  globalThis.localStorage={getItem:key=>privateFiles.get(key)??null}
  t.after(()=>delete globalThis.localStorage)
  const raw=exportSave()
  assert.equal(raw.includes('portrait'),false)
  assert.equal(raw.includes('demo-photo-asset'),false)
  const forged=JSON.parse(raw)
  forged.state['portrait.driver']='untrusted photo'
  assert.throws(()=>importSave(JSON.stringify(forged)),/unknown format/)
})
