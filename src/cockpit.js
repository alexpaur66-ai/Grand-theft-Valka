import { bladeAngle, bladePivots, windscreenRain } from './windscreen.js'
import { rearView } from './rear-view.js'
import { driverHands } from './vltava-gloves.js'
import { familyStrip } from './family-strip.js'
import { indexed } from './vehicle-geometry.js'
import { enamel } from './vehicle-finish.js'
import { liveries } from './liveries.js'
import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

// Camera space, metres, looking down -Z. The instrument pod, wheel and
// windscreen have independent depths so the rim masks the dash naturally.
const { PI, sin, cos }=Math
const TAU=2*PI
const sides=[-1,1]
const clamp=T.MathUtils.clamp
const sweep=fraction=>PI*(1.25-1.5*clamp(fraction,0,1))

function sheet(w,h,draw){
  const c=document.createElement('canvas')
  c.width=w
  c.height=h
  draw(c.getContext('2d'))
  const map=new T.CanvasTexture(c)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  return map
}
const ink=(map,color=0xffffff)=>new T.MeshBasicMaterial({map,color,toneMapped:false})
const lit=(color,shine=28,specular=0x323234)=>new T.MeshPhongMaterial({color,shininess:shine,specular})

function upholstery(){
  const grain=sheet(256,128,p=>{
    const pixels=p.createImageData(256,128)
    let seed=349317
    for(let i=0;i<pixels.data.length;i+=4){
      seed=(Math.imul(seed,1664525)+1013904223)>>>0
      const shade=191+(seed>>>26)
      pixels.data.set([shade,shade,shade,255],i)
    }
    p.putImageData(pixels,0,0)
  })
  grain.wrapS=grain.wrapT=T.RepeatWrapping
  grain.repeat.set(3.1,1.15)
  return grain
}

// Draw the walnut veneer once. Laminar grain bends around two burl knots.
function walnut(){
  return sheet(768,192,p=>{
    const data=p.createImageData(768,192)
    let seed=374
    for(let j=0;j<192;j++)for(let i=0;i<768;i++){
      const n=(j*768+i)*4
      seed=(Math.imul(seed,1664525)+1013904223)>>>0
      const x=i/768,y=j/192
      const d=(a,b)=>Math.exp(-((x-a)**2*105+(y-b)**2*32))
      const uv=98*y+2.7*sin(x*9+y*6)+11*d(.267,.314)-19*d(.735,.706)
      const wave=sin(uv*.37)+.19*sin(uv*1.78)+.13*sin(uv*6)
      const v=82+12*wave+5*cos(uv*1.4)+14*seed/4294967296+23*(1-y)
      data.data[n]=v*1.28
      data.data[n+1]=v*.69
      data.data[n+2]=v*.34
      data.data[n+3]=255
    }
    p.putImageData(data,0,0)
  })
}

function instrument(tach){
  return sheet(512,512,p=>{
    p.translate(256,256)
    const dial=p.createRadialGradient(90,83,10,0,0,256)
    dial.addColorStop(0,'#2c3032')
    dial.addColorStop(.85,'#14181b')
    dial.addColorStop(1,'#05080b')
    p.fillStyle=dial
    p.fillRect(-256,-256,512,512)
    const limit=tach?7:160, steps=tach?35:32
    const major=tach?5:4
    p.textAlign='center'
    p.textBaseline='middle'
    p.font=tach?'bold 50px sans-serif':'bold 46px sans-serif'
    const arc=(r,angle)=>[r*cos(angle),-r*sin(angle)]
    if(tach){
      p.strokeStyle='#d5351b'
      p.lineWidth=17
      p.beginPath()
      p.arc(0,0,237,-sweep(5.5/7),-sweep(1))
      p.stroke()
    }
    for(let i=0;i<=steps;i++){
      const a=sweep(i/steps),long=i%major===0
      p.strokeStyle=p.fillStyle=tach&&i>=29?'#ff7856':'#fff9e8'
      p.lineWidth=long?7:3.5
      p.beginPath()
      p.moveTo(...arc(long?202:216,a))
      p.lineTo(...arc(235,a))
      p.stroke()
      if(long)p.fillText(Math.round(limit*i/steps),...arc(157,a))
    }
    p.fillStyle='#cec9b8'
    p.font='bold 23px sans-serif'
    p.fillText('V L T A V A',0,-71)
    p.font='bold 32px sans-serif'
    p.fillStyle='#fff9e8'
    p.fillText(tach?'×1000':'km/h',0,114)
    if(tach){
      p.font='25px sans-serif'
      p.fillText('ot/min',0,157)
    }
    for(const x of [-84,84]){
      p.fillStyle='#858986'
      p.beginPath()
      p.arc(x,3,7,0,TAU)
      p.fill()
      p.fillStyle='#343737'
      p.fillRect(x-5,1,10,3)
    }
    const sheen=p.createLinearGradient(-33,-180,64,70)
    sheen.addColorStop(0,'#d3e6ff2e')
    sheen.addColorStop(.55,'#c6def318')
    sheen.addColorStop(.57,'#ffffff00')
    p.fillStyle=sheen
    p.fillRect(-256,-256,512,512)
  })
}

function radioBand(){
  return sheet(640,128,p=>{
    p.fillStyle='#181713'
    p.fillRect(0,0,640,128)
    p.fillStyle='#fff3c9'
    p.font='bold 29px sans-serif'
    p.textAlign='center'
    for(let i=0;i<=50;i++){
      const x=42+i*11
      p.fillRect(x,10,i%5?2:4,i%5?13:24)
      if(i%10===0)p.fillText(88+i*.4,x,66)
    }
    p.font='bold 26px serif'
    p.fillText('V  L  T  A  V  A      •      F M',320,107)
    p.fillStyle='#ed391b'
    p.fillRect(383,0,6,82)
  })
}

// Merge fixed pieces by finish. Only the hands, wheel, gear selector and
// wipers move. No textures are redrawn when the car steers or accelerates.
function fittings(group){
  const batches=new Map()
  function part(m,g,x,y,z,angles){
    const object=angles?g.applyQuaternion(new T.Quaternion().setFromEuler(new T.Euler(...angles))):g
    if(!batches.has(m))batches.set(m,[])
    batches.get(m).push(object.translate(x,y,z))
  }
  function box(m,x,y,z,w,h,d,r=0,angles){
    part(m,r?new RoundedBoxGeometry(w,h,d,r>.01?2:1,r):new T.BoxGeometry(w,h,d),x,y,z,angles)
  }
  function disc(m,x,y,z,r,depth=.005,n=40){
    part(m,new T.CylinderGeometry(r,r,depth,n).rotateX(PI/2),x,y,z)
  }
  function ring(m,x,y,z,r,wire,n=48){
    part(m,new T.TorusGeometry(r,wire,wire<.003?5:8,n),x,y,z)
  }
  function pipe(m,points,r,n=5){
    const path=points.map(a=>new T.Vector3(...a))
    const curve=path.length===2?new T.LineCurve3(...path):new T.CatmullRomCurve3(path)
    part(m,new T.TubeGeometry(curve,path.length===2?1:n,r,7,false),0,0,0)
  }
  function plate(m,x,y,z,w,h){
    part(m,new T.PlaneGeometry(w,h),x,y,z)
  }
  function finish(){
    for(const [mat,parts] of batches){
      const geos=parts.map(indexed)
      const mesh=new T.Mesh(mergeGeometries(geos),mat)
      group.add(mesh)
    }
  }
  return {part,box,disc,ring,pipe,plate,finish}
}

// Group the rigid trim by material across the dashboard, A-pillars,
// steering column and instrument binnacle. Moving joints stay independent.
function joinTrim(root){
  const rigid=new Set([root.name,'Instrument binnacle','Walnut fascia','Steering column'])
  const batches=new Map()
  root.updateWorldMatrix(true,true)
  const base=root.matrixWorld.clone().invert()
  root.traverse(o=>{
    if(!o.isMesh||!rigid.has(o.parent.name))return
    if(!batches.has(o.material))batches.set(o.material,[])
    batches.get(o.material).push(o)
  })
  for(const [finish,meshes] of batches){
    if(meshes.length<2)continue
    const geos=meshes.map(o=>{
      o.removeFromParent()
      return o.geometry.applyMatrix4(base.clone().multiply(o.matrixWorld))
    })
    root.add(new T.Mesh(mergeGeometries(geos),finish))
  }
}

function joint(parent,name,x,y,z,tilt=0){
  const g=new T.Group()
  g.name=name
  g.position.set(x,y,z)
  g.rotation.x=tilt
  parent.add(g)
  return g
}

function trimKit(){
  const veneer=lit(0xffffff,55,0x3c2a15)
  veneer.map=walnut()
  const face=lit(0x252327,21,0x1d1b19)
  const leather=lit(0x262727,28,0x191816)
  leather.map=upholstery()
  leather.emissiveMap=leather.map
  veneer.emissiveMap=veneer.map
  const grip=lit(0xb8876c,53,0x73402b)
  grip.map=veneer.map
  grip.emissiveMap=grip.map
  const edge=lit(0x8a8a82,67,0x9ca3a7)
  const chrome=lit(0xd0cec5,92,0xbfb8ab)
  const matte=lit(0x101212,28,0x141414)
  const seam=lit(0x9f7753,27)
  face.emissive.setHex(0x191b1d)
  leather.emissive.setHex(0x17181a)
  matte.emissive.setHex(0x0d0e0f)
  const red=ink(null,0xed3b1a)
  const mirror=enamel('mirror',{vertexColors:false,roughness:.08,metalness:.89,color:0x9badbf})
  const hood=enamel('paint',{color:0xff870e,vertexColors:false})
  return {veneer,face,leather,grip,edge,chrome,matte,seam,red,hood,mirror}
}

function instruments(root,m){
  const pod=joint(root,'Instrument binnacle',0,-.229,-.567,-.30)
  const g=fittings(pod)
  const dials=[]
  g.box(m.leather,0,0,-.047,.438,.194,.154,.038)
  g.box(m.edge,0,0,.026,.419,.173,.016,.008)
  g.box(m.face,0,0,.032,.410,.165,.016,.008)
  const handMaterial=ink(null,0xff5322)
  function meter(x,tach){
    g.disc(m.matte,x,0,.046,.078,.01,64)
    g.ring(m.chrome,x,0,.053,.074,.004)
    g.ring(m.matte,x,0,.054,.069,.004)
    const dial=ink(instrument(tach))
    dials.push(dial)
    g.part(dial,new T.CircleGeometry(.068,64),x,0,.053)
    const name=tach?'Tachometer needle':'Speedometer needle'
    const hand=joint(pod,name,x,0,.057)
    const blade=new T.Shape()
    blade.moveTo(-.019,-.003)
    blade.lineTo(.062,-.00095)
    blade.lineTo(.062,.00095)
    blade.lineTo(-.019,.003)
    hand.add(new T.Mesh(new T.ShapeGeometry(blade),handMaterial))
    g.disc(m.matte,x,0,.061,.009,.006)
    g.disc(m.chrome,x,0,.065,.0054,.003)
    return hand
  }
  const tach=meter(-.093,true),speed=meter(.093,false)

  // The trip counter only changes when another tenth of a kilometre rolls by.
  const trip=ink(sheet(320,82,()=>{}))
  g.plate(trip,.093,-.047,.054,.059,.0145)
  function readout(distance){
    const p=trip.map.image.getContext('2d')
    const digits=String(distance).padStart(5,'0')
    p.textAlign='center'
    p.font='bold 73px monospace'
    p.fillStyle='#080909'
    p.fillRect(0,0,320,82)
    for(let i=0;i<5;i++){
      p.fillStyle=i===4?'#f9f2d9':'#1c1e1e'
      p.fillRect(i*64+2,3,60,76)
      p.fillStyle=i===4?'#27231a':'#fff7dd'
      p.fillText(digits[i],i*64+32,66)
    }
    trip.map.needsUpdate=true
  }
  const gear=ink(sheet(128,640,p=>{
    p.fillStyle='#0c0c0b'
    p.fillRect(0,0,128,640)
    p.font='bold 104px sans-serif'
    p.textAlign='center'
    for(let i=0;i<5;i++){
      p.fillStyle=i?'#fff5d5':'#ff6238'
      p.fillText(i||'R',64,128*i+102)
    }
  }))
  gear.map.repeat.y=.2
  g.box(m.edge,0,.006,.043,.028,.032,.007,.003)
  g.plate(gear,0,.006,.047,.024,.027)
  const brake=ink(null,0x512018),lights=ink(null,0x123221)
  const arrows=[]
  for(const side of sides){
    const indicator=ink(null,0x1b2c26)
    const shape=new T.Shape()
    shape.moveTo(-.008,-.0024)
    shape.lineTo(0,-.0024)
    shape.lineTo(0,-.007)
    shape.lineTo(.009,0)
    shape.lineTo(0,.007)
    shape.lineTo(0,.0024)
    shape.lineTo(-.008,.0024)
    g.part(indicator,new T.ShapeGeometry(shape),side*.012,.061,.046,[0,0,side<0?PI:0])
    arrows.push(indicator)
  }
  for(const [y,bulb] of [[-.028,brake],[.039,lights]]){
    g.ring(m.matte,0,y,.044,.008,.002)
    g.disc(bulb,0,y,.044,.006,.004,20)
  }
  g.finish()
  let previous=-1
  const warm=new T.Color(0xffb259)
  const faces=[...dials,trip,gear]
  return (car,weather,signal)=>{
    speed.rotation.z=sweep(Math.abs(car.speed)*3.6/160)
    tach.rotation.z=sweep(car.rpm/7000)
    gear.map.offset.y=.2*(4-(car.reversing?0:car.gear))
    const distance=Math.floor(Math.abs(car.wheelTravel||0)/100)%100000
    if(distance!==previous){
      previous=distance
      readout(distance)
    }
    for(const mat of faces)mat.color.setHex(0xffffff).lerp(warm,[0,.64,1][weather])
    brake.color.setHex(car.brake?0xff3411:0x512018)
    lights.color.setHex(weather?0x55e6a3:0x123221)
    for(const [i,bulb] of arrows.entries()){
      if(signal===sides[i])bulb.color.setRGB(.38,2.52,.51)
      else bulb.color.setHex(0x1b3026)
    }
  }
}

function steeringWheel(root,m){
  const column=joint(root,'Steering column',0,-.248,-.42,-.342)
  const wheel=joint(column,'Steering wheel',0,0,0)
  const g=fittings(wheel), stalk=fittings(column)
  // Narrow wood-rimmed three-spoke steering wheel with drilled alloy arms.
  g.ring(m.grip,0,0,0,.183,.015,112)
  g.ring(m.matte,0,0,.012,.175,.00145,96)
  g.ring(m.seam,0,0,.014,.186,.00075,96)
  for(let i=0;i<20;i++){
    const a=TAU*i/20
    g.disc(m.chrome,.183*cos(a),.183*sin(a),.0145,.00245,.0018,9)
  }
  for(const a of [-.023,PI+.023,1.5*PI]){
    const shape=new T.Shape()
    shape.moveTo(.016,-.024)
    shape.lineTo(.18,-.012)
    shape.lineTo(.18,.012)
    shape.lineTo(.016,.024)
    for(const [x,r] of [[.063,.012],[.099,.01],[.13,.008],[.155,.0055]]){
      const hole=new T.Path()
      hole.absarc(x,0,r,0,TAU,true)
      shape.holes.push(hole)
    }
    const spoke=new T.ExtrudeGeometry(shape,{
      depth:.004,bevelSegments:1,bevelThickness:.001,bevelSize:.0009,curveSegments:8
    })
    g.part(m.edge,spoke,0,0,-.003,[0,0,a])
  }
  g.disc(m.matte,0,0,.006,.052,.026)
  g.ring(m.chrome,0,0,.018,.047,.003)
  g.disc(m.face,0,0,.022,.041,.013)
  g.ring(m.edge,0,0,.029,.031,.0016)
  for(const s of sides)g.pipe(m.chrome,[[.02*s,.012,.031],[0,-.017,.031]],.003)
  g.finish()
  stalk.disc(m.matte,0,0,-.062,.043,.121)
  stalk.pipe(m.edge,[[-.04,-.029,-.06],[-.182,.032,-.06],[-.215,.06,-.045]],.004,6)
  stalk.box(m.matte,-.231,.062,-.045,.077,.025,.026,.008,[0,0,-.183])
  for(let i=0;i<3;i++)stalk.box(m.edge,-.25+i*.005,.065,-.045,.002,.026,.026)
  stalk.finish()
  return {wheel,hands:driverHands(column)}
}

function dashboard(root,m){
  const g=fittings(root)
  const console=joint(root,'Walnut fascia',.348,-.318,-.614,-.211)
  const fascia=fittings(console)
  g.box(m.matte,.342,-.676,-.774,1.714,.857,.182,.062)
  g.box(m.leather,.342,-.211,-.737,1.686,.059,.275,.023)
  g.pipe(m.edge,[[-.465,-.212,-.599],[.346,-.214,-.598],[1.159,-.212,-.599]],.0018,22)
  fascia.box(m.veneer,0,0,.023,1.65,.204,.034,.008)
  for(const y of [.092,-.088])fascia.box(m.edge,0,y,.041,1.652,.008,.009)
  // A seam just under the crash pad, demister vents and the centre speaker.
  g.pipe(m.seam,[[-.463,-.203,-.599],[.346,-.205,-.598],[1.157,-.203,-.599]],.00088,22)
  for(const x of [-.149,.836]){
    g.box(m.matte,x,-.18,-.796,.45,.006,.046)
    for(let i=-5;i<=5;i++)g.box(m.leather,x+i*.039,-.176,-.796,.007,.004,.046)
    g.box(m.face,x,-.176,-.796,.45,.004,.004)
  }
  g.box(m.face,.348,-.181,-.741,.25,.006,.12)
  for(let i=-6;i<=6;i++)g.box(m.matte,.348,-.177,-.741+i*.008,.224,.003,.004)
  // Circular louvred vents, glovebox, radio face and knurled knobs.
  for(const x of [-.694,-.056,.061,.686]){
    fascia.disc(m.matte,x,.039,.043,.046,.017)
    fascia.ring(m.chrome,x,.039,.054,.043,.003)
    fascia.disc(m.face,x,.039,.052,.036,.005)
    for(let i=-3;i<=3;i++){
      const width=2*Math.sqrt(.036**2-(i*.009)**2)
      fascia.box(m.matte,x,.039+i*.009,.058,width,.005,.009,0,[.45,0,0])
    }
    fascia.box(m.edge,x,.037,.063,.008,.031,.006)
  }
  fascia.box(m.matte,.36,.065,.041,.407,.004,.004)
  fascia.box(m.chrome,.36,.046,.049,.097,.012,.016,.005)
  const logo=ink(sheet(512,80,p=>{
    p.fillStyle='#192125'
    p.fillRect(0,0,512,80)
    p.fillStyle='#ab2412'
    p.fillRect(392,5,115,70)
    p.fillStyle='#ece4cb'
    p.font='bold 59px sans-serif'
    p.fillText('V L T A V A',16,61,356)
    p.font='bold italic 59px sans-serif'
    p.fillText('GT',402,61,96)
  }))
  fascia.box(m.chrome,.236,-.014,.044,.164,.035,.009,.004)
  fascia.plate(logo,.236,-.014,.049,.157,.025)
  const band=ink(radioBand())
  fascia.box(m.edge,0,-.054,.05,.252,.073,.028,.009)
  fascia.box(m.matte,0,-.054,.063,.246,.067,.017,.007)
  fascia.plate(band,0,-.045,.072,.16,.03)
  for(let i=-3;i<=3;i++){
    const key=i===0?m.chrome:m.edge
    fascia.box(key,i*.019,-.074,.078,.016,.009,.013,.002)
  }
  for(const s of sides){
    fascia.disc(m.chrome,s*.101,-.053,.079,.016,.024,24)
    fascia.disc(m.matte,s*.101,-.053,.092,.013,.005,24)
    fascia.box(m.seam,s*.101,-.045,.095,.0015,.008,.002)
  }
  for(let i=0;i<3;i++){
    const x=-.707+.061*i
    fascia.box(m.matte,x,-.044,.05,.051,.056,.023,.005)
    fascia.box(i===2?m.red:m.face,x,-.043,.065,.033,.046,.019,.004,[.213,0,0])
    fascia.box(m.chrome,x,-.035,.076,.017,.003,.003)
  }
  fascia.finish()
  g.finish()
  return band
}

function windscreen(root,m){
  const g=fittings(root)
  // The driver sits 34 cm to the left of the car's centre. The dashboard
  // therefore extends much farther to the passenger side of the screen.
  const roof=joint(root,'Headlining',.34,.242,-.299)
  const topBand=fittings(roof)
  topBand.box(m.leather,0,0,0,1.648,.046,.09,.019)
  topBand.finish()
  for(const s of sides){
    const base=.34+s*.824
    const top=.34+s*.676
    const bottom=[base,-.315,-.804],peak=[top,.256,-.266]
    g.pipe(m.hood,[bottom,peak],.035)
    g.pipe(m.matte,[[base,-.316,-.783],[top,.257,-.245]],.038)
    g.pipe(m.face,[[base-s*.013,-.316,-.755],[top-s*.013,.257,-.217]],.026)
    g.pipe(m.edge,[[base-s*.037,-.316,-.733],[top-s*.037,.257,-.195]],.002)
    g.box(m.matte,base,-.618,-.391,.084,.766,.864,.032)
    g.box(m.leather,base,-.214,-.749,.113,.09,.219,.041)
    g.box(m.leather,base,-.245,-.391,.088,.048,.854,.021)
    g.box(m.veneer,base-.041*s,-.308,-.391,.027,.063,.85)
    g.box(m.chrome,base-.05*s,-.274,-.391,.011,.008,.864)
    g.pipe(m.hood,[[base,-.246,-.789],[base,-.176,-.097]],.014)
    // Quarter window seals occupy the outer edges on ultrawide displays.
    g.pipe(m.matte,[[base,-.22,-.495],[.34+s*.751,-.021,-.506]],.008)
    g.pipe(m.chrome,[[base-.004*s,-.22,-.489],[.34+s*.747,-.021,-.5]],.003)
  }
  // A convex door mirror is just visible past the driver's quarter-light.
  g.pipe(m.edge,[[-.494,-.203,-.585],[-.561,-.145,-.613],[-.625,-.132,-.596]],.012)
  const axis=[-.09,.426,.1]
  function mirror(mat,z,w,h,d){
    const oval=new T.SphereGeometry(1,28,12).scale(w,h,d)
    g.part(mat,oval,-.672+.41*z,-.118+.08*z,-.584+z,axis)
  }
  mirror(m.chrome,0,.097,.063,.029)
  mirror(m.matte,.005,.092,.058,.027)
  mirror(m.mirror,.012,.087,.053,.024)
  // The bonnet and the two raised fender lines share the exterior paint.
  g.box(m.hood,.34,-.359,-1.37,1.546,.108,1.278,.05,[.058,0,0])
  for(const s of sides){
    const x=.34+s*.749
    g.box(m.hood,x,-.351,-1.371,.197,.16,1.281,.074,[.058,0,0])
    g.pipe(m.matte,[[x-s*.18,-.262,-.924],[x-s*.18,-.346,-1.978]],.0034)
    for(let j=0;j<7;j++){
      g.box(m.matte,.34+s*(.22+.031*j),-.284,-1.091,.011,.005,.109,0,[.058,0,0])
    }
  }
  g.box(m.matte,.34,-.234,-.837,1.661,.032,.198,.013)
  g.box(m.face,.34,-.211,-.887,1.617,.024,.021,.01)
  g.finish()

  // Pivot in the raked plane of the windscreen. The short metal arm and
  // the rubber blade rotate together and park below the driver's sightline.
  const wipers=[]
  const plane=joint(root,'Windscreen',0,-.2,-.89,.78)
  for(const x of bladePivots){
    const pivot=joint(plane,'Wiper',x,0,0)
    const w=fittings(pivot)
    w.disc(m.matte,0,0,0,.014,.022)
    w.pipe(m.matte,[[0,0,0],[-.315,.026,.015],[-.392,.03,.004]],.006,5)
    w.box(m.matte,-.39,.031,0,.424,.012,.012)
    w.box(m.edge,-.39,.034,.005,.381,.002,.004)
    w.finish()
    wipers.push(pivot)
  }
  return {wipers,roof,rain:windscreenRain(plane)}
}

function centreMirror(root,m,camera){
  const mount=joint(root,'Rear-view mirror',.179,.149,-.355)
  const mirror=joint(mount,'Anti-glare glass',0,0,0,.057)
  mirror.rotation.y=-.139
  const housing=fittings(mirror),arm=fittings(mount)
  housing.box(m.matte,0,0,-.013,.248,.088,.034,.016)
  housing.box(m.edge,0,0,.001,.235,.078,.011,.005)
  housing.box(m.matte,0,0,.004,.232,.076,.008,.004)
  housing.box(m.matte,0,-.045,0,.046,.017,.024,.004)
  housing.box(m.edge,0,-.047,.012,.027,.003,.002)
  const glass=new T.MeshBasicMaterial({color:0xc2d3d9,fog:false})
  housing.plate(glass,0,0,.009,.222,.068)
  housing.finish()
  arm.pipe(m.matte,[[0,.013,-.012],[0,.063,-.017],[0,.129,.072]],.008)
  arm.box(m.face,0,.129,.073,.052,.054,.041,.011)
  arm.finish()
  const render=rearView(mount,glass,m.mirror)
  return function drawMirror(renderer,scene,car,time,quality,weather){
    // Retain a clear road view as the lens widens for narrow displays.
    const ratio=Math.tan(camera.fov*PI/360)/.7
    mount.position.x=.179*Math.min(1,camera.aspect/1.49)
    mount.position.y=.149*ratio
    mount.scale.setScalar(.66*Math.min(1,camera.aspect/1.42))
    render(renderer,scene,car,time,quality,weather)
  }
}

export function buildCockpit(scene,camera){
  const root=joint(camera,'Vltava GT · cockpit',0,0,0)
  const m=trimKit()
  const radio=dashboard(root,m)
  const meters=instruments(root,m)
  const {wheel,hands}=steeringWheel(root,m)
  const {wipers,roof,rain}=windscreen(root,m)
  const mirror=centreMirror(root,m,camera)
  let sky=0
  const stripeKits=Object.entries(liveries).map(([name,kit])=>{
    const stripes=joint(root,name,0,0,0)
    const parts=fittings(stripes)
    const paint=enamel('paint',{color:kit.ink,vertexColors:false})
    for(const s of sides)for(const [offset,width] of kit.bands){
      parts.box(paint,.34+s*offset,-.303,-1.37,width,.002,1.176,0,[.058,0,0])
    }
    parts.finish()
    return stripes
  })
  const exterior=scene.getObjectByName('Vltava GT · 1974')?.getObjectByName('paint')?.material
  joinTrim(root)
  root.traverse(obj=>obj.layers.set(2))
  root.visible=false
  const portraits=familyStrip(root)

  function cockpit(visible,car,weather=0,time=performance.now()/1000,settings={}){
    root.visible=visible
    sky=weather
    if(!visible){
      camera.layers.disable(2)
      return
    }
    camera.layers.enable(2)
    portraits.light(weather)
    // Keep the headliner at the edge as portrait screens widen the lens.
    roof.position.y=.242*Math.max(1,Math.tan(camera.fov*PI/360)/.7)
    root.rotation.z=clamp((car.lateral||0)*.0011,-.014,.014)
    if(exterior){
      m.hood.color.copy(exterior.color)
      m.mirror.color.copy(exterior.color)
    }
    for(const kit of stripeKits)kit.visible=kit.name===exterior?.userData.edition
    meters(car,weather,exterior?.userData.signal||0)
    wheel.rotation.z=-car.steer*7.2
    const warm=exterior?.userData.warmth||0
    hands(car,weather,warm)
    rain(weather,time,car,warm)
    const amber=[0,.12,.19][weather]+warm*.33
    radio.color.setHex(settings.radio&&settings.sound!==false?0xffc470:weather?0x615043:0xbbad97)
    m.veneer.emissive.setRGB(amber*.92,amber*.64,amber*.39)
    m.edge.emissive.setRGB(amber*.094,amber*.037,amber*.01)
    m.grip.emissive.setRGB(amber*.75,amber*.55,amber*.32)
    const wipe=weather===2 ? bladeAngle(time) : 0
    for(const blade of wipers)blade.rotation.z=wipe
  }
  cockpit.setPortraits=portraits.update
  cockpit.rearView=(renderer,scene,car,time,quality)=>{
    if(root.visible)mirror(renderer,scene,car,time,quality,sky)
  }
  return cockpit
}
