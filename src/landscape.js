import * as T from 'three'

const cube = new T.BoxGeometry()
const up = new T.Vector3(0, 1, 0)
const rods = new Map()

// Combine even the tapered, oblique pieces into a single static mesh per material.
export class Batch {
  constructor() {
    this.points=[]
    this.normals=[]
    this.colors=[]
    this.uv=[]
    this.faces=[]
    this.item=new T.Object3D()
    this.normalMatrix=new T.Matrix3()
    this.v=new T.Vector3()
    this.tint=new T.Color()
  }
  add(geo,color,x,y,z,w=1,h=1,d=1,yaw=0,pitch=0,roll=0) {
    const {item,normalMatrix,v,tint} = this
    const base = this.points.length/3
    item.position.set(x,y,z)
    item.scale.set(w,h,d)
    if (yaw.isQuaternion) item.quaternion.copy(yaw)
    else item.rotation.set(pitch,yaw,roll,'YXZ')
    item.updateMatrix()
    normalMatrix.getNormalMatrix(item.matrix)
    tint.set(color)
    const {position,normal,uv} = geo.attributes
    for (let i=0;i<position.count;i++) {
      v.fromBufferAttribute(position,i).applyMatrix4(item.matrix)
      this.points.push(v.x,v.y,v.z)
      v.fromBufferAttribute(normal,i).applyNormalMatrix(normalMatrix)
      this.normals.push(v.x,v.y,v.z)
      this.colors.push(tint.r,tint.g,tint.b)
      this.uv.push(uv.getX(i),uv.getY(i))
    }
    if (geo.index) for (const i of geo.index.array) this.faces.push(base+i)
    else for (let i=0;i<position.count;i++) this.faces.push(base+i)
  }
  box(...args) { this.add(cube,...args) }
  rod(a,b,r,color,taper=1,n=6) {
    const key = taper+'-'+n
    if (!rods.has(key)) rods.set(key,new T.CylinderGeometry(taper,1,1,n,1,true))
    const offset=new T.Vector3(b[0]-a[0],b[1]-a[1],b[2]-a[2])
    const h=offset.length()
    const rotation=new T.Quaternion().setFromUnitVectors(up,offset.normalize())
    this.add(rods.get(key),color,(a[0]+b[0])/2,(a[1]+b[1])/2,(a[2]+b[2])/2,r,h,r,rotation)
  }
  build(scene,name,material,cast=true) {
    if (!this.faces.length) return
    const geo=new T.BufferGeometry()
    geo.setIndex(this.faces)
    geo.setAttribute('position',new T.Float32BufferAttribute(this.points,3))
    geo.setAttribute('normal',new T.Float32BufferAttribute(this.normals,3))
    geo.setAttribute('color',new T.Float32BufferAttribute(this.colors,3))
    geo.setAttribute('uv',new T.Float32BufferAttribute(this.uv,2))
    const mesh=new T.Mesh(geo,material)
    mesh.name=name
    mesh.castShadow=cast
    mesh.receiveShadow=true
    scene.add(mesh)
    return mesh
  }
}

// Three scales of seamless variation share a single small data texture.
// Red carries soft stains, green vertical rain streaks, blue fine grain.
// The material maps world metres to these channels to avoid stretched texels.
let patina
export function patinaMap() {
  if (patina) return patina
  const n=256, data=new Uint8Array(4*n*n)
  let seed=547377
  const rand=()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
  const ease=t=>t*t*(3-2*t)
  function lattice(w,h) {
    const grid=Float32Array.from({length:w*h},rand)
    return (u,v)=>{
      const x=u*w/n, y=v*h/n, i=Math.floor(x), j=Math.floor(y)
      const dx=ease(x-i),dy=ease(y-j),a=j*w,b=((j+1)%h)*w,k=(i+1)%w
      const lo=grid[a+i]*(1-dx)+grid[a+k]*dx
      const hi=grid[b+i]*(1-dx)+grid[b+k]*dx
      return lo*(1-dy)+hi*dy
    }
  }
  const broad=lattice(6,6), medium=lattice(21,21), porous=lattice(64,64)
  const stain=lattice(46,8), fleck=lattice(114,31)
  for(let y=0;y<n;y++) for(let x=0;x<n;x++) {
    const i=4*(y*n+x)
    data[i]=139*broad(x,y)+74*medium(x,y)+42*porous(x,y)
    data[i+1]=160*stain(x,y)+95*fleck(x,y)
    data[i+2]=rand()*255
    data[i+3]=255
  }
  patina=new T.DataTexture(data,n,n)
  patina.wrapS=patina.wrapT=T.RepeatWrapping
  patina.magFilter=T.LinearFilter
  patina.minFilter=T.LinearMipmapLinearFilter
  patina.generateMipmaps=true
  patina.needsUpdate=true
  return patina
}

export function landscapeTexture(w,h,paint) {
  const c=document.createElement('canvas')
  c.width=w
  c.height=h
  paint(c.getContext('2d'))
  const map=new T.CanvasTexture(c)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  return map
}

export const randomLandscape = seed => () =>
  (seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296

// A group retains the same trunk and primary branches at every distance.
// Upload new *indices* only when a tree or a planting bed crosses a boundary.
// Each range is [first, end of silhouette, end of middle, end of detail].
export function landscapeIndexStream(mesh,ranges) {
  const {geometry}=mesh
  const indices=geometry.index
  const source=indices.array.slice()
  indices.setUsage(T.DynamicDrawUsage)
  return levels=>{
    let offset=0
    for(let i=0;i<levels.length;i++) {
      if(!levels[i])continue
      const range=ranges[i], start=range[0], end=range[levels[i]]
      indices.array.set(source.subarray(start,end),offset)
      offset+=end-start
    }
    geometry.setDrawRange(0,offset)
    indices.clearUpdateRanges()
    if(offset) {
      indices.addUpdateRange(0,offset)
      indices.needsUpdate=true
    }
  }
}
