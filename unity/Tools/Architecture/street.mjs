import {encode} from './encode.mjs'
import * as T from 'three'
import {buildFacades} from '../../../src/facades.js'
import {buildStreet} from '../../../src/street.js'
import {createExhibit} from '../../../src/prints-layout.js'
import printUrl from '../../../src/assets/prague.webp'
import woodUrl from '../../../src/assets/mahogany.webp'
import {makeFinishes, finishUV, plaque, lacquer} from './materials.mjs'

// The source renders north at -Z. Work in its axes until emitting vertices.
// Each detached part is independently placeable along either side of a road.
const rows={
  west:[-65,-49,-36,-22,-10,3,15,26,39,52,65],
  east:[-65,-52,-37,-24,-11,4,16,30,42,54,65]
}

export const parcels=[]
for(const side of ['west','east']) {
  const edges=rows[side]
  for(let i=0;i<edges.length-1;i++){
    const start=edges[i],end=edges[i+1]
    parcels.push({
      part:side+String(i+1).padStart(2,'0'),side:side==='west'?-1:1,
      start,end,center:.5*(start+end),width:end-start
    })
  }
}

function parcelAt(x,z) {
  const item=parcels.find(b=>b.side===Math.sign(x) && -z>=b.start-.0001 && -z<=b.end+.0001)
  if(!item)throw Error('Missing parcel at '+x+', '+z)
  return item
}

const batches=new Map(), maps=new Map()
function register(name,image,png=false) {
  maps.set(name,{image,png})
  return 'Architecture/'+name
}
const masonry={name:'Carved masonry and joinery',doubleSided:true,smoothness:.16}
const finishes={name:'Tiles, awnings and gables',texture:'Architecture/Finishes',doubleSided:true,smoothness:.21}
const brass={name:'Metal inlay',metallic:.34,smoothness:.59}
const walnut={name:'Varnished panels',texture:'Architecture/Walnut',smoothness:.44}
const lamps={name:'Lamp mantles',mode:'unlit'}
const glazing={name:'Glazing',mode:'glass',smoothness:.95,metallic:.09}

function getBatch(part,style) {
  const id=part+' · '+style.name
  if(!batches.has(id))batches.set(id,{
    ...style,name:id,part,positions:[],normals:[],uvs:[],colors:[],indices:[]
  })
  return batches.get(id)
}

function writeVertex(batch,p,n,uv,rgb,alpha=255) {
  const i=batch.positions.length/3
  batch.positions.push(p.x,p.y,-p.z)
  batch.normals.push(n.x,n.y,-n.z)
  if(batch.texture)batch.uvs.push(...uv)
  const {r,g,b}=rgb.convertLinearToSRGB()
  const encode=v=>Math.max(0,Math.min(255,Math.round(v*255)))
  batch.colors.push(encode(r),encode(g),encode(b),alpha)
  return i
}

const point=new T.Vector3(), normal=new T.Vector3(), baseColor=new T.Color()
const tint=new T.Color(), mat=new T.Matrix4(), normalMatrix=new T.Matrix3()
const extent=new T.Vector3(), origin=new T.Vector3()

// Export instanced and regular source geometry through the same vertex path.
// Pass original indices to the shared writer, correcting mirrored instances.
// The writer swaps each triangle once to account for the Z mirror.
// In particular, keep the relief on the shop letters and hardware rather than
// flattening these pieces into façade textures.
function append(mesh,style,{tile,part,glass,wallFixture=false,wires=false}={}) {
  const {geometry:g,material:m}=mesh
  if(!g.attributes.normal)g.computeVertexNormals()
  const {position,normal:ns,uv,color,lamp,display}=g.attributes
  const idx=g.index?.array
  const meshCount=mesh.isInstancedMesh?mesh.count:1
  const va=new T.Vector3(),vb=new T.Vector3(),vc=new T.Vector3()
  const remap=new Int32Array(position.count)
  const tagged=new Array(position.count)
  for(let j=0;j<meshCount;j++){
    baseColor.copy(m.color??new T.Color())
    if(mesh.isInstancedMesh) {
      mesh.getMatrixAt(j,mat)
      mat.premultiply(mesh.matrixWorld)
      if(mesh.instanceColor) {
        mesh.getColorAt(j,tint)
        baseColor.multiply(tint)
      }
    }else mat.copy(mesh.matrixWorld)
    const {x,y,z}=origin.setFromMatrixPosition(mat)
    if(wallFixture && Math.abs(x)<7)continue
    normalMatrix.getNormalMatrix(mat)
    extent.setFromMatrixScale(mat)
    const mirror=mat.determinant()<0
    const owner=part||(mesh.isInstancedMesh?parcelAt(x,z).part:null)
    const shell=!part && g.type==='BoxGeometry' && extent.y>10 && extent.z>=11
    if(shell) {
      const lot=parcelAt(x,z)
      lot.height=extent.y
      lot.color=baseColor.clone()
    }
    if(!part && g.type==='BoxGeometry' && extent.x>10 && Math.abs(extent.y-.26)<.0001 && y>12) {
      parcelAt(x,z).ridge=y
    }
    tagged.fill(null)
    function emit(batch,k) {
      if(tagged[k]===batch)return remap[k]
      point.fromBufferAttribute(position,k).applyMatrix4(mat)
      normal.fromBufferAttribute(ns,k)
      if(normal.lengthSq()<.00001)normal.set(0,1,0)
      let u=uv?.getX(k)??0,v=uv?.getY(k)??0
      tint.copy(baseColor)
      if(color){
        tint.r*=color.getX(k)
        tint.g*=color.getY(k)
        tint.b*=color.getZ(k)
      }
      if(glass)tint.set(glass[0])
      if(lamp) {
        const f=lamp.getX(k)
        tint.r*=1+f*.42
        tint.g*=1+f*.28
        tint.b*=1+f*.17
      }
      if(display && display.getX(k)>1){
        tint.g*=.94
        tint.b*=.85
      }
      if(style===walnut) {
        const w=Math.abs(normal.x)>.6?extent.z:extent.x
        const h=Math.abs(normal.y)>.6?extent.z:extent.y
        ;[u,v]=w>h?[u*w*.36+z*.215,v*h*.65+y*.215]:[v*h*.36+z*.215,u*w*.65+y*.215]
        tint.multiplyScalar(1.42)
      } else if(tile) {
        ;[u,v]=finishUV(tile,u,v)
      } else if(style===masonry) {
        // Dirt settles along the plinth. Keep brilliant white plaster above.
        const damp=1-.18*T.MathUtils.clamp((1.05-point.y)*1.1,0,1)
        tint.multiplyScalar(damp)
      }
      normal.applyNormalMatrix(normalMatrix)
      remap[k]=writeVertex(batch,point,normal,[u,v],tint,glass?.[1])
      tagged[k]=batch
      return remap[k]
    }
    const count=idx?.length??position.count
    for(let i=0;i<count;i+=3) {
      const a=idx?idx[i]:i,b=idx?idx[i+1]:i+1,c=idx?idx[i+2]:i+2
      // Some source lathes duplicate their centre vertex all the way
      // around a pole. Drop the zero-area triangles before packing.
      va.fromBufferAttribute(position,a)
      vb.fromBufferAttribute(position,b).sub(va)
      vc.fromBufferAttribute(position,c).sub(va)
      if(vb.cross(vc).lengthSq()<1e-23)continue
      // The web builder hides party walls behind other houses. Replace
      // its plain sides and back with closed, textured elevations below.
      if(shell && (Math.abs(ns.getX(a))>.5 || ns.getZ(a)<-.5))continue
      if(wires && Math.max(Math.abs(position.getZ(a)),Math.abs(position.getZ(b)),Math.abs(position.getZ(c)))>65)continue
      if(!owner)point.fromBufferAttribute(position,a).add(normal.fromBufferAttribute(position,b))
        .add(normal.fromBufferAttribute(position,c)).multiplyScalar(1/3).applyMatrix4(mat)
      const batch=getBatch(owner??parcelAt(point.x,point.z).part,style)
      batch.indices.push(emit(batch,a),emit(batch,mirror?c:b),emit(batch,mirror?b:c))
    }
  }
}

function gable(lot) {
  const {part,height,ridge,color,side}=lot
  if(!height||!ridge||!color)throw Error('No roof profile in '+part)
  const b=getBatch(part,finishes)
  const a=8.4*side, r=20.4*side
  // The cut ends sit slightly inside the lot to avoid coincident faces
  // when a block is assembled. Back and side walls meet along one edge.
  const north=-lot.end+.004,south=-lot.start-.004
  for(const d of [-1,1]){
    const z=d<0?north:south
    normal.set(0,0,d)
    function v(x,y,tile,u,v) {
      return writeVertex(b,point.set(x,y,z),normal,finishUV(tile,u,v),tint.copy(color))
    }
    const [left,right]=side===d?[a,r]:[r,a]
    const wall=lot.part==='west01'&&d>0||lot.part==='east10'&&d<0?'first':'second'
    const p=v(left,-.28,wall,0,0),q=v(right,-.28,wall,1,0)
    const j=v(right,height,wall,1,1),k=v(left,height,wall,0,1)
    b.indices.push(p,q,j,p,j,k)
    b.indices.push(v(left,height,'attic',0,0),v(right,height,'attic',1,0),
      v(14.4*side,ridge,'attic',.5,1))
  }

  normal.set(side,0,0)
  const [left,right]=side>0?[south,north]:[north,south]
  function back(z,y,u,v){
    return writeVertex(b,point.set(r,y,z),normal,finishUV('second',u,v),tint.copy(color))
  }
  const p=back(left,-.28,0,0),q=back(right,-.28,1,0)
  const j=back(right,height,1,1),k=back(left,height,0,1)
  b.indices.push(p,q,j,p,j,k)
}

function addHouses(group) {
  const mapStyles=new Map()
  const roof=group.children.find(o=>o.geometry?.type==='BoxGeometry'&&o.material.map)
  const canopy=group.children.find(o=>o.geometry?.type==='PlaneGeometry'&&o.material.map&&!o.material.transparent)
  register('Finishes',makeFinishes(roof.material.map.image,canopy.material.map.image))
  for(const obj of group.children) {
    const {material:m,geometry:g}=obj
    if(m.isShaderMaterial) {
      // The base elevations already include curtains and street reflections.
      // Add smooth transparent glazing in front of those painted windows.
      append(obj,glazing,{glass:g.attributes.room?[0x8ca0af,39]:[0xa6c0d3,48]})
    }else if(obj.userData.printSheet) {
      append(obj,{name:'Fotografie prints',texture:register('Prints',m.map.image),smoothness:.33})
    }else if(g.attributes.display) {
      if(!mapStyles.has(m.map)) {
        const name='Elevations'+(mapStyles.size+1)
        mapStyles.set(m.map,{name,texture:register(name,m.map.image,true),mode:'cutout',doubleSided:true,smoothness:.14})
      }
      append(obj,mapStyles.get(m.map))
    }else if(obj===roof||obj===canopy) {
      append(obj,finishes,{tile:obj===roof?'tile':'canopy'})
    }else if(m.isMeshBasicMaterial) {
      // Bloom and contact-shadow overlays in the original are camera passes.
      if(!m.transparent)append(obj,lamps)
    }else {
      const kind=m.userData.finish
      append(obj,kind==='brass'||kind==='metal'?brass:kind==='wood'||kind==='lacquer'?walnut:masonry)
    }
  }
  for(const lot of parcels)gable(lot)
}

function addHardware(group) {
  for(const obj of group.children) {
    if(obj.name.includes('wires')) {
      append(obj,{name:'Ceramic insulators and catenary'},{wires:true,part:'wires'})
    }else if(obj.name.includes('brackets')||obj.name.includes('lanterns')){
      append(obj,masonry,{wallFixture:true})
    }else if(obj.name.includes('mantles')){
      append(obj,lamps,{wallFixture:true})
    }else if(obj.material.isMeshPhongMaterial) {
      append(obj,glazing,{wallFixture:true,glass:[0xffe6bd,110]})
    }
  }
  // Short spans bend with the road when resampled along the route.
  const rail=new T.CylinderGeometry(.015,.015,130,6,65,true)
  rail.rotateX(Math.PI/2)
  rail.translate(0,5.7,0)
  append(new T.Mesh(rail,new T.MeshBasicMaterial({color:0x443630})),
    {name:'Ceramic insulators and catenary'},{part:'wires'})
  const sign=new T.BoxGeometry(.061,.37,1.091)
  sign.translate(-8.376,3.966,0)
  append(new T.Mesh(sign,new T.MeshBasicMaterial({color:0x58231f})),{name:'Bronze frame'},{part:'plaque'})
  const front=new T.PlaneGeometry(1.08,.36)
  front.rotateY(Math.PI/2)
  front.translate(-8.343,3.966,0)
  append(new T.Mesh(front,new T.MeshBasicMaterial()),
    {name:'Radlická, Smíchov',texture:register('Radlicka',plaque()),smoothness:.28},{part:'plaque'})
}

export async function build(){
  const scene=new T.Scene()
  buildFacades(scene)
  buildStreet(scene,[])
  scene.updateMatrixWorld(true)
  const [houses,fixtures]=scene.children
  const cards=houses.children.find(o=>o.userData.printSheet).material.map
  await createExhibit(cards,new T.ImageLoader().loadAsync(printUrl))({})
  register('Walnut',await lacquer(woodUrl))
  addHouses(houses)
  addHardware(fixtures)
}

export function inventory(){
  return {
    parcels:parcels.map(({part,start,end,height,ridge})=>({part,start,end,height,ridge})),
    maps:[...maps.keys()],
    objects:[...batches.values()].map(({name,part,positions,indices})=>({name,part,v:positions.length/3,t:indices.length/3}))
  }
}

export function mapData(name){
  const {image,png}=maps.get(name)
  if(!png)return image.toDataURL('image/jpeg',.942)
  // The wall maps use alpha as an illumination mask in their web shader.
  // URP uses only a cutout. Quantizing the noisy pigment below a visible
  // level keeps the published atlas significantly smaller than RGBA32.
  const out=document.createElement('canvas')
  out.width=image.width
  out.height=image.height
  const p=out.getContext('2d',{willReadFrequently:true})
  const data=image.getContext('2d').getImageData(0,0,out.width,out.height)
  const rgba=data.data
  for(let i=0;i<rgba.length;i+=4) {
    if(rgba[i+3]<120) {
      rgba[i]=rgba[i+1]=rgba[i+2]=rgba[i+3]=0
      continue
    }
    for(let k=i;k<i+3;k++)rgba[k]=Math.round(rgba[k]/5)*5
    rgba[i+3]=255
  }
  p.putImageData(data,0,0)
  return out.toDataURL('image/png')
}

export const exportData=()=>encode([...batches.values()])
