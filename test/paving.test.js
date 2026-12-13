import test, { before } from 'node:test'
import assert from 'node:assert/strict'
import { Scene, Raycaster, Vector3, Matrix4, RepeatWrapping } from 'three'
import { segments } from '../src/city.js'
import { buildPaving, stoneMaterial } from '../src/paving.js'
import { pavingRandom } from '../src/paving-materials.js'
import { buildStreet } from '../src/street.js'
import { buildRoads } from '../src/roads.js'

const scene = new Scene(), solids = []
const find = name => scene.getObjectByName(name)
const ray = new Raycaster(new Vector3(),new Vector3(0,-1,0),0,1.1)

before(() => {
  // The atlas lettering uses a canvas. Keep the actual mesh generation, lamp
  // matrices and procedural texture bytes in the tests.
  const context = {
    beginPath(){}, arc(){}, stroke(){}, fill(){}, fillRect(){}, strokeRect(){}, fillText(){},
    moveTo(){}, lineTo(){}, save(){}, restore(){}, translate(){}, rotate(){},
    createLinearGradient(){return {addColorStop(){}}},
    getImageData(x,y,w,h){return {data:new Uint8ClampedArray(w*h*4)}}
  }
  const original = globalThis.document
  globalThis.document = {createElement:()=>({getContext:()=>context})}
  try {
    buildPaving(scene)
    buildStreet(scene,solids)
    buildRoads(scene,solids)
    scene.updateMatrixWorld(true)
  } finally {
    if(original === undefined) delete globalThis.document
    else globalThis.document = original
  }
})

test('the quarry repeats deterministically, with relief and distinct polish at the joints',()=>{
  const tile = seed => stoneMaterial('street',6,8,31,25,pavingRandom(seed))
  const a = tile(61), b = tile(61), c = tile(91)
  for(const key of ['map','normalMap']) {
    assert.equal(a[key].wrapS,RepeatWrapping)
    assert.equal(a[key].wrapT,RepeatWrapping)
    assert.deepEqual(a[key].image.data,b[key].image.data)
    assert.notDeepEqual(a[key].image.data,c[key].image.data)
  }
  const polish=a.map.image.data.filter((_,i)=>i%4===3)
  assert.ok(Math.max(...polish)-Math.min(...polish)>70)
  const normals=a.normalMap.image.data
  assert.ok(normals.some((v,i)=>i%4===0&&Math.abs(v-128)>40))
  assert.ok(normals.every((v,i)=>i%4!==2||v>=128))
})

test('the district reuses stone resources with the same wet material tags',()=>{
  const pavers=find('Karmelitská · setts and gutters').material
  const walk=find('Karmelitská · marble paving').material
  const asphalt=find('District · asphalt').material
  assert.equal(pavers,find('District · sett gutters').material)
  assert.equal(walk,find('District · marble paving').material)
  assert.deepEqual([pavers,walk,asphalt].map(m=>m.userData.wetSurface),['stone','walk','asphalt'])
  for(const name of ['District · granite kerbs','District · worn road paint',
    'Prague · cast iron covers','Karmelitská · grooved tram rails']) {
    assert.equal(find(name).material.userData.wetSurface,'trim')
  }
  for(const m of [pavers,walk,asphalt]) assert.ok(m.map&&m.normalMap&&m.vertexColors)
})

test('asphalt repairs and wheel ruts keep every triangle facing up',()=>{
  const geometry=find('District · asphalt').geometry
  const p=geometry.getAttribute('position'), index=geometry.index.array
  for(let i=0;i<index.length;i+=3) {
    const a=index[i],b=index[i+1],c=index[i+2]
    const normalY=(p.getZ(b)-p.getZ(a))*(p.getX(c)-p.getX(a))
      -(p.getX(b)-p.getX(a))*(p.getZ(c)-p.getZ(a))
    assert.ok(normalY>0)
  }
})

function groundAt(objects,x,z) {
  ray.ray.origin.set(x,1,z)
  return ray.intersectObjects(objects,false)[0]?.point.y
}

test('standard gauge and recessed flange ways continue across both tram junctions',()=>{
  const rail=find('Karmelitská · grooved tram rails')
  for(const z of [-90,-78,-65,0,65,78,214,220]) for(const side of [-1,1]) {
    const y=x=>groundAt([rail],x*side,z)
    assert.ok(y(.7175)>.0139)
    assert.ok(y(.744)>.017)
    assert.ok(y(.696)<.003)
    assert.equal(y(.9),undefined)
  }
})

test('every approach meets a continuous street surface, a raised footway and a stop bar in the incoming lane',()=>{
  const bases = ['District · asphalt','District · marble paving','District · granite kerbs',
    'Karmelitská · setts and gutters','Karmelitská · marble paving','Karmelitská · granite kerbs'].map(find)
  const paint = [find('District · worn road paint')]
  for(const side of [-1,1]) for(const end of [-1,1]) {
    const y=groundAt(bases,side*5.7,end*64.9)
    assert.ok(y>.14&&y<.16,'kerb return')
  }
  for(const {a,v,length,name} of segments) {
    const sample=(t,s,parts=bases)=>groundAt(parts,a.x+(v?s:t),a.z+(v?t:s))
    for(const dir of [1,-1]) {
      const along=d=>dir===1 ? d : length-d
      const lane=dir*(v?3.2:-3.2)
      const stop=along(10.85)
      assert.ok(sample(stop,lane,paint)>0,name)
      assert.equal(sample(stop,-lane,paint),undefined,name)
      assert.ok(sample(along(8.7),1.365,paint)>0,name)
      for(const d of [5.99,6.01,12.99,13.01,length*.5]) {
        const y=sample(along(d),lane)
        assert.ok(y>=-.015&&y<=.001,`${name} road at ${d} m`)
        if(d>6) {
          const foot=sample(along(d),Math.sign(lane)*6.45)
          assert.ok(foot>.14&&foot<.16,`${name} pavement at ${d} m`)
        }
      }
    }
  }
})

test('all lamp glare anchors coincide with the glass or gas mantle, including wall lamps',()=>{
  const wall=find('Street lamps, enamel plaques and catenary').userData.wallLamps
  assert.equal(wall.length,10)
  const lights=[...solids.filter(o=>o.lamp),...wall]
  const matrix=new Matrix4()
  for(const name of ['Gaslight · mantles','District · frosted glass']) {
    const batch=find(name)
    batch.geometry.computeBoundingBox()
    for(let i=0;i<batch.count;i++) {
      batch.getMatrixAt(i,matrix)
      const p=batch.geometry.boundingBox.getCenter(new Vector3()).applyMatrix4(matrix)
      const index=lights.findIndex(o=>Math.hypot(p.x-o.x,p.y-o.lamp,p.z-o.z)<.002)
      assert.notEqual(index,-1,`${name} at ${p.x}, ${p.z}`)
      lights.splice(index,1)
    }
  }
  assert.equal(lights.length,0)
})
