import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { indexed, vehicleLevels } from './vehicle-geometry.js'
import { enamel, watchSky } from './vehicle-finish.js'
import { makePortrait } from './citizens/portrait.js'
import { addHalo, warmHaloMaterial } from './street.js'
import { bladeAngle } from './windscreen.js'

// Line 22 runs towards +Z. All exterior fixtures follow the original
// clearance gauge, including the 5.7 metre overhead contact.
const { PI,cos,sin }=Math
const { lerp,smoothstep }=T.MathUtils
const sides=[-1,1]
const rubber=0x141920,steel=0x919493,ivory=0xf6e6c1,red=0xc4212a
const rail=0x91703f,apron=0x86232b,frame=0x312f30,ceiling=0xcdc0a3
const doors=[-5.4,0,5.4]
const bays=[-6.12,-4.68,-3.36,-2.04,-.72,.72,2.04,3.36,4.68,6.12]
const bow=[[0,6.95],[.339,6.932],[.621,6.882],[.868,6.78],[1.046,6.647],[1.167,6.477],[1.228,6.303],[1.24,6.12]]
const outline=[...bow.slice(1).reverse().map(([x,z])=>[-x,z]),...bow]
const roofSlant=y=>Math.max(0,y-1.47)*.018
const nose=(i,y,s,lift=0)=>{
  const [x,z]=outline[i],inset=roofSlant(y)
  return [x*(1-inset*.8),y,s*(z-inset*2.9+lift)]
}

// Each finish becomes a single buffer. The smaller shell casts the
// shadow, while seats, trim, passengers and light fittings receive it.
class Coach {
  parts=[]
  rider=-1
  joint=0
  add(g,tint,x=0,y=0,z=0){
    for(const a of Object.keys(g.attributes)){
      if(!['color','normal','position'].includes(a))g.deleteAttribute(a)
    }
    if(tint!==null){
      const rgb=new Float32Array(g.attributes.position.count*3)
      const color=new T.Color(tint)
      for(let i=0;i<rgb.length;i+=3)color.toArray(rgb,i)
      g.setAttribute('color',new T.BufferAttribute(rgb,3))
    }
    if(this.rider>=0){
      const weights=new Float32Array(g.attributes.position.count*2)
      for(let i=0;i<weights.length;i+=2){
        weights[i]=this.rider
        weights[i+1]=this.joint
      }
      g.setAttribute('uv',new T.BufferAttribute(weights,2))
    }
    this.parts.push(indexed(g.translate(x,y,z)))
  }
  box(tint,x,y,z,w,h,d,r=0,tilt=0) {
    const g=r?new RoundedBoxGeometry(w,h,d,1,r):new T.BoxGeometry(w,h,d)
    this.add(tilt?g.rotateX(tilt):g,tint,x,y,z)
  }
  disc(tint,x,y,z,r,length,alongZ=false,n=18) {
    const g=new T.CylinderGeometry(r,r,length,n)
    this.add(alongZ?g.rotateX(PI/2):g.rotateZ(PI/2),tint,x,y,z)
  }
  oval(tint,x,y,z,w,h,d,meridians=9,parallels=5) {
    this.add(new T.SphereGeometry(1,meridians,parallels).scale(w,h,d),tint,x,y,z)
  }
  rod(tint,a,b,r=.014,n=6) {
    const v=new T.Vector3(...a),end=new T.Vector3(...b)
    const delta=end.clone().sub(v)
    const g=new T.CylinderGeometry(r,r,delta.length(),n,1,true)
    v.lerp(end,.5)
    g.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),delta.normalize()))
    this.add(g,tint,v.x,v.y,v.z)
  }
  quad(tint,a,b,c,d,top=tint){
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute([...a,...b,...c,...d],3))
    g.setIndex([0,1,2,0,2,3])
    g.computeVertexNormals()
    this.add(g,tint)
    const shade=new T.Color(top),rgb=g.attributes.color
    for(const i of [2,3])rgb.setXYZ(i,shade.r,shade.g,shade.b)
  }
  join(tint,a,b,top=tint){
    for(let i=1;i<a.length;i++)this.quad(tint,a[i-1],a[i],b[i],b[i-1],top)
  }
  finish(){
    return mergeGeometries(this.parts)
  }
  attach(parent,material,name,cast=false){
    const mesh=new T.Mesh(this.finish(),material)
    mesh.castShadow=cast
    mesh.receiveShadow=!material.transparent
    mesh.name=name
    parent.add(mesh)
    return mesh
  }
}

// The lower skirts stop at each entry. Genuine gaps in the skin make it
// possible to see through the split windscreens and out the other side.
function bodyShell(body,trim,glass,saloon){
  const sections=[
    [.334,.954,rubber],[.451,.989,apron],[.504,.998,ivory],[.595,1,0x971925],
    [1.029,1,red],[1.292,1,ivory],[1.481,1,null],[2.637,.982,ivory],
    [2.78,.979,red],[2.834,.976,0x91887c],[2.957,.961,0xb7b2a7],
    [3.066,.925,0xcecabe],[3.14,.86]
  ]
  const cross=(s,[h,f])=>outline.map(([x,z])=>[x*f,h,s*(z-(1-f)*3.2)])
  for(let i=1;i<sections.length;i++){
    const [y0,f0,ink]=sections[i-1],[y1,f1]=sections[i]
    if(ink===null)continue
    for(const s of sides){
      const tint=y0===.595?red:ink
      body.join(ink,cross(s,sections[i-1]),cross(s,sections[i]),tint)
      const point=(z,y,f)=>[1.24*s*f,y,z-(1-f)*3.2*Math.sign(z)]
      const spans=s>0&&y0<1.48?[[-4.68,-.72],[.72,4.68]]:[[-6.12,6.12]]
      for(const [a,b] of spans){
        body.quad(ink,point(a,y0,f0),point(b,y0,f0),point(b,y1,f1),point(a,y1,f1),tint)
      }
    }
  }
  body.box(0xb9b5b1,0,3.044,0,2.158,.183,12.05,.08)
  body.box(rubber,0,.492,0,1.853,.302,12.76)
  saloon.box(0x473b32,-.152,.794,0,2.095,.079,12.447)
  saloon.box(ceiling,0,2.782,0,2.375,.119,12.426)
  for(const s of sides){
    // Bridge the rounded end of the ceiling and seal the triangular prow.
    for(let i=1;i<outline.length;i++){
      const cap=(u,y)=>nose(u,y,s)
      const a=cap(i-1,2.715),b=cap(i,2.715)
      saloon.quad(ceiling,a,b,[b[0],b[1],5.92*s],[a[0],a[1],5.92*s])
      const c=cap(i-1,1.465),d=cap(i,1.465)
      body.quad(frame,c,d,[d[0],d[1],6.1*s],[c[0],c[1],6.1*s])
      const e=cross(s,sections.at(-1))
      body.quad(0xccc6b9,e[i-1],e[i],[e[i][0],3.14,5.61*s],[e[i-1][0],3.14,5.61*s])
    }
    for(let i=1;i<bays.length;i++){
      const a=bays[i-1],b=bays[i],z=(a+b)/2
      if(s>0&&doors.includes(z))continue
      const pane=(k,y,d=.0)=>[s*(1.24-roofSlant(y)+d),y,k]
      const strip=(target,tint,l,r,y,h,lift=0,top=tint)=>{
        target.quad(tint,pane(l,y,lift),pane(r,y,lift),pane(r,h,lift),pane(l,h,lift),top)
      }
      for(const p of [a,b]){
        const edge=p===a?p+.046:p-.046
        strip(body,ivory,p,edge,1.477,2.641)
        strip(trim,rubber,edge,edge+(p===a?.041:-.041),1.481,2.644,.008)
      }
      for(const y of [1.48,2.576])strip(trim,rubber,a+.042,b-.042,y,y+.063,.009)
      strip(glass,0x162433,a+.081,b-.081,1.54,2.578,.005,0x456473)
      strip(trim,steel,a+.059,b-.058,2.262,2.292,.017)
      strip(trim,steel,z-.012,z+.012,2.284,2.579,.015)
      strip(trim,0x645346,a+.059,b-.059,1.494,1.514,.017)
      trim.box(steel,s*1.237,2.314,z+.093,.042,.026,.13)
      trim.box(0x46363a,s*1.247,1.315,z,.018,.018,b-a)
      trim.box(0xe4c889,s*1.248,.573,z,.022,.021,b-a)
      if(Math.abs(z)>4.65||Math.abs(z)<.08)trim.box(0xec7b1d,s*1.254,.739,z,.036,.076,.133)
    }
    for(let i=0;i<11;i++)trim.box(0x772029,s*1.246,.796+.035*i,-2.62,.022,.015,1.196)
    for(const z of [-3.299,-1.941])trim.box(apron,s*1.248,.974,z,.015,.496,.014)
    // The front and rear each have a curved, split windscreen.
    const edge=outline.length-1
    for(let i=1;i<=edge;i++){
      const slice=(target,colour,y,h,top=colour,lift=0)=>{
        target.quad(colour,nose(i-1,y,s,lift),nose(i,y,s,lift),nose(i,h,s,lift),nose(i-1,h,s,lift),top)
      }
      if(i===1||i===edge){
        slice(body,ivory,1.461,2.656)
        continue
      }
      slice(trim,rubber,1.464,1.539,rubber,.008)
      slice(trim,rubber,2.589,2.646,rubber,.008)
      slice(glass,0x152635,1.531,2.593,0x365568,.004)
      if([2,4,8,12,14].includes(i))trim.rod(rubber,nose(i-1,1.476,s,.006),nose(i-1,2.639,s,.006),i===8?.019:.028)
      if(i===edge-1)trim.rod(rubber,nose(i,1.476,s,.006),nose(i,2.639,s,.006),.028)
    }
  }
}

function boardingSteps(cabin){
  for(const z of doors){
    for(const s of sides){
      cabin.box(frame,1.069,.64,z+s*.698,.344,.497,.081)
      cabin.rod(rail,[.898,.843,z+s*.664],[.898,2.697,z+s*.664],.024)
      cabin.rod(steel,[.898,1.779,z+s*.673],[1.153,1.779,z+s*.673],.016)
    }
    for(let k=0;k<3;k++){
      const x=1.168-.131*k,y=.442+.184*k
      cabin.box(frame,x,y,z,.139,.191,1.338)
      cabin.box(0xd6ac58,x+.061,y+.087,z,.024,.021,1.348)
    }
    cabin.box(steel,1.211,2.602,z,.081,.152,1.428)
  }
}

// Two linked pairs of folding leaves at each of the three entries. Their
// hinges always move inboard of the collision box. Use one instance buffer
// for the panels and one for the clear panes.
function foldingDoors(parent,paint,glazing){
  const panel=new Coach(),pane=new Coach()
  panel.box(red,0,.906,0,.038,.746,.343)
  panel.box(ivory,0,1.302,0,.039,.127,.343)
  panel.box(ivory,0,.553,0,.04,.088,.343)
  panel.box(rubber,0,.485,0,.039,.063,.346)
  panel.box(ivory,0,2.537,0,.043,.194,.343)
  for(const s of sides){
    panel.box(ivory,0,1.889,s*.142,.044,1.134,.063)
    panel.box(rubber,0,1.889,s*.108,.051,1.136,.024)
    panel.box(rubber,0,1.553,s*.171,.048,2.129,.016)
    panel.box(rubber,0,1.89+s*.55,0,.052,.045,.243)
    panel.box(steel,.026,1.225,s*.071,.009,.038,.026)
  }
  pane.quad(0x162434,[.002,1.361,-.103],[.002,1.361,.103],[.002,2.433,.103],[.002,2.433,-.103],0x526977)
  function copies(template,mat,name){
    const mesh=new T.InstancedMesh(template.finish(),mat,12)
    mesh.boundingSphere=new T.Sphere(new T.Vector3(1,1.52,0),6.32)
    mesh.instanceMatrix.setUsage(T.DynamicDrawUsage)
    mesh.receiveShadow=true
    mesh.name=name
    parent.add(mesh)
    return mesh
  }
  const leaves=copies(panel,paint,'Folding tram doors')
  const glass=copies(pane,glazing,'Door windows')
  const unit=new T.Object3D()
  let previous
  function move(dwell){
    const open=smoothstep(dwell,1,1.96)*(1-smoothstep(dwell,8.64,9.71))
    if(open===previous)return
    previous=open
    const a=1.259*open
    let i=0
    for(const z of doors)for(const dir of sides)for(const link of [0,1]){
      unit.position.set(1.243-.178*sin(a),0,z+dir*(.707-(.5+link)*.352*cos(a)))
      unit.rotation.y=dir*a*(1-2*link)
      unit.updateMatrix()
      leaves.setMatrixAt(i,unit.matrix)
      glass.setMatrixAt(i++,unit.matrix)
    }
    leaves.instanceMatrix.needsUpdate=glass.instanceMatrix.needsUpdate=true
  }
  move(10)
  return move
}

// The driver and riders borrow the same heads and clothing dyes as the
// street crowd. The Unity bake can keep complete seated riders in a skin.
function carriage(cabin,light,riders){
  boardingSteps(cabin)
  function person(style,x,y,z,yaw,jacket,standing=false,driver=false,slot=-1){
    const model=slot<0?cabin:riders
    model.rider=slot
    const face=makePortrait(style,false)
    model.joint=1
    model.add(face.geometry.rotateY(yaw),null,x,y,z)
    const skin=0xbc8564
    model.joint=-1
    model.oval(skin,x,y-.107,z,.056,.073,.06)
    model.joint=0
    model.oval(jacket,x,y-.353,z-.017,.208,.282,.127)
    for(const s of sides){
      model.rod(0xebe0cb,[x+s*.077,y-.139,z+.041],[x,y-.233,z+.096],.019)
      const reach=standing&&s>0
      const elbow=[x+s*.211,y-(reach?.038:.409),z+.066]
      const hand=reach?[x+.181,2.411,z+.165]:[x+s*.133,y-(driver?.502:.549),z+(driver?.413:.224)]
      model.rod(jacket,[x+s*.146,y-.212,z],elbow,.069)
      model.joint=s*x<0?2:0
      model.rod(jacket,elbow,hand,.055)
      model.oval(skin,...hand,.041,.046,.048)
      model.joint=0
    }
    if(standing){
      for(const s of sides)cabin.rod(0x343b45,[x+s*.088,y-.571,z],[x+s*.123,.851,z],.085)
    }
    if(!riders||standing||driver)return

    // The upper body in the original window model ends above the cushion.
    // Seat the existing riders and keep their lower bodies in the fixed
    // region of the same skin, including the five with static upper bodies.
    const trousers=[0x343331,0x42444c,0x3e4648,0x4a4539][(slot<0?style:slot)%4]
    riders.rider=slot<0?4:slot
    riders.joint=3
    riders.oval(trousers,x,1.364,z-.017,.171,.113,.118,7,4)
    for(const s of sides){
      const k=x+s*.094
      // The door-side floor stops at x=.8955. Angle both ankles slightly
      // towards the aisle, keeping the knee under the original sleeve.
      const ankle=x>0?Math.min(.852,k-.019):k
      riders.oval(trousers,k,1.314,z+.112,.078,.070,.175,7,4)
      riders.rod(trousers,[k,1.311,z+.225],[ankle,.924,z+.279],.065,7)
      riders.oval(trousers,k,1.286,z+.226,.069,.086,.073,7,4)
      riders.oval(0x2f2b27,ankle,.8945,z+.343,.063,.061,.125,8,4)
    }
    riders.rider=-1
  }
  for(const s of sides){
    const x=s*.834
    cabin.rod(rail,[s*.573,2.411,-5.496],[s*.573,2.411,4.987],.021)
    for(const z of [-5.496,-3.381,-1.521,.86,2.88,4.987]){
      cabin.rod(rail,[s*.573,2.411,z],[s*.573,2.726,z],.018)
      cabin.rod(rail,[s*.628,1.42,z],[s*.575,2.411,z],.021)
    }
    for(let i=0;i<11;i++){
      const z=-5.006+i*.922
      cabin.rod(0x885230,[s*.573,2.402,z],[s*.573,2.311,z],.013)
      const grip=new T.TorusGeometry(.056,.009,4,9).rotateY(PI/2)
      cabin.add(grip,0xe4c492,s*.573,2.266,z)
    }
    for(const z of [-5.03,-4.208,-3.414,-2.62,-1.826,-1.032,-.238,.556,1.35,2.144,2.938,3.732,4.526]){
      if(s>0&&doors.some(center=>Math.abs(center-z)<.91))continue
      cabin.box(0x87372b,x,1.231,z,.443,.063,.425)
      cabin.box(0xb04831,x,1.46,z-.189,.446,.483,.067,0,-.116)
      cabin.box(0xcc6144,x,1.691,z-.219,.444,.045,.089)
      cabin.rod(steel,[x,.836,z],[x,1.199,z],.042)
    }
    for(let i=-2;i<=2;i++){
      const z=i*2.35
      cabin.box(0xa18562,s*.612,2.719,z,.258,.081,1.494)
      light.box(0xffe6ae,s*.612,2.669,z,.193,.036,1.429)
    }
  }
  for(const [style,s,z,yaw,coat,slot=-1] of [
    [6,-1,-4.208,-.213,0x85563f,0],[3,1,-3.414,.102,0x9c4844,1],
    [2,-1,-2.62,.39,0x404963],[1,1,-1.826,-.561,0x8e5732],
    [6,-1,-.238,.111,0x3f584b],[8,1,1.35,.245,0x475159],
    [3,-1,2.144,-.387,0x995944],[2,1,2.938,-.176,0x52565f,2],
    [1,-1,4.526,.427,0x876037,3]
  ])person(style,s*.834,1.963,z,yaw,coat,false,false,riders?slot:-1)
  person(8,.392,2.352,-.772,-.359,0x856448,true)
  // Cab divider, driver's seat and mechanical controller.
  cabin.box(0x573928,-.327,1.473,5.193,1.634,1.252,.057)
  cabin.box(0x372c28,.314,1.682,5.485,.541,.829,.127,.046,-.124)
  cabin.box(0x434a46,.061,1.459,6.259,1.692,.319,.364,.041)
  cabin.box(0x282c2d,.056,1.615,6.284,1.659,.057,.342)
  for(let i=-4;i<=4;i++)cabin.disc(i%3?steel:apron,i*.135,1.648,6.138,.025,.035,true,9)
  cabin.rod(steel,[.487,1.611,6.203],[.461,1.753,6.119],.012)
  cabin.oval(rubber,.461,1.753,6.119,.032,.031,.034)
  person(0,.302,2.237,5.733,.043,0x273b4a,false,true)
}

function fixtures(trim,light){
  for(const center of [-3.35,3.35]){
    trim.box(0x282728,0,.32,center,1.52,.38,2.35)
    for(const s of sides)for(const z of [center-.76,center+.76]){
      trim.disc(0x252326,.718*s,.332,z,.332,.152)
      trim.disc(0x6a6661,.803*s,.332,z,.226,.06,false,14)
      trim.disc(0x343237,.843*s,.332,z,.099,.063,false,10)
      trim.rod(0x5b5754,[s*.872,.318,z],[s*.929,.293,center],.071)
    }
  }
  for(const s of sides){
    // Fluted headlamps, cast surrounds and rear marker lamps.
    trim.disc(rubber,s*.526,1.029,6.912,.154,.087,true,24)
    trim.disc(steel,s*.526,1.029,6.968,.133,.066,true,24)
    trim.disc(rubber,s*.526,1.029,7.004,.116,.017,true,24)
    light.disc(0xffeac3,s*.526,1.029,7.015,.104,.018,true,24)
    for(let i=-4;i<=4;i++){
      const x=i*.021,h=Math.sqrt(.103**2-x*x)
      trim.box(0xefd5a8,s*.526+x,1.029,7.025,.003,h*2,.002)
    }
    trim.box(0x5c423b,.866*s,1.222,6.788,.161,.091,.092,.03)
    light.box(0xf97518,.866*s,1.222,6.831,.121,.055,.029)
    trim.box(frame,.718*s,.918,-6.84,.216,.174,.107,.041)
    light.box(0xcf201a,.718*s,.918,-6.898,.171,.124,.021)
    trim.rod(rubber,[s*1.14,2.59,6.439],[s*1.484,2.323,6.546],.021)
    trim.box(rubber,s*1.486,2.189,6.55,.18,.334,.094,.035)
    trim.box(0x7d8b8d,s*1.486,2.189,6.6,.128,.26,.014)
    trim.box(rubber,0,.52,s*6.92,1.57,.156,.195,.067)
    trim.box(0x403f3d,0,.44,s*7.033,.22,.21,.367,.044)
    trim.box(rubber,0,.446,s*7.213,.154,.129,.024)
  }
  trim.box(ivory,0,2.833,6.749,1.568,.433,.409,.069)
  trim.box(frame,0,2.837,6.944,1.452,.319,.043,.018)
  trim.disc(ivory,0,.926,6.959,.109,.032,true)
  trim.disc(apron,0,.926,6.983,.081,.021,true)
  trim.rod(ivory,[-.061,.898,7.002],[.062,.951,7.002])
  for(const z of [-4.39,-1.47,1.47,4.39]){
    trim.box(0x686661,0,3.19,z,1.04,.178,1.45,.058)
    for(let i=-5;i<6;i++)trim.box(0x96948f,0,3.292,z+i*.106,.946,.044,.036)
  }
  for(const s of sides){
    trim.rod(0x3e3938,[s*.699,3.18,-4.42],[s*.699,3.18,4.42],.031)
    trim.box(rubber,s*.473,3.279,3,.14,.319,.14)
    trim.box(0x413837,s*.473,3.396,3,.111,.095,.786)
  }
}

function collector(trim,lightweight=false){
  for(const s of sides){
    const x=s*.473
    for(const end of sides){
      const elbow=[x,4.533,3+end*1.04]
      trim.rod(0x393133,[x,3.421,3+end*.36],elbow,.039,5)
      trim.rod(0x463738,elbow,[x,5.66,3+end*.094],.029,5)
      if(!lightweight){
        trim.rod(0x3e3836,elbow,[-x,4.533,3+end*1.04],.019)
        trim.disc(0x6a5142,...elbow,.066,.088,false,10)
      }
    }
    trim.rod(rubber,[s*.89,5.679,3],[s*1.084,5.516,3],.019)
  }
  trim.box(0x403b38,0,5.669,3,1.8,.048,.246)
}

// One sheet covers every sign. Pale enamel text stays legible at night
// under the strip lamp behind the scrolling destination blind.
function signs(){
  const c=document.createElement('canvas')
  c.width=1024
  c.height=512
  const p=c.getContext('2d')
  const rect=(t,x,y,w,h)=>{p.fillStyle=t;p.fillRect(x,y,w,h)}
  const type=(text,x,y,w,h,col)=>{
    p.font='bold '+h+'px Arial, sans-serif'
    p.textAlign='center'
    p.textBaseline='middle'
    p.fillStyle=col
    p.fillText(text,x,y,w)
  }
  rect('#262622',0,0,1024,512)
  const lit='#ffe4a8'
  type('22',129,107,197,158,lit)
  rect('#7e755e',251,26,4,148)
  type('BÍLÁ HORA',633,110,692,123,lit)
  rect('#a81e21',0,202,512,180)
  type('7246',256,299,456,153,'#f8eaca')
  rect('#f8ebcd',513,202,511,296)
  type('22',770,364,412,257,'#a91e24')
  rect('#af2124',0,382,512,124)
  type('P R A H A',256,451,443,77,'#f9ebce')
  const pieces=[]
  function sign(x,y,z,w,h,angle,x0,y0,x1,y1){
    const g=new T.PlaneGeometry(w,h)
    const uv=g.attributes.uv
    for(let i=0;i<4;i++)uv.setXY(i,lerp(x0,x1,uv.getX(i))/1024,1-lerp(y1,y0,uv.getY(i))/512)
    pieces.push(g.rotateY(angle).translate(x,y,z))
  }
  sign(0,2.836,6.968,1.399,.286,0,1,1,1023,199)
  sign(0,1.166,6.963,.391,.137,0,1,203,510,379)
  sign(0,1.158,-6.966,.391,.137,PI,1,203,510,379)
  sign(0,2.388,-6.929,.511,.285,PI,516,205,1021,495)
  for(const s of sides){
    sign(1.256*s,2.426,4.027,1.139,.231,s*PI/2,1,1,1023,199)
    sign(1.246*s,1.156,4.027,.387,.135,s*PI/2,1,203,510,379)
    sign(1.249*s,.942,4.027,.462,.119,s*PI/2,1,383,510,502)
  }
  const map=new T.CanvasTexture(c)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  const mesh=new T.Mesh(mergeGeometries(pieces),new T.MeshBasicMaterial({map}))
  mesh.name='Route and fleet numbers'
  return mesh
}

// Follow the curved nose instead of swinging the blades through the glass.
function wipers(parent,material){
  const vertices=[],tri=[]
  function strip(s,start,end,width,lift){
    for(let i=0;i<=10;i++){
      const n=vertices.length
      if(i)tri.push(n-2,n-1,n,n,n-1,n+1)
      for(const edge of sides)vertices.push([s,lerp(start,end,i/10),width*edge,lift])
    }
  }
  for(const s of sides){
    strip(s,0,.603,.009,.041)
    strip(s,.296,.984,.014,.025)
  }
  const geometry=new T.BufferGeometry()
  const position=new T.BufferAttribute(new Float32Array(vertices.length*3),3)
  position.setUsage(T.DynamicDrawUsage)
  geometry.setAttribute('position',position)
  const normal=new T.Float32BufferAttribute(vertices.flatMap(()=>[0,.045,1]),3)
  geometry.setAttribute('normal',normal)
  geometry.setAttribute('color',new T.Float32BufferAttribute(vertices.flatMap(()=>[.01,.012,.014]),3))
  geometry.setIndex(tri)
  geometry.boundingSphere=new T.Sphere(new T.Vector3(0,2,6.8),1.2)
  const mesh=new T.Mesh(geometry,material)
  mesh.name='Cab wipers'
  parent.add(mesh)
  let previous
  function move(a){
    if(previous===a)return
    previous=a
    const c=cos(a),s=sin(a)
    for(const [i,[side,r,w,h]] of vertices.entries()){
      const x=side*(.481+r*s+w*c),y=1.521+r*c-w*s
      const u=Math.abs(x)/(1-roofSlant(y)*.8)
      const j=bow.findIndex(row=>row[0]>u)
      const [x0,z0]=bow[j-1],[x1,z1]=bow[j]
      position.setXYZ(i,x,y,lerp(z0,z1,(u-x0)/(x1-x0))-2.9*roofSlant(y)+h)
    }
    position.needsUpdate=true
  }
  move(.426)
  return move
}

function distantTram(){
  const simple=new Coach()
  const points=outline.filter((_,i)=>i%2===0||i===7)
  const sections=[
    [.334,.954,rubber],[.48,.994,ivory],[.59,1,red],[1.304,1,ivory],
    [1.476,1,0x24313b],[2.637,.982,ivory],[2.79,.98,red],
    [2.83,.976,0x998e82],[3.14,.86]
  ]
  for(const s of sides){
    function ring([y,f]){return points.map(([x,z])=>[x*f,y,s*(z-(1-f)*3.2)])}
    for(let i=1;i<sections.length;i++){
      const [y0,f0,ink]=sections[i-1],[y1,f1]=sections[i]
      const tint=y0===1.476?0x71899a:ink
      simple.join(ink,ring(sections[i-1]),ring(sections[i]),tint)
      simple.quad(ink,[1.24*f0*s,y0,-6.12],[1.24*f0*s,y0,6.12],
        [1.24*f1*s,y1,6.12],[1.24*f1*s,y1,-6.12],tint)
    }
    for(const z of bays)simple.box(ivory,1.234*s,2.072,z,.042,1.189,.127)
    for(const z of [-3.35,3.35])simple.box(rubber,s*.725,.276,z,.275,.522,2.236)
    simple.box(rubber,0,.52,s*6.92,1.57,.156,.195)
    simple.box(rubber,s*.444,2.058,s*6.945,.042,1.128,.074)
  }
  for(const z of doors)for(const d of sides)simple.box(ivory,1.253,1.546,z+d*.359,.034,2.125,.079)
  simple.box(0xb9b5b1,0,3.042,0,2.13,.207,12.41)
  simple.box(ivory,0,2.833,6.749,1.568,.433,.409)
  simple.box(0x5d5c56,0,3.229,3,.947,.344,.791)
  simple.box(rubber,0,2.051,6.961,.063,1.155,.06)
  collector(simple,true)
  const mesh=new T.Mesh(simple.finish(),new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide}))
  mesh.castShadow=mesh.receiveShadow=true
  return mesh
}

export function line22({splitInterior=false,splitPassengers=false}={}){
  const full=new T.Group()
  const tram=vehicleLevels(full,distantTram(),42)
  tram.name='Line 22 · Bílá Hora'
  const body=new Coach(),trim=new Coach(),glass=new Coach(),cabin=new Coach(),light=new Coach()
  const saloon=splitInterior?new Coach():body
  const riders=splitPassengers?new Coach():null
  bodyShell(body,trim,glass,saloon)
  fixtures(trim,light)
  collector(trim)
  carriage(cabin,light,riders)
  const paint=enamel('paint',{roughness:.36,metalness:.113})
  const glazing=enamel('glass',{roughness:.18,opacity:.414})
  const inside=new T.MeshLambertMaterial({side:T.DoubleSide,vertexColors:true})
  inside.onBeforeCompile=shader=>{
    shader.fragmentShader=shader.fragmentShader.replace('#include <emissivemap_fragment>',
      'totalEmissiveRadiance*=vColor.rgb;')
  }
  const lamps=new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide})
  const glow=warmHaloMaterial(.49)
  let rain=false,lastTime=0
  watchSky(lamps,(index,quality)=>{
    rain=index===2
    moveBlades(.426+(rain?.642*bladeAngle(.773*lastTime+.489):0))
    const brightness=[1.29,1.67,2.12][index]
    lamps.color.setRGB(brightness,brightness*.952,brightness*.902)
    glow.opacity=[.31,.53,.74][index]
    const warmth=[.32,.56,1.06][index]
    inside.emissive.setRGB(warmth,warmth*.671,warmth*.361)
    tram.levels[1].distance=quality==='low'?26:quality==='medium'?34:42
  })
  body.attach(full,paint,'Ivory and red body',true)
  if(splitInterior)saloon.attach(full,paint,'Saloon floor and ceiling',true)
  trim.attach(full,paint,'Running gear')
  glass.attach(full,glazing,'Saloon windows')
  cabin.attach(full,inside,'Driver and passengers')
  if(riders)riders.attach(full,inside,'Seated riders')
  light.attach(tram,lamps,'Headlamps and interior lights')
  for(const x of [-.526,.526])addHalo(tram,glow,x,1.029,7.067,1.32)
  tram.add(signs())
  const moveDoors=foldingDoors(full,paint,glazing)
  const moveBlades=wipers(full,paint)
  function animate(time,dwell){
    lastTime=time
    moveDoors(dwell)
    moveBlades(.426+(rain?.642*bladeAngle(.773*time+.489):0))
  }
  return {tram,animate}
}
