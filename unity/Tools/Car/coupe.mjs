import * as T from 'three'
import {addLenses, lensAtlas} from './optics.mjs'
import {HINGE, MAX_OPEN, area, components, divide, intrusion, regions, swing, triangleSide} from './doors.mjs'
import {cabinInterior, isCabinTub, mirrorSide} from './door-aperture.mjs'
import {buildCoupe} from '../../../src/coupe.js'

function car() {
  const gt=buildCoupe(new T.Scene())
  gt.update(0,{active:true},0)
  gt.root.updateMatrixWorld(true)
  return gt.root.levels[0].object
}

export function inventory() {
  const rows=[]
  car().traverseVisible(obj=>{
    if(!obj.isMesh)return
    const path=[]
    for(let o=obj;o;o=o.parent)if(o.name)path.unshift(o.name)
    const {geometry:g,material:m}=obj
    const image=m.map?.image
    rows.push([path.join('/'),g.type,g.attributes.position.count,g.index?.count/3,
      image?image.width+'x'+image.height:'-',m.type,m.id,Object.keys(g.attributes).join('/')].join(' '))
  })
  return rows.join('\n')
}

const corners={
  'Front left wheel':'FL','Front right wheel':'FR',
  'Rear left wheel':'RL','Rear right wheel':'RR'
}
const pixel=value=>Math.round(T.MathUtils.clamp(value,0,1)*255)
const quantize=value=>Math.round(value*1e6)

// Combine materials while preserving sharp creases, UV seams and pivots.
// Rounded trim in the source is unindexed and has many coincident corners.
class Batch {
  constructor(part,name,properties) {
    this.mesh={part,name,...properties,positions:[],normals:[],uvs:[],colors:[],indices:[]}
    this.vertices=new Map()
    this.edge=new T.Vector3()
    this.face=new T.Vector3()
    this.a=new T.Vector3()
  }
  vertex(p,n,uv=[],rgba=[]) {
    const key=[...p,...n,...uv].map(quantize).concat(rgba).join('/')
    const existing=this.vertices.get(key)
    if(existing!==undefined)return existing
    const id=this.vertices.size
    this.vertices.set(key,id)
    this.mesh.positions.push(...p.map(Math.fround))
    this.mesh.normals.push(...n)
    this.mesh.uvs.push(...uv)
    this.mesh.colors.push(...rgba)
    return id
  }
  triangle(i,j,k) {
    if(i===j||i===k||j===k)return
    // Trim coincident ends of the stamped arches and the closed seams of
    // the portrait. The shared writer orients surviving triangles from the
    // final Unity normals after the Z mirror, including double-sided trim.
    const {positions:p,indices}=this.mesh
    const a=this.a.fromArray(p,3*i)
    const edge=this.edge.fromArray(p,3*j).sub(a)
    const face=this.face.fromArray(p,3*k).sub(a).cross(edge)
    if(face.lengthSq()<1e-20)return
    indices.push(i,j,k)
  }
}

function canvas(width,height) {
  const c=document.createElement('canvas')
  c.width=width
  c.height=height
  return c
}

function makeShadow(map) {
  const {data,width,height}=map.image
  const c=canvas(width,height)
  const p=c.getContext('2d')
  const im=p.createImageData(width,height)
  // The Three DataTexture starts on the bottom scan line.
  for(let y=0;y<height;y++) {
    const row=(height-1-y)*width*4
    im.data.set(data.subarray(row,row+4*width),y*width*4)
  }
  p.putImageData(im,0,0)
  return c
}

// Bake the driver's tiny fabric swatches into the existing portrait colours.
// A 576 x 768 atlas at dashboard scale would mostly go unused.
function fabric(map,uv,colour) {
  const {data,width:w,height:h}=map.image
  const x=T.MathUtils.clamp(Math.floor(uv.x*w),0,w-1)
  const y=T.MathUtils.clamp(Math.floor(uv.y*h),0,h-1)
  const k=4*(y*w+x)
  colour.r*=data[k]/255
  colour.g*=data[k+1]/255
  colour.b*=data[k+2]/255
}

function assemble(obj,plate,register,batch) {
  // The view-facing shader is a glow, not another lens or an unlit plane.
  if(obj.geometry.isInstancedBufferGeometry)return
  if(obj.name==='Light clusters')return addLenses(obj,batch)
  const m=obj.material
  let g=obj.geometry
  let part='body',name=obj.name,uvRect=null,driver=false
  const settings={mode:'solid',doubleSided:m.side===T.DoubleSide,
    metallic:m.metalness??0,smoothness:1-(m.roughness??1)}
  const pivot=new T.Vector3()
  for(let parent=obj.parent;parent;parent=parent.parent) {
    if(parent.name==='Driver')driver=true
    if(corners[parent.name]) {
      parent.getWorldPosition(pivot)
      part=(obj.name==='Brake caliper'?'caliper':'wheel')+corners[parent.name]
      break
    }
  }

  if(obj.name==='Contact shadow') {
    // Subdivision lets the player wrap the soft contact patch onto a hill.
    part='shadow'
    g=new T.PlaneGeometry(2.72,5.38,10,20).rotateX(-Math.PI/2)
    register('Contact',makeShadow(m.map))
    Object.assign(settings,{mode:'glass',texture:'Car/Contact',smoothness:0})
  } else if(obj.name==='Vltava touring radial') {
    register('Radial',m.map.image)
    settings.texture='Car/Radial'
  } else if(m.map?.isCanvasTexture) {
    // Pack the two registrations and the rear wordmark into one material.
    const src=m.map.image
    const x=(plate.width-src.width)/2,y=src.width===768?42:304
    plate.getContext('2d').drawImage(src,x,y)
    uvRect=[x/plate.width,1-(y+src.height)/plate.height,src.width/plate.width,src.height/plate.height]
    name='Enamel lettering'
    Object.assign(settings,{texture:'Car/Lettering',smoothness:.61})
  } else if(name==='glass') {
    settings.mode='glass'
  } else if(name==='Windscreen blades'||name==='Pilot'||m.map?.isDataTexture) {
    name='trim'
    Object.assign(settings,{doubleSided:true,metallic:.09,smoothness:1-.68})
  } else if(name==='chrome') {
    // Retain diffuse response on a street without reflection probes.
    settings.metallic=.67
  }
  // Keep the seated occupant under the suspended body with its own renderer.
  const target=batch(part,driver?'Driver':name,settings)
  const {position,normal,color,uv}=g.attributes
  const nMatrix=new T.Matrix3().getNormalMatrix(obj.matrixWorld)
  const p=new T.Vector3(),n=new T.Vector3(),st=new T.Vector2(),tint=new T.Color()
  const remap=[],verts=[]
  for(let i=0;i<position.count;i++) {
    p.fromBufferAttribute(position,i).applyMatrix4(obj.matrixWorld).sub(pivot)
    n.fromBufferAttribute(normal,i).applyNormalMatrix(nMatrix)
    if(n.lengthSq()<.5)n.set(0,1,0)
    if(uv)st.fromBufferAttribute(uv,i)
    if(uvRect)st.set(uvRect[0]+uvRect[2]*st.x,uvRect[1]+uvRect[3]*st.y)
    let rgba=[]
    if(color) {
      tint.fromBufferAttribute(color,i).multiply(m.color)
      if(name==='paint')tint.multiplyScalar(.63+.37*T.MathUtils.smoothstep(p.y,.17,.72))
      if(m.map?.isDataTexture)fabric(m.map,st,tint)
      tint.convertLinearToSRGB()
      rgba=[pixel(tint.r),pixel(tint.g),pixel(tint.b),pixel(m.opacity)]
    }
    verts.push({p:p.toArray(),n:n.toArray(),uv:settings.texture?st.toArray():[],c:rgba})
  }
  const at=i=>g.index?g.index.getX(i):i
  const triangles=[]
  for(let i=0;i<(g.index?.count??position.count);i+=3)triangles.push([at(i),at(i+1),at(i+2)])
  const bodyParts=part==='body'&&!driver?components(verts.map(v=>v.p),triangles):[]
  const owners=new Map()
  for(const bounds of bodyParts) {
    if(owners.has(bounds))continue
    const mirror=mirrorSide(name,bounds)
    const tub=isCabinTub(name,bounds)
    owners.set(bounds,{mirror,tub})
    if(mirror)doorStats.mirrors[mirror<0?'doorL':'doorR'][name]++
    if(tub)doorStats.replacedTubs++
  }
  const cuts=bodyParts.map((bounds,k)=>{
    const {mirror,tub}=owners.get(bounds)
    const poly=triangles[k].map(i=>verts[i])
    return {poly,side:mirror||triangleSide(poly,bounds),mirror,tub}
  })
  if(!cuts.some(({side,tub})=>side||tub)) {
    // Unchanged layout for every part without a door panel.
    for(const v of verts)remap.push(write(target,v))
    for(const [a,b,c] of triangles)target.triangle(remap[a],remap[b],remap[c])
    return
  }
  const zones=doorZones()
  for(const {poly,side:s,mirror,tub} of cuts) {
    if(tub)continue
    if(!s) {
      fan(target,[poly],[0,0,0])
      continue
    }
    const {door,body}=mirror?{door:[poly],body:[]}:divide(poly,s,zones)
    const tally=doorStats.area[name]??={closed:0,body:0,door:0}
    tally.closed+=area(poly)
    for(const piece of body)tally.body+=area(piece)
    for(const piece of door)tally.door+=area(piece)
    fan(target,body,[0,0,0])
    fan(batch(s<0?'doorL':'doorR',name,settings),door,[s*HINGE.x,0,HINGE.z])
  }
}

function addCabinInterior(target) {
  const position=new T.Vector3(),normal=new T.Vector3()
  for(const {tint,mesh} of cabinInterior()) {
    const {position:p,normal:n}=mesh.attributes
    const index=mesh.index
    const ids=[]
    const color=[tint>>16,(tint>>8)&255,tint&255,255]
    for(let i=0;i<p.count;i++) {
      ids.push(write(target,{p:position.fromBufferAttribute(p,i).toArray(),
        n:normal.fromBufferAttribute(n,i).toArray(),uv:[],c:color}))
    }
    for(let i=0;i<(index?.count??p.count);i+=3) {
      const vertex=k=>ids[index?index.getX(k):k]
      target.triangle(vertex(i),vertex(i+1),vertex(i+2))
    }
  }
}

// Door parts keep their vertices relative to the hinge, like each wheel hub.
const write=(target,v,origin=[0,0,0])=>target.vertex(
  [v.p[0]-origin[0],v.p[1]-origin[1],-(v.p[2]-origin[2])],[v.n[0],v.n[1],-v.n[2]],v.uv,v.c.map(Math.round))

function fan(target,polygons,origin) {
  for(const poly of polygons) {
    const ids=poly.map(v=>write(target,v,origin))
    for(let i=1;i+1<ids.length;i++)target.triangle(ids[0],ids[i],ids[i+1])
  }
}

let zoneCache=null,doorStats=null
function doorZones() {
  if(!zoneCache) {
    const {lower,window,windowDeviation}=regions()
    zoneCache=[...lower,window]
    doorStats.windowDeviation=windowDeviation
  }
  return zoneCache
}

// Sweep the finished door panels, in Unity coordinates relative to the car.
function doorSweep(meshes) {
  const out={hinge:[HINGE.x,0,-HINGE.z],maxOpen:MAX_OPEN,intrusion:{},envelope:[]}
  const sides={doorL:-1,doorR:1}
  const points={doorL:[],doorR:[]}
  // Half-width of the closed enamel, for the swing's reach beyond the body.
  out.bodyHalfWidth=0
  for(const m of meshes) {
    if(m.part==='body'&&m.name==='paint')
      for(let i=0;i<m.positions.length;i+=3)out.bodyHalfWidth=Math.max(out.bodyHalfWidth,Math.abs(m.positions[i]))
    if(!(m.part in sides))continue
    const s=sides[m.part],q=m.positions
    for(let i=0;i<q.length;i+=3)points[m.part].push([q[i]+s*HINGE.x,q[i+1],-q[i+2]+HINGE.z])
  }
  for(const [part,list] of Object.entries(points)) {
    const s=sides[part]
    let worst=-Infinity,where=null
    for(let a=1;a<=MAX_OPEN;a++)for(const p of list) {
      const moved=swing(p,s,a),depth=intrusion(moved,s)
      if(depth>worst)worst=depth,where={angle:a,at:[moved[0],moved[1],-moved[2]]}
    }
    out.intrusion[part]={depth:worst,...where,vertices:list.length}
  }
  for(const angle of [0,15,30,45,MAX_OPEN]) {
    const moved=points.doorR.map(p=>swing(p,1,angle))
    const xs=moved.map(p=>p[0]),ys=moved.map(p=>p[1]),zs=moved.map(p=>-p[2])
    out.envelope.push({angle,outer:Math.max(...xs),rear:Math.min(...zs),front:Math.max(...zs),
      low:Math.min(...ys),high:Math.max(...ys)})
  }
  return out
}

export function bake() {
  zoneCache=null
  doorStats={area:{},mirrors:{doorL:{chrome:0,trim:0},doorR:{chrome:0,trim:0}},replacedTubs:0}
  const buckets=new Map(),textures={},plate=canvas(1024,512)
  const batch=(part,name,props)=>{
    const key=part+'/'+name
    if(!buckets.has(key))buckets.set(key,new Batch(part,name,props))
    return buckets.get(key)
  }
  const register=(name,image)=>{
    if(!textures[name])textures[name]=image.toDataURL('image/png').split(',')[1]
  }
  car().traverseVisible(obj=>{if(obj.isMesh)assemble(obj,plate,register,batch)})
  addCabinInterior(buckets.get('body/trim'))
  register('Lettering',plate)
  register('Lenses',lensAtlas())
  const meshes=[...buckets.values()].map(item=>item.mesh)
  return {textures,meshes,doors:{...doorStats,...doorSweep(meshes)}}
}
