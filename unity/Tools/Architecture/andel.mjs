import {ShapeUtils,Vector2} from 'three'
import {levels} from './andel.json'
import {glass,stores,shops,randomSequence,shopUV,labelUV,titleUV,metroUV,plaqueUV,metroLetterUV,lineUV} from './glass.mjs'
import {encode} from './encode.mjs'

// Paired glass skins and bronze spandrels on the stepped Plzeňská corner.
// All dimensions are local Unity metres in the same frame as the route.
// OSM-derived data, attribution and licensing are in andel.json.
const maps=new Map()
const batches=[]
const rnd=randomSequence(341)
const plate={name:'Spandrels and reveals',smoothness:.27}
const metal={name:'Bronze and steel',smoothness:.56,metallic:.24}
const light={name:'Soffit lights',mode:'unlit'}
const mirror={name:'Curtain wall',texture:'Architecture/AndelGlass',smoothness:.79,metallic:.16}
const shade={name:'Shop glass',texture:'Architecture/AndelGlass',mode:'glass',smoothness:.85,metallic:.13}
const shop={name:'Retail displays',texture:'Architecture/AndelShops',smoothness:.24}
const panel={name:'Enamel and shop signs',texture:'Architecture/AndelShops',smoothness:.25}
const luminous={...panel,name:'Metro lightbox',mode:'unlit'}

const up=[0,1,0],down=[0,-1,0]
const steel=0x94a2a3,graphite=0x283336,bronze=0xad814d,pale=0xdab678,teal=0x344c53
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

function glassUV(f,u0,u1,y0,y1,corner=false){
  const offset=(rnd()-.5)*.0043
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
    bar(metal,0x57432f,0,w,y0+.09,y0+.153,.001,.108)
    front(metal,0xe6bc79,0,w,y0+.119,y0+.148,.111)
    front(metal,0xc3ac85,0,w,y1-.16,y1-.126,.029)
    front(metal,0x415965,0,w,y1-.66,y1-.631,.033)
  }else{
    front(metal,0x788f93,0,w,y0+.258,y0+.304,.029)
    front(metal,0x5c737c,0,w,y1-.342,y1-.291,.029)
  }
}

function address(f,u,kind){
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

function store(f,u0,u1,index){
  if(index==null)return lobby(f,u0,u1)
  const {front,end,bar,cap,t}=f
  const width=u1-u0
  const shadeTint=[0xb3905c,0xa9bac0,0xccb58b][index%3]
  const recess=-.62
  const door=Math.min(1.65,width*.3)
  const split=index%2?u0+door:u1-door
  const lo=index%2?split:u0,hi=index%2?u1:split
  front(shop,0xfffcf4,u0,u1,.08,3.5,recess,shopUV(index))
  end(plate,0x53463b,u0,.08,3.55,recess,.035)
  end(plate,0x53463b,u1,.08,3.55,recess,.035,scale(t,-1))
  cap(plate,0x3c3028,u0,u1,3.37,recess,.035,down)
  cap(plate,0x83684f,u0,u1,.088,recess,.035)
  cap(light,0xffe6b3,u0+.1,u1-.1,3.35,-.3,-.24,down)
  front(shade,0xbad8e5,u0,u1,.13,3.37,.003,glassUV(f,u0,u1,.13,3.37),68)
  bar(metal,graphite,u0,u1,.04,.206,-.024,.049)
  bar(metal,graphite,u0,u1,2.61,2.686,-.024,.063)
  front(metal,steel,u0,u1,2.64,2.656,.068)
  for(const u of [u0+.053,split,u1-.053])bar(metal,graphite,u-.051,u+.051,.125,3.4,-.052,.065)
  const lights=Math.ceil((hi-lo)/1.79)
  for(let j=1;j<lights;j++){
    const u=lo+(hi-lo)*j/lights
    bar(metal,shadeTint,u-.027,u+.027,.14,3.41,-.007,.036)
  }
  // Twin leaf entrance and grab handles.
  const middle=index%2?u0+door/2:u1-door/2
  bar(metal,steel,middle-.027,middle+.027,.17,2.607,-.008,.051)
  for(const x of [middle-.123,middle+.123]){
    bar(metal,pale,x-.017,x+.017,.814,1.559,.085,.124,true)
    for(const y of [.86,1.47])bar(metal,bronze,x-.018,x+.018,y,y+.03,-.01,.102)
  }
  bar(metal,teal,u0,u1,3.37,4.21,-.055,.091)
  const signWidth=Math.min(3.35,width-.37)
  const mid=(u0+u1)/2
  bar(metal,shadeTint,mid-signWidth/2-.022,mid+signWidth/2+.022,3.386,4.192,.085,.155)
  front(panel,0xffffff,mid-signWidth/2,mid+signWidth/2,3.403,4.175,.161,labelUV(index))
  windowDisplay(f,lo,hi,index)
}

function windowDisplay(f,left,right,id){
  const {bar,front,p,t,n}=f
  const type=shops[id][3]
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
  bar(plate,0x765d46,left+.115,right-.115,.37,.45,-.58,-.092)
  bar(metal,0xd4b880,left+.115,right-.115,.404,.431,-.095,-.078)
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

const frontage=new Map([
  [0,[6,9]],[6,[10,7]],[7,[5,6,9]],[16,[3,10,7]],[19,[8,5]],
  [21,[5,7,4,9,10,6]],[25,[1]],[26,[3]],[32,[0,1,null,2,6]]
])

function ground(f,id){
  const {w,front,bar}=f
  front(plate,graphite,0,w,-1,.123,.032)
  front(metal,steel,0,w,.104,.172,.037)
  if(id===17)metro(f)
  else if(frontage.has(id)){
    const list=frontage.get(id)
    const bay=w/list.length
    list.forEach((key,j)=>store(f,j*bay,(j+1)*bay,key))
    if(id===32)address(f,2*bay,0)
    if(id===21)address(f,3*bay,1)
  }else{
    const hero=f.crest!=null
    front(plate,hero?0x465b5c:0x636a65,0,w,.102,4.392,0)
    if(w<.4)return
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
  front(plate,0x2d3a3c,0,w,4.195,4.49,.018)
  if(id===32)title(f,w*.5,7.08)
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
  perimeter(base).forEach(ground)
  belt(base,4.206,4.481,-.09,.694,0x607172,0xa07a40,0x665c4d)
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
