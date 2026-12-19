import {ShapeUtils,Vector2} from 'three'
import {levels} from './andel.json'
import bayPlan from './andel-bays.json'
import {glass,stores,shops,labelWidth,randomSequence,shopUV,drugstoreUV,labelUV,titleUV,metroUV,plaqueUV,metroLetterUV,lineUV} from './glass.mjs'
import {encode} from './encode.mjs'

// Paired glass skins and bronze spandrels on the stepped Plzeňská corner.
// All dimensions are local Unity metres in the same frame as the route.
// OSM-derived data, attribution and licensing are in andel.json.
const maps=new Map()
const batches=[]
const rnd=randomSequence(341)
const plate={name:'Spandrels and reveals',smoothness:.27}
const metal={name:'Bronze and steel',smoothness:.56,metallic:.24}
// Solid shop fittings use the existing material constants and vertex tint.
const aluminium={name:'Shop aluminium',smoothness:.655,metallic:.82}
const paintedSteel={name:'Shop painted steel',smoothness:.595,metallic:0}
const light={name:'Soffit lights',mode:'unlit'}
const mirror={name:'Curtain wall',texture:'Architecture/AndelGlass',smoothness:.79,metallic:.16}
const shade={name:'Shop glass',texture:'Architecture/AndelGlass',mode:'glass',smoothness:.85,metallic:.13}
const shop={name:'Retail displays',texture:'Architecture/AndelShops',smoothness:.24}
const panel={name:'Enamel and shop signs',texture:'Architecture/AndelShops',smoothness:.25}
const luminous={...panel,name:'Metro lightbox',mode:'unlit'}

const up=[0,1,0],down=[0,-1,0]
// Silver-grey aluminium where the earlier interpretation used bronze and
// pale gold: the dated photos (2013-2025) show cool glass and silver frames.
const steel=0x94a2a3,graphite=0x283336,bronze=0x8d969a,pale=0xc5cbcd,teal=0x344c53
const scale=(v,s)=>v.map(x=>s*x)
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
const sub=(a,b)=>a.map((v,i)=>v-b[i])
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
const last=new Map()

function batch(style){
  let b=last.get(style)
  if(!b||b.positions.length>3*59000){
    b={...style,name:style.name+' '+batches.length,positions:[],normals:[],uvs:[],colors:[],indices:[]}
    batches.push(b)
    last.set(style,b)
  }
  return b
}

function vertex(b,p,n,rgb,u,v,alpha=255){
  // Follow the local .3% plaza grade at the foot of the wall and
  // fade to a level soffit above the doors.
  const [x,y,z]=p
  const apron=Math.max(0,-z*.003-.04)*Math.min(1,Math.max(0,1.08-y/3.2))
  b.positions.push(x,y+.17+apron,z)
  b.normals.push(...n)
  b.colors.push(rgb>>>16&255,rgb>>>8&255,rgb&255,alpha)
  if(b.texture)b.uvs.push(u,v)
}

function face(style,n,a,b,c,d,rgb,uv,alpha){
  // Build in the same source convention as the mirrored street generator.
  // The shared writer reverses the order once for Unity. Its output has
  // cross(v1-v0, v2-v0) pointing along the supplied outward normal.
  const sink=batch(style)
  const i=sink.positions.length/3
  const [u0,v0,u1,v1]=uv??[]
  vertex(sink,a,n,rgb,u0,v0,alpha)
  vertex(sink,b,n,rgb,u1,v0,alpha)
  vertex(sink,c,n,rgb,u1,v1,alpha)
  vertex(sink,d,n,rgb,u0,v1,alpha)
  if(dot(cross(sub(b,a),sub(c,a)),n)>0)sink.indices.push(i,i+2,i+1)
  else sink.indices.push(i,i+1,i+2)
  // At concave joins one end of a sill can taper to almost nothing.
  if(dot(cross(sub(c,a),sub(d,a)),n)>0)sink.indices.push(i,i+3,i+2)
  else sink.indices.push(i,i+2,i+3)
}

// Increasing U follows each counter-clockwise perimeter, left to right
// when observed from the street. Positive depth faces the viewer.
function wall(a,b){
  const w=Math.hypot(b[0]-a[0],b[1]-a[1])
  const dx=(b[0]-a[0])/w,dz=(b[1]-a[1])/w
  const n=[dz,0,-dx],t=[dx,0,dz]
  const p=(u,y,v)=>[a[0]+u*dx+v*dz,y,a[1]+u*dz-v*dx]
  const front=(style,rgb,x0,x1,y0,y1,d,uv,alpha)=>{
    face(style,n,p(x0,y0,d),p(x1,y0,d),p(x1,y1,d),p(x0,y1,d),rgb,uv,alpha)
  }
  const cap=(style,rgb,x0,x1,y,d0,d1,normal=up)=>{
    face(style,normal,p(x0,y,d1),p(x1,y,d1),p(x1,y,d0),p(x0,y,d0),rgb)
  }
  const end=(style,rgb,x,y0,y1,d0,d1,normal=t)=>{
    face(style,normal,p(x,y0,d0),p(x,y0,d1),p(x,y1,d1),p(x,y1,d0),rgb)
  }
  const bar=(style,rgb,x0,x1,y0,y1,d0,d1,closed=false)=>{
    front(style,rgb,x0,x1,y0,y1,d1)
    if(closed)face(style,scale(n,-1),p(x1,y0,d0),p(x0,y0,d0),p(x0,y1,d0),p(x1,y1,d0),rgb)
    cap(style,rgb,x0,x1,y1,d0,d1)
    cap(style,rgb,x0,x1,y0,d0,d1,down)
    end(style,rgb,x0,y0,y1,d0,d1,scale(t,-1))
    end(style,rgb,x1,y0,y1,d0,d1)
  }
  return {a,b,w,n,t,p,front,cap,end,bar}
}

// Develop the curved wall along its perimeter before laying out UVs.
// The northern anchor belongs to all six tiers. An orthographic projection
// would pinch the gold pattern where the upper storeys taper sideways.
function perimeter(ring){
  const frames=ring.map((a,i)=>wall(a,ring[(i+1)%ring.length]))
  const anchor=frames.findIndex(f=>f.a[0]===-4.637&&f.a[1]===-14.903)
  if(anchor>=0){
    const length=frames.reduce((total,f)=>total+f.w,0)
    let station=0
    for(let i=0;i<frames.length;i++){
      const f=frames[(anchor+i)%frames.length]
      const middle=station+f.w*.5
      const u=middle>length/2?station-length:station
      if(u+f.w*.5>=-19.4&&u+f.w*.5<=31&&Math.max(f.a[1],f.b[1])>=-31.4)f.crest=u
      station+=f.w
    }
  }
  return frames
}

function roof(ring,y){
  const points=ring.map(p=>new Vector2(...p))
  const sink=batch(plate),idx=sink.positions.length/3
  for(const [x,z] of ring)vertex(sink,[x,y,z],up,0x6c7776)
  for(const [a,b,c] of ShapeUtils.triangulateShape(points,[]))sink.indices.push(idx+a,idx+b,idx+c)
}

function glassUV(f,u0,u1,y0,y1,corner=false,draw=rnd){
  const offset=(draw()-.5)*.0043
  const u=u=>{
    const [x,,z]=f.p(u,0,0)
    return (corner?(24.734+f.crest+u)/56:(-x*f.n[2]+z*f.n[0])/45)+offset
  }
  const v=y=>(corner?0:.5)+.01+.48*y/26
  return [u(u0),v(y0),u(u1),v(y1)]
}

// Continuous plinth and perimeter bands. Mitred corners meet even where
// the upper floors peel away from the mapped footprint.
function belt(ring,y0,y1,setBack,lip,body,edge,underside){
  const frames=ring.map((a,i)=>wall(a,ring[(i+1)%ring.length]))
  const offsets=frames.map((f,i)=>{
    const g=frames[(i+frames.length-1)%frames.length]
    const denom=Math.max(.54,1+dot(f.n,g.n))
    return [(g.n[0]+f.n[0])/denom,(g.n[2]+f.n[2])/denom]
  })
  const at=(i,y,d)=>[ring[i][0]+offsets[i][0]*d,y,ring[i][1]+offsets[i][1]*d]
  frames.forEach((f,i)=>{
    if(f.w<(lip-setBack)*.55)return
    const j=(i+1)%ring.length
    face(metal,f.n,at(i,y0,lip),at(j,y0,lip),at(j,y1,lip),at(i,y1,lip),edge)
    face(plate,up,at(i,y1,lip),at(j,y1,lip),at(j,y1,setBack),at(i,y1,setBack),body)
    face(plate,down,at(i,y0,lip),at(j,y0,lip),at(j,y0,setBack),at(i,y0,setBack),underside)
  })
}

function office(f,y0,y1){
  if(clad(f))return cladding(f,y0,y1)
  const {w,a,front,bar}=f
  const hero=f.crest!=null
  const spine=a[1]<-32&&a[1]>-44&&y0>=17&&a[0]<-7&&a[0]>-21
  const count=Math.max(1,Math.round(w/(hero?1.39:1.75)))
  const span=w/count
  const rail=hero?bronze:teal
  const cap=hero?pale:steel
  front(plate,spine?0x566268:hero?0x304852:0x273b44,0,w,y0,y1,0)
  if(w<.36)return
  for(let i=0;i<count;i++){
    const u=i*span,v=u+span
    const tint=Math.floor(220+rnd()*36)*0x10101
    const sill=y0+(hero?.16:.33)
    const head=y1-(hero?.15:.37)
    const uv=glassUV(f,u,v,sill,head,hero)
    front(mirror,tint,u,v,sill,head,.016,uv)
    if(!hero&&rnd()<.17){
      const bottom=head-.15-.82*rnd()
      front(plate,spine?0x777973:0x758384,u,v,bottom,head,.021)
      front(metal,0xb6b8ad,u,v,bottom,bottom+.033,.026)
    }
    if(hero||w<35||i%3===0){
      const brim=i%3===1&&hero?.123:.069
      bar(metal,rail,u-.024,u+.024,y0,y1,.004,brim)
      front(metal,cap,u-.016,u-.002,y0,y1,brim+.006)
    }else front(plate,graphite,u-.021,u+.021,y0,y1,.029)
  }
  if(hero){
    bar(metal,0x3e4549,0,w,y0+.09,y0+.153,.001,.108)
    front(metal,0xd3d9db,0,w,y0+.119,y0+.148,.111)
    front(metal,0xaab3b6,0,w,y1-.16,y1-.126,.029)
    front(metal,0x415965,0,w,y1-.66,y1-.631,.033)
  }else{
    front(metal,0x788f93,0,w,y0+.258,y0+.304,.029)
    front(metal,0x5c737c,0,w,y1-.342,y1-.291,.029)
  }
}

// The clad blocks behind the glass corner ("west block" and "Nádražní
// wing" in rows 5 and 6 of the Anděl photo-mismatch table). Photos c7
// (2020) and c11 (2013) show light-grey ribbed cladding, ribbon windows in
// silver frames and dark louvred balcony trays, with glass only on the
// rounded corner. Every size here is an estimate from photo proportions.
// The west return of the Plzeňská glass, facing Stroupežnického, keeps the
// earlier glass grid: c8 shows the glass running to the synagogue and no
// dated photo shows that face.
const clad=f=>f.crest==null&&!(f.n[0]<-.8&&Math.max(f.a[1],f.b[1])>-37.5)
const cladRnd=randomSequence(344)
const panelGrey=0xc0c5c4,rib=0xd3d7d6,lining=0xe2e5e4,sash=0xd0d5d6,trayBody=0x3f4649,louvre=0x586063
function cladding(f,y0,y1){
  const {w,front,bar,cap}=f
  // The corner's glass tints and UV offsets come from the shared sequence.
  // Draw what the earlier glass grid drew here so the corner stays as it was.
  if(w>=.36)for(let i=Math.max(1,Math.round(w/1.75));i>0;i--){rnd();rnd();if(rnd()<.17)rnd()}
  const ribs=(a,b)=>{for(let y=a+.07;y<b-.03;y+=.115)front(plate,rib,0,w,y,y+.035,.012)}
  // Short returns and notches stay blank, like the ribbed pier beside the corner.
  if(w<5){
    front(plate,panelGrey,0,w,y0,y1,0)
    if(w>=.36)ribs(y0+.16,y1)
  }else{
    const sill=y0+.95,head=y1-.42,set=-.07
    front(plate,panelGrey,0,w,y0,sill,0)
    front(plate,panelGrey,0,w,head,y1,0)
    ribs(y0+.16,sill-.06)
    ribs(head+.05,y1)
    cap(plate,lining,0,w,sill,set,0)
    cap(plate,lining,0,w,head,set,0,down)
    const count=Math.max(1,Math.round(w/1.3)),span=w/count
    for(let i=0;i<count;i++){
      const u=i*span,v=u+span
      const tint=Math.floor(214+cladRnd()*40)*0x10101
      front(mirror,tint,u,v,sill,head,set,glassUV(f,u,v,sill,head,false,cladRnd))
      if(i)bar(metal,sash,u-.028,u+.028,sill,head,set,set+.05)
    }
    bar(metal,sash,0,w,sill,sill+.05,set,set+.06)
    bar(metal,sash,0,w,head-.05,head,set,set+.05)
  }
  // Light floor line between storeys.
  front(plate,lining,0,w,y0,y0+.16,.03)
  if(w>=9&&f.n[0]>.8&&y0>5)trays(f,y0)
}

// Balcony trays on the Nádražní faces: a dark slab with a louvred front,
// staggered from storey to storey as in c11. Count and spacing are design.
function trays(f,y0){
  const {w,bar,front}=f
  const storey=Math.round(y0/3),slots=Math.max(1,Math.round(w/9.6))
  const out=1.25,top=y0+1.08
  for(let j=0;j<slots;j++){
    if((j+storey)%2)continue
    const a=j*w/slots+.5,b=(j+1)*w/slots-.5
    bar(plate,trayBody,a,b,y0-.16,y0+.04,.03,out)
    bar(metal,louvre,a,b,y0+.04,top,out-.07,out)
    for(let y=y0+.14;y<top-.05;y+=.13)front(metal,0x737b7e,a,b,y,y+.035,out+.006)
    for(const x of [a,b-.06])bar(metal,louvre,x,x+.06,y0+.04,top,.03,out-.07)
  }
}

function address(f,u,kind){
  // A door with no mapped house number carries no plaque.
  if(kind==null)return
  for(let i=0;i<2;i++){
    const x=u+(i-.5)*.398
    f.bar(metal,0x3f4543,x-.194,x+.194,2.77,2.988,.091,.149)
    f.front(panel,0xffffff,x-.188,x+.188,2.777,2.981,.152,plaqueUV(kind*2+i))
  }
}

function title(f,u,width){
  const a=u-width*.5,b=u+width*.5
  f.bar(metal,bronze,a-.035,b+.035,3.074,4.259,.005,.207)
  f.front(panel,0xffffff,a,b,3.11,4.224,.216,titleUV)
}

// Ground-floor bay kit. Proportions follow the bay sheet in
// References/andel-bays.md: mullions about 1.35 m apart, a transom at
// 2.62 m, a clerestory to the soffit at 4.19 m, sliding door pairs of
// 1.8 to 2.1 m and slim kick plates. All of these are estimates read from
// photograph proportions, not measurements.
const H=4.19,alu=0xe2e6e4,ink=0x2b3134
const kinds={shop:.35,service:.25,door:.35}
const layout=new Map(Object.entries(bayPlan.edges).map(([k,v])=>[+k,v.bays]))
const depthOf=bay=>bay?bay.depth??kinds[bay.kind]??0:0
// Translate a frame inward along its normal. U stays the same.
const inset=(f,d)=>wall([f.a[0]-f.n[0]*d,f.a[1]-f.n[2]*d],[f.b[0]-f.n[0]*d,f.b[1]-f.n[2]*d])

// Mitre offsets shared with belt(). A recess that continues around a
// corner meets its neighbour on the bisector instead of overlapping it.
let mitres=[]
function mitreOffsets(ring){
  const frames=ring.map((a,i)=>wall(a,ring[(i+1)%ring.length]))
  mitres=frames.map((f,i)=>{
    const g=frames[(i+frames.length-1)%frames.length]
    const denom=Math.max(.54,1+dot(f.n,g.n))
    return [(g.n[0]+f.n[0])/denom,(g.n[2]+f.n[2])/denom]
  })
}

function wallPatch(f,style,rgb,pts,n,shopIndex){
  const [u0,v0,u1,v1]=shopUV(shopIndex,1)
  face(style,n,...pts,rgb,[u0,v0,u1,v1])
}

function column(x,z){
  // Round steel column standing inside the footprint line.
  const r=bayPlan.columns.radius,count=12
  for(let i=0;i<count;i++){
    const a0=2*Math.PI*i/count,a1=2*Math.PI*(i+1)/count,am=(a0+a1)/2
    const n=[Math.cos(am),0,Math.sin(am)]
    const P=(a,y,rr=r)=>[x+rr*Math.cos(a),y,z+rr*Math.sin(a)]
    face(metal,n,P(a0,-.3),P(a1,-.3),P(a1,H),P(a0,H),0xb3b8b7)
    face(metal,n,P(a0,-.3,r+.03),P(a1,-.3,r+.03),P(a1,.32,r+.03),P(a0,.32,r+.03),0x6f7574)
    face(metal,up,P(a0,.32,r),P(a1,.32,r),P(a1,.32,r+.03),P(a0,.32,r+.03),0x8a908f)
  }
}

function signBoard(g,uA,uB,index,y=3.02,outset=0,limit=.7){
  // Present-day lit fascia boxes read larger than the old category boards.
  let h=Math.min(limit,uB-uA>6?.7:.56),sw=h*labelWidth[index]/120
  if(sw>uB-uA-.4){h*=(uB-uA-.4)/sw;sw=uB-uA-.4}
  const mid=(uA+uB)/2
  g.bar(metal,0x22282a,mid-sw/2-.03,mid+sw/2+.03,y-.03,y+h+.03,.01+outset,.11+outset)
  g.front(panel,0xffffff,mid-sw/2,mid+sw/2,y,y+h,.115+outset,labelUV(index))
}

function doorPair(g,u0,u1){
  // Two sliding leaves with slim frames, a header and pull bars.
  const mid=(u0+u1)/2
  g.bar(aluminium,alu,u0,u1,2.5,2.6,-.04,.07)
  for(const [a,b] of [[u0,mid],[mid,u1]]){
    g.bar(aluminium,alu,a,a+.045,.02,2.5,-.03,.05)
    g.bar(aluminium,alu,b-.045,b,.02,2.5,-.03,.05)
    g.bar(aluminium,alu,a,b,.02,.09,-.03,.05)
    const x=a<mid-.01?b-.16:a+.16
    g.bar(metal,0xd8dcda,x-.015,x+.015,.85,1.55,.05,.09,true)
  }
  g.front(plate,0x1d2224,u0,u1,.021,.022,.35)
}

// A short facet has a shallower room to keep its inner edge from folding.
const roomDepth=bay=>bay.door==='none'&&bay.to-bay.from<3?1.3:2.6
function sideNormal(f,sign,slope){
  return f.t.map((t,i)=>sign*(t+slope*f.n[i])/Math.hypot(1,slope))
}

const bakeryCorner=[]
const bakeryFasciaLip=.096
function bakeryTrim(g,id,uA,uB,left,right){
  const {fascia,canopy}=bayPlan.bakeryTrim
  // The fascia runs in front of the mullions. Follow the recess mitres at
  // the glass corners so the dark band joins cleanly around the turn.
  if(id>=fascia.firstEdge&&id<=fascia.lastEdge){
    const a=uA-(left?.slope??0)*bakeryFasciaLip
    const b=id===fascia.lastEdge?fascia.end:uB-(right?.slope??0)*bakeryFasciaLip
    g.front(plate,0x262b2e,a,b,fascia.bottom,fascia.top,bakeryFasciaLip)
  }
  if(id!==canopy.edge)return
  const {from,to,attachment,projection,top,drop,valance}=canopy
  const edge=top-drop,hem=edge-valance
  const slope=[g.n[0]*drop,projection-attachment,g.n[2]*drop]
  const normal=scale(slope,1/Math.hypot(...slope))
  const underside=scale(normal,-1)
  // Use geometry colours for the fabric so it shares the existing material.
  function panel(a,b,colour,lining){
    const a0=g.p(a,top,attachment),b0=g.p(b,top,attachment)
    const a1=g.p(a,edge,projection),b1=g.p(b,edge,projection)
    face(plate,normal,a0,b0,b1,a1,colour)
    face(plate,underside,b0,a0,a1,b1,lining)
    g.front(plate,colour,a,b,hem,edge,projection)
  }
  const repeat=(to-from)/4,stripe=repeat*.14
  let start=from
  for(let mid=from+repeat*.5;mid<to;mid+=repeat){
    panel(start,mid-stripe,0x303b40,0x263034)
    panel(mid-stripe,mid+stripe,0xb7bab1,0x858b83)
    start=mid+stripe
  }
  panel(start,to,0x303b40,0x263034)
  for(const [u,side] of [[from,-1],[to,1]])
    face(plate,scale(g.t,side),g.p(u,top,attachment),g.p(u,edge,projection),
      g.p(u,hem,projection),g.p(u,edge,attachment),0x303b40)
}

function shopfront(f,bay,uA,uB,D,left,right,id){
  const index=bay.shop
  const g=inset(f,D)
  const width=uB-uA
  const Di=roomDepth(bay)
  // Follow the same bisector as the glass at the back of the room.
  // Partition different tenants, steps in room depth and the corner post.
  function side(u,join,sign){
    const slope=join?.slope??0
    if(!join||join.partition){
      const p=(d,y)=>g.p(u+slope*d,y,-d)
      const normal=sideNormal(g,sign,slope)
      wallPatch(g,shop,0x847e76,[p(Di,.03),p(0,.03),p(0,H-.05),p(Di,H-.05)],normal,index)
    }
    return u+slope*Di
  }
  const a=side(uA,left,1),b=side(uB,right,-1)
  if(b<=a)throw Error('Anděl shop back wall folds at a corner')
  if(shops[index][3]==='bottles'){
    // Frame the aisle behind the sliding doors. Projecting shelf edges
    // catch the light and separate the bays at oblique viewing angles.
    const mid=(a+b)/2,aisle=1.2
    g.front(shop,0xf5f2e7,mid-aisle,mid+aisle,.03,H-.05,-Di,drugstoreUV(index,1))
    for(const start of [a,mid+aisle]){
      const w=((b-a)/2-aisle)/2
      for(let j=0;j<2;j++){
        const u=start+j*w
        g.front(shop,j?0xebf4ff:0xffe6ca,u,u+w,.03,H-.05,-Di,drugstoreUV(index,0))
        for(let r=0;r<5;r++){
          const y=.43+.521*r
          g.bar(plate,0xb0b2a1,u+.045,u+w-.045,y,y+.045,-Di+.002,-Di+.23)
        }
        g.bar(metal,0x354c4a,u,u+.044,.035,3.54,-Di+.003,-Di+.24)
      }
    }
  }else if(shops[index][3]==='bread'&&Di<2){
    // One painting wraps the shallow, adjoining facets of the bakery.
    // The full tile on each facet would compress the loaves up to 13:1.
    bakeryCorner.push({g,a,b,Di,index})
  }else{
    const parts=Math.max(1,Math.round((b-a)/4.1))
    for(let k=0;k<parts;k++){
      g.front(shop,0xf8f5f0,a+(b-a)*k/parts,a+(b-a)*(k+1)/parts,.03,H-.05,-Di,shopUV(index))
    }
  }
  wallPatch(g,shop,0x585453,[g.p(uA,H-.05,0),g.p(uB,H-.05,0),g.p(b,H-.05,-Di),g.p(a,H-.05,-Di)],down,index)
  wallPatch(g,shop,0x615e58,[g.p(a,.03,-Di),g.p(b,.03,-Di),g.p(uB,.03,0),g.p(uA,.03,0)],up,index)
  for(let x=uA+.9;x<uB-.5;x+=1.8)g.cap(light,0xfff1dc,x-.5,x+.5,H-.06,-Di*.62,-Di*.55,down)
  // Door position.
  let d0=null,d1=null
  if(bay.door&&bay.door!=='none'){
    const dw=Math.min(2.1,Math.max(1.8,width*.32))
    if(bay.door==='a'){d0=uA+.25;d1=d0+dw}
    else if(bay.door==='b'){d1=uB-.25;d0=d1-dw}
    else{d0=(uA+uB-dw)/2;d1=d0+dw}
  }
  // Window displays on either side of the door.
  const spans=d0==null?[[uA,uB]]:[[uA,d0],[d1,uB]]
  for(const [a,b] of spans)if(b-a>.75)windowDisplay(g,a,b,index,a===uA)
  // Glass with mullions, transom and kick plate.
  // PragueSurface uses alpha 55 to select clear glazing for this bakery.
  const glassAlpha=index===0?55:54
  g.front(shade,0xc8dde6,uA,uB,.02,H-.02,.0,glassUV(g,uA,uB,.02,H-.02),glassAlpha)
  for(const [a,b] of spans)if(b-a>.02)g.bar(paintedSteel,ink,a,b,.02,.3,-.04,.04)
  const modules=[]
  for(const [a,b] of spans){
    const n=Math.max(1,Math.round((b-a)/1.35))
    for(let j=0;j<=n;j++)modules.push(a+(b-a)*j/n)
  }
  for(const u of modules)g.bar(aluminium,alu,u-.03,u+.03,.02,H,-.05,.06)
  g.bar(aluminium,alu,uA,uB,2.6,2.68,-.05,.06)
  g.bar(aluminium,alu,uA,uB,H-.07,H,-.05,.06)
  if(d0!=null)doorPair(g,d0,d1)
  if(index===0)bakeryTrim(g,id,uA,uB,left,right)
  if(bay.band){
    // Transit band above the transom on the approach to E6.
    g.bar(metal,0xf2bf25,uA,uB,2.86,3.42,.06,.12)
    for(let x=uA+1.2;x<uB-.6;x+=3.4)g.front(luminous,0xffffff,x-.27,x+.27,2.9,3.38,.125,metroLetterUV)
  }
  if(bay.sign!==false){
    const fascia=bayPlan.bakeryTrim.fascia
    const onFascia=index===0&&id===fascia.lastEdge
    // The bakery sign stays inside its fascia; the band bays stop under the soffit.
    signBoard(g,uA,onFascia?fascia.end:uB,index,bay.band?3.5:3.02,onFascia?bakeryFasciaLip-.06:0,
      onFascia?.46:bay.band?.58:.7)
  }
}

function pier(f,u0,u1){
  // Grey corrugated cladding over a dark plinth.
  f.front(plate,0x8f9597,u0,u1,.1,H,0)
  for(let x=u0+.06;x<u1-.04;x+=.12)f.front(plate,0xa9afb0,x-.03,x+.03,.12,H-.02,.014)
  f.front(plate,graphite,u0,u1,-1,.12,.03)
}

function service(f,u0,u1,D){
  // Roller shutter with a louvred head. No public entrance implied.
  const g=inset(f,D)
  g.front(plate,0x5c6264,u0,u1,.02,H,0)
  for(let y=.08;y<2.4;y+=.09)g.front(metal,0x7d8486,u0+.08,u1-.08,y,y+.05,.012)
  for(let y=2.62;y<H-.12;y+=.11)g.bar(metal,0x41484a,u0+.08,u1-.08,y,y+.04,.01,.05)
  g.bar(aluminium,alu,u0,u1,2.42,2.52,.0,.06)
}

function entrance(f,bay,uA,uB,D){
  // A narrow office door between shops, with its house numbers.
  const g=inset(f,D)
  const Di=1.3
  g.front(plate,0xc7b9a2,uA,uB,.03,H-.05,-Di)
  g.cap(plate,0x8c8070,uA,uB,H-.05,-Di,0,down)
  g.cap(plate,0x9f998e,uA,uB,.03,-Di,0)
  g.end(plate,0xb9ad98,uA,.03,H,-Di,0)
  g.end(plate,0xb9ad98,uB,.03,H,-Di,0,scale(g.t,-1))
  g.cap(light,0xffe3a8,uA+.4,uB-.4,H-.06,-.8,-.5,down)
  g.front(shade,0xc8dde6,uA,uB,.02,H-.02,0,glassUV(g,uA,uB,.02,H-.02),50)
  for(const u of [uA,uB])g.bar(aluminium,alu,u-.03,u+.03,.02,H,-.05,.06)
  g.bar(aluminium,alu,uA,uB,2.6,2.68,-.05,.06)
  doorPair(g,uA+.1,uB-.1)
  address(g,(uA+uB)/2,bay.plaque)
}

function recessShell(f,uA,uB,D,oA,oB,rgbFloor=0x413f3c,rgbSoffit=0x565453,patch=7){
  // Paving and soffit in front of a set-back storefront. Uses the shop
  // sheet's plain wall tone so the shader adds a warm spill at blue hour.
  const [ax,az]=[oA[0],oA[1]],[bx,bz]=[oB[0],oB[1]]
  const pa=f.p(uA,0,-D),pb=f.p(uB,0,-D)
  const at=(q,y)=>[q[0],y,q[2]]
  const A=[ax,0,az],B=[bx,0,bz]
  wallPatch(f,shop,rgbFloor,[at(pb,.02),at(pa,.02),at(A,.02),at(B,.02)],up,patch)
  wallPatch(f,shop,rgbSoffit,[at(pa,H),at(pb,H),at(B,H),at(A,H)],down,patch)
  const n=Math.max(1,Math.round((uB-uA)/2.3))
  for(let j=0;j<n;j++){
    const u=uA+(uB-uA)*(j+.5)/n
    f.cap(light,0xffe6b3,u-.16,u+.16,H-.012,-D*.5-.16,-D*.5+.16,down)
  }
}

function frontageRow(f,id,frames){
  const bays=layout.get(id)
  const prev=layout.get((id+frames.length-1)%frames.length)
  const next=layout.get((id+1)%frames.length)
  const ends=[depthOf(prev?.at(-1)),depthOf(next?.[0])]
  const plinth=(u0,u1)=>{
    f.front(plate,graphite,u0,u1,-1,.123,.032)
    f.front(metal,steel,u0,u1,.104,.172,.037)
  }
  bays.forEach((bay,j)=>{
    const D=depthOf(bay)
    let uA=bay.from,uB=Math.min(bay.to,f.w)
    if(j===bays.length-1)uB=f.w
    const before=j?depthOf(bays[j-1]):ends[0]
    const after=j<bays.length-1?depthOf(bays[j+1]):ends[1]
    // Mitre a recess that turns the corner with its neighbour.
    let oA=f.p(uA,0,0),oB=f.p(uB,0,0)
    function join(vertex,other){
      if(bay.kind!=='shop'||other?.kind!=='shop')return null
      const m=mitres[vertex]
      const partition=bay.shop!==other.shop||roomDepth(bay)!==roomDepth(other)||
        bayPlan.columns.vertices.includes(vertex)
      return {slope:-(m[0]*f.t[0]+m[1]*f.t[2]),partition}
    }
    const joinA=j===0?join(id,prev?.at(-1)):null
    const joinB=j===bays.length-1?join((id+1)%frames.length,next?.[0]):null
    const sA=uA+(joinA?.slope??0)*D,sB=uB+(joinB?.slope??0)*D
    if(D<.5)plinth(uA,uB)
    if(bay.kind==='shop'){
      if(D>0)recessShell(f,sA,sB,D,[oA[0],oA[2]],[oB[0],oB[2]],undefined,undefined,bay.shop)
      shopfront(f,bay,sA,sB,D,joinA,joinB,id)
    }else if(bay.kind==='service'){
      if(D>0)recessShell(f,uA,uB,D,[oA[0],oA[2]],[oB[0],oB[2]])
      service(f,uA,uB,D)
    }else if(bay.kind==='door'){
      recessShell(f,uA,uB,D,[oA[0],oA[2]],[oB[0],oB[2]])
      entrance(f,bay,uA,uB,D)
    }else if(bay.kind==='lobby'){
      lobby(f,uA,uB)
      address(f,uA+.5,bay.plaque)
      if(id===32)title(f,(uA+uB)/2,7.08)
    }else if(bay.kind==='pier')pier(f,uA,uB)
    else if(bay.kind==='metro')metro(f)
    // Returns between recesses, including the angled join at edges 25–26.
    function reveal(u,join,d,sign){
      if(D<=d)return
      const slope=join?.slope??0
      const p=(v,y)=>f.p(u+slope*v,y,-v)
      const normal=sideNormal(f,sign,slope)
      face(plate,normal,p(D,.02),p(d,.02),p(d,H),p(D,H),0x6f7374)
    }
    reveal(uA,joinA,before,1)
    reveal(uB,joinB,after,-1)
  })
  const spec=bayPlan.columns.edges[id]
  if(spec)for(const u of spec){
    const q=f.p(u,0,-bayPlan.columns.inset)
    column(q[0],q[2])
  }
}

function windowDisplay(f,left,right,id,first){
  const {bar,front,p,t,n}=f
  const type={press:'books',dining:'coffee',shoes:'fashion',counter:'screens',generic:'books',homeware:'books'}[shops[id][3]]??shops[id][3]
  const rng=randomSequence(id+431)
  const width=right-left
  // Small lathed profiles for bread, crockery, produce and vases. Use the
  // panel frame for positions so they remain upright on angled storefronts.
  function turned(x,z,y,rx,rz,rings,rgb,count=7){
    const point=(angle,[h,r])=>p(x+rx*r*Math.cos(angle),y+h,z+rz*r*Math.sin(angle))
    for(let i=0;i<count;i++){
      const lo=2*Math.PI*i/count,hi=2*Math.PI*(i+1)/count
      const cos=Math.cos((lo+hi)/2),sin=Math.sin((lo+hi)/2)
      const normal=(a,b)=>{
        const lift=(a[1]-b[1])/(b[0]-a[0])
        const v=[t[0]*cos/rx+n[0]*sin/rz,lift,t[2]*cos/rx+n[2]*sin/rz]
        return scale(v,1/Math.hypot(...v))
      }
      for(let j=1;j<rings.length;j++){
        const a=rings[j-1],b=rings[j]
        face(plate,normal(a,b),point(lo,a),point(hi,a),point(hi,b),point(lo,b),rgb)
      }
    }
  }
  bar(plate,0xe4e3df,left+.115,right-.115,.37,.45,-.58,-.092)
  bar(metal,0xa7aeb1,left+.115,right-.115,.404,.431,-.095,-.078)
  if(type==='bottles'){
    // Suspended posters at staggered heights between the glazing
    // and the back wall. Both are inset from the sliding leaves.
    const x=left+width*(first?.63:.90),y=first?1.25:1.32
    for(const u of [x-.37,x+.37])bar(metal,steel,u-.009,u+.009,y+1.79,H-.055,-1.04,-1.02)
    bar(plate,graphite,x-.498,x+.498,y-.018,y+1.79,-1.05,-1.01,true)
    front(shop,0xfff9ec,x-.48,x+.48,y,y+1.77,-1,drugstoreUV(id,first?2:3))
    // Stepped groups of toiletry bottles and cartons, arranged by range.
    const groups=Math.floor(width/.86)
    for(let i=0;i<groups;i++){
      const u=left+width*(i+.5)/groups,k=(i+(first?0:3))%5
      const rgb=[0x4c9588,0xda805a,0xe6d4ab,0xb15b69,0x91b3c5][k]
      const base=.45+[.22,0,.38,.12,.27][k]
      if(base>.45){
        bar(plate,0x355553,u-.365,u+.365,.45,base,-.54,-.126)
        front(metal,pale,u-.365,u+.365,base-.034,base-.012,-.12)
      }
      for(const dx of [-.25,-.08,.09]){
        const mid=u+dx,h=.21+.08*rng()
        turned(mid,-.262,base,.07,.07,[[0,1],[h,1],[h+.032,.48]],rgb,6)
        bar(metal,bronze,mid-.032,mid+.032,base+h+.032,base+h+.09,-.294,-.23,true)
        front(plate,0xe8dec9,mid-.034,mid+.034,base+.051,base+.159,-.198)
      }
      bar(plate,0xe8dac0,u+.193,u+.336,base,base+.356,-.408,-.242)
      front(plate,rgb,u+.193,u+.336,base+.115,base+.274,-.238)
    }
    return
  }
  const tones=[0x9e593e,0xdbcda5,0x384f52,0xc58b49,0x8e413d]
  const count=Math.floor(width/.53)
  for(let j=0;j<count;j++){
    const x=left+.14+(width-.28)*(j+.5)/count
    const rgb=tones[(id+j)%tones.length]
    if(type==='bread'||type==='fruit'){
      const food=type==='bread'?[0xd89043,0xc98239,0xecac5b]:[0xbe4837,0xe29b49,0xa9a342]
      const radius=type==='bread'?.106:.076
      for(const row of [0,1]){
        const mid=x+row*.226-.113
        turned(mid,-.28,.455,radius,.104,[[0,.54],[.07,1],[.15,.84],[.196,.13]],food[(row+j)%3],6)
        if(type==='bread'){
          for(let slit=0;slit<3;slit++)front(plate,0xeccc8d,
            mid+slit*.044-.05,mid+slit*.044-.035,.538,.575,-.174)
        }
      }
      bar(plate,0xa26b39,x-.207,x+.207,.463,.514,-.422,-.142)
    }else if(type==='coffee'){
      // Stacked espresso cups and a narrow menu card.
      if(j%3===0){
        bar(plate,0xf5dfaa,x-.18,x+.18,.45,.894,-.296,-.207)
        front(plate,0x273b39,x-.153,x+.153,.481,.867,-.203)
        for(let l=0;l<5;l++)front(plate,0xe0cba1,x-.132,x-.056+.171*rng(),.539+l*.061,.55+l*.061,-.199)
      }else{
        turned(x,-.256,.455,.14,.12,[[0,.68],[.146,1],[.166,.93]],j%2?0xefe1c4:0x84a4a0,10)
        turned(x,-.256,.601,.123,.123,[[0,.89],[.018,.84]],0x684b3c,10)
      }
    }else if(type==='flowers'){
      turned(x,-.272,.452,.128,.123,[[0,.76],[.194,1],[.212,.81]],rgb)
      for(let k=0;k<3;k++){
        const flower=x+(k-1)*.056
        const height=.271+.22*rng()
        bar(plate,0x5a7246,flower-.009,flower+.009,.654,.614+height,-.31,-.282)
        turned(flower,-.26,.59+height,.066,.056,[[0,.32],[.061,1],[.092,.63]],
          [0xe8a04f,0xae2e36,0xe28f96][(j+k)%3],5)
      }
    }else if(type==='fashion'){
      bar(plate,rgb,x-.158,x+.158,.45,.718,-.413,-.175)
      for(const dx of [-.085,.085])bar(metal,pale,x+dx-.012,x+dx+.012,.702,.816,-.308,-.286)
      bar(metal,pale,x-.097,x+.097,.8,.82,-.308,-.286)
      front(metal,0xe9a947,x-.032,x+.032,.623,.668,-.17)
    }else if(type==='phones'){
      // Handsets on clear stands with lit screens, cases on a pegboard strip.
      bar(plate,0xf2f3f3,x-.2,x+.2,.45,.52,-.4,-.16)
      for(const dx of [-.11,0,.11]){
        const top=.68+(dx===0?.05:0)
        bar(plate,0x15171b,x+dx-.038,x+dx+.038,.52,top,-.3,-.288)
        front(plate,[0x3aa7e0,0x7bd389,0xf0a35e,0xc9b3f2][(j+Math.round(dx*20)+3)%4],x+dx-.031,x+dx+.031,.53,top-.012,-.287)
      }
      if(j%2===0)front(plate,[0xff5a5f,0x14c3ff,0xffd23f][j%3],x-.15,x+.15,1.6,1.66,-.42)
    }else if(type==='screens'){
      // Free-standing digital posters (design), not a real campaign.
      if(j%3===1){
        bar(plate,0x1d2326,x-.29,x+.29,.45,1.75,-.52,-.46)
        front(plate,j%2?0x9be15d:0x4fb3a5,x-.26,x+.26,.52,1.68,-.459)
        front(plate,0xf4f7f5,x-.2,x+.2,1.3,1.4,-.458)
      }
    }else if(type==='optics'){
      bar(plate,0x8b8178,x-.162,x+.162,.45,.571,-.369,-.132)
      for(const dx of [-.073,.073]){
        bar(metal,bronze,x+dx-.072,x+dx+.072,.565,.662,-.297,-.21)
        front(plate,0x354651,x+dx-.062,x+dx+.062,.575,.652,-.204)
      }
    }else{
      for(let k=0;k<4;k++){
        const u=x-.137+k*.088,h=.726+rng()*.159
        bar(plate,tones[(j+k)%tones.length],u-.042,u+.042,.45,h,-.411,-.185)
        front(plate,0xd3c58f,u-.027,u+.027,h-.106,h-.088,-.181)
      }
    }
  }
}

function lobby(f,u0,u1){
  const {front,end,bar,cap,t}=f
  const mid=(u0+u1)/2
  // Deep, warm lobby under the office's bronze nameplate.
  end(plate,0xa1886c,u0,.041,3.8,-2.16,.038)
  end(plate,0xa1886c,u1,.041,3.8,-2.16,.038,scale(t,-1))
  cap(plate,0x4e3d33,u0,u1,3.643,-2.16,.025,down)
  cap(plate,0xa29c89,u0,u1,.08,-2.16,.021)
  front(plate,0x5e4937,u0,u1,.08,3.688,-2.154)
  for(let j=0;j<20;j++){
    const u=u0+.12+(u1-u0-.24)*j/19
    bar(metal,0x926f48,u-.024,u+.024,.08,3.509,-2.158,-2.093)
  }
  for(const x of [mid-1.42,mid,mid+1.42]){
    cap(light,0xffdb94,x-.279,x+.279,3.62,-1.92,-.31,down)
    bar(light,0xf3c576,x-.031,x+.031,.154,3.49,-2.084,-2.03)
  }
  bar(plate,0x655243,mid-.397,u1-.31,.082,1.202,-1.874,-1.148)
  bar(metal,0x998e7e,mid-.429,u1-.284,1.179,1.236,-1.892,-1.105)
  front(light,0xf3c376,mid-.397,u1-.31,1.081,1.103,-1.143)
  bar(plate,0x272d2e,mid+.34,mid+.982,1.226,1.618,-1.623,-1.558)
  front(shade,0x9dc6db,u0,u1,.082,3.19,.007,glassUV(f,u0,u1,.082,3.19),106)
  for(const x of [u0+.04,mid-1.024,mid,mid+1.024,u1-.04])
    bar(metal,bronze,x-.043,x+.043,.074,3.231,-.028,.105)
  bar(metal,bronze,u0,u1,2.638,2.72,-.028,.105)
  for(const x of [mid-.17,mid+.17]){
    bar(metal,pale,x-.026,x+.026,.791,1.92,.133,.182,true)
    for(const y of [.864,1.816])bar(metal,bronze,x-.026,x+.026,y,y+.026,-.028,.136)
  }
  front(plate,0x292d2f,u0,u1,3.114,4.218,.026)
}

function metro(f){
  // E6 is inside the footprint. A 12 m deep arcade terminates close to the
  // mapped entrance. This is a visual recess, with no station gameplay.
  const {w,front,bar,end,cap,t,p}=f
  const depth=-11.97
  front(plate,0x141b1f,0,w,.065,4.3,depth)
  front(luminous,0xffffff,.5,w-.5,2.69,3.5,depth+.074,metroUV)
  cap(plate,0x867f70,0,w,.09,depth,.016)
  for(let i=0;i<11;i++)cap(plate,0x716e67,0,w,.093,-i-1.026,-i-.978)
  for(let j=0;j<7;j++){
    const u=w*j/7
    cap(plate,0x65625a,u,u+.016,.092,depth,.013)
  }
  for(const z of [-.32,-.54,-5.27,-5.49])cap(plate,pale,.28,w-.28,.095,z-.132,z)
  cap(plate,0xcea043,w*.5-.147,w*.5+.147,.096,-5.27,-.54)
  cap(plate,0x50493c,0,w,3.708,depth,.016,down)
  for(const side of [0,1]){
    const x=w*side,n=side?scale(t,-1):t
    end(plate,0x6e7471,x,0,4.3,depth,.018,n)
    for(let i=0;i<12;i++){
      const u=x+(side?-.025:.025)
      end(metal,0x444941,u,.18,2.87,-i-.96,-i-.91,n)
      end(metal,0xd19329,u,2.59,2.805,-i-.98,-i-.065,n)
    }
    for(const z of [-1,-3.6,-6.2,-8.8,-11.4])
      cap(light,0xffedc4,x+(side?-1.31:.68),x+(side?-.68:1.31),3.676,z-.13,z+.13,down)
  }
  // Backlit route diagrams and ticket machines set into the arcade.
  for(const side of [0,1]){
    const x=side?w-.052:.052,n=side?scale(t,-1):t
    end(metal,0x283336,x,.72,2.38,-4.76,-1.92,n)
    const sign=x+(side?-.025:.025)
    const a=side?-4.66:-2.02,b=side?-2.02:-4.66
    face(luminous,n,p(sign,.83,a),p(sign,.83,b),p(sign,2.27,b),p(sign,2.27,a),0xffffff,lineUV)
    const z=-6.637
    const mid=side?w-.56:.56
    bar(metal,0x393e3d,mid-.367,mid+.367,.14,1.868,z-.34,z,true)
    bar(metal,0xe2a225,mid-.344,mid+.344,.22,1.811,z-.017,z+.067)
    bar(metal,0x3f454a,mid-.265,mid+.265,1.09,1.68,z+.036,z+.086)
    front(light,0x80b1b8,mid-.22,mid+.22,1.22,1.61,z+.096)
    front(plate,0x353639,mid-.183,mid+.183,.55,.672,z+.073)
    front(plate,0x333139,mid-.22,mid-.13,.79,1.032,z+.079)
  }
  for(const x of [.25,w-.25]){
    bar(plate,0x526266,x-.25,x+.25,-.6,4.22,-.84,.21)
    bar(metal,0xc0ad8e,x-.25,x+.25,.13,.36,-.09,.24)
  }
  for(let j=0;j<3;j++){
    const u=.88+(w-1.76)/3*(j+.5)
    bar(metal,0x363a3c,u-.62,u+.62,.09,.184,depth,-6.2)
    for(let i=0;i<14;i++){
      const z=-6.25-i*.398
      cap(metal,0x7d8079,u-.61,u+.61,.19,z-.055,z)
    }
    cap(metal,pale,u-.614,u+.614,.19,-6.308,-6.209)
    bar(metal,0xc89640,u-.043,u+.043,.16,.99,depth,-6.55)
    bar(metal,0x393e40,u-.053,u+.053,.99,1.13,depth,-6.51)
  }
  for(const edge of [1.01,w-1.01]){
    bar(metal,0x4d5657,edge-.129,edge+.129,.18,1.1,depth,-6.5)
    bar(metal,0x22272b,edge-.146,edge+.146,1.1,1.24,depth,-6.446)
    bar(light,0xffd385,edge-.077,edge+.077,.8,.904,-6.53,-6.466)
  }
  bar(metal,0x272d2d,0,w,3.245,4.254,-.09,.283)
  front(luminous,0xffffff,.155,w-.155,3.297,4.186,.297,metroUV)
  bar(metal,0x303739,w+.014,w+.972,3.205,4.156,-.317,.329,true)
  front(luminous,0xffffff,w+.049,w+.931,3.238,4.119,.339,metroLetterUV)
}


function ground(f,id,frames){
  if(layout.has(id))frontageRow(f,id,frames)
  else{
    const {w,front,bar}=f
    front(plate,graphite,0,w,-1,.123,.032)
    front(metal,steel,0,w,.104,.172,.037)
    const hero=f.crest!=null
    front(plate,hero?0x465b5c:0x636a65,0,w,.102,4.392,0)
    if(w>=.4){
      const panes=Math.max(1,Math.round(w/1.82))
      for(let i=0;i<panes;i++){
        const x=w*i/panes,x1=w*(i+1)/panes
        front(mirror,hero?0xbcc5bb:0x9ca9a8,x,x1,.22,4.245,.025,glassUV(f,x,x1,.22,4.245,hero))
        bar(metal,hero?bronze:teal,x-.028,x+.028,.123,4.23,.003,.085)
      }
      bar(metal,hero?bronze:graphite,0,w,2.88,2.94,.014,.089)
      if(id===11||id===12||id===9||id===10){
        for(let x=3;x<w-3;x+=12){
          bar(plate,0x565e5b,x-1.75,x+1.75,.12,3.19,.011,.13)
          for(let i=0;i<10;i++)front(plate,0x444f4d,x-1.69,x+1.69,.2+.297*i,.223+.297*i,.145)
        }
      }
    }
  }
  f.front(plate,0x2d3a3c,0,f.w,4.195,4.49,.018)
}

function railing(ring,y){
  if(y>=26)return
  const frames=perimeter(ring)
  if(!frames.some(f=>f.crest!=null))return
  for(const f of frames){
    const {w,a,b,bar,front}=f
    if(Math.max(a[0],b[0])>-4.62||Math.max(a[1],b[1])<-35||f.n[2]<-.32)continue
    let x0=0
    if(a[0]>-10&&a[0]>b[0]){
      x0=w*(-10-a[0])/(b[0]-a[0])
      if(w-x0<.12)continue
    }
    const count=Math.ceil((w-x0)/1.62)
    for(let j=0;j<=count;j++){
      const x=x0+(w-x0)*j/count
      bar(metal,teal,x-.018,x+.018,y+.01,y+.952,-.268,-.227,true)
    }
    bar(metal,steel,x0,w,y+.936,y+.98,-.28,-.214,true)
    front(metal,teal,x0,w,y+.496,y+.523,-.25)
    front(metal,teal,x0,w,y+.183,y+.211,-.25)
  }
}

function roofVents(x,z,width,y){
  const frame=wall([x-width*.5,z],[x+width*.5,z])
  frame.bar(plate,0x5f6b6b,0,width,y,y+.745,0,1.84,true)
  frame.bar(metal,0x9e9d90,-.062,width+.062,y+.745,y+.824,-.09,1.97,true)
  const count=Math.floor(width/1.53)
  for(let i=0;i<count;i++){
    const u=width*(i+.5)/count
    frame.cap(plate,0x3c4748,u-.571,u+.571,y+.833,.342,1.484)
    for(let j=0;j<9;j++)frame.cap(metal,steel,u-.541,u+.541,y+.842,.39+j*.115,.444+j*.115)
  }
  for(let j=0;j<5;j++)frame.front(plate,0x39464a,.17,width-.17,y+.12+j*.111,y+.19+j*.111,1.86)
}

export async function build(){
  maps.set('AndelGlass',glass())
  maps.set('AndelShops',stores())
  const base=levels[0].rings[0]
  mitreOffsets(base)
  perimeter(base).forEach(ground)
  const length=bakeryCorner.reduce((sum,{a,b})=>sum+b-a,0)
  let offset=0
  for(const {g,a,b,Di,index} of bakeryCorner){
    const [u0,v0,u1,v1]=shopUV(index)
    const start=u0+(u1-u0)*offset/length
    offset+=b-a
    g.front(shop,0xf8f5f0,a,b,.03,H-.05,-Di,[start,v0,u0+(u1-u0)*offset/length,v1])
  }
  for(const v of bayPlan.columns.vertices){
    const m=mitres[v],d=bayPlan.columns.inset
    column(base[v][0]-m[0]*d,base[v][1]-m[1]*d)
  }
  belt(base,4.206,4.481,-.09,.694,0x607172,0xaab1b4,0x5d6366)
  belt(base,4.276,4.344,.67,.713,bronze,pale,bronze)
  let bottom=4.464
  for(const {top,rings} of levels){
    for(const ring of rings){
      const tiers=top===11?[7.72,top]:[top]
      let y=bottom
      for(const finish of tiers){
        for(const f of perimeter(ring))office(f,y,finish)
        belt(ring,finish-.069,finish+.026,-.036,.141,0x69787b,0x41616d,0x344448)
        y=finish
      }
      roof(ring,top)
      railing(ring,top)
      belt(ring,top+.018,top+.107,-.024,.105,steel,top===26?pale:steel,graphite)
    }
    bottom=top
  }
  for(const [x,z,w,y] of [[-13,-38,3,26],[-11,-53,7,17],[-12,-58,7,17],
    [-2,-112,7,11],[4,-126,9,11],[32,-142,4,23],[33,-148,4,23],[6,-146,11,11]])roofVents(x,z,w,y)
}

export const inventory=()=>({
  maps:[...maps.keys()],
  objects:batches.map(({name,positions,indices})=>({name,v:positions.length/3,t:indices.length/3}))
})
export const mapData=name=>maps.get(name).toDataURL('image/jpeg',.942)
export const exportData=()=>encode(batches)
