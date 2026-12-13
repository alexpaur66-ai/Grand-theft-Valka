import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { contactTexture } from './transit.js'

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
    const g=geometry.index?geometry.toNonIndexed():geometry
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
  function join(low,A,B,high=low) {
    for(let i=1;i<A.length;i++)quad(low,A[i-1],A[i],B[i],B[i-1],high)
  }
  function finish(){
    if(positions.length){
      const g=new T.BufferGeometry()
      g.setAttribute('position',new T.Float32BufferAttribute(positions,3))
      g.setAttribute('color',new T.Float32BufferAttribute(colors,3))
      g.computeVertexNormals()
      pieces.push(g)
    }
    return mergeGeometries(pieces)
  }
  return {box,rod,disc,oval,quad,join,finish}
}

function wheelGeometry(){
  const {disc,rod,finish}=assembly()
  disc(0x28282a,[0,0,0],tire,.179,false,24)
  disc(0x393e41,[.09,0,0],.204,.013,false)
  disc(0x9b9b93,[.097,0,0],.167,.009,false)
  for(let i=0;i<6;i++) {
    const a=PI*i/3
    rod(chrome,[.106,0,0],[.106,.18*cos(a),.18*sin(a)],.022)
  }
  disc(0xc0c0ba,[.118,0,0],.068,.011,false,12)
  disc(black,[.124,0,0],.029,.007,false,8)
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
  rect('#17497d',7,7,48,114)
  p.fillStyle='#fff9df'
  p.font='bold 23px sans-serif'
  p.fillText('CZ',31,104)
  p.fillStyle='#191920'
  p.font='bold 94px sans-serif'
  p.fillText(plate,280,99,418)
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
    return new T.Mesh(mergeGeometries(pieces),new T.MeshBasicMaterial({map,toneMapped:false}))
  }
  return {sign,finish}
}

function shell(body,paint,height,end,span){
  const {box,join,quad}=body
  const radius=.372
  const rows=[]
  for(const s of sides){
    const z=s*axle
    rows.push([s<0?-end:.025,.172],[s<0?-end+.205:.47,.172],[z-radius,.172])
    for(let i=0;i<=12;i++){
      const a=i*PI/12
      rows.push([z-radius*cos(a),tire+radius*sin(a)])
    }
    rows.push([z+radius,.172],[s>0?end-.205:-.47,.172],[s>0?end:-.025,.172])
    box(black,[0,.331,z],[1.559,.396,.704])
  }
  const shade=new T.Color(paint).multiplyScalar(.69)
  const highlight=new T.Color(paint).multiplyScalar(1.19)
  // Loft both sides around open arches. The flanks turn in at the bumpers.
  for(const side of sides){
    let previous
    for(const [z,y] of rows){
      const i=side*(span-.098*Math.max(0,1-(end-abs(z))/.205))
      const face=[[i*.944,y,z],[i,y+.25*(height-y),z],[i,height-.063,z],[i*.966,height,z]]
      if(previous){
        quad(shade,previous[0],face[0],face[1],previous[1],paint)
        quad(paint,previous[1],face[1],face[2],previous[2],highlight)
        quad(highlight,previous[2],face[2],face[3],previous[3],paint)
      }
      previous=face
    }
    const mirror=side*(span-.098)
    const cap=[[-mirror*.944,.172,side*end],[-mirror,lerp(.172,height,.25),side*end],[-mirror,height-.063,side*end],[-mirror*.966,height,side*end]]
    join(paint,cap,cap.map(([x,y,z])=>[-x,y,z]))
    box(black,[0,.308,side*(end+.011)],[1.708,.107,.116],.046)
    box(chrome,[0,.331,side*(end+.067)],[1.56,.024,.009])
    box(black,[side*(span-.029),.204,0],[.053,.052,1.941])
    box(chrome,[side*(span+.002),height-.088,0],[.012,.011,3.768])
    for(const z of [-axle,axle]){
      for(let i=0;i<12;i++){
        const point=(step,x)=>[x,tire+radius*sin(PI*step/12),z-radius*cos(PI*step/12)]
        quad(black,point(i,side*span*.944),point(i+1,side*span*.944),point(i+1,side*.67),point(i,side*.67))
      }
    }
  }
  box(black,[0,.211,0],[1.447,.127,2*end-.071])
  // Horizontal metal over the engine bay and boot.
  let previous
  for(const z of [-end,-end+.205,0,end-.205,end]){
    const x=(span-(abs(z)===end ? .098 : 0))*.966
    const cap=[[-x,height,z],[0,abs(z)===end?height:height+.016,z],[x,height,z]]
    if(previous)join(paint,previous,cap)
    previous=cap
  }
}

function cabInterior(body,van) {
  const {rod,box,oval}=body
  const y=van?1.013:.83, z=van ? .982 : -.095
  box(black,[0,y,van?1.216:-.104],[1.637,.044,van?1.499:2.398])
  box(0x2d2925,[0,y+.045,z+.582],[1.472,.126,.343])
  for(const s of sides) {
    box(0x352826,[s*.366,y+.09,z-.219],[.44,.317,.131],.054,-.203)
    box(0x49322a,[s*.366,y+.283,z-.25],[.254,.127,.097],.034)
  }
  // The models face +Z, so the driver's side is local +X.
  const h=y+(van ? .455 : .306)
  oval(0x303b48,[.36,h-.188,z],[.19,.176,.126])
  oval(0xad7954,[.36,h,z],[.085,.11,.094])
  oval(0x27201f,[.36,h+.039,z-.032],[.095,.092,.096])
  for(const s of sides)rod(0x293449,[.36+s*.157,h-.158,z],[.36+s*.107,h-.154,z+.343],.038)
}

function passengerCabin(body,glass,art,style,paint){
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
    // Reflected sky and the darker shop fronts across the street.
    const corners=t=>[point(side,rearAt(t),t),point(side,frontAt(t),t)]
    const at=(u,t)=>{
      const [a,b]=corners(t)
      return [a[0],a[1],lerp(a[2],b[2],u)]
    }
    quad(0x15222e,at(0,0),at(1,0),at(1,.42),at(0,.42),0x293541)
    quad(0x19232b,at(0,.42),at(1,.42),at(1,1),at(0,1),0x91aac0)
    for(const edge of [0,1])rod(paint,at(edge,0),at(edge,1),edge===0 ? .077 : .042)
    rod(chrome,at(0,0),at(1,0))
    rod(cap,at(0,1),at(1,1),.048)
    for(const z of estate?[-1.11,-.272]:[-.256]){
      rod(black,point(side,z,0),point(side,z-.075,1),.044)
    }
    for(const z of [-1.004,-.234,.958])box(black,[side*.889,.526,z],[.009,.425,.006])
    for(const z of [-.918,-.117]){
      box(black,[side*.89,.669,z],[.022,.052,.19])
      box(chrome,[side*.901,.675,z],[.029,.026,.153])
    }
    rod(black,point(side,1.047,.082),[side*.945,.912,.893],.023)
    box(paint,[side*.936,.931,.907],[.157,.104,.138],.041)
    if(taxi){
      for(const z of [-.902,.902]){
        art.sign(279,323,[side*.9,.71,z],1.805,.054,side*PI/2)
      }
    }
  }
  for(const [z,a] of [[rear,rearRoof],[front,.426]]){
    const corner=(s,t)=>point(s,lerp(z,a,t),t)
    quad(0x141d25,corner(-1,0),corner(1,0),corner(1,1),corner(-1,1),0x6d8a9e)
    rod(black,corner(-1,0),corner(1,0),.026)
    rod(cap,corner(-1,1),corner(1,1),.047)
    if(z>0){
      for(const x of [-.49,.384])rod(black,[x-.232,.824,z-.014],[x+.212,.874,z-.06],.009)
    }
  }
  box(cap,[0,top-.062,(rearRoof+.426)/2],[1.375,.119,.505-rearRoof],.055)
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

function deliveryCabin(body,glass,art,paint){
  const {box,quad,rod}=body
  const point=(s,z,h)=>[s*(.864-.06*h),.947+h*.947,z]
  for(const s of sides){
    const p=(z,h)=>point(s,z,h)
    quad(cream,p(-2.127,0),p(.451,0),p(.451,1),p(-2.127,1))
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
  quad(cream,point(1,-2.127,0),point(-1,-2.127,0),point(-1,-2.127,1),point(1,-2.127,1))
  box(cream,[0,1.941,-.221],[1.743,.186,3.959],.092)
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
  const lamps=assembly(),indicators=assembly()
  const front=van ? .636 : .571
  box(black,[0,front,end+.009],[1.477,.245,.031],.015)
  for(let i=-3;i<=3;i++)box(chrome,[0,front+i*.031,end+.027],[.745,.007,.014])
  for(const s of sides){
    art.sign(0,127,[0,s>0 ? .412 : .493,s*(end+.039)],.483,.111,s<0?PI:0)
    if(van||style==='taxi'){
      disc(chrome,[s*.554,front,end+.021],.116,.046)
      disc(0x282f34,[s*.554,front,end+.044],.104,.012)
      disc(0xffedc4,[s*.554,front,end+.051],.091,.011)
    }else{
      box(chrome,[s*.557,front,end+.019],[.319,.207,.04],.017)
      box(0xfde9bb,[s*.557,front,end+.044],[.286,.155,.018],.008)
      box(0xb7bbb4,[s*.57,front,end+.055],[.008,.156,.006])
    }
    const indicator=s===turnSide?indicators:body
    indicator.box(amber,[s*.723,front,end+.049],[.058,.164,.035])
    const x=van ? .693 : .547
    const y=van ? .658 : hatch ? .604 : .574
    box(black,[s*x,y,-end-.012],van?[.167,.373,.046]:[.389,.189,.044],.019)
    lamps.box(0xffffff,[s*x,y-.017,-end-.04],van?[.129,.274,.021]:[.346,.119,.021],.009)
    indicator.box(amber,[s*x,y+(van ? .139 : .061),-end-.04],van?[.128,.057,.024]:[.347,.039,.028])
    if(!van)box(0xcfd4d9,[s*.419,y-.021,-end-.055],[.069,.102,.018])
  }
  box(chrome,[0,front,end+.045],[.117,.074,.014])
  disc(black,[0,front,end+.055],.026,.009)
  box(black,[0,.64,-end-.014],[.187,.027,.039])
  disc(chrome,[-.513,.167,-end-.009],.044,.074)
  disc(black,[-.513,.167,-end-.048],.038,.009)
  return {lamps,indicators}
}

export function trafficFactory(){
  const finish=new T.MeshPhongMaterial({
    vertexColors:true,side:T.DoubleSide,specular:0x57534d,shininess:62
  })
  const glazing=new T.MeshPhongMaterial({
    vertexColors:true,side:T.DoubleSide,transparent:true,opacity:.64,depthWrite:false,
    specular:0x859ba5,shininess:42
  })
  glazing.forceSinglePass=true
  const wheel=wheelGeometry()
  const wheelFinish=new T.MeshStandardMaterial({vertexColors:true,roughness:.52})
  const shadowMat=new T.MeshBasicMaterial({map:contactTexture(),transparent:true,depthWrite:false})
  const unit=new T.Object3D()
  return function create(index,turnSide){
    const [style,paint,plate,company]=fleet[index]
    const van=style==='van'
    const end=style==='hatch'?2.092:2.147
    const mesh=new T.Group()
    mesh.name=company||style
    const body=assembly(),glass=assembly()
    const art=graphics(plate,company)
    shell(body,paint,van ? .936 : .798,end,van ? .902 : .889)
    cabInterior(body,van)
    if(van)deliveryCabin(body,glass,art,paint)
    else passengerCabin(body,glass,art,style,paint)
    const {lamps,indicators}=fittings(body,art,style,end,turnSide)
    const coachwork=new T.Mesh(body.finish(),finish)
    coachwork.castShadow=coachwork.receiveShadow=true
    const rear=new T.Mesh(lamps.finish(),new T.MeshStandardMaterial({
      color:0x820509,emissive:0xff0f04,roughness:.26
    }))
    rear.name='Brake lights'
    const flasher=new T.Mesh(indicators.finish(),new T.MeshBasicMaterial({toneMapped:false}))
    flasher.name='Turn signals'
    const wheels=new T.InstancedMesh(wheel,wheelFinish,4)
    wheels.instanceMatrix.setUsage(T.DynamicDrawUsage)
    wheels.boundingSphere=new T.Sphere(new T.Vector3(),2)
    wheels.name='Wheels'
    const shadow=new T.Mesh(new T.PlaneGeometry(2.574,2*end+.58).rotateX(-PI/2),shadowMat)
    shadow.position.y=.019
    mesh.add(coachwork,new T.Mesh(glass.finish(),glazing),wheels,art.finish(),rear,flasher,shadow)

    function animate(travel,steer,braking,blink){
      rear.material.emissiveIntensity=braking ? .98 : .036
      flasher.material.color.setHex(blink?0xffbd3f:0x995421)
      let i=0
      for(const s of sides)for(const e of sides){
        unit.position.set(.788*s,tire,e*axle)
        unit.rotation.set(travel/tire,e>0?steer:0,s<0?PI:0,'YXZ')
        unit.updateMatrix()
        wheels.setMatrixAt(i++,unit.matrix)
      }
      wheels.instanceMatrix.needsUpdate=true
    }
    return {mesh,animate}
  }
}
