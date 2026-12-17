// Unity's near portraits use the existing head, lid and jaw weights. The
// brow, lids and mouth sit directly on the sampled skull of each outfit.
import { Color, Vector3 } from 'three'
import { bind, head as HEAD, lids as LIDS, jaw as JAW } from '../../../src/citizens/rig.js'
import { Tailor, skin, lips, hair, brow, iris, sweep } from '../../../src/citizens/tailor.js'

const [headX,headY,headZ] = bind[HEAD]
const unit = .001, tau = 2*Math.PI
const clamp = (v,lo=0,hi=1) => Math.max(lo,Math.min(hi,v))
const ramp = (v,lo,hi) => {
  const t = clamp((v-lo)/(hi-lo))
  return t*t*(3-2*t)
}
const bell = (v,w) => Math.exp(-((v/w)**2))
const lerp = (a,b,t) => a+(b-a)*t

// Widths and offsets in millimetres. These are four invented character
// treatments, with quiet differences visible under the same street lights.
const profiles = new Map([
  [0, {eye:31.8, aperture:13.4, lift:.65, tilt:-.8, upper:4.05, lower:2.6,
    arch:11.8, browSlope:1.6, browWidth:4.62, mouth:22.8, smile:1.0, lip:.87, mustache:true, closeCut:true,
    part:.7, temples:.010, hairline:.054, crown:.123, cheeks:.65, cool:.09, jaw:.043, nose:-.0022, chin:-.0006, zygoma:.00085, neck:.944}],
  [1, {eye:30.0, aperture:13.6, lift:.1, tilt:1.4, upper:4.45, lower:2.69,
    arch:12.0, browSlope:3.5, browWidth:3.8, mouth:21.8, smile:1.55, lip:1.04,
    cheeks:.76, cool:.08, jaw:-.086, nose:-.0038, chin:.0039, zygoma:.00045, neck:.924}],
  [7, {eye:32.8, aperture:13.1, lift:-.85, tilt:.1, upper:4.49, lower:2.56,
    arch:11.6, browSlope:2.6, browWidth:3.91, mouth:22.7, smile:2.33, lip:1.10, waves:true,
    cheeks:.81, cool:.09, jaw:.071, nose:.0030, chin:-.0018, zygoma:.0023, neck:.94}],
  [10, {eye:31.0, aperture:12.9, lift:-1.35, tilt:-.65, upper:3.8, lower:2.47,
    arch:11.3, browSlope:1.65, browWidth:4.18, mouth:23.2, smile:.23, lip:.81,
    mustache:true, closeCut:true, older:true, part:.51, temples:.014, hairline:.062, crown:.125,
    cheeks:.92, cool:.1, jaw:-.027, nose:.0007, chin:-.0017, zygoma:-.0008, neck:.943}]
])

// Tailor produces separate, consecutively indexed panels. Keep each strip
// or surface intact when replacing a feature so there are no split triangles.
function panels(geometry) {
  const pos=geometry.attributes.position, groups=[]
  let last=-1
  for (let i=0;i<geometry.index.count;i+=3) {
    const a=geometry.index.getX(i), b=geometry.index.getX(i+1), c=geometry.index.getX(i+2)
    const first=Math.min(a,b,c)
    if (first>last) groups.push({first,last:first,indices:[]})
    last=Math.max(last,a,b,c)
    const group=groups[groups.length-1]
    if (first<group.first) throw Error('Portrait panels must use separate vertices')
    group.last=last
    group.indices.push(a,b,c)
  }
  return groups.map(group=>{
    const min=[Infinity,Infinity,Infinity], max=[-Infinity,-Infinity,-Infinity]
    for (let i=group.first;i<=group.last;i++) {
      const p=[pos.getX(i)-headX,pos.getY(i)-headY,pos.getZ(i)-headZ]
      for (let j=0;j<3;j++) {
        min[j]=Math.min(min[j],p[j])
        max[j]=Math.max(max[j],p[j])
      }
    }
    return {...group,min,max}
  })
}

function skullSurface(geometry, skull) {
  const {position,color}=geometry.attributes
  const rig=skull.indices, points=[], xs=[], ys=[], zs=[], tones=[]
  const rows=new Map()
  for (let index=skull.first;index<=skull.last;index++) {
    const x=(position.getX(index)-headX)/unit,y=(position.getY(index)-headY)/unit,z=(position.getZ(index)-headZ)/unit
    const local=index-skull.first
    xs[local]=x
    ys[local]=y
    zs[local]=z
    tones[local]=[color.getX(index),color.getY(index),color.getZ(index)]
    const h=Math.round(y)
    const row=rows.get(h)??{y:h,w:0,back:Infinity,front:-Infinity}
    row.w=Math.max(row.w,Math.abs(x))
    row.back=Math.min(row.back,z)
    row.front=Math.max(row.front,z)
    rows.set(h,row)
  }
  for (let t=0;t<rig.length;t+=3) {
    const i=rig[t]-skull.first,j=rig[t+1]-skull.first,k=rig[t+2]-skull.first
    const a=xs[j]-xs[i], b=ys[j]-ys[i], c=xs[k]-xs[i], d=ys[k]-ys[i]
    const det=a*d-b*c
    if (Math.abs(det)>.0001) points.push({i,j,k,a,b,c,d,det})
  }
  const levels=[...rows.values()].sort((a,b)=>a.y-b.y)
  function section(y) {
    let lower=0
    while (lower+2<levels.length && levels[lower+1].y<y) lower++
    const a=levels[lower],b=levels[lower+1],t=clamp((y-a.y)/(b.y-a.y))
    return {w:lerp(a.w,b.w,t),back:lerp(a.back,b.back,t),front:lerp(a.front,b.front,t)}
  }
  function at(x,y) {
    let best=-Infinity,tone
    for (const {i,j,k,a,b,c,d,det} of points) {
      const dx=x-xs[i],dy=y-ys[i]
      const u=(dx*d-dy*c)/det,v=(a*dy-b*dx)/det
      const w=1-u-v
      if (Math.min(u,v,w)<-1e-5) continue
      const z=w*zs[i]+u*zs[j]+v*zs[k]
      if (z>best) {
        best=z
        tone=tones[i].map((t,n)=>w*t+u*tones[j][n]+v*tones[k][n])
      }
    }
    if (tone) return {z:best,tone}
    const row=section(y)
    return {z:(row.front+row.back)*.5+(row.front-row.back)*.5*
      Math.max(0,1-(x/row.w)**2)**.36,tone:[.65,.60,.57]}
  }
  return {at,section}
}

function eyes(g,face,profile) {
  const n=17
  for (const side of [-1,1]) {
    function opening(u) {
      const t=2*u-1, outside=side*t
      const arch=Math.max(0,1-t*t)**.66
      const x=side*profile.eye+(profile.aperture+(side>0?.26:-.26))*t
      const line=-3.45+profile.lift+profile.tilt*outside+side*.19
      const top=line+profile.upper*arch,bottom=line-profile.lower*arch
      // Stride lowers joint 2 by 7.2 mm at full close.
      return {x,arch,top,bottom,close:(top-bottom)/7.2}
    }
    // Follow the recess around the orbit. A narrow opening partially
    // covers the iris, with the upper rim darker than the wet lower lid.
    const irisStart=g.uv.length
    g.panel(HEAD,0xc8c2b8,n,5,(u,v)=>{
      const {x,arch,top,bottom,close}=opening(u)
      const y=lerp(bottom,top,v)
      return [unit*x,unit*y,unit*(face.at(x,y).z+.57+1.65*arch),
        (.67+.23*arch)-.25*v**2,v*close]
    },{tile:iris,blend:LIDS})
    // Use a little more of the existing iris and less of its sclera tile.
    for(let i=irisStart;i<g.uv.length;i+=2) {
      g.uv[i]=lerp(5/6,g.uv[i],.84)
      g.uv[i+1]=lerp(3/8,g.uv[i+1],.97)
    }
    for (const upper of [false,true]) {
      g.panel(HEAD,skin,n,5,(u,v)=>{
        const {x,arch,top,bottom,close}=opening(u)
        const fromRim=upper?v:1-v
        const y=(upper?top:bottom)+(upper?1:-1)*fromRim*(upper?6.2:6.3)*arch
        const base=face.at(x,y)
        const roll=(.83+1.7*arch)*(1-fromRim)**2
        const fold=(upper?1.1:.52)*arch*Math.sin(Math.PI*fromRim)
        const edge=1-ramp(fromRim,0,.38)
        const shadow=1-(upper?.40:.13)*edge
        const color=base.tone.map((channel,i)=>channel*shadow*(i===0?1+.13*edge:1))
        return [unit*x,unit*y,unit*(base.z+.26+roll+fold),color,
          upper?(1-fromRim)**1.35*close:0]
      },{blend:LIDS})
    }
    // The fine lashes carry the fold through the final part of a blink.
    // Its skin weights follow the same rim as the sclera, including at rest.
    g.panel(HEAD,0x704740,n,1,(u,v)=>{
      const {x,arch,top,bottom,close}=opening(u)
      const y=top+(.09+.77*v)*arch
      const z=Math.max(face.at(x,y).z,face.at(x,bottom).z-.84*arch)
      return [unit*x,unit*y,unit*(z+.77+2.13*arch),.74+.2*v,close]
    },{blend:LIDS})
    g.panel(HEAD,brow,n,3,(u,v)=>{
      const t=side>0?u:1-u
      const x=side*(profile.eye-18.5+39.2*t)
      const thickness=profile.browWidth*Math.sin(Math.PI*(.10+.89*t))**.78
      const slope=profile.browSlope*Math.sin(Math.PI*t*.91) - 2.7*t**4
      const y=profile.arch+slope+(v-.5)*thickness+side*.33+.16*Math.sin(31*t+2*side)
      const base=face.at(x,y)
      const strength=(profile.older?.75:.86)*(.83+.30*Math.sin(v*Math.PI))*(1-.27*t)
      return [unit*x,unit*y,unit*(base.z+1.10+.76*Math.sin(Math.PI*v)),strength]
    },{tile:sweep})
  }
}

function mouth(g,face,profile) {
  for (const part of [-1,0,1]) {
    g.panel(HEAD,part===0?0x694440:lips,24,4,(u,v)=>{
      const t=2*u-1,x=profile.mouth*t
      const span=(1-t*t)**.89
      const mid=-65.3+profile.smile*t*t+.80*t
      const bow=bell(Math.abs(t)-.26,.19)
      const y=part===0?mid+(v-.5)*1.26*span:part>0?
        mid+span*(.51+v*profile.lip*(3.05+1.34*bow)):
        mid-span*(.51+(1-v)*profile.lip*4.47)
      const base=face.at(x,y)
      const round=part===0?2.03:2.05+1.01*Math.sin(Math.PI*v)
      const rim=part===0?0:part>0?v:1-v
      const light=part===0?.70+.14*v:part>0?.77+.23*rim:.87+.16*Math.sin(Math.PI*v)
      return [unit*x,unit*y,unit*(base.z+.35+round*span),light,
        span*(part<0?1:part===0?1-v:0)]
    },{blend:JAW})
  }
  if (profile.mustache) {
    for (const side of [-1,1])g.panel(HEAD,hair,19,5,(u,v)=>{
      const t=side>0?u:1-u
      const x=side*lerp(1,profile.older?19.6:22.6,t)
      const shape=Math.sin(Math.PI*(.15+.85*t))**.72
      const y=-57.8+(v-.34)*(profile.older?4.3:6.7)*shape-4.1*t*t
      const base=face.at(x,y)
      const light=(profile.older?.73:.78)+.14*Math.sin(v*Math.PI)+.08*Math.cos(t*17+side)
      return [unit*x,unit*y,unit*(base.z+.84+.99*shape*Math.sin(v*Math.PI)),light]
    },{tile:sweep})
  }
}

function ears(g,profile) {
  for (const side of [-1,1])g.panel(HEAD,skin,22,8,(u,v)=>{
    const a=tau*u, lobes=Math.sin(a), curl=Math.cos(a)
    const edgeZ=(14.4+2.9*lobes)*curl
    const y=-23.8+v*((24.3+1.7*side)*lobes-4.16*curl)
    const z=-1.8+v*edgeZ+.108*y
    const helix=(3.2+2.2*ramp(lobes,-.55,.63))*bell(v-.77,.24)
    const ridge=3.9*bell(v-.47,.15)*ramp(-curl,-.16,.69)*ramp(lobes,-.64,.72)
    const tragus=2.4*bell(v-.59,.21)*ramp(curl,.31,.93)*bell(lobes+.34,.49)
    const shell=helix+ridge+tragus
    const x=side*(68.8+shell+2.6*(1-v)*Math.max(0,lobes))
    const core=bell(v-.38,.29)*(.74+.41*ramp(curl,-.1,.85))
    const tint=.85+.2*bell(v-.68,.35)-.34*core+.047*ramp(-lobes,.21,.95)
    return [unit*x,unit*y,unit*z,[tint*(1+.11*core),tint*(1-.14*core),tint*(1-.10*core)]]
  },{wrap:true,flip:side<0})
}

function hairShell(g,face,profile) {
  const crownBase=face.section(104)
  g.panel(HEAD,hair,46,14,(u,v)=>{
    if(v===1) return [0,profile.crown,-.012,.9]
    const a=tau*(u-.5),bend=.077*Math.sin(Math.PI*v)*Math.cos(3*a+profile.part)
    const theta=a+bend, t=Math.abs(theta)
    const peak=bell(theta-profile.part,.24)
    const temple=bell(t-.68,.36)
    const sideburn=(profile.older?.008:.012)*bell(t-1.22,.25)
    const low=profile.hairline-.034*ramp(t,.42,1.18) - .081*ramp(t,1.39,2.54)
      +profile.temples*temple+.006*peak+.0035*Math.sin(2.7*theta+profile.part)-sideburn
    const y=lerp(low,profile.crown,v)
    const row=face.section(y/unit)
    const topBand=clamp((y-.104)/(profile.crown-.104))
    const scalp=Math.sqrt(1-topBand*topBand)
    const front=Math.cos(theta), side=Math.sin(theta)
    const drift=.00085*Math.sin(28*theta-6*v+profile.part)+.00053*Math.sin(61*theta-12*v)
    const thickness=lerp(-.001,.006,ramp(v,0,.15)) + drift*Math.sin(Math.PI*v)
    const rim=topBand>0?crownBase:row
    const width=(unit*rim.w+thickness)*scalp
    const zcentre=lerp(.0005*(rim.front+rim.back),-.012,topBand)
    const depth=(.0005*(rim.front-rim.back)+thickness)*scalp
    const curve=front>0?front**.72:front
    const roots=1-.17*bell(v,.19)-.10*peak*bell(v-.08,.37)
    const templeLight=profile.older?.15*temple*(1-v):0
    const tone=(profile.older?.76:.91)*roots+.13*v+templeLight+.052*Math.sin(theta*13-6*v)
    return [width*side,y,zcentre+depth*curve,tone]
  },{tile:sweep,wrap:true})
}

export function refinePortrait(body, style) {
  const profile=profiles.get(style)
  if (!profile) return
  const {cut,uv}=body.attributes
  const groups=panels(body)
  let skull
  const omit=new Uint8Array(cut.count)
  for (const piece of groups) {
    const i=piece.first
    if (cut.getX(i)!==HEAD) continue
    const dye=cut.getW(i), blend=cut.getY(i), tile=Math.floor(uv.getX(i)*3)+3*Math.floor(uv.getY(i)*4)
    const {min,max}=piece
    if (dye===skin && blend===JAW && max[0]-min[0]>.132) skull=piece
    const eye=tile===iris || (blend===LIDS && (dye===skin||dye===brow))
    const eyebrow=dye===brow && min[1]>.002 && max[1]<.035
    const lip=dye===lips || (dye===0 && blend===JAW && min[1]>-.08 && max[1]<-.055)
    const whiskers=dye===hair && min[2]>.065 && min[1]>-.077 && max[1]<-.043
    const oldEar=profile.closeCut && dye===skin && blend===HEAD &&
      Math.max(min[0],-max[0])>.059 && min[2]>-.033 && max[2]<.028 && max[1]<.012
    const oldCrown=dye===hair && !whiskers && profile.closeCut
    const raisedFringe=dye===hair && !profile.closeCut && min[2]>.045
    if (eye||eyebrow||lip||whiskers||oldEar||oldCrown||raisedFringe) omit.fill(1,i,piece.last+1)
  }
  if (!skull) throw Error('Missing fitted skull for resident '+style)
  const face=skullSurface(body,skull)
  const head=new Tailor()
  eyes(head,face,profile)
  mouth(head,face,profile)
  if (profile.closeCut) ears(head,profile)
  if (profile.closeCut) hairShell(head,face,profile)
  return {geometry:head.finish(),omit,profile}
}

// Pigment and brightness vary gradually between the forehead, lower face
// and cheek. The same swatches and shader still serve skin and clothing.
export function faceFinish(point, shade, dye, uv, profile) {
  const x=Math.abs(point.x-headX)/unit,y=(point.y-headY)/unit
  if (dye===skin || dye===lips) {
    uv.x=(profile.closeCut?1:0)/3+.1667+clamp(point.x*2,-.15,.15)
    uv.y=.875+clamp(y*.001,-.113,.113)
  }
  if (dye===hair && !profile.closeCut) {
    const part=profile.waves?.030:-.018
    const root=bell(point.x-part,.033)*bell(y-58,38)*ramp(point.z,.063,.119)
    const tip=1-ramp(y,-144,-17)
    shade.r*=1-.16*root+.052*tip
    shade.g*=1-.18*root+.035*tip
    shade.b*=1-.15*root
  }
  if (point.z<.046) return
  if (dye===skin) {
    const cheek=bell(x-40,21)*bell(y+29,24)
    const orbital=bell(x-31,17)*bell(y+5,12)
    const cheekBalance=cheek*profile.cheeks
    shade.r*=1-.13*cheekBalance-.08*orbital
    shade.g*=1+.063*cheekBalance-.036*orbital
    shade.b*=1+profile.cool*cheekBalance-.020*orbital
    if (profile.older) {
      const fold=bell(x-28+.24*(y+46),3.4)*bell(y+56,13)
      const bag=bell(x-34,18)*bell(y+14,3.2)
      const browFold=bell(y-24-.002*x*x,3.6)*bell(x,31)
      shade.multiplyScalar(1-.087*fold-.081*bag-.065*browFold)
    }
  }
}

export function neckFinish(point,shade) {
  const y=point.y,x=Math.abs(point.x)
  const tendon=bell(x-.044-.22*(y-.55),.010)*bell(y-.571,.041)*ramp(point.z,.014,.063)
  const throat=bell(x,.027)*bell(y-.611,.033)*ramp(point.z,.034,.082)
  shade.multiplyScalar(1+.16*tendon-.16*throat)
}

export function portraitDyes(dyes, profile) {
  const mouth = new Color(profile.closeCut ? 0x925d55 : profile.waves ? 0xab625e : 0x944d50)
  dyes[lips].copy(dyes[skin]).lerp(mouth,profile.closeCut?.56:.73)
  if (profile.older) dyes[brow].copy(dyes[hair]).lerp(new Color(0x4b4640),.76)
  if (profile.waves) dyes[hair].lerp(new Color(0x73553d),.32)
}

const tangential = new Vector3()
const bitangent = new Vector3()
const tx = new Vector3(), ty = new Vector3()

// Transform the authored normals with the shape. This keeps the narrow
// profile edits from leaving the highlights on the original cheek plane.
export function sculptPortrait(point, normal, profile, neck, dye) {
  const doNeck=neck && point.y>.49
  const longHair=!neck && dye===hair && !profile.closeCut
  if (!doNeck && !longHair && (neck || point.y>.694 || point.z<.049)) return
  function shape(p) {
    if (doNeck) {
      const t=ramp(p.y,.506,.602)
      p.x*=lerp(1,profile.neck,t)
      const tendon=bell(Math.abs(p.x)-.045-.19*(p.y-.55),.012)*bell(p.y-.573,.039)
      p.z+=(.0025*tendon-.0036)*t
      return
    }
    if(longHair) {
      const y=p.y-headY,back=1-ramp(p.z,-.052,.049)
      const fall=1-ramp(y,-.134,.039)
      const fringe=bell(y-.051,.029)*ramp(p.z,.063,.126)
      const bend=profile.waves?1:-1
      p.x+=bend*.0064*fall*(.39+.61*back)
      p.y+=fringe*(.0035*Math.sin(53*p.x+bend*1.26)+.0018*Math.sin(142*p.x))
      p.z-=.0021*fringe
      return
    }
    const y=(p.y-headY)/unit, x=Math.abs(p.x-headX)/unit
    const front=ramp(p.z,.058,.112)
    const jawPlane=profile.closeCut?front:ramp(p.z,.054,.099)
    p.x*=1+profile.jaw*jawPlane*bell(y+81,28)
    p.z+=front*(profile.nose*bell(x,17)*bell(y+31,15)+profile.zygoma*bell(x-42,17)*bell(y+27,16))
    p.y+=profile.chin*front*bell(x,38)*bell(y+91,15)
  }
  if (Math.abs(normal.y)<.87) tangential.set(0,1,0)
  else tangential.set(1,0,0)
  tangential.cross(normal).normalize()
  bitangent.crossVectors(normal,tangential)
  tx.copy(point).addScaledVector(tangential,.00028)
  ty.copy(point).addScaledVector(bitangent,.00028)
  shape(tx)
  shape(ty)
  shape(point)
  normal.crossVectors(tx.sub(point),ty.sub(point)).normalize()
}
