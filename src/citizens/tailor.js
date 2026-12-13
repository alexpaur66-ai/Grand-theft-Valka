import { BufferGeometry, Color, DataTexture, Float32BufferAttribute, LinearFilter,
  LinearMipmapLinearFilter, Vector3 } from 'three'
import { bind } from './rig.js'

const { PI, sin, cos, abs, floor, min, max }=Math
const tau=2*PI
export const plain=0, coat=1, trousers=2, skin=3, hair=4, scarf=5, leather=6, lips=7, brow=8
export const wool=1, tweed=2, knit=3, locks=4, iris=5, print=6, plait=7, grain=8
export const pores=9, shave=10, sweep=11
const tileSize=192, columns=3, rows=4

// A small shared swatch book, generated once. Lighting, ambient occlusion
// and skin tone stay in linear vertex colours. Only nearby people sample
// the woven cloth, hair, leather and the iris of the eye.
let atlas
export function swatches() {
  if(atlas)return atlas
  const w=tileSize*columns,h=tileSize*rows,data=new Uint8Array(4*w*h)
  let seed=9313
  const rand=()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
  function channel(v){return max(0,min(255,Math.round(v*255)))}
  for(let y=0;y<tileSize;y++)for(let x=0;x<tileSize;x++){
    const u=x/tileSize, v=y/tileSize
    const fuzz=(rand()+rand()-1)*.19
    function put(i,r,g=r,b=r) {
      const px=x+i%columns*tileSize,py=y+floor(i/columns)*tileSize
      const k=(py*w+px)*4
      data[k]=channel(r); data[k+1]=channel(g); data[k+2]=channel(b); data[k+3]=255
    }
    put(plain,1)
    const thread=.078*sin((x+y%2)*2.1)+fuzz
    const zig=(floor(x/9)%2?1:-1)*x
    put(wool,.862+.055*cos((zig+y)*1.18)+thread)
    const pane=t=>t%64<3?.65:t%64<7?.92:t%64===9?.41:t%64<32?.85:1
    const weave=.91*pane(x)*pane(y)+thread
    put(tweed,weave,weave*.959,weave*.885)
    put(knit,.794+.123*sin(x*1.14+.863*sin(y*.285))+.069*cos(y*.876)+fuzz)
    const strand=x+.43*sin(x*.21+v*10)+3.6*sin(v*5+.014*x)
    const sheen=.806+.143*sin(strand*2.39)+.114*sin(strand*.39)+.053*sin(strand*4)+fuzz*.5
    put(locks,sheen,sheen*.98,sheen*.949)
    // Leave room around the aperture for a moving pupil. Its apparent
    // size is independent of how far the upper lid drops during a blink.
    const dx=(u-.5)/.835,dy=(v-.5)/.617,r=Math.hypot(dx*2,dy*.785), angle=Math.atan2(dy,dx)
    const light=.77+.19*v+.054*cos(9*u)
    const colour=.087+.042*sin(angle*41+sin(angle*15))+.034*sin(angle*63)+.028*rand()
    if((dx+.049)**2*4+(dy-.139)**2<.081**2)put(iris,1)
    else if((dx+.096)**2*4+(dy-.181)**2<.036**2)put(iris,.86,.943,.99)
    else if(r<.177)put(iris,.004,.004,.003)
    else if(r<.369) {
      const glow=(1-.46*dy-.221*sin(16*r))*colour
      put(iris,glow*1.64,glow*1.27,glow*.826)
    } else if(r<.421)put(iris,.026,.017,.016)
    else put(iris,light,light*.91,light*.85)
    // Folded street guide with a river, blocks, pencil routes and an
    // oxblood cover. Both sides of the crease have a paper margin.
    const river=Math.abs(u-.51-.102*sin(v*6.92)-.035*cos(12*v))<.035
    const route=Math.abs(v-.54-.183*cos(u*5.7))<.009
    const road=(x+floor(13*sin(v*4)))%17<2 || (y-x*.17)%15<1.6
    if(u<.071||v<.073||u>.93||v>.923)put(print,.83,.76,.55)
    else if(route)put(print,.59,.071,.02)
    else if(river)put(print,.13,.416,.532)
    else if(road)put(print,.87,.806,.702)
    else put(print,.57+fuzz,.474+fuzz,.306+fuzz)
    put(plait,.82+.12*sin((x+.85*sin(y*.51))*.68)+.072*sin(y*1.52)+fuzz)
    put(grain,.897+fuzz+.036*sin(x*.126+sin(y*.17)))
    // Uneven deposits of pigment break the flat colour on a close
    // cheek. Only the lower jaw of the clerk has a shaved beard.
    const mottling=.031*sin(x*.637+cos(y*.573))*sin(.957*y+.14*x)+.021*sin(.298*x)*cos(.469*y)
    const pigment=.937+.294*fuzz+.608*mottling
    const spot=((x*311+y*491+x*y*71)%199)<2?.108:0
    put(pores,pigment+.03-.84*spot,pigment-spot,pigment-.871*spot)
    const jaw=max(0,min(1,(.374-v)/.174+1.12*abs(u-.5)))
    const whiskers=jaw*(fuzz<-.074?.133:fuzz<-.031?.054:0)
    put(shave,pigment-whiskers,pigment-whiskers*.81,pigment+.022-whiskers*.51)
    const fibre=x+.728*sin(x*.342+v*4.9)+1.878*sin(v*7.53+.073*x)
    const strandLight=.634+.195*sin(fibre*1.93)+.171*cos(fibre*.55)+.097*cos(fibre*3.05)+.431*fuzz
    put(sweep,strandLight,strandLight*.961,strandLight*.913)
  }
  atlas=new DataTexture(data,w,h)
  atlas.magFilter=LinearFilter
  atlas.minFilter=LinearMipmapLinearFilter
  atlas.generateMipmaps=true
  atlas.anisotropy=2
  atlas.needsUpdate=true
  return atlas
}

// Garments are continuous rings or tailored panels in joint-local space.
// A second influence at knees, shoulders and elbows blends the seams, so
// a uniformly shaded sleeve can bend without exposing separate ball joints.
export class Tailor {
  pos=[]; color=[]; skinning=[]; uv=[]; index=[]; seams=[]
  tint=new Color()
  vertex(joint,dye,point,u,v,opt) {
    const [x,y,z,tone=1,weight=0]=point, [ox,oy,oz]=bind[joint]
    this.pos.push(x+ox,y+oy,z+oz)
    const shade=dye<=brow ? this.tint.setRGB(1,1,1) : this.tint.setHex(dye)
    const gain=opt.gain??1
    if(typeof tone==='number')shade.multiplyScalar(tone*gain)
    else {shade.r*=tone[0]*gain; shade.g*=tone[1]*gain;shade.b*=tone[2]*gain}
    this.color.push(shade.r,shade.g,shade.b)
    this.skinning.push(point[6]??joint,point[5]??opt.blend??joint,weight,dye<=brow?dye:plain)
    const tile=opt.tile??0
    const a=tile===iris?.5+(u-.5)*.835:tile?u*.958+.021:.5
    const b=tile===iris?.5+(v-.5)*.617:tile?v*.958+.021:.5
    this.uv.push((tile%columns+a)/columns,(floor(tile/columns)+b)/rows)
  }
  panel(joint,dye,n,m,sample,opt={}) {
    const stride=n+1,start=this.pos.length/3
    for(let i=0;i<=m;i++){
      if(opt.wrap)this.seams.push(start+i*stride,start+i*stride+n)
      for(let j=0;j<=n;j++){
        const point=sample(j/n,i/m,j,i)
        this.vertex(joint,dye,point,j/n,i/m,opt)
        if(!i||!j)continue
        const a=start+(i-1)*stride+j-1,b=a+1
        if(opt.flip)this.index.push(a,a+stride,b,b,a+stride,b+stride)
        else this.index.push(a,b,a+stride,b,b+stride,a+stride)
      }
    }
    if(opt.cap) {
      const top=start+stride*m
      for(let i=1;i<n-1;i++)this.index.push(start,start+i+1,start+i,top,top+i,top+i+1)
    }
  }
  // [height, half width, half depth, forward, light, centre X, influence].
  loft(joint,dye,rings,n=12,opt={}) {
    const regular={cap:true,wrap:true,...opt}
    this.panel(joint,dye,n,rings.length-1,(u,v,j,i)=>{
      const a=tau*(u-.5),[y,w,d,z=0,c=1,x=0,k=0]=rings[i]
      const point=[x+w*sin(a),y,z+d*cos(a),c,k]
      if(opt.shape)opt.shape(point,a,i,v)
      return point
    },regular)
  }
  oval(joint,dye,x,y,z,w,h,d,n=10,m=6,opt={}) {
    this.panel(joint,dye,n,m,(u,v)=>{
      const a=tau*(u-.5),b=(PI-.002)*(v-.5)
      const point=[x+w*cos(b)*sin(a),y+h*sin(b),z+d*cos(b)*cos(a),.78+.22*v]
      if(opt.shape)opt.shape(point,a,b,v)
      return point
    },{wrap:true,...opt})
  }
  // Low-sided round piping follows a 3D seam. A transported transverse
  // vector keeps the facets from twisting at sharp bends and at the ends.
  cord(joint,dye,points,r,n=5,opt={}) {
    const follow=new Vector3(), tangent=new Vector3(), across=new Vector3()
    const previous=new Vector3(),tmp=new Vector3()
    this.panel(joint,dye,n,points.length-1,(u,v,j,i)=>{
      const p=points[i],a=tau*u
      if(j===0) {
        previous.fromArray(points[max(0,i-1)])
        follow.fromArray(points[min(points.length-1,i+1)]).sub(previous).normalize()
        if(!i)across.set(0,0,1)
        if(abs(across.dot(follow))>.985)across.set(0,1,0)
        across.addScaledVector(follow,-across.dot(follow)).normalize()
        tangent.crossVectors(follow,across)
      }
      const radius=p[3]??r
      tmp.copy(across).multiplyScalar(radius*cos(a)).addScaledVector(tangent,radius*sin(a))
      return [p[0]+tmp.x,p[1]+tmp.y,p[2]+tmp.z,p[4]??1,p[5]??0]
    },{wrap:true,cap:true,...opt})
  }
  box(joint,dye,x,y,z,w,h,d,opt={}) {
    for(let k=0;k<3;k++)for(let s of [-1,1]) {
      const dims=[w,h,d],n=(k+1)%3,m=(k+2)%3
      this.panel(joint,dye,1,1,(u,v)=>{
        const p=[x,y,z]
        p[k]+=s*dims[k]/2
        p[n]+=(u-.5)*dims[n];p[m]+=(v-.5)*dims[m]
        return p
      },{...opt,flip:s<0})
    }
  }
  finish() {
    const geometry=new BufferGeometry()
    geometry.setAttribute('position',new Float32BufferAttribute(this.pos,3))
    geometry.setAttribute('color',new Float32BufferAttribute(this.color,3))
    geometry.setAttribute('cut',new Float32BufferAttribute(this.skinning,4))
    geometry.setAttribute('uv',new Float32BufferAttribute(this.uv,2))
    geometry.setIndex(this.index)
    geometry.computeVertexNormals()
    const normals=geometry.attributes.normal
    const a=new Vector3(),b=new Vector3()
    for(let i=0;i<this.seams.length;i+=2) {
      const j=this.seams[i],k=this.seams[i+1]
      a.fromBufferAttribute(normals,j).add(b.fromBufferAttribute(normals,k)).normalize()
      normals.setXYZ(j,a.x,a.y,a.z)
      normals.setXYZ(k,a.x,a.y,a.z)
    }
    return geometry
  }
}
