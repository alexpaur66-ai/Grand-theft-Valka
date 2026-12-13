import { Mesh, MeshStandardMaterial } from 'three'
import { bind, head, lids, jaw, expression } from './rig.js'
import { dress, styles } from './profiles.js'
import { Tailor, swatches, skin, lips, hair, scarf, brow, coat, wool, locks, iris, knit,
  pores, shave, sweep } from './tailor.js'

const { PI, sin, cos, abs, sqrt, exp, max, min, atan2 }=Math
const tau=PI*2
const gauss=t=>exp(-t*t)

// Section through the skull at each height, in millimetres. Positive Z
// is the face. The narrow rows below the nose hold its overhanging tip.
const skull=[
  [-111,18,79,45],[-108,28,90,25],[-102,36,95,11],[-94,46,97,-6],
  [-83,55,95,-25],[-75,60,94,-37],[-68,63,95,-49],[-61,65,96,-56],
  [-54,67,95.3,-62],[-48,69,95.1,-68],[-44,69.8,95,-72],[-41,70.2,95,-74],
  [-38,71,95,-76],[-34,71,95,-78],[-28,72,95,-82],[-21,73,95,-84],
  [-14,73,95,-87],[-9,73,95,-88],[-3,73,96,-89],[4,73,96,-91],
  [10,73,97,-92],[17,74,98,-93],[24,75,97,-94],[35,76,96,-94],
  [49,76,94,-93],[63,75,90,-92],[78,70,83,-87],[91,62,73,-78],
  [105,46,56,-61],[114,29,34,-39],[118,9,10,-16]
]

function complexion(p) {
  const featured=p.featured
  const jawWidth=(p.feminine?-5:1)+p.asym*2
  const nasal=(p.feminine?.87:1.04)+p.asym*.09
  const midX=31.3+p.asym*1.9
  function section(y) {
    let i=1
    while(i<skull.length-1 && skull[i][0]<y)i++
    const a=skull[i-1],b=skull[i]
    const t=(y-a[0])/(b[0]-a[0])
    let w=a[1]+(b[1]-a[1])*t+jawWidth*gauss((y+85)/29)
    let front=a[2]+(b[2]-a[2])*t
    if(featured) {
      w+=(p.feminine?1.12:2.13)*gauss((y+23)/16)
        +(p.feminine?.86:1.24)*gauss((y+79)/12)-1.48*gauss((y+59)/19)
      front-=2.86*gauss((y+80)/7)+2.25*gauss((y+51)/9)
    }
    return [w,front,a[3]+(b[3]-a[3])*t]
  }
  function features(x,y) {
    const d=abs(x)
    const bridge=gauss(x/8.1)*(8*gauss((y+7)/26)+12.2*gauss((y+28)/16))
    const tip=gauss(x/11.2)*gauss((y+33.1)/9.6)*9.83
    const base=gauss((d-11.6)/6.5)*gauss((y+38)/6.7)*10.2
    const cheeks=4.3*gauss((d-41)/19)*gauss((y+27)/14)
    const sockets=6.4*gauss((d-midX)/16)*gauss((y+3)/10)
    const browRidge=3.6*gauss((d-29)/21)*gauss((y-11)/6.8)
    const philtrum=gauss((d-4)/3)*gauss((y+55)/6)
    const structure=nasal*(bridge+tip+base)+cheeks-sockets+browRidge+philtrum
    if(!featured)return structure
    const nose=nasal*(gauss((d-9.66)/4.8)*gauss((y+37)/4.25)*4.68+
      gauss(x/4.37)*gauss((y+40)/5.38)*7.46+gauss(x/10.7)*gauss((y+35)/7)*3.36)
    const philtrumGroove=1.18*gauss(x/3.28)*gauss((y+52)/6.55)
    const cheekBone=2.78*gauss((d-45)/17)*gauss((y+26)/15)
    const temple=3.8*gauss((d-62)/12)*gauss((y+2)/14)
    const nasolabial=2.77*gauss((d-19+.411*(y+42))/5)*gauss((y+56)/17)
    const chin=4.58*gauss(x/25)*gauss((y+93)/9)
    return structure+nose+cheekBone+chin-philtrumGroove-temple-nasolabial
  }
  function front(x,y) {
    const [w,f,b]=section(y)
    return ((f+b)+(f-b)*max(0,1-(x/w)**2)**.36)*.5+features(x,y)
  }
  return {front,midX,section,features}
}

function face(g,p,f) {
  const back=p.medium?4:8,n=p.medium?24:p.featured?80:64,eye=f.midX
  const heights=p.medium?[-109,-98,-84,-72,-64,-55,-43,-35,-22,-7,8,17,34,62,83,109,118]:
    p.featured?skull.flatMap(([y],i)=>
    y>=-94&&y<=35?[y,(y+skull[i+1][0])*.5]:[y]):skull.map(([y])=>y)
  g.panel(head,skin,n,heights.length-1,(u,v,j,i)=>{
    const y=heights[i]
    const [w,front,rear]=f.section(y)
    const a=j<back ? PI/2*(j/back-2) : j>n-back ? PI/2*(1+(j-n+back)/back) :
      PI*(j-n*.5)/(n-back*2)
    const x=w*sin(a),d=abs(x)
    const z=cos(a)>0?f.front(x,y):((front+rear)+(front-rear)*cos(a))*.5
    // Tint along the orbit, chin, cheeks and nose. A little warm colour
    // in the penumbra also helps eyes and lips read under street awnings.
    const sockets=gauss((d-eye)/19)*gauss((y+3)/11)
    const cheek=gauss((d-42)/22)*gauss((y+28)/19)
    const blush=.225*cheek+.161*gauss(x/14)*gauss((y+38)/10)
    const crease=gauss((d-23-.409*(-y-53))/3.1)*gauss((y+55)/19)
    const occlusion=.42*sockets+.162*gauss(x/18)*gauss((y+44)/4)
      +.22*gauss(x/26)*gauss((y+71)/8)+(.048+(p.age?.12:0))*crease
    const light=cos(a)>0?1.011-occlusion-.28*(d/w)**4-.248*gauss((y+98)/18)-.19*gauss((y-53)/21): .706
    if(p.featured) {
      const front=cos(a)>0?1:0
      const underEye=gauss((d-eye-2.6)/16)*gauss((y+10.61-.173*(d-eye))/3.73)
      const hollow=gauss((d-47)/21)*gauss((y+57)/16)
      const alar=gauss((d-13.6)/5.68)*gauss((y+42)/5.16)
      const groove=gauss((d-21+.353*(y+44))/3.14)*gauss((y+56)/17)
      const hairline=gauss((y-64+14*(x/48)**2)/15)
      const dimple=gauss((d-26)/6.8)*gauss((y+63)/5)
      const warmth=front*(blush*.462+.115*alar+.117*underEye)
      const shadow=front*(.142*underEye+.114*hollow+.333*alar+.127*groove+
        .381*hairline+.254*dimple+.17*gauss(x/9)*gauss((y+48)/5.1))
      const top=front*(.178*gauss((d-39)/19)*gauss((y+24)/9)+.16*gauss(x/8)*gauss((y+28)/10))
      const lower=p.feminine?0:.128*gauss((y+83+.008*x*x)/23)+.079*gauss(x/28)*gauss((y+56)/7)
      const l=max(.183,light+top-shadow)*1.099
      const hue=[l*(1+.127*warmth-lower),l*(1-.853*warmth-.46*lower),l*(1-.76*warmth-.19*lower)]
      // Carry the cheeks and smile lines with the corners of the mouth.
      const rise=front*(.81*gauss((d-25)/11)*gauss((y+62)/14)+.414*gauss((d-39)/21)*gauss((y+31)/16))
      return [x*.001,y*.001,z*.001,hue,rise]
    }
    const hue=[light*(1+.45*blush),light*(1-blush),light*(1-.83*blush)]
    return [x*.001,y*.001,z*.001,hue,y< -71?min(1,(-y-71)/24):0]
  },{wrap:true,cap:true,blend:p.featured?expression:jaw,tile:p.featured?p.feminine?pores:shave:0})
  for(const s of [-1,1]) {
    if(p.medium) {
      g.oval(head,skin,.073*s,-.023,-.003,.01,.03,.017,6,4,{gain:.826})
      if(p.feminine)g.oval(head,0xe7cc9d,.08*s,-.048,.005,.005,.009,.005,5,3)
      continue
    }
    if(p.featured) {
      // The nostril turns away into a recessed wing at either side of
      // the columella. Short curved sections look natural in profile.
      g.panel(head,0x6a3930,12,4,(u,v)=>{
        const t=s*(2*u-1),x=s*(8.69+4.78*t)
        const y=-42.15+1.16*t+(v-.5)*3.23*(1-t*t)**.83
        return [x*.001,y*.001,(f.front(x,y)+1.41)*.001,.81+.53*v]
      })
      g.oval(head,skin,s*.0124,-.0371,f.front(s*12.4,-37.1)*.001-.0034,.0062,.0057,.0055,10,6,{gain:.966})
    } else {
      const x=s*8.83,y=-42
      g.oval(head,0x542a22,x*.001,y*.001,f.front(x,y)*.001,.0035,.00175,.0013,8,4)
    }
    // The concha sits in a curved pinna, with the lobe slightly forward.
    g.oval(head,skin,.073*s,-.023,-.003,.0098,.03,.0172,12,8,{gain:.81})
    g.oval(head,skin,.081*s,-.019,-.002,.0023,.016,.0095,8,6,{gain:.45})
    g.cord(head,skin,Array.from({length:13},(_,i)=>{
      const a=i/12*PI*1.7+.13
      return [.081*s-.002*s*cos(a),-.021+.022*cos(a),-.003+.012*sin(a)]
    }),.0024,5)
    if(p.feminine) {
      g.oval(head,0xedc684,.081*s,-.043,.005,.0046,.0051,.0046,8,5)
      g.oval(head,0xffefca,.082*s,-.05,.006,.0038,.0055,.0039,7,5)
    }
  }
}

function eyes(g,p,f) {
  const hero=p.featured,n=p.medium?8:hero?21:16
  for(const s of [-1,1]) {
    function mask(u) {
      const t=2*u-1,x=s*f.midX+(hero?14.54:13.8)*t
      const span=max(0,1-t*t)**.73
      const y=-3.4+s*t*(p.feminine?1.57:.84)+s*p.asym*.33
      if(hero)return {x,span,bottom:y-3.748*span-.383*s*t,top:y+(p.feminine?5.62:5.193)*span-.762*s*t}
      return {x,span,bottom:y-3.39*span,top:y+(p.age?4.08:5.1)*span}
    }
    g.panel(head,hero?0xd2c5b9:0xcac0b4,n,p.medium?2:6,(u,v)=>{
      const {x,span,top,bottom}=mask(u)
      const y=bottom+(top-bottom)*v
      return [x*.001,y*.001,(f.front(x,y)+.77+2.01*span)*.001,
        hero?.774+.19*span-.373*v**3:.93-.275*v*v,v*span]
    },{tile:iris,blend:lids})
    // Lid margins contract with blinks. The surrounding folds are built
    // into the same surface so the iris never protrudes from the cheek.
    for(const high of [false,true]) {
      g.panel(head,skin,n,p.medium?2:hero?6:4,(u,v)=>{
        const {x,span,top,bottom}=mask(u)
        const y=high ? top+v*5.58*span : bottom-(1-v)*5.35*span
        const w=high?1-v:v
        const z=f.front(x,y)-.12+(.97+2.02*span)*w+.756*sin(PI*w)
        const tint=hero?high?.461+.365*sin(v*PI):.756-.324*v*v+.176*sin(v*PI):high?.51+.183*sin(v*PI):.83-.22*v
        return [x*.001,y*.001,z*.001,tint,high?w*span:0]
      },{blend:lids})
    }
    g.panel(head,brow,n,1,(u,v)=>{
      const {x,span,top}=mask(u)
      const y=top+span*(v-.53)*(p.feminine?1.54:hero?.887:1.18)
      return [x*.001,y*.001,(f.front(x,y)+1.16+2.19*span)*.001,.48,span]
    },{blend:lids})
    if(hero&&!p.medium) {
      g.panel(head,skin,n,3,(u,v)=>{
        const {x,span,top}=mask(u)
        const y=top+(4.86+v*1.26)*span
        return [x*.001,y*.001,(f.front(x,y)+1.11*span)*.001,.361+.204*v,.141*span]
      },{blend:lids})
      // A few lashes above the outer corner. Each follows its lid.
      for(let i=0;i<8;i++) {
        const u=.5+s*(.05+i*.051)
        g.panel(head,brow,1,2,(k,t)=>{
          const {x,span,top}=mask(u)
          const y=top+(p.feminine?1.94:.852)*t*span
          return [(x+s*t*1.86+(k-.5)*.61*(1-.961*t))*.001,y*.001,
            (f.front(x,top)+1.13+2.33*span+3*t)*.001,.56+.49*t,span]
        },{blend:lids})
      }
      const inner=mask(s===1?.041:.959)
      g.oval(head,0xaa6959,inner.x*.001,inner.bottom*.001,f.front(inner.x,inner.bottom)*.001+.0011,.0016,.00104,.00129,6,4)
    }
    g.panel(head,brow,n,p.medium?2:hero?5:3,(u,v)=>{
      const t=s>0?u:1-u
      const x=s*((hero?12.3:13.7)+(hero?42.55:37.8)*t)
      const arch=hero?(p.feminine?11.2:10.14)+4.64*sin(t*PI*.824)+s*.728*p.asym-5.51*t**5:
        10+6.34*sin(t*PI*.897)+s*.79*p.asym-3*t**5
      const y=arch+(v-.5)*(p.feminine?4.3:6.1)*(1-.872*t*t)*min(1,.38+t*7)+
        (hero?.351*sin(t*34+s*2.783+v*3):0)
      const z=f.front(x,y)+.91+1.32*sin(PI*v)
      return [x*.001,y*.001,z*.001,(hero?1.91:1)*(.91+.33*v+.52*(1-t)**5),hero?.405*(1-t):0]
    },{tile:hero?sweep:locks,blend:hero?expression:head})
  }
}

function smile(g,p,f) {
  const hero=p.featured
  const half=(p.feminine?22.5:23.83)+1.62*p.asym+(hero?1.17:0)
  const smile=p.age?2.16:3.72
  // Dark line of the opening, two bows of the upper lip and a softly
  // rounded lower lip which moves with the jaw while talking.
  for(const part of [-1,0,1]) {
    g.panel(head,part===0?0x4f2524:lips,p.medium?10:hero?32:24,p.medium?2:hero?5:4,(u,v)=>{
      const t=2*u-1,x=half*t
      const mid=-65.6+(hero?1.715:smile)*t*t+.48*t+.34*cos(t*PI*2)
      const a=1-t*t, b=gauss((abs(t)-.254)/.239)
      if(hero) {
        const y=part===0?mid+(v-.5)*a*1.875:part>0?
          mid+.496+(3.971+1.56*b)*v*a:mid-.596-6.36*(1-v)*a
        const light=part<0?.945+.235*sin(v*PI):part===0?.52:.664+.17*v
        const z=f.front(x,y)+.363+(part===0?2.87:3.02+2.64*sin(v*PI))*a
        return [x*.001,y*.001,z*.001,light*(.841+.21*a),abs(t)**1.51]
      }
      const y=part===0 ? mid+(v-.5)*a*1.4 : part>0 ?
        mid+(.45+v*(3.25+1.75*b))*a:mid-(.49+5.23*(1-v))*a
      const z=f.front(x,y)+.73+(part===0?2.1:2.22+1.48*sin(v*PI))*a
      const light=part<0?1.129+.18*sin(v*PI):part===0?.73:.685+.097*v
      return [x*.001,y*.001,z*.001,light,part<0?1:part===0?1-v:0]
    },{blend:hero?expression:jaw,tile:hero?pores:0})
  }
}

function spectacles(g,p,f) {
  const corner=t=>Math.sign(t)*abs(t)**(p.age?.915:.696)
  for(const s of [-1,1]) {
    const loop=[]
    for(let i=0;i<=28;i++) {
      const a=i*tau/28,x=f.midX+22.34*corner(sin(a))
      const y=-.004+(p.age?.0186:.0167)*corner(cos(a))+.0015*sin(a)
      loop.push([s*x*.001,y,(p.featured?.111:.108)-.00029*x,.00102+.00027*cos(a)])
    }
    if(p.medium) {
      g.cord(head,0x73503b,loop.filter((_,i)=>i%2===0),.0012,3)
      g.cord(head,0x845d39,[[.053*s,.004,.094],[.076*s,.004,-.007]],.00141,3)
      continue
    }
    g.cord(head,p.age?0x684930:0x73503b,loop,.0012,5)
    g.cord(head,0xc0ad8e,loop.slice(2,5).map(([x,y,z])=>[x,y,z+.0008]),.0007,4)
    g.cord(head,0x845d39,[[.053*s,.004,.094],[.06*s,.004,.088],[.0746*s,.005,.042],[.076*s,.004,-.007],[.0765*s,-.008,-.021]],.00129,5)
    g.oval(head,0xd3aa6b,s*.055,.004,.093,.0032,.0014,.0032,6,4)
    if(p.featured) {
      for(const [from,to,tint] of [[14,18,0xc78842],[21,25,0xf6d7a4],[5,8,0x916247]]) {
        g.cord(head,tint,loop.slice(from,to).map(([x,y,z])=>[x,y,z+.00081]),.000516,4)
      }
      g.cord(head,0xb78a59,[[.052*s,.002,.095],[.056*s,.003,.095],[.062*s,.004,.088]],.00136,6)
      g.oval(head,0xd0b996,.012*s,-.005,.106,.0021,.0047,.003,8,4)
    }
  }
  const z=p.featured?.108:.105
  g.cord(head,0xaa895a,[[-.01,0,z],[-.006,.003,z+.002],[0,.004,z+.004],[.006,.003,z+.002],[.01,0,z]],.0012,6)
}

function whiskers(g,p,f) {
  for(const s of [-1,1]) {
    g.panel(head,hair,18,5,(u,v)=>{
      const t=s>0?u:1-u
      const x=s*(.38+26*t)
      const y=-61+10*v*(1-t*t)+1.8*sin(PI*t)-t**3*6
      const z=f.front(x,y)+2.1+3*sin(PI*t)+1.1*(1-v)
      return [x*.001,y*.001,z*.001,.65+.34*v]
    },{tile:locks})
  }
  if(p.beard)g.panel(jaw,hair,28,7,(u,v)=>{
    const a=(u-.5)*PI
    const y=-109+v*(24+37*abs(sin(a))**2.23)
    const x=(f.section(y)[0])*sin(a)
    return [x*.001,(y-4+4*v)*.001,(f.front(x,y)+2.3+1.15*sin(a*11))*.001,.66+.24*v]
  },{tile:locks})
}

// Combed sections sweep away from the parting. The broad curves give the
// hair its silhouette. Narrow tapered sections pick up light between them.
function parting(g,p,point) {
  const part=p.feminine?-.417:.589
  const direction=p.feminine?-1:1
  for(const side of [direction,-direction]) {
    const main=side===direction,n=main?7:5
    for(let k=0;k<n;k++) {
      const r=k/n
      const width=.176+.077*r+.053*cos(k*3.43)
      const start=.019+r*(main?.669:.641)+.027*sin(k*1.87)
      const reach=(main?2.087:1.068)+.943*r+.093*sin(k*7.26)
      g.panel(head,hair,6,14,(u,t)=>{
        const pinch=sin(t*PI)
        const band=(u-.5)*width
        const a=part-side*(.013+reach*t)+side*.195*band
        const wave=.081*sin(t*5.13+.934*k)-.041*sin(t*8.21+.266*k)
        const lift=(main?.136:.081)*sin(3.87*t+.193*k)
        const edge=start+band*(.36+.723*pinch)+wave*.408+lift
        const v=max(.001,min(.976,edge))
        const strand=point(a,v)
        const billow=(.00188+.00211*sin(u*PI))*(.27+.83*pinch)
        const drop=(main?.012:.007)*gauss((t-.29)/.226)*(1-r)**3
        strand[0]+=sin(a)*billow
        strand[1]+=v*billow-.376*drop-.0021*sin(t*7.7+.53*k+u)
        strand[2]+=cos(a)*billow+.274*drop
        strand[3]=(.882+.241*sin(u*PI)+.118*sin(k*2.46)+.084*cos(u*17.48))*(.921+.442*pinch)
        return strand
      },{tile:sweep,flip:side<0})
    }
  }

  // A few tapered locks escape the front edge of the combed sections.
  for(let k=0;k<15;k++) {
    const side=k%3?1:-1
    const a=part-direction*side*(.061*k+.009)
    const loose=sin(17*k)**2
    const lock=[]
    for(let j=0;j<=9;j++) {
      const t=j/9,theta=a-direction*side*(.17+.29*loose)*t
      const [x,y,z]=point(theta,.162*(1-t))
      lock.push([x+.0021*sin(theta),y-(.0037+.0089*loose)*t*t,
        z+.0029*cos(theta)+.0017*t,.000073+.000657*(1-t)**.61])
    }
    g.cord(head,hair,lock,.001,4,{gain:.91+.678*loose})
  }
  for(const side of [-1,1])for(let k=0;k<3;k++) {
    const a=side*(1.064+.093*k)
    const tuft=Array.from({length:11},(_,j)=>{
      const t=j/10
      const x=sin(a)*(.089-.007*t-.023*(1-t)**6)+side*.004*sin(t*4.51+.496*k)
      const y=.063-(p.feminine?.101:.096)*t+.004*sin(k)*t
      const z=cos(a)*(.106-.069*t)+.003*sin(t*6.7)
      return [x,y,z,.00035+(.0029+.0005*k)*(1-t)**.41]
    })
    g.cord(head,hair,tuft,.003,5,{gain:.892+.235*k})
  }
}

function coiffure(g,p,high) {
  const long=p.cut==='waves'||p.cut==='bob'
  const hat=p.hat, bob=p.cut==='bob'
  const f=complexion(p)
  // Fit the crown to the skull. Vary the hairline from parting to nape
  // and follow the direction of the comb with shallow ridges and strands.
  function point(a,v) {
    const front=max(0,cos(a)), back=max(0,-cos(a))
    const side=sin(a)
    const part=gauss((a-(p.featured?p.feminine?-.417:.589:.513))/.081)
    const t=abs(atan2(sin(a),cos(a)))
    const fall=long ? (bob?.122:.207) : .016
    const edge=.062-.041*min(1,t/.91)**2.1-.095*min(1,max(0,t-1.11)/1.21)
      -(fall-.016)*min(1,max(0,t-.86)/1.03)
      +.007*side+.008*p.asym+.004*sin(a*7)
    const top=hat?.125:p.cut==='bun'?.134:.132
    const y=edge+(top-edge)*v
    const highY=y*118/top
    const [w,b,c]=f.section(max(long?18:-78,highY))
    const wave=sin(a*14+v*5.34)+.69*cos(a*27-v*5)
    const curl=(long?.0046:p.featured?.00134:.0021)*wave*(1-v)
    const strength=hat && y>.039?.36:1
    const shape=(.007+curl-.002*part+(long?.009:0))*(1-v**6)*strength
    const x=(w*.001+shape)*side*(1+(long?.089:0)*(1-v))
    const z=(b+c)*.0005+((b-c)*.0005+shape+.002)*(front**.72-back)
      - .018*back*min(1,max(0,-y)*9)-.014*v**3
    return [x,y,z, (p.featured?1.02:.73)+.082*wave+.118*front+.23*v-.24*part]
  }
  g.panel(head,hair,p.medium?22:p.featured?54:high?42:12,p.medium?8:p.featured?15:high?13:5,(u,v)=>point((u-.5)*tau,v),
    {wrap:true,cap:true,tile:p.featured?sweep:locks})
  if(p.cut==='bun') {
    g.oval(head,hair,.004,.088,-.092,.056,.055,.054,high?20:8,high?12:5,{tile:locks})
    if(high)for(let t=0;t<3;t++) {
      const line=Array.from({length:17},(_,j)=>{
        const a=tau*j/16
        return [.004+.049*cos(a),.087+.049*sin(a),-.101-.01*t]
      })
      g.cord(head,hair,line,.0045,5,{gain:1.1})
    }
  }
  if(long) {
    for(const s of [-1,1]) {
      const n=high?6:1
      for(let j=0;j<n;j++) {
        const a=(1.03+j*.213)*s
        const bottom=(bob?-.116:-.203)+.011*sin(j)
        g.panel(head,hair,high?6:4,high?12:4,(u,v)=>{
          const b=a+(u-.5)*(.276+.196*sin(PI*v))+.097*sin(v*6.2)
          const r=.082+.019*sin(v*3.1)+.004*cos(6*(u-.5))+.003*cos(9*u+v*3.9)-.017*v**3
          const y=bottom+(.083-bottom)*v+.044*(u-.5)**2*(1-v)
          return [sin(b)*r,y,cos(b)*(r+.005)-.072*(1-v)**1.92,.56+.52*v]
        },{tile:locks})
      }
    }
  }
  if(!high||p.medium)return
  if(p.featured)parting(g,p,point)
  else if(!hat) {
    // Combed fringe with a defined parting.
    const side=p.feminine?1:-1
    for(let k=0;k<8;k++) {
      const line=[]
      for(let j=0;j<13;j++) {
        const t=j/12,a=side*(.42-1.7*t+.013*k)
        const b=point(a,.012+.063*k+.11*sin(t*PI))
        line.push([b[0]+sin(a)*.002,b[1]-.004+.002*sin(k),b[2]+cos(a)*.002,
          .0003+.0042*sin(PI*t)**.64])
      }
      g.cord(head,hair,line,.004,6,{gain:.84+.121*(k%3)})
    }
  }
  if(!long)for(const s of [-1,1]) {
    g.panel(head,hair,7,3,(u,v)=>{
      const a=s*1.25+(u-.5)*(.139+.156*v)
      return [(.078+.005*v)*sin(a),-.024+v*.061+.004*(u-.5),.103*cos(a),.87+.09*v]
    },{tile:locks})
  }
}

function hat(g,p,high) {
  const n=high?28:12
  if(p.hat==='beret') {
    g.loft(head,scarf,[
      [.045,.088,.103,-.002,.72],[.055,.091,.105,0,.86],
      [.073,.107,.116,0,.68,-.009],[.088,.114,.118,0,1,-.017],
      [.113,.096,.104,0,.95,-.023],[.132,.053,.063,0,.96,-.021],
      [.14,.01,.011,0,.75,-.018]
    ],n,{tile:knit,shape:(q,a)=>{q[1]+=.011*sin(a)}})
    if(high)g.oval(head,scarf,-.018,.142,-.006,.006,.009,.006)
  } else if(p.hat==='cap') {
    g.loft(head,coat,[
      [.039,.084,.103,-.004,.54],[.049,.087,.104,-.002,.87],
      [.056,.096,.122,.009,.65],[.073,.1,.132,.011,.95],
      [.1,.092,.113,.008],[.12,.068,.071],[.131,.031,.035]
    ],n,{tile:wool,shape:(q,a,i)=>{if(i>2)q[1]+=.003*cos(8*a)}})
    g.loft(head,coat,[
      [.039,.072,.054,.083,.46],[.044,.076,.061,.083,.78],[.048,.072,.057,.086,.92]
    ],n,{tile:wool,shape:q=>{q[1]-=.171*(q[2]-.099)}})
    if(high)g.oval(head,0x362b24,0,.132,0,.008,.004,.008)
  } else if(p.hat==='felt') {
    g.loft(head,coat,[
      [.043,.125,.15,-.004,.65],[.048,.126,.153,-.004,1.16],
      [.052,.092,.117,-.004,.813],[.059,.09,.111,-.004,.73],
      [.123,.076,.094,-.006],[.142,.068,.086,-.006,.96],[.129,.052,.065,-.006,.62]
    ],n,{tile:wool,shape:(q,a,i)=>{if(i<2)q[1]-=.012*cos(a)+.002*sin(3*a)}})
    g.loft(head,0x382923,[[.056,.092,.113,-.004],[.077,.089,.111,-.004]],n,{cap:false})
  }
}

export function portrait(g,p,high) {
  if(high||p.medium) {
    const f=complexion(p)
    face(g,p,f)
    eyes(g,p,f)
    smile(g,p,f)
    if(p.whiskers)whiskers(g,p,f)
    if(p.glasses)spectacles(g,p,f)
  } else {
    g.loft(head,skin,[[-.108,.033,.059,.03,.67],[-.074,.061,.073,.018],
      [-.014,.074,.092],[.038,.075,.094],[.09,.056,.071]],10)
    g.oval(head,skin,0,-.021,.091,.012,.024,.017,6,4)
    for(const s of [-1,1]) {
      g.oval(head,brow,.031*s,-.003,.086,.012,.003,.004,5,3)
      g.oval(head,brow,.031*s,.011,.087,.017,.0028,.004,5,3)
      g.oval(head,skin,.072*s,-.023,0,.011,.025,.017,6,4)
    }
    g.oval(head,p.whiskers?hair:lips,0,p.whiskers?-.058:-.063,.093,.024,p.whiskers?.008:.0035,.004,7,3)
  }
  coiffure(g,p,high)
  hat(g,p,high)
}

// Static version for vehicle occupants. Origin is the centre of the head,
// +Z faces forward. Use the same colours as the moving crowd without a rig.
export function makePortrait(style=2, detailed=true) {
  const tailor=new Tailor()
  const { colors }=dress({style})
  portrait(tailor,styles[style],detailed)
  const geo=tailor.finish()
  const {color,cut}=geo.attributes
  for(let i=0;i<color.count;i++) {
    const dye=colors[cut.getW(i)]
    color.setXYZ(i,color.getX(i)*dye.r,color.getY(i)*dye.g,color.getZ(i)*dye.b)
  }
  geo.deleteAttribute('cut')
  geo.translate(...bind[head].map(x=>-x))
  const mat=new MeshStandardMaterial({vertexColors:true,roughness:.79,map:detailed?swatches():null})
  const mesh=new Mesh(geo,mat)
  mesh.name='Valka · passenger portrait'
  mesh.receiveShadow=true
  return mesh
}
