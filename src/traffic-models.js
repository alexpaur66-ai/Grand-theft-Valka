import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { contactTexture, indexed, vehicleLevels } from './vehicle-geometry.js'
import { fleetDistance } from './fleet-distance.js'
import { enamel, watchSky } from './vehicle-finish.js'
import { makePortrait } from './citizens/portrait.js'

const { PI, sin, cos, abs }=Math
const { lerp }=T.MathUtils
const sides=[-1,1]
const black=0x171b1f, chrome=0xc9c9bf, amber=0xff8918, cream=0xf5ebca
const axle=1.362, tire=.308

// These vehicles face +Z in model space. Artwork and plates are specific
// to the car, while the tyres, finishes and contact shadow are shared.
const fleet=[
  ['taxi',0xf3ab2c,'6AT 2482'],
  ['van',0x327383,'2AR 1377','PEKÁRNA'],
  ['hatch',0xb23b2b,'4AB 9206'],
  ['estate',0x406149,'5AH 3881'],
  ['van',0x963c28,'7AJ 1625','KVĚTINY'],
  ['taxi',0xffd969,'2AT 5341'],
  ['saloon',0x3e536b,'3AP 8127'],
  ['hatch',0x9ebfb9,'6AC 1473']
]

// Batch fixed details into a single draw per vehicle. Quad corners are
// ordered bottom left, bottom right, top right, top left.
function assembly(){
  const pieces=[],positions=[],colors=[]
  function part(geometry,color,at){
    const g=indexed(geometry)
    g.deleteAttribute('uv')
    const data=new Float32Array(g.attributes.position.count*3)
    const rgb=new T.Color(color)
    for(let i=0;i<data.length;i+=3)rgb.toArray(data,i)
    g.setAttribute('color',new T.BufferAttribute(data,3))
    pieces.push(g.translate(...at))
  }
  function box(color,at,size,r=0,tilt=0){
    const g=r?new RoundedBoxGeometry(...size,1,r):new T.BoxGeometry(...size)
    part(g.rotateX(tilt),color,at)
  }
  function rod(color,a,b,r=.012){
    const start=new T.Vector3(...a),end=new T.Vector3(...b)
    const g=new T.CylinderGeometry(r,r,start.distanceTo(end),5,1,true)
    const dir=end.clone().sub(start).normalize()
    g.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),dir))
    part(g,color,start.lerp(end,.5).toArray())
  }
  function disc(color,at,r,d,alongZ=true,n=18){
    const g=new T.CylinderGeometry(r,r,d,n)
    part(alongZ?g.rotateX(PI/2):g.rotateZ(PI/2),color,at)
  }
  function oval(color,at,size){
    part(new T.SphereGeometry(1,9,6).scale(...size),color,at)
  }
  function quad(low,a,b,c,d,high=low){
    positions.push(...a,...b,...c,...a,...c,...d)
    const l=new T.Color(low).toArray(),h=new T.Color(high).toArray()
    colors.push(...l,...l,...h,...l,...h,...h)
  }
  function loft(rows,paint){
    const xyz=[],index=[],tint=[]
    const n=paint.length
    const rgb=paint.map(c=>new T.Color(c).toArray())
    for(const [i,row] of rows.entries())for(let j=0;j<n;j++){
      xyz.push(...row[j])
      tint.push(...rgb[j])
      const a=i*n+j
      if(i&&j)index.push(a-n-1,a-1,a,a,a-n,a-n-1)
    }
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(xyz,3))
    g.setAttribute('color',new T.Float32BufferAttribute(tint,3))
    g.setIndex(index)
    g.computeVertexNormals()
    pieces.push(g)
  }
  function finish(){
    if(positions.length){
      const g=new T.BufferGeometry()
      g.setAttribute('position',new T.Float32BufferAttribute(positions,3))
      g.setAttribute('color',new T.Float32BufferAttribute(colors,3))
      g.computeVertexNormals()
      pieces.push(indexed(g))
    }
    return mergeGeometries(pieces)
  }
  return {box,rod,disc,oval,quad,loft,finish}
}

function wheelGeometry(){
  const {disc,rod,loft,finish}=assembly()
  const profile=[[-.089,.188],[-.095,.256],[-.084,.296],[-.061,tire],[.067,tire],[.088,.286],[.099,.244],
    [.099,.206],[.095,.188],[.104,.181],[.107,.159],[.089,.145],[.095,.107],[.112,.078]]
  const rubber=0x333333
  const colours=[black,black,rubber,rubber,rubber,rubber,0x3e3d3b,rubber,black,chrome,0x7d817f,black,0x51585a,chrome]
  const rows=[]
  for(let i=0;i<=20;i++){
    const a=PI*i/10
    rows.push(profile.map(([x,r])=>[x,r*cos(a),r*sin(a)]))
  }
  loft(rows,colours)
  for(let i=0;i<6;i++) {
    const a=PI*i/3
    rod(0x979994,[.112,.071*cos(a),.071*sin(a)],[.105,.166*cos(a),.166*sin(a)],.011)
  }
  disc(0x9ea19b,[.112,0,0],.084,.019,false,14)
  disc(black,[.123,0,0],.057,.008,false,12)
  disc(chrome,[.128,0,0],.043,.009,false,12)
  return finish()
}

// One small sheet supplies plates, roof signs, door graphics and cab stripes.
function graphics(plate,company){
  const c=document.createElement('canvas')
  c.width=512
  c.height=512
  const p=c.getContext('2d')
  p.textAlign='center'
  function rect(color,x,y,w,h){p.fillStyle=color;p.fillRect(x,y,w,h)}
  function line(color,text,y,font,w=492){
    p.fillStyle=color
    p.font=font
    p.fillText(text,256,y,w)
  }
  rect('#262626',0,0,512,128)
  rect('#f4f2dc',6,6,500,116)
  p.fillStyle='#191920'
  p.font='bold 94px sans-serif'
  p.fillText(plate,256,99,438)
  for(const x of [18,494]){
    p.beginPath()
    p.arc(x,64,5,0,PI*2)
    p.fill()
  }
  rect('#ffdb52',0,128,512,149)
  line('#111419','T A X I',246,'bold 124px sans-serif',455)
  rect('#fff0bc',0,277,512,48)
  for(let i=0;i<16;i++)rect('#221f1a',i*32,277+(i%2)*24,32,24)
  if(company){
    const ink=company==='PEKÁRNA'?'#21535f':'#9d3629'
    rect(ink,0,326,512,186)
    rect('#f7eaca',6,332,500,174)
    rect(ink,11,337,490,164)
    rect('#f7eaca',14,340,484,158)
    line(ink,company,430,'bold 88px serif',452)
    line(ink,'•  U   M O S T U  •',481,'bold 38px serif')
  }
  const map=new T.CanvasTexture(c)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  const pieces=[]
  function sign(y0,y1,at,w,h,yaw,tilt=0){
    const g=new T.PlaneGeometry(w,h)
    const uv=g.attributes.uv
    for(let i=0;i<4;i++)uv.setY(i,1-lerp(y1,y0,uv.getY(i))/512)
    pieces.push(g.rotateX(tilt).rotateY(yaw).translate(...at))
  }
  function finish(){
    const ink=new T.MeshBasicMaterial({map,toneMapped:false})
    watchSky(ink,index=>ink.color.setHex([0xfff9f1,0xd4c0aa,0x9398a6][index]))
    return new T.Mesh(mergeGeometries(pieces),ink)
  }
  return {sign,finish}
}

function shell(body,trim,paint,height,end,span){
  const {quad,loft}=body
  const {box,rod}=trim
  const radius=.372
  const rows=[]
  for(const s of sides){
    const z=s*axle
    rows.push([s<0?-end:.025,.172],[s<0?-end+.063:.49,.172],[s<0?-end+.21:.877,.172],[z-radius,.172])
    for(let i=0;i<=14;i++){
      const a=i*PI/14
      rows.push([z-radius*cos(a),tire+radius*sin(a)])
    }
    rows.push([z+radius,.172],[s>0?end-.21:-.877,.172],[s>0?end-.063:-.49,.172],[s>0?end:-.025,.172])
    box(black,[0,.396,z],[1.458,.603,.753])
  }
  const shade=new T.Color(paint).multiplyScalar(.52)
  const highlight=new T.Color(paint).multiplyScalar(1.09)
  const width=z=>span-.098*Math.max(0,1-(end-abs(z))/.233)**2+.013*Math.exp(-((abs(z)-axle)**2)/.148)
  const cap=z=>height-.012*(z/end)**6
  // Shoulder curvature and flared arch lips share smooth section normals.
  for(const side of sides){
    const section=(z,y)=>{
      const x=side*width(z),h=cap(z)
      return [[x*.944,y,z],[x*.985,y+.16*(h-y),z],[x,y+.32*(h-y),z],
        [x,h-.078,z],[x*.996,h-.039,z],[x*.984,h-.018,z],[x*.958,h,z]]
    }
    const finish=[shade,paint,paint,highlight,paint,paint,paint]
    loft(rows.map(([z,y])=>section(z,y)),finish)
    const edge=section(side*end,.172)
    const profile=x=>edge.map(([u,y,z])=>[x*u,y,z+side*.012*(1-x*x)])
    loft([-1,-.77,0,.77,1].map(profile),finish)
    // Rubber over-riders wrap the chrome bar around the corner.
    box(black,[0,.308,side*(end+.011)],[1.708,.107,.116],.046)
    box(chrome,[0,.326,side*(end+.069)],[1.58,.037,.014])
    for(const s of sides)box(black,[s*.412,.307,side*(end+.074)],[.064,.128,.022])
    box(black,[side*(span-.029),.204,0],[.053,.052,1.941])
    box(chrome,[side*(span+.002),.233,0],[.013,.018,1.939])
    for(const [a,b] of [[-1.865,-1.34],[-1.34,-.81],[-.81,.81],[.81,1.34],[1.34,1.865]]){
      const edge=z=>[side*(width(z)+.007),cap(z)-.083,z]
      rod(chrome,edge(a),edge(b),.0076)
    }
    for(const z of [-axle,axle]){
      for(let i=0;i<14;i++){
        const point=(step,x,r)=>{
          const a=PI*step/14,k=z-r*cos(a)
          return [side*(width(k)*x),tire+r*sin(a),k]
        }
        quad(black,point(i,.944,radius),point(i+1,.944,radius),point(i+1,.749,radius),point(i,.749,radius))
        const rim=.986
        quad(shade,point(i,.944,radius),point(i+1,.944,radius),point(i+1,rim,radius+.008),point(i,rim,radius+.008),paint)
        quad(paint,point(i,rim,radius+.008),point(i+1,rim,radius+.008),point(i+1,.992,radius+.027),point(i,.992,radius+.027),highlight)
      }
    }
  }
  box(black,[0,.211,0],[1.447,.127,2*end-.071])
  // A soft crown rolls down to the bonnets at both ends.
  const stations=[-end,-end+.062,-end+.21,-1.45,-.08,1.26,end-.21,end-.062,end]
  const deck=(u,z)=>[u*width(z)*.958,cap(z)+(1-u*u)*.021,z]
  const cross=[-1,-.934,-.782,-.446,0,.446,.782,.934,1]
  loft(stations.map(z=>cross.map(u=>deck(u,z))),cross.map(()=>paint))
  for(const s of sides){
    const seam=(u,z)=>{
      const point=deck(u,z)
      point[1]+=.0016
      return point
    }
    for(const [a,b] of [[1.29,end-.214],[end-.214,end-.084]]){
      rod(black,seam(.777*s,a),seam(.777*s,b),.0032)
    }
    rod(black,seam(.777*s,end-.084),seam(0,end-.084),.003)
    if(height<.9){
      for(let j=0;j<6;j++){
        const u=(.34+.055*j)*s
        rod(black,seam(u,1.353),seam(u,1.46),.005)
      }
    }
  }
}

function cabInterior(body,van,parked) {
  const {rod,box,oval,disc}=body
  const y=van?1.013:.83, z=van?.982:-.095
  box(black,[0,y,van?1.216:-.104],[1.621,.042,van?1.499:2.398])
  box(0x282728,[0,y+.045,z+.79],[1.397,.12,.343])
  box(0x774a32,[0,y+.042,z+.613],[1.355,.075,.016])
  for(const s of sides){
    box(0x49332b,[s*.366,y+.103,z-.219],[.44,.317,.131],.054,-.203)
    box(0x593a2a,[s*.366,y+.283,z-.25],[.254,.127,.097],.034)
    for(const x of [-.079,.079])rod(chrome,[s*.366+x,y+.17,z-.212],[s*.366+x,y+.299,z-.238],.009)
    if(!van)box(0x39271f,[s*.366,y+.039,-1.18],[.671,.234,.136],.032,-.261)
  }
  // The models face +Z, so the driver's side is local +X.
  const h=y+(van?.455:.306)
  const hub=[.36,h-.153,z+.309]
  disc(black,hub,.043,.125)
  const point=a=>[.36+.145*cos(a),hub[1]+.128*sin(a),hub[2]+.051*sin(a)]
  for(let i=0;i<14;i++){
    rod(black,point(i*PI/7),point((i+1)*PI/7),.013)
    if(i===0||i===7)rod(chrome,hub,point(i*PI/7),.011)
  }
  if(parked)return
  oval(0x354452,[.36,h-.188,z],[.19,.176,.126])
  oval(0xad7954,[.36,h-.107,z],[.06,.08,.063])
  for(const s of sides){
    rod(0x293449,[.36+s*.157,h-.158,z],[.36+s*.135,h-.114,z+.313],.04)
    oval(0xc18764,[.36+s*.133,h-.111,z+.314],[.027,.041,.04])
  }
  rod(0x202126,[.527,h-.097,z+.039],[.286,h-.251,z+.139],.018)
  return [.36,h,z+.024]
}

function passengerCabin(body,glass,art,style,paint,shell,parked){
  const {box,rod}=body
  const {quad}=glass
  const hatch=style==='hatch',estate=style==='estate',taxi=style==='taxi'
  const rear=hatch||estate?-1.939:-1.548
  const rearRoof=estate?-1.704:hatch?-1.422:-.928
  const top=estate?1.538:hatch?1.496:1.415
  const front=hatch?1.424:1.265
  const cap=hatch?cream:paint
  const point=(x,z,t)=>[x*lerp(.817,.666,t),lerp(.798,top-.073,t),z]
  for(const side of sides){
    const rearAt=t=>lerp(rear,rearRoof,t)
    const frontAt=t=>lerp(front,.426,t)
    // Side glass, quarter-light, metal channel and rubber seal.
    const corners=t=>[point(side,rearAt(t),t),point(side,frontAt(t),t)]
    const at=(u,t)=>{
      const [a,b]=corners(t)
      return [a[0],a[1],lerp(a[2],b[2],u)]
    }
    quad(0x12212b,at(0,0),at(1,0),at(1,1),at(0,1),0x344653)
    for(const edge of [0,1]){
      const pillar=edge===0?.066:.035
      shell.rod(paint,at(edge,0),at(edge,1),pillar)
      rod(black,at(edge===0?.028:.983,0),at(edge===0?.039:.972,1),.019)
    }
    rod(black,at(0,.019),at(1,.019),.017)
    rod(chrome,at(0,0),at(1,0),.014)
    shell.rod(cap,at(0,1),at(1,1),.043)
    rod(black,point(side,.752,0),point(side,.617,.705),.011)
    rod(chrome,point(side*1.012,.752,0),point(side*1.012,.617,.705),.005)
    for(const z of estate?[-1.11,-.272]:[-.256]){
      rod(black,point(side,z,0),point(side,z-.075,1),.042)
      rod(chrome,point(side*1.051,z,0),point(side*1.061,z-.075,1),.007)
    }
    for(const z of [-1.004,-.234,.958]){
      rod(black,[side*.889,.373,z],[side*.89,.742,z],.005)
      if(z===-.234)rod(black,[side*.878,.247,z],[side*.889,.373,z],.004)
    }
    for(const z of [-.918,-.117]){
      box(black,[side*.89,.641,z],[.022,.047,.18])
      box(chrome,[side*.901,.65,z],[.029,.023,.153])
    }
    rod(black,point(side,1.047,.082),[side*.945,.912,.893],.023)
    box(paint,[side*.933,.931,.907],[.142,.091,.119],.041)
    box(black,[side*.933,.931,.851],[.122,.079,.014])
    box(0x78919c,[side*.933,.931,.842],[.106,.061,.008])
    if(taxi){
      for(const z of [-.902,.902]){
        art.sign(279,323,[side*.9,.71,z],1.805,.054,side*PI/2)
      }
    }
  }
  for(const [z,a] of [[rear,rearRoof],[front,.426]]){
    const corner=(s,t)=>point(s,lerp(z,a,t),t)
    const curved=(x,t)=>{
      const p=corner(x,t)
      p[2]+=Math.sign(z)*(1-x*x)*.047
      return p
    }
    const grid=Array.from({length:11},(_,i)=>[-1+i*.2])
    glass.loft(grid.map(([x])=>[curved(x,0),curved(x,.56),curved(x,1)]),[0x162632,0x1b2b35,0x415462])
    for(let i=1;i<grid.length;i++){
      const left=grid[i-1][0],right=grid[i][0]
      rod(black,curved(left,0),curved(right,0),.02)
      shell.rod(cap,curved(left,1),curved(right,1),.039)
    }
    if(z>0){
      for(const x of [-.52,.38]){
        const a=curved(x-.29,.069),b=curved(x+.27,.126)
        rod(black,a,b,.012)
        rod(black,curved(x+.177,0),curved(x,.101),.0077)
      }
    }
  }
  shell.box(cap,[0,top-.062,(rearRoof+.426)/2],[1.375,.119,.505-rearRoof],.055)
  if(taxi){
    box(black,[0,top+.018,-.22],[.641,.051,.254],.024)
    box(0xffcc34,[0,top+.11,-.22],[.553,.17,.205],.033)
    for(const s of sides)art.sign(130,273,[0,top+.116,-.22+s*.104],.491,.136,s<0?PI:0)
  }
  if(estate){
    for(const s of sides)rod(chrome,[s*.536,top+.055,rearRoof+.108],[s*.536,top+.055,.244],.023)
    for(const z of [-1.33,-.172]){
      box(black,[0,top+.053,z],[1.171,.047,.05])
      for(const s of sides)box(black,[s*.532,top+.027,z],[.084,.055,.083])
    }
    if(parked)return
    // A leather weekend case strapped to the estate's roof rack.
    box(0x71412a,[0,top+.208,-.751],[.907,.251,1.289],.063)
    for(const s of sides){
      box(0x39271f,[s*.253,top+.218,-.751],[.048,.252,1.31],.021)
      box(0xc39656,[s*.253,top+.215,-1.412],[.062,.056,.021])
    }
  }
  if(hatch){
    box(cream,[0,top-.052,rearRoof-.112],[1.442,.063,.22],.026)
  }
}

function deliveryCabin(body,glass,art,paint,shell){
  const {box,quad,rod}=body
  const point=(s,z,h)=>[s*(.864-.06*h),.947+h*.947,z]
  for(const s of sides){
    const p=(z,h)=>point(s,z,h)
    shell.quad(cream,p(-2.127,0),p(.451,0),p(.451,1),p(-2.127,1))
    glass.quad(0x172734,p(.451,0),p(2.077,0),p(1.663,1),p(.451,1),0x7394a6)
    rod(cream,p(.451,0),p(.451,1),.059)
    rod(cream,p(-2.127,0),p(-2.127,1),.055)
    rod(cream,p(2.077,0),p(1.663,1),.047)
    rod(black,p(1.511,0),p(1.511,1),.022)
    rod(black,p(.504,.028),p(2.06,.028),.02)
    rod(chrome,p(-2.127,0),p(2.077,0),.027)
    box(black,[s*.906,.625,.451],[.009,.619,.012])
    box(chrome,[s*.921,.798,.644],[.039,.038,.195])
    rod(black,p(1.68,.176),[s*.994,1.259,1.588],.018)
    box(black,[s*.994,1.265,1.575],[.136,.235,.088],.041)
    art.sign(328,510,[s*.844,1.43,-.858],1.916,.688,s*PI/2,-.063)
    for(const y of [.799,.851])box(cream,[s*.906,y,-.811],[.011,.023,2.185])
    for(const z of [-1.633,.686]){
      box(black,[s*.637,2.053,z],[.113,.134,.093])
      rod(chrome,[s*.789,2.118,z],[0,2.118,z],.024)
    }
  }
  glass.quad(0x162732,point(-1,2.077,0),point(1,2.077,0),point(1,1.663,1),point(-1,1.663,1),0x90a7bc)
  shell.quad(cream,point(1,-2.127,0),point(-1,-2.127,0),point(-1,-2.127,1),point(1,-2.127,1))
  shell.box(cream,[0,1.941,-.221],[1.743,.186,3.959],.092)
  box(paint,[0,.933,-.014],[1.742,.044,4.212],.019)
  for(const s of sides){
    rod(black,[s*.661,1.082,2.031],[s*.129,.991,2.064],.011)
    box(black,[s*.412,1.481,-2.142],[.673,.514,.052],.024)
    box(0x334651,[s*.412,1.481,-2.166],[.624,.457,.012])
    box(chrome,[s*.746,1.038,-2.144],[.104,.06,.053])
  }
  rod(black,[0,.403,-2.157],[0,1.875,-2.157],.009)
  box(black,[.145,.827,-2.159],[.184,.038,.033])
}

function fittings(body,art,style,end,turnSide){
  const {box,disc}=body
  const van=style==='van',hatch=style==='hatch'
  const lamps=assembly()
  const front=van ? .636 : .571
  box(black,[0,front,end+.009],[1.477,.245,.031],.015)
  for(let i=-3;i<=3;i++)box(chrome,[0,front+i*.031,end+.027],[.745,.007,.014])
  for(const s of sides){
    art.sign(0,127,[0,s>0 ? .412 : .493,s*(end+.039)],.483,.111,s<0?PI:0)
    if(van||style==='taxi'){
      disc(chrome,[s*.554,front,end+.021],.116,.046)
      disc(0x282f34,[s*.554,front,end+.044],.104,.012)
      lamps.disc(0xff0000,[s*.554,front,end+.051],.091,.011)
    }else{
      box(chrome,[s*.557,front,end+.019],[.319,.207,.04],.017)
      lamps.box(0xff0000,[s*.557,front,end+.044],[.286,.155,.018],.008)
      box(0xb7bbb4,[s*.57,front,end+.055],[.008,.156,.006])
    }
    const indicator=s===turnSide?lamps:body
    const lens=s===turnSide?0x0000ff:amber
    indicator.box(lens,[s*.723,front,end+.049],[.058,.164,.035])
    const x=van ? .693 : .547
    const y=van ? .658 : hatch ? .604 : .574
    box(black,[s*x,y,-end-.012],van?[.167,.373,.046]:[.389,.189,.044],.019)
    lamps.box(0x00ff00,[s*x,y-.017,-end-.04],van?[.129,.274,.021]:[.346,.119,.021],.009)
    indicator.box(lens,[s*x,y+(van ? .139 : .061),-end-.04],van?[.128,.057,.024]:[.347,.039,.028])
    if(!van)box(0xcfd4d9,[s*.419,y-.021,-end-.055],[.069,.102,.018])
  }
  box(chrome,[0,front,end+.045],[.117,.074,.014])
  disc(black,[0,front,end+.055],.026,.009)
  box(black,[0,.64,-end-.014],[.187,.027,.039])
  disc(chrome,[-.513,.167,-end-.009],.044,.074)
  disc(black,[-.513,.167,-end-.048],.038,.009)
  return lamps
}

// Colour channels identify the three lamp circuits in one indexed mesh.
// The low beams, tail lamps, brake lamps and turn repeaters stay independent.
function runningLights(geometry,parked){
  const lamps=new T.Vector4(0,parked?0:1,0,0)
  const material=new T.ShaderMaterial({
    vertexColors:true,side:T.DoubleSide,
    uniforms:{lamps:{value:lamps}},
    vertexShader:`
      varying vec3 circuit,point;
      void main(){
        circuit=color;
        point=position;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      varying vec3 circuit,point;
      uniform vec4 lamps;
      void main(){
        vec2 groove=point.xy*vec2(427.,354.);
        vec2 aa=1.-smoothstep(vec2(.4),vec2(3.2),fwidth(groove));
        float facet=1.+dot(sin(groove)*aa,vec2(.124,.197));
        float on=lamps.y;
        vec3 head=mix(vec3(.39,.363,.313),vec3(1.11,.947,.686)*(1.+2.8*lamps.x),on);
        vec3 stop=vec3(1.,.017,.002)*(.29+on*(1.79*lamps.z+.59*lamps.x));
        vec3 turn=vec3(1.,.271,.012)*(.35+2.35*lamps.w);
        vec3 lens=head*circuit.r+stop*circuit.g+turn*circuit.b;
        gl_FragColor=vec4(lens*facet,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  const mesh=new T.Mesh(geometry,material)
  mesh.name='Running lights'
  return {mesh,lamps}
}

function fleetBuilder(){
  const finish=enamel('paint',{roughness:.36,metalness:.116})
  const glazing=enamel('glass',{roughness:.21,opacity:.571})
  const wheel=wheelGeometry()
  const wheelFinish=new T.MeshStandardMaterial({vertexColors:true,roughness:.50,side:T.DoubleSide})
  const shadowMat=new T.MeshBasicMaterial({map:contactTexture(),transparent:true,depthWrite:false})
  const unit=new T.Object3D()
  return function create([style,paint,plate,company],turnSide,index=0){
    const parked=turnSide===0
    const van=style==='van'
    const end=style==='hatch'?2.092:2.147
    const full=new T.Group()
    const body=assembly(),trim=assembly(),glass=assembly()
    const art=graphics(plate,company)
    shell(body,trim,paint,van?.936:.798,end,van?.902:.889)
    const driverAt=cabInterior(trim,van,parked)
    if(van)deliveryCabin(trim,glass,art,paint,body)
    else passengerCabin(trim,glass,art,style,paint,body,parked)
    const circuits=fittings(trim,art,style,end,turnSide)
    const lights=runningLights(circuits.finish(),parked)
    const lettering=art.finish()
    const state=lights.lamps
    const simple=fleetDistance(style,paint,turnSide,state,lettering)
    const mesh=vehicleLevels(full,simple.mesh,21)
    mesh.name=parked?'Parked '+style:company||style
    const coachwork=new T.Mesh(body.finish(),finish)
    coachwork.castShadow=coachwork.receiveShadow=true
    const detail=new T.Mesh(trim.finish(),finish)
    detail.receiveShadow=true
    const wheels=new T.InstancedMesh(wheel,wheelFinish,4)
    if(!parked)wheels.instanceMatrix.setUsage(T.DynamicDrawUsage)
    wheels.boundingSphere=new T.Sphere(new T.Vector3(),2.23)
    wheels.name='Wheels'
    wheels.receiveShadow=true
    const shadow=new T.Mesh(new T.PlaneGeometry(2.574,2*end+.58).rotateX(-PI/2),shadowMat)
    shadow.position.y=.019
    mesh.add(shadow)
    full.add(coachwork,detail,new T.Mesh(glass.finish(),glazing),wheels,lettering,lights.mesh)
    if(driverAt){
      const head=makePortrait([2,0,3,6,2,8,1,6][index],false)
      head.position.set(...driverAt)
      head.rotation.y=(index%3-1)*.063
      full.add(head)
    }
    function animate(travel,steer,braking,blink){
      state.z=braking?1:0
      state.w=blink?1:0
      simple.spin(travel/tire)
      let i=0
      for(const s of sides)for(const e of sides){
        unit.position.set(.788*s,tire,e*axle)
        unit.rotation.set(travel/tire,e>0?steer:0,s<0?PI:0,'YXZ')
        unit.updateMatrix()
        wheels.setMatrixAt(i++,unit.matrix)
      }
      wheels.instanceMatrix.needsUpdate=true
    }
    watchSky(lights.mesh.material,(weather,quality)=>{
      state.x=[0,.47,1][weather]
      mesh.levels[1].distance=quality==='low'?13:quality==='medium'?17:21
    })
    animate(0,0,false,false)
    return {mesh,animate}
  }
}

export function trafficFactory(){
  const create=fleetBuilder()
  return (index,turnSide)=>create(fleet[index],turnSide,index)
}

let park
export function parkedCar(paint,estate,plate){
  park??=fleetBuilder()
  return park([estate?'estate':'saloon',paint,plate],0).mesh
}
