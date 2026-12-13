import * as T from 'three'

// Static scenery shares one indexed mesh per finish. A local frame puts
// cabinet backs, signs and window faces directly against any of the four walls.
class Batch {
  xyz = []
  uv = []
  rgb = []
  index = []

  point(tint, p, u, v, strength) {
    this.xyz.push(p[0],p[1],p[2])
    this.uv.push(u,v)
    this.rgb.push(tint.r*strength,tint.g*strength,tint.b*strength)
  }

  quad(tint, points, uv, bottom, top) {
    const n = this.xyz.length / 3
    const [u,v,s,t] = uv
    this.point(tint,points[0],u,v,bottom)
    this.point(tint,points[1],s,v,bottom)
    this.point(tint,points[2],s,t,top)
    this.point(tint,points[3],u,t,top)
    this.index.push(n,n+1,n+2,n,n+2,n+3)
  }

  finish(group, name, material, shadow) {
    if (!this.index.length) return
    const g = new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(this.xyz,3))
    g.setAttribute('color',new T.Float32BufferAttribute(this.rgb,3))
    if (material.map) g.setAttribute('uv',new T.Float32BufferAttribute(this.uv,2))
    g.setIndex(this.index)
    g.computeVertexNormals()
    const mesh = new T.Mesh(g,material)
    mesh.name = 'Workshop · ' + name
    mesh.castShadow = shadow
    mesh.receiveShadow = !material.isMeshBasicMaterial
    group.add(mesh)
  }
}

const full = [0,0,1,1]
const front = [4,5,6,7], back = [1,0,3,2], left = [0,4,7,3], right = [5,1,2,6]
const top = [7,6,2,3], bottom = [0,1,5,4]
const corners = [[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
  [-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]]
const faces = [front, back, left, right, top, bottom]

function frame(a,b) {
  const axis = new T.Vector3().subVectors(b,a).normalize()
  const u = new T.Vector3(0,1,0)
  if (Math.abs(axis.y)>.99) u.set(0,0,1)
  u.cross(axis).normalize()
  const v = new T.Vector3().crossVectors(axis,u)
  return [u,v]
}

class Frame {
  constructor(kit,x,y,z,yaw) {
    this.kit = kit
    this.x = x
    this.y = y
    this.z = z
    this.yaw = yaw
    this.c = Math.cos(yaw)
    this.s = Math.sin(yaw)
  }
  point(x,y,z) {
    return [this.x+this.c*x+this.s*z, this.y+y, this.z+this.c*z-this.s*x]
  }
  at(x,y,z,yaw=0) {
    return new Frame(this.kit,...this.point(x,y,z),this.yaw+yaw)
  }
  color(tint) {
    if(!this.kit.colors.has(tint)) this.kit.colors.set(tint,new T.Color(tint))
    return this.kit.colors.get(tint)
  }
  quad(tint,points,material='solid',uv=full,low=1,high=1) {
    const g = this.kit.batches[material]
    g.quad(this.color(tint),points.map(p=>this.point(...p)),uv,low,high)
  }
  face(tint,x,y,z,w,h,material='solid',uv=full,low=1,high=1) {
    this.quad(tint,[[x-w/2,y-h/2,z],[x+w/2,y-h/2,z],
      [x+w/2,y+h/2,z],[x-w/2,y+h/2,z]],material,uv,low,high)
  }
  print(id,x,y,z,w,h,tint=0xffffff,glow=0) {
    const uv = this.kit.tiles[id]
    this.face(tint,x,y,z,w,h,glow?'window':'labels',uv,glow||.89,glow||1)
  }
  section(id,index,count,x,y,z,w,h,glow=0) {
    const [u,v,s,t]=this.kit.tiles[id], step=(s-u)/count
    this.face(0xffffff,x,y,z,w,h,glow?'window':'labels',
      [u+step*index,v,u+step*(index+1),t],glow||.89,glow||1)
  }
  dial(id,x,y,z,r,glow=0,n=24) {
    const [u,v,s,t]=this.kit.tiles[id]
    const g=this.kit.batches[glow?'window':'labels']
    const color=this.color(0xffffff)
    const f=g.xyz.length/3, power=glow||1
    g.point(color,this.point(x,y,z),(u+s)/2,(v+t)/2,power)
    for(let i=0;i<n;i++) {
      const a=i*Math.PI*2/n, c=Math.cos(a), b=Math.sin(a)
      g.point(color,this.point(x+r*c,y+r*b,z),u+(s-u)*(c+1)/2,v+(t-v)*(b+1)/2,power)
      g.index.push(f,f+1+i,f+1+(i+1)%n)
    }
  }
  shade(x,z,w,d) {
    this.quad(0x160f0c,[[x-w/2,.006,z+d/2],[x+w/2,.006,z+d/2],
      [x+w/2,.006,z-d/2],[x-w/2,.006,z-d/2]],'shade')
  }
  prism(points,tint,material,base) {
    const g=this.kit.batches[material]
    const c=this.color(tint)
    for (const face of faces) {
      const light = face===top ? 1.07 : face===bottom ? .67 : 1
      const vertices=face.map(i=>points[i])
      const [x,y,z]=vertices[0], u=(x+.74*z)*.81, v=(y+.73*z)*.81
      const length=([a,b,c])=>Math.hypot(a-x,b-y,c-z)*.81
      // Only vertical faces darken toward the floor. A gradient on a shallow
      // underside can extrapolate past black at grazing MSAA samples.
      g.quad(c,vertices,[u,v,u+length(vertices[1]),v+length(vertices[3])],
        light*(face===top || face===bottom ? 1 : base),light)
    }
  }
  box(tint,x,y,z,w,h,d,material='solid',base=.83) {
    const p = corners.map(([i,j,k])=>this.point(x+w*i/2,y+h*j/2,z+d*k/2))
    this.prism(p,tint,material,base)
  }
  beam(tint,start,end,w,h,material='solid') {
    const a=new T.Vector3(...this.point(...start)), b=new T.Vector3(...this.point(...end))
    const [u,v]=frame(a,b)
    this.prism(corners.map(([i,j,k])=>(k<0?a:b).clone()
      .addScaledVector(u,w*i/2).addScaledVector(v,h*j/2).toArray()),tint,material,.96)
  }
  tube(tint,start,end,r,r2=r,n=8,material='metal',caps=true) {
    const a=new T.Vector3(...this.point(...start)), b=new T.Vector3(...this.point(...end))
    const [u,v]=frame(a,b)
    const g=this.kit.batches[material], c=this.color(tint)
    const f=g.xyz.length/3, p=new T.Vector3()
    const sides=[]
    for(let i=0;i<n;i++) {
      const t=2*Math.PI*i/n
      p.copy(u).multiplyScalar(Math.cos(t)).addScaledVector(v,Math.sin(t))
      const q = [a.x+r*p.x,a.y+r*p.y,a.z+r*p.z]
      const s = [b.x+r2*p.x,b.y+r2*p.y,b.z+r2*p.z]
      const k=f+2*i, l=f+2*((i+1)%n)
      g.point(c,q,i/n,0,.94)
      g.point(c,s,i/n,1,1)
      g.index.push(k,l,k+1,k+1,l,l+1)
      if(caps) sides.push([q,s])
    }
    if(!caps) return
    // Separate rim normals keep the end faces flat.
    const d=f+2*n
    for(const [q,s] of sides) {
      g.point(c,q,0,0,.89)
      g.point(c,s,0,1,1)
    }
    for(let i=1;i<n-1;i++) {
      const k=d+2*i
      g.index.push(d,k+2,k,d+1,k+1,k+3)
    }
  }
  pipe(tint,points,r,n=5,material='metal') {
    for(let i=1;i<points.length;i++) {
      this.tube(tint,points[i-1],points[i],r,r,n,material,false)
    }
  }
  loop(tint,x,y,z,r,wire,n=14,material='metal') {
    const points=Array.from({length:n+1},(_,i)=>{
      const t=i*Math.PI*2/n
      return [x+r*Math.cos(t),y+r*Math.sin(t),z]
    })
    this.pipe(tint,points,wire,5,material)
  }
}

export function fittings(tiles, materials) {
  const kit={tiles,colors:new Map(),batches:{}}
  for(const key in materials) kit.batches[key]=new Batch()
  const world = new Frame(kit,0,0,0,0)
  world.finish=group=>{
    for(const [id,g] of Object.entries(kit.batches)) {
      g.finish(group,id,materials[id],id==='cast'||id==='wall')
    }
  }
  return world
}
