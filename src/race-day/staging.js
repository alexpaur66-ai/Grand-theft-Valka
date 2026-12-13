import * as T from 'three'

// Each verge is one static indexed batch. Local +X runs across a board and
// local +Z points toward oncoming cars, irrespective of the compass bearing.
const white=0xffffff, timber=0x97653c
const front=[4,5,6,7]
const facets=[front,[1,0,3,2],[0,4,7,3],[5,1,2,6],[7,6,2,3],[0,1,5,4]]
const corners=[[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
  [-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]]

export class Batch {
  vertices=[]
  shades=[]
  uvs=[]
  indices=[]
  colors=new Map()
  constructor(tiles) {
    this.tiles=tiles
  }
  point(position,key,u,v,tint=white,shade=1) {
    const [x,y,w,h]=this.tiles[key]
    const k=this.vertices.length/3
    if(!this.colors.has(tint))this.colors.set(tint,new T.Color(tint))
    const c=this.colors.get(tint)
    this.vertices.push(...position)
    this.uvs.push(x+u*w,y+v*h)
    this.shades.push(c.r*shade,c.g*shade,c.b*shade)
    return k
  }
  patch(w,h,emit,reverse=false) {
    for(let j=0;j<=h;j++)for(let i=0;i<=w;i++){
      const a=this.vertices.length/3,b=a+w+1
      emit(i/w,j/h)
      if(i===w||j===h)continue
      if(reverse)this.indices.push(a,b,a+1,b,b+1,a+1)
      else this.indices.push(a,a+1,b,b,a+1,b+1)
    }
  }
  quad([a,b,c,d],tint,key='plain') {
    const k=this.point(a,key,0,0,tint)
    this.point(b,key,1,0,tint)
    this.point(c,key,1,1,tint)
    this.point(d,key,0,1,tint)
    this.indices.push(k,k+1,k+2,k,k+2,k+3)
  }
  at(x,z,heading=0) {
    return new Frame(this,x,z,heading)
  }
  mesh(group,material,name,shadow=true) {
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(this.vertices,3))
    g.setAttribute('color',new T.Float32BufferAttribute(this.shades,3))
    g.setAttribute('uv',new T.Float32BufferAttribute(this.uvs,2))
    g.setIndex(this.indices)
    g.computeVertexNormals()
    g.computeBoundingSphere()
    const mesh=new T.Mesh(g,material)
    mesh.name='Vltavský okruh · '+name
    mesh.castShadow=shadow
    mesh.receiveShadow=true
    group.add(mesh)
    return mesh
  }
}

class Frame {
  constructor(batch,x,z,h) {
    this.batch=batch
    this.x=x;this.z=z
    this.c=Math.cos(h);this.s=Math.sin(h)
  }
  pt(x,y,z=0) {
    return [this.x+this.c*x-this.s*z,y,this.z+this.s*x+this.c*z]
  }
  board(key,x,y,z,w,h,d=.041,tint=timber) {
    const corners3=corners.map(([i,j,k])=>this.pt(x+w*i/2,y+h*j/2,z+d*k/2))
    for(const face of facets) {
      const image=face===front ? key : key&&face===facets[1] ? 'timber' : null
      this.batch.quad(face.map(i=>corners3[i]),image?white:tint,image||'plain')
    }
  }
  rod(start,end,r,tint,n=5) {
    const a=new T.Vector3(...this.pt(...start)),b=new T.Vector3(...this.pt(...end))
    const axis=b.clone().sub(a).normalize()
    const u=new T.Vector3(axis.z,0,-axis.x)
    if(u.lengthSq()<.00001)u.set(1,0,0)
    else u.normalize()
    const v=axis.clone().cross(u), k=this.batch.vertices.length/3
    for(let i=0;i<n;i++){
      const theta=2*Math.PI*i/n
      const d=u.clone().multiplyScalar(r*Math.cos(theta)).addScaledVector(v,r*Math.sin(theta))
      this.batch.point(a.clone().add(d).toArray(),'plain',0,0,tint)
      this.batch.point(b.clone().add(d).toArray(),'plain',0,0,tint)
      const l=k+2*i,m=k+2*((i+1)%n)
      this.batch.indices.push(l,m,l+1,m,m+1,l+1)
    }
  }
  cord(a,b,y,z,sag,r,tint,n=8) {
    const point=u=>[a+(b-a)*u,y-4*u*(1-u)*sag,z]
    for(let i=0;i<n;i++)this.rod(point(i/n),point((i+1)/n),r,tint,3)
  }
  // Fabric between a pair of eyelets. Across the unsupported span the two
  // sewn edges droop by different amounts, with narrow folds at the corners.
  ribbon(key,x0,x1,y,z,h,sag,fold=.032,columns=14) {
    const face=back=>(u,v)=>{
      const s=4*u*(1-u)
      const dx=x0+u*(x1-x0)
      const dy=y-(1-v)*h-s*sag*(1.08-.14*v)
      const crease=Math.sin(32*u+v*1.34+.5)*.71+.42*Math.sin(17*u-v*1.1)
      const dz=z+s*fold*(crease+1.03*Math.sin(u*6+v))
      const tone=(.98+.06*crease)*(.84+.16*v)*(back?.81:1)
      this.batch.point(this.pt(dx,dy,dz),key,back?1-u:u,v,white,tone)
    }
    this.batch.patch(columns,3,face(false))
    this.batch.patch(columns,3,face(true),true)
  }
}

// Wind pushes the same cloth in the main view, wet-street mirrors, shadow
// map and replay. Only the free edge flaps. Keep the hoist fixed to its pole.
export class Cloth extends Batch {
  flags=[]
  hangings=[]
  standard(key,frame,x,y,width,height) {
    // Cut a shallow fork in the free edge of the two-colour standards.
    // The top edge is tensioned across the existing brass lamp bracket.
    const start=this.vertices.length/3
    const phase=.29*frame.z+.12*frame.x
    const {c,s}=frame
    this.hangings.push({start,phase,c,s})
    this.patch(10,4,(u,v)=>{
      const cut=.127*(1-v)*(1-Math.abs(2*u-1))
      const drop=height*(1-v-cut)+.072*u*(1-u)
      this.point(frame.pt(x+width*u,y-drop),key,u,v+cut,white,.87+.13*v)
    })
  }
  flag(key,anchor,angle,width,height,drop=.16) {
    const start=this.vertices.length/3
    const [x,y,z]=anchor
    const phase=1.87*x-1.206*z
    const c=Math.cos(angle),s=Math.sin(angle)
    this.flags.push({start,anchor,phase,c,s,width,height,drop})
    this.patch(10,4,(u,v)=>this.point(
      [x+width*u*c,y-(1-v)*height-drop*u,z+width*u*s],
      key,u,v,white,.89+.11*v))
  }
  waves(group,material,name) {
    const mesh=this.mesh(group,material,'vlajky · '+name)
    const {geometry}=mesh
    const {position,normal}=geometry.attributes
    geometry.boundingSphere.radius+=.7
    geometry.computeBoundingBox()
    position.setUsage(T.DynamicDrawUsage)
    normal.setUsage(T.DynamicDrawUsage)
    const flags=this.flags,hangings=this.hangings
    const rest=hangings.length?position.array.slice():null
    let previous
    return (time,quality,eye,range)=>{
      mesh.visible=geometry.boundingBox.distanceToPoint(eye)<range
      if(!mesh.visible)return
      const rate=quality==='low'?15:quality==='medium'?30:60
      const sample=Math.floor(time*rate)/rate
      if(sample===previous)return
      previous=sample
      for(const {start,phase,c,s} of hangings) {
        let k=start
        for(let j=0;j<=4;j++)for(let i=0;i<=10;i++){
          const free=1-j/4
          const w=phase+sample*2.65+i*.155-free*2.16
          const bow=free*(.046+.029*Math.sin(w)+.018*Math.sin(i*1.452-w))
          const lift=free*free*.011*Math.cos(w*1.21)
          const n=k*3
          position.setXYZ(k++,rest[n]-s*bow,rest[n+1]+lift,rest[n+2]+c*bow)
        }
      }
      for(const {start,phase,anchor,c,s,width,height,drop} of flags) {
        const [x,y,z]=anchor
        const sway=.094*Math.sin(sample*1.51+phase)
        const wind=.063+.037*Math.sin(phase+sample*.84)
        let k=start
        for(let j=0;j<=4;j++)for(let i=0;i<=10;i++){
          const u=i/10,v=j/4
          const wave=phase+sample*4.33-u*8.7+v*.78
          const bow=width*u*(sway+wind*Math.sin(wave)+.029*u*Math.sin(2.19*wave))
          const lift=u*height*(.071*Math.cos(.86*wave)+.04*u*Math.cos(2.4*wave))
          const reach=u*width*.965
          position.setXYZ(k++,x+c*reach-s*bow,y-height*(1-v)-drop*u+lift,z+s*reach+c*bow)
        }
      }
      position.needsUpdate=true
      geometry.computeVertexNormals()
    }
  }
}
