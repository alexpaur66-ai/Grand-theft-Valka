// The browser's Vltava lamps are written in GLSL (src/vehicle-optics.js).
// Bake four diffuser patterns in linear light. The red reflectors, clear
// reverse inserts and left/right amber lamps each have a separate renderer.
import {Color, MathUtils} from 'three'

const tile=256, margin=8
const {cos, exp, hypot, abs}=Math
const smooth=(a,b,x)=>MathUtils.smoothstep(x,a,b)
const mix=MathUtils.lerp

function diffuser(kind,x,y) {
  const r=hypot(x,y), rib=cos(r*84), stripe=cos(x*51)
  const ring=1-smooth(.046,.18,abs(r-.76))
  const centre=exp(-5*r*r)
  const flash=.114*exp(-64*((x+.21)**2+(y-.66)**2))
  if(kind===0) {
    // The old sealed beam had a diffuser and a hot tungsten filament at
    // its focus. Keep the flutes, metal rim and aiming marks visible when lit.
    const angle=Math.atan2(y,x)
    const rim=smooth(.8,.91,r)*(1-smooth(.91,1.01,r))
    const ridges=.72+.28*cos(x*83+2*cos(y*6))
    const sector=.78+.22*cos(angle*16+r*9)
    const divider=.74+.26*smooth(.014,.037,abs(y+.22))
    const bowl=(.16+.105*stripe+.09*ring+.12*centre)*sector
    const beam=(.108+.30*centre+1.5*exp(-28*r*r)+.13*ring)*ridges
    const lens=(1-.8*smooth(.79,.965,r))*divider*(.88+.12*rib)
    const glint=.38*exp(-140*((x-.32)**2+(y-.61)**2))
    return [.71,.80,.89].map((c,i)=>(c*bowl+beam*[1,.88,.60][i])*lens
      +(.10+.08*cos(angle*4))*rim+flash+glint)
  }
  if(kind===3)return [1,.35,.025].map(c=>c*.39*(.86+.14*stripe))
  let bowl
  if(kind===1) {
    const field=.126+.036*rib+.015*stripe+.095*ring-.046*y
    const halo=.047*(1+.23*rib+1.18*ring+centre)
    bowl=[1,.004,.0007].map(c=>c*mix(field+.018,field+halo,smooth(.38,.40,r))
      *(1-.58*smooth(.88,1,r)))
  } else {
    bowl=[.283,.335,.37].map(c=>c*(.79+.16*stripe+.31*rib))
  }
  const bezel=.67*(1-smooth(.009,.027,abs(r-.415)))
  return bowl.map((c,i)=>c+[.24,.18,.11][i]*bezel+flash)
}

export function lensAtlas() {
  const canvas=document.createElement('canvas'), color=new Color()
  canvas.width=canvas.height=tile*2
  const p=canvas.getContext('2d')
  for(let k=0;k<4;k++) {
    const image=p.createImageData(tile,tile)
    for(let y=0;y<tile;y++)for(let x=0;x<tile;x++) {
      const u=(x+.5-tile*.5)/(tile*.5-margin),v=(tile*.5-y-.5)/(tile*.5-margin)
      const [r,g,b]=diffuser(k,u,v)
      color.setRGB(r,g,b).convertLinearToSRGB()
      image.data.set([color.r*255,color.g*255,color.b*255,255],4*(x+y*tile))
    }
    p.putImageData(image,(k%2)*tile,(k>>1)*tile)
  }
  return canvas
}

function uv(k,x,y) {
  const radius=(tile*.5-margin)/(tile*2)
  return [k%2*.5+.25+x*radius,.75-(k>>1)*.5+y*radius]
}

// Interpolate the boundary along the original convex cover. Adjacent red
// and white faces share the exact same edge. No floating overlay or z-fight.
function split(vertices,inner) {
  const result=[]
  for(let i=0;i<vertices.length;i++) {
    const a=vertices[i],b=vertices[(i+1)%vertices.length]
    const ap=Math.hypot(a[3],a[4])-.4,bp=Math.hypot(b[3],b[4])-.4
    if(inner?ap<=0:ap>=0)result.push(a)
    if(ap*bp<0)result.push(a.map((x,j)=>mix(x,b[j],ap/(ap-bp))))
  }
  return result
}

export function addLenses(obj,batch) {
  const {index,attributes:{lampCode:q,position:p}}=obj.geometry
  const add=(points,k)=>{
    if(!points.length)return
    const left=points[0][0]<0
    const part=['body','brakes','reverse',left?'signalL':'signalR'][k]
    const name=['Headlamps','Stop lamps','Reverse lamps',left?'Left indicators':'Right indicators'][k]
    const target=batch(part,name,{texture:'Car/Lenses',mode:'unlit',doubleSided:true})
    const ids=points.map(([x,y,z,u,v])=>{
      const normal=k===3&&abs(x)>.8?[Math.sign(x)*.9852,0,.1714]:[0,0,z>0?-1:1]
      return target.vertex([x,y,-z],normal,uv(k,u,v))
    })
    for(let i=1;i<ids.length-1;i++)target.triangle(ids[0],ids[i],ids[i+1])
  }
  for(let i=0;i<index.count;i+=3) {
    const kind=q.getZ(index.getX(i))
    const tri=[0,1,2].map(j=>{
      const v=index.getX(i+j)
      return [p.getX(v),p.getY(v),p.getZ(v),q.getX(v),q.getY(v)]
    })
    if(kind===1||kind===2) {
      // The inboard bowl contains the reverse light, the outboard bowl
      // the rear indicator. Both retain a red brake ring around the insert.
      add(split(tri,false),1)
      add(split(tri,true),kind===1?2:3)
    } else add(tri,kind)
  }
}
