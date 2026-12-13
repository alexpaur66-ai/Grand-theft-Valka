import test, { before } from 'node:test'
import assert from 'node:assert/strict'
import { Raycaster, Scene, Vector3 } from 'three'
import { buildFacades } from '../src/facades.js'
import { buildDistrict } from '../src/district.js'
import { segments } from '../src/city.js'

const scene=new Scene(), lettering=new Set()
let town,district,townLights,districtLights

// Leave the actual Three.js geometry, room dimensions, atlas packing,
// world placement and light controls intact. Replace only browser drawing.
function canvas(){
  const surface={width:300,height:150,getContext:()=>context}
  const context={
    canvas:surface,save(){},restore(){},translate(){},scale(){},rotate(){},resetTransform(){},
    beginPath(){},closePath(){},clip(){},arc(){},ellipse(){},rect(){},moveTo(){},lineTo(){},
    bezierCurveTo(){},quadraticCurveTo(){},fill(){},stroke(){},clearRect(){},fillRect(){},
    strokeRect(){},fillText(name){lettering.add(name)},drawImage(){},putImageData(){},
    createPattern(){return '#ccc'},
    createRadialGradient(){return {addColorStop(){}}},
    createLinearGradient(){return {addColorStop(){}}},
    createImageData(w,h){return {data:new Uint8ClampedArray(w*h*4)}}
  }
  return surface
}

before(()=>{
  const {document,Path2D}=globalThis
  globalThis.document={createElement:canvas}
  globalThis.Path2D=class {roundRect(){}}
  try{
    townLights=buildFacades(scene)
    districtLights=buildDistrict(scene)
    town=scene.getObjectByName('Malá Strana – townhouses')
    district=scene.getObjectByName('Malá Strana – outer district')
    scene.updateMatrixWorld(true)
  }finally{
    if(document===undefined)delete globalThis.document
    else globalThis.document=document
    if(Path2D===undefined)delete globalThis.Path2D
    else globalThis.Path2D=Path2D
  }
})

test('district end walls meet the eaves on all four tram-street corners',()=>{
  for(const side of [-1,1])for(const direction of [-1,1]){
    const height=town.userData.eaves[side+':'+direction]
    assert.ok(height>10)
    const meets=district.children.some(mesh=>{
      const points=mesh.geometry.attributes.position
      for(let i=0;i<points.count;i++){
        if(Math.abs(points.getX(i)-side*8.405)<.01&&
          Math.abs(points.getZ(i)-direction*65.036)<.01&&
          Math.abs(points.getY(i)-height)<.01)return true
      }
      return false
    })
    assert.ok(meets,'open corner at '+side+', '+direction)
  }
})

test('the studio mirror covers both doors and both displays, with all six prints behind it',()=>{
  const mirror=town.children.find(mesh=>mesh.userData.mirror)
  const prints=town.children.find(mesh=>mesh.userData.printSheet)
  const ray=new Raycaster(new Vector3(),new Vector3(-1,0,0))
  for(const z of [12.4,15.6,16.4,19.5]){
    ray.ray.origin.set(-6,1.7,z)
    const hit=ray.intersectObject(mirror)[0]
    assert.ok(hit&&Math.abs(hit.point.x+8.369)<.001)
  }
  const slots=new Set()
  for(const center of [16-1.79-3.51/2,16+1.79+3.51/2]){
    for(const j of [-1,0,1]){
      ray.ray.origin.set(-6,1.9,center+j*3.51/3)
      const print=ray.intersectObject(prints)[0]
      assert.ok(print&&print.point.x<-8.4)
      slots.add(Math.floor(print.uv.x*3)+Math.floor(print.uv.y*2)*3)
    }
  }
  assert.equal(slots.size,6)
})

test('the district names follow navigation and all packed UVs stay on the texture',()=>{
  for(const road of segments)assert.ok(lettering.has(road.name.toUpperCase()),road.name)
  const maps=new Set()
  for(const mesh of [...town.children,...district.children]){
    if(mesh.isInstancedMesh||!mesh.material.map)continue
    maps.add(mesh.material.map)
    const {position,uv}=mesh.geometry.attributes
    assert.ok(position.array.every(Number.isFinite),mesh.name)
    assert.ok(uv.array.every(v=>v>=0&&v<=1),mesh.name)
  }
  for(const map of maps){
    assert.ok(map.image.width>1&&map.image.height>1)
    assert.ok(Math.max(map.image.width,map.image.height)<=4096)
  }
  // Signs, flowers and stock share sheets instead of one texture per bay.
  assert.ok(maps.size<=8)
})

test('all inhabited windows follow the same night setting without rebuilding the street',()=>{
  const windows=town.children.filter(mesh=>mesh.geometry.getAttribute('room'))
  assert.ok(windows.length>0)
  const occupied=new Set()
  for(const mesh of windows){
    const attrs=mesh.geometry.getAttribute('room')
    for(let i=0;i<attrs.count;i+=4){
      assert.ok(attrs.getX(i)>0&&attrs.getY(i)>0)
      occupied.add(Math.floor(attrs.getZ(i)))
    }
  }
  for(const style of [6,7,8,9,10])assert.ok(occupied.has(style))
  const count=town.children.length+district.children.length
  for(const time of [1,.47,0,1,0]){
    townLights(time)
    districtLights(time)
    for(const mesh of windows)assert.equal(mesh.material.uniforms.night.value,time)
    assert.equal(town.children.length+district.children.length,count)
  }
})
