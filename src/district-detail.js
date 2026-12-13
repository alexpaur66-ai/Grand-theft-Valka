import * as T from 'three'

// Every panel, bevel and cornice still belongs to its original street
// batch. Sort only the indices at construction time. Each lens can then
// submit a shorter prefix without uploading, moving or cloning any vertices.
const roof=0,wall=1,moulding=2,hardware=3
const curtainHeight=9.6

function span(a,b){
  const x=a[0]-b[0],y=a[1]-b[1],z=a[2]-b[2]
  return x*x+y*y+z*z
}

// The row builder finishes one contiguous section before it starts the
// next. Reuse its scratch storage so a new town does not create millions
// of short-lived JS numbers. Finished meshes own exact-size copies.
export function districtSections(){
  const sets=[[],[],[],[]]
  // The widest present section has just under 18k vertices.
  let count=0,capacity=18432
  let pos=new Float32Array(capacity*3),uv=new Float32Array(capacity*2)
  let tint=new Uint16Array(capacity*3),lights=new Uint8Array(capacity*4)

  function grow(old){
    const next=new old.constructor(old.length*2)
    next.set(old)
    return next
  }
  function reserve(n,glow,sign,elevation,type){
    if(count+n>capacity){
      capacity*=2
      pos=grow(pos)
      uv=grow(uv)
      tint=grow(tint)
      lights=grow(lights)
    }
    const end=(count+n)*4
    for(let i=count*4;i<end;i+=4){
      lights[i]=glow
      lights[i+1]=sign
      lights[i+2]=elevation
      lights[i+3]=type
    }
    return count
  }
  function vertex(x,y,z,col,u,v,l){
    const j=count*3,k=count*2
    pos[j]=x
    pos[j+1]=y
    pos[j+2]=z
    tint[j]=T.DataUtils.toHalfFloat(col.r*l)
    tint[j+1]=T.DataUtils.toHalfFloat(col.g*l)
    tint[j+2]=T.DataUtils.toHalfFloat(col.b*l)
    uv[k]=u
    uv[k+1]=v
    count++
  }

  function panel(a,b,c,d=c,structural=false){
    if(!structural){
      const u=span(a,b),v=span(a,d)
      const narrow=Math.min(u,v),long=Math.max(u,v)
      if(long<.4*.4||(narrow<.069*.069&&long<1.35*1.35))return sets[hardware]
      if(narrow<.195*.195||long<.75*.75)return sets[moulding]
    }
    return sets[Math.max(a[1],b[1],c[1],d[1])>curtainHeight?roof:wall]
  }

  function finish(){
    if(!count)return null
    const geo=new T.BufferGeometry()
    geo.setAttribute('position',new T.BufferAttribute(pos.slice(0,count*3),3))
    geo.setAttribute('color',new T.Float16BufferAttribute(tint.subarray(0,count*3),3))
    geo.setAttribute('uv',new T.BufferAttribute(uv.slice(0,count*2),2))
    geo.setAttribute('interior',new T.BufferAttribute(lights.slice(0,count*4),4,true))
    const size=sets.reduce((total,indices)=>total+indices.length,0)
    const Index=count>=65535?T.Uint32BufferAttribute:T.Uint16BufferAttribute
    const index=new Index(size,1)
    let cursor=0
    const ends=sets.map(indices=>{
      index.array.set(indices,cursor)
      cursor+=indices.length
      indices.length=0
      return cursor
    })
    count=0
    geo.setIndex(index)
    geo.setAttribute('normal',normals(geo.attributes.position.array,index.array))
    geo.computeBoundingBox()
    geo.computeBoundingSphere()
    return {geo,ends}
  }
  return {reserve,vertex,panel,finish}
}

// Compute the same area-weighted normals as BufferGeometry, then pack
// directly to normalised bytes. Sum before quantisation at folded corners
// in the cloth, hips and spires. Positions and UVs stay at full precision.
function normals(position,index){
  const sums=new Float32Array(position.length)
  for(let i=0;i<index.length;i+=3){
    const a=index[i]*3,b=index[i+1]*3,c=index[i+2]*3
    const ax=position[a]-position[b],ay=position[a+1]-position[b+1],az=position[a+2]-position[b+2]
    const cx=position[c]-position[b],cy=position[c+1]-position[b+1],cz=position[c+2]-position[b+2]
    const x=cy*az-cz*ay,y=cz*ax-cx*az,z=cx*ay-cy*ax
    for(let j=i;j<i+3;j++){
      const k=index[j]*3
      sums[k]+=x
      sums[k+1]+=y
      sums[k+2]+=z
    }
  }
  const normal=new T.Int8BufferAttribute(sums.length,3,true)
  for(let i=0;i<sums.length;i+=3){
    const x=sums[i],y=sums[i+1],z=sums[i+2]
    const scale=1/(Math.sqrt(x*x+y*y+z*z)||1)
    normal.array[i]=Math.round(Math.fround(x*scale)*127)
    normal.array[i+1]=Math.round(Math.fround(y*scale)*127)
    normal.array[i+2]=Math.round(Math.fround(z*scale)*127)
  }
  return normal
}

// Continuous, opaque elevations, inset slightly from the corners. Leave
// out the park, the open ends of the tramway and the separately culled
// Karmelitská houses. These are all taller than curtainHeight.
const across=[
  [-68.5,21.7,96.3],[68.5,21.7,96.3],[-68.5,115.7,202.3],
  [68.5,115.7,202.3],[87.5,9.7,96.3],[204.5,9.7,96.3]
]
const along=[
  [96.5,-68.3,68.3],[115.5,-68.3,68.3],[202.5,-68.3,68.3],
  [9.5,87.7,204.3],[96.5,87.7,204.3]
]
function behind(walls,u,v,minU,maxU,minV,maxV){
  for(let i=0;i<walls.length;i++){
    const [depth,left,right]=walls[i]
    if(!((u<depth&&minU>depth+.5)||(u>depth&&maxU<depth-.5)))continue
    const a=(depth-u)/(minU-u),b=(depth-u)/(maxU-u)
    if(v+a*(minV-v)>left&&v+b*(minV-v)>left&&
       v+a*(maxV-v)<right&&v+b*(maxV-v)<right)return true
  }
  return false
}

const frustum=new T.Frustum(),matrix=new T.Matrix4(),eye=new T.Vector3()
export function districtDetail(mesh,ends,x,z,dx,dz){
  const g=mesh.geometry,box=g.boundingBox
  const {min,max}=box
  function visible(camera){
    matrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
    return frustum.setFromProjectionMatrix(matrix).intersectsBox(box)
  }
  function select(renderer,camera){
    // District vertices are immutable world metres. The long, narrow boxes
    // in an avenue are much tighter than the engine's initial sphere test.
    if(!visible(camera))return 0
    eye.setFromMatrixPosition(camera.matrixWorld)
    const distance=box.distanceToPoint(eye)
    if(distance>30&&eye.y>0&&eye.y<curtainHeight&&(
      behind(across,eye.z,eye.x,min.z,max.z,min.x,max.x)||
      behind(along,eye.x,eye.z,min.x,max.x,min.z,max.z)
    ))return ends[roof]
    if(dx*(eye.z-z)-dz*(eye.x-x)<-12)return ends[wall]
    const height=renderer.getRenderTarget()?.height??renderer.domElement.height
    const pixel=2*distance/(height*camera.projectionMatrix.elements[5])
    return ends[pixel>.225?wall:pixel>.086?moulding:hardware]
  }
  mesh.onBeforeRender=(renderer,scene,camera)=>g.setDrawRange(0,select(renderer,camera))
  mesh.onBeforeShadow=(renderer,object,camera,lens)=>g.setDrawRange(0,visible(lens)?ends[moulding]:0)
  mesh.onAfterRender=mesh.onAfterShadow=()=>g.setDrawRange(0,Infinity)
}
