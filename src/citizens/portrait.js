import { Mesh, MeshStandardMaterial } from 'three'
import { bind, head, lids, jaw } from './rig.js'
import { dress, styles } from './profiles.js'
import { Tailor, swatches, skin, lips, hair, scarf, brow, coat, wool, locks, iris, knit } from './tailor.js'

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
  const jawWidth=(p.feminine?-5:1)+p.asym*2
  const nasal=(p.feminine?.87:1.04)+p.asym*.09
  const midX=31.3+p.asym*1.9
  function section(y) {
    let i=1
    while(i<skull.length-1 && skull[i][0]<y)i++
    const a=skull[i-1],b=skull[i]
    const t=(y-a[0])/(b[0]-a[0])
    const w=a[1]+(b[1]-a[1])*t+jawWidth*gauss((y+85)/29)
    return [w,a[2]+(b[2]-a[2])*t,a[3]+(b[3]-a[3])*t]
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
    return nasal*(bridge+tip+base)+cheeks-sockets+browRidge+philtrum
  }
  function front(x,y) {
    const [w,f,b]=section(y)
    return ((f+b)+(f-b)*max(0,1-(x/w)**2)**.36)*.5+features(x,y)
  }
  return {front,midX,section,features}
}

function face(g,p,f) {
  const back=8,n=64,eye=f.midX
  g.panel(head,skin,n,skull.length-1,(u,v,j,i)=>{
    const y=skull[i][0]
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
    const hue=[light*(1+.45*blush),light*(1-blush),light*(1-.83*blush)]
    return [x*.001,y*.001,z*.001,hue,y< -71?min(1,(-y-71)/24):0]
  },{wrap:true,cap:true,blend:jaw})
  for(const s of [-1,1]) {
    const x=s*8.83,y=-42
    g.oval(head,0x542a22,x*.001,y*.001,f.front(x,y)*.001,.0035,.00175,.0013,8,4)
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
  for(const s of [-1,1]) {
    function mask(u) {
      const t=2*u-1,x=s*f.midX+13.8*t
      const span=max(0,1-t*t)**.73
      const y=-3.4+s*t*(p.feminine?1.57:.84)+s*p.asym*.33
      return {x,span,bottom:y-3.39*span,top:y+(p.age?4.08:5.1)*span}
    }
    g.panel(head,0xcac0b4,16,6,(u,v)=>{
      const {x,span,top,bottom}=mask(u)
      const y=bottom+(top-bottom)*v
      return [x*.001,y*.001,(f.front(x,y)+.77+2.01*span)*.001,
        .93-.275*v*v,v*span]
    },{tile:iris,blend:lids})
    // Lid margins contract with blinks. The surrounding folds are built
    // into the same surface so the iris never protrudes from the cheek.
    for(const high of [false,true]) {
      g.panel(head,skin,16,4,(u,v)=>{
        const {x,span,top,bottom}=mask(u)
        const y=high ? top+v*5.58*span : bottom-(1-v)*5.35*span
        const w=high?1-v:v
        const z=f.front(x,y)-.12+(.97+2.02*span)*w+.756*sin(PI*w)
        const tint=high?.51+.183*sin(v*PI):.83-.22*v
        return [x*.001,y*.001,z*.001,tint,high?w*span:0]
      },{blend:lids})
    }
    g.panel(head,brow,16,1,(u,v)=>{
      const {x,span,top}=mask(u)
      const y=top+span*(v-.53)*(p.feminine?1.54:1.18)
      return [x*.001,y*.001,(f.front(x,y)+1.16+2.19*span)*.001,.48,span]
    },{blend:lids})
    g.panel(head,brow,16,3,(u,v)=>{
      const t=s>0?u:1-u
      const x=s*(13.7+37.8*t)
      const arch=10+6.34*sin(t*PI*.897)+s*.79*p.asym-3*t**5
      const y=arch+(v-.5)*(p.feminine?4.3:6.1)*(1-.872*t*t)*min(1,.38+t*7)
      const z=f.front(x,y)+.91+1.32*sin(PI*v)
      return [x*.001,y*.001,z*.001,.91+.33*v+.52*(1-t)**5]
    },{tile:locks})
  }
}

function smile(g,p,f) {
  const half=(p.feminine?22.5:23.83)+1.62*p.asym
  const smile=p.age?2.16:3.72
  // Dark line of the opening, two bows of the upper lip and a softly
  // rounded lower lip which moves with the jaw while talking.
  for(const part of [-1,0,1]) {
    g.panel(head,part===0?0x4f2524:lips,24,4,(u,v)=>{
      const t=2*u-1,x=half*t
      const mid=-65.6+smile*t*t+.48*t+.34*cos(t*PI*2)
      const a=1-t*t, b=gauss((abs(t)-.254)/.239)
      const y=part===0 ? mid+(v-.5)*a*1.4 : part>0 ?
        mid+(.45+v*(3.25+1.75*b))*a:mid-(.49+5.23*(1-v))*a
      const z=f.front(x,y)+.73+(part===0?2.1:2.22+1.48*sin(v*PI))*a
      const light=part<0?1.129+.18*sin(v*PI):part===0?.73:.685+.097*v
      return [x*.001,y*.001,z*.001,light,part<0?1:part===0?1-v:0]
    },{blend:jaw})
  }
}

function spectacles(g,p,f) {
  const corner=t=>Math.sign(t)*abs(t)**(p.age?.915:.696)
  for(const s of [-1,1]) {
    const loop=[]
    for(let i=0;i<=28;i++) {
      const a=i*tau/28,x=f.midX+22.34*corner(sin(a))
      const y=-.004+(p.age?.0186:.0167)*corner(cos(a))+.0015*sin(a)
      loop.push([s*x*.001,y,.108-.00029*x,.00102+.00027*cos(a)])
    }
    g.cord(head,p.age?0x684930:0x73503b,loop,.0012,5)
    g.cord(head,0xc0ad8e,loop.slice(2,5).map(([x,y,z])=>[x,y,z+.0008]),.0007,4)
    g.cord(head,0x845d39,[[.053*s,.004,.094],[.06*s,.004,.088],[.0746*s,.005,.042],[.076*s,.004,-.007],[.0765*s,-.008,-.021]],.00129,5)
    g.oval(head,0xd3aa6b,s*.055,.004,.093,.0032,.0014,.0032,6,4)
  }
  g.cord(head,0xaa895a,[[-.01,0,.105],[-.006,.003,.107],[0,.004,.109],[.006,.003,.107],[.01,0,.105]],.0012,6)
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

function coiffure(g,p,high) {
  const long=p.cut==='waves'||p.cut==='bob'
  const hat=p.hat, bob=p.cut==='bob'
  const f=complexion(p)
  // Fit the crown to the skull. Vary the hairline from parting to nape
  // and follow the direction of the comb with shallow ridges and strands.
  function point(a,v) {
    const front=max(0,cos(a)), back=max(0,-cos(a))
    const side=sin(a)
    const part=gauss((a-.513)/.081)
    const t=abs(atan2(sin(a),cos(a)))
    const fall=long ? (bob?.122:.207) : .016
    const edge=.062-.041*min(1,t/.91)**2.1-.095*min(1,max(0,t-1.11)/1.21)
      -(fall-.016)*min(1,max(0,t-.86)/1.03)
      +.007*side+.008*p.asym+.004*sin(a*7)
    const top=hat?.125:p.cut==='bun'?.139:.132
    const y=edge+(top-edge)*v
    const highY=y*118/top
    const [w,b,c]=f.section(max(long?18:-78,highY))
    const wave=sin(a*14+v*5.34)+.69*cos(a*27-v*5)
    const curl=(long?.0046:.0021)*wave*(1-v)
    const strength=hat && y>.039?.36:1
    const shape=(.007+curl-.002*part+(long?.009:0))*(1-v**6)*strength
    const x=(w*.001+shape)*side*(1+(long?.089:0)*(1-v))
    const z=(b+c)*.0005+((b-c)*.0005+shape+.002)*(front**.72-back)
      - .018*back*min(1,max(0,-y)*9)-.014*v**3
    return [x,y,z, .73+.082*wave+.118*front+.23*v-.24*part]
  }
  g.panel(head,hair,high?42:12,high?13:5,(u,v)=>point((u-.5)*tau,v),
    {wrap:true,cap:true,tile:locks})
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
  if(!high)return
  if(!hat) {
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
  if(high) {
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
