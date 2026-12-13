import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { addHalo, warmHaloMaterial } from './street.js'

const rubber = 0x141920, metal = 0x919493, ivory = 0xf6e6c1, red = 0xbd1721

// Bake each vehicle's paint, trim and running gear into a single buffered mesh.
// All measurements are in metres with the nose towards +Z.
function coachwork(group) {
  const pieces = []
  function add(geometry, tint, x = 0, y = 0, z = 0) {
    const g = geometry.index ? geometry.toNonIndexed() : geometry
    g.deleteAttribute('uv')
    const rgb = new Float32Array(g.attributes.position.count * 3)
    const color = new THREE.Color(tint)
    for (let i = 0; i < rgb.length; i += 3) color.toArray(rgb, i)
    g.setAttribute('color', new THREE.BufferAttribute(rgb, 3))
    pieces.push(g.translate(x,y,z))
  }
  function box(tint,x,y,z,w,h,d,r = 0) {
    add(r ? new RoundedBoxGeometry(w,h,d,2,r) : new THREE.BoxGeometry(w,h,d),tint,x,y,z)
  }
  function disc(tint,x,y,z,r,length,alongZ = false) {
    const shape = new THREE.CylinderGeometry(r,r,length,24)
    if (alongZ) shape.rotateX(Math.PI/2)
    else shape.rotateZ(Math.PI/2)
    add(shape,tint,x,y,z)
  }
  function rod(tint,a,b,r=.014) {
    const v = new THREE.Vector3(...a), delta = new THREE.Vector3(...b).sub(v)
    const g = new THREE.CylinderGeometry(r,r,delta.length(),7)
    v.lerp(new THREE.Vector3(...b),.5)
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,1,0),delta.normalize()))
    add(g,tint,v.x,v.y,v.z)
  }
  function quad(tint,a,b,c,d,top = tint) {
    const g = new THREE.BufferGeometry()
    g.setAttribute('position',new THREE.Float32BufferAttribute([a,b,c,a,c,d].flat(),3))
    g.computeVertexNormals()
    add(g,tint)
    const sky = new THREE.Color(top)
    for (const i of [2,4,5]) sky.toArray(g.attributes.color.array,i*3)
  }
  // Loft matching rings along the body profile.
  function skin(tint,A,B,highlight) {
    A.forEach((v,i) => {
      const j = (i+1)%A.length
      quad(tint,v,A[j],B[j],B[i],highlight)
    })
  }
  function finish() {
    const mesh = new THREE.Mesh(mergeGeometries(pieces),new THREE.MeshStandardMaterial({
      vertexColors:true, roughness:.39, metalness:.16, side:THREE.DoubleSide
    }))
    mesh.castShadow = mesh.receiveShadow = true
    group.add(mesh)
    pieces.forEach(g=>g.dispose())
  }
  return {box,disc,rod,quad,skin,finish}
}

function lettering(group,text,x,y,z,w,h,background,foreground) {
  const canvas = document.createElement('canvas')
  canvas.width = 512
  canvas.height = Math.round(512*h/w)
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = background
  ctx.fillRect(0,0,canvas.width,canvas.height)
  ctx.font = 'bold ' + Math.round(canvas.height*.86) + 'px Arial, sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillStyle = foreground
  ctx.fillText(text,256,canvas.height*.54,484)
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  map.anisotropy = 4
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w,h),new THREE.MeshBasicMaterial({map,toneMapped:false}))
  mesh.position.set(x,y,z)
  group.add(mesh)
}

function makeTram() {
  const group = new THREE.Group()
  group.name = 'Line 22 · Bílá Hora'
  const {box,disc,rod,quad,skin,finish} = coachwork(group)
  // The curved bow wraps back into straight flanks at the front doors.
  const bow = [[-1.24,6.12],[-1.2,6.42],[-.99,6.68],[-.58,6.89],[0,6.95],[.58,6.89],[.99,6.68],[1.2,6.42],[1.24,6.12]]
  const outline = [...bow,...bow.map(([x,z])=>[-x,-z])]
  const ring = (y,f) => outline.map(([x,z])=>[x*f,y,z*f])
  const profile = [
    [.33,.956,rubber],[.48,.99,red],[.54,1,ivory],[.61,1,red],
    [1.32,1,ivory],[1.47,1,ivory],[2.65,.985,ivory],[2.78,.982,red],
    [2.83,.98,0xb2aba1],[2.96,.965,0xb9b5b1],[3.07,.935,0xcac6bd],[3.14,.875]
  ]
  for(let i=0;i<profile.length-1;i++){
    const [y,s,tint] = profile[i]
    skin(tint,ring(y,s),ring(...profile[i+1]))
  }
  box(0xb9b5b1,0,3.04,0,2.1,.19,11.86,.08)
  box(rubber,0,.4,0,2.12,.28,12.76)
  for(const side of [-1,1]) {
    const X = side*1.235
    for (const center of [-3.35,3.35]) {
      box(0x282728,0,.32,center,1.52,.38,2.35)
      for(const z of [center-.76,center+.76]){
        disc(0x252021,.717*side,.33,z,.33,.138)
        disc(0x665f55,.8*side,.33,z,.23,.05)
        disc(0x343130,.84*side,.33,z,.09,.055)
      }
    }
    for (const z of [-5.4,0,5.4]) {
      if (side===1) {
        box(rubber,X,.5,z,.04,.055,1.44)
        box(rubber,X,1.5,z,.04,2.23,1.45)
        for(let i=0;i<4;i++) {
          const Z = z+(i-1.5)*.352
          box(ivory,X+.03,1.51,Z,.05,2.125,.324)
          box(rubber,X+.067,1.93,Z,.02,1.19,.285,.009)
          box(0x354752,X+.08,1.93,Z,.01,1.12,.23)
          box(red,X+.06,.84,Z,.02,.57,.324)
        }
      } else {
        windowPane(z,1.38)
      }
    }
    for (const direction of [-1,1]) {
      for(let j=0;j<3;j++) windowPane(direction*(1.405+1.315*j),1.275)
    }
    function windowPane(z,w) {
      box(rubber,X,2.062,z,.035,1.132,w,.017)
      const pane = (l,r,y,h,base,sky) => {
        const p = (dy,dz)=>[X+side*.022,dy,z+dz]
        quad(base,p(y,l),p(y,r),p(h,r),p(h,l),sky)
      }
      pane(-w/2+.055,w/2-.055,1.96,2.57,0x15212b,0x7897ad)
      pane(-w/2+.055,w/2-.055,1.55,1.96,0x26373e,0x15212b)
      box(metal,X+side*.028,2.28,z,.02,.022,w-.075)
      box(metal,X+side*.028,2.424,z,.02,.3,.018)
      box(0x494848,X+side*.02,1.5,z,.023,.024,w)
    }
    for(const z of [-4.6,-.85,.85,4.6]) box(0xfb8723,X+side*.01,.744,z,.03,.067,.115)
    box(0x553832,X*1.005,1.315,0,.024,.016,12.15)
    for(let i=0;i<11;i++) box(0x702324,X*1.005,.82+.03*i,-2.62,.02,.012,1.25)
    // Rear and front windscreens are split along the line of the prow.
    for(let i=1;i<bow.length-2;i++){
      const point = (t,y) => {
        const scale = 1.005-(y-1.47)*.012
        const x = THREE.MathUtils.lerp(bow[i][0],bow[i+1][0],t)
        const z = THREE.MathUtils.lerp(bow[i][1],bow[i+1][1],t)
        return [x*scale,y,side*z*scale]
      }
      const pane = (l,r,y,h,base,sky) => quad(base,point(l,y),point(r,y),point(r,h),point(l,h),sky)
      pane(0,1,1.47,2.65,0x15181c,0x181a1d)
      const panePt = (t,y)=>{
        const p=point(t,y)
        p[2]+=side*.008
        return p
      }
      const a = (i === 2 || i === 5) ? .06 : .018
      quad(0x101b23,panePt(a,1.523),panePt(1-a,1.523),panePt(1-a,2.6),panePt(a,2.6),0x7993a1)
      quad(0x283941,panePt(a,1.523),panePt(1-a,1.523),panePt(1-a,1.76),panePt(a,1.83),0x1d282c)
      rod(0x27292a,point(0,1.47),point(0,2.65),.024)
    }
    for (const [r,z,c] of [[.147,6.902,rubber],[.128,6.96,metal],[.105,6.992,0xfff2c5]]) disc(c,.52*side,1.035,z,r,.07,true)
    box(0xff9821,.855*side,1.224,6.803,.132,.061,.088,.024)
    box(0xb22324,.718*side,.918,-6.84,.195,.13,.09,.036)
    rod(rubber,[side*.47,1.55,6.96],[side*.79,2.07,6.89],.015)
    rod(rubber,[side*.63,1.8,6.901],[side*.93,2.39,6.803],.018)
    rod(rubber,[side*1.14,2.59,6.439],[side*1.484,2.323,6.546],.022)
    box(rubber,side*1.486,2.189,6.55,.18,.334,.094,.035)
    box(0x71777a,side*1.486,2.189,6.6,.128,.26,.014)
    box(rubber,0,.52,side*6.92,1.57,.156,.195,.067)
    box(0x403f3d,0,.44,side*7.033,.22,.21,.367,.044)
  }
  const glow = warmHaloMaterial(.55)
  for(const x of [-.52,.52]) {
    const lamp = new THREE.Mesh(new THREE.CircleGeometry(.098,24),new THREE.MeshBasicMaterial({
      color:0xfff6d2, toneMapped:false
    }))
    lamp.position.set(x,1.035,7.03)
    group.add(lamp)
    addHalo(group,glow,x,1.035,7.066,1.32)
  }
  box(ivory,0,2.829,6.752,1.51,.422,.385,.079)
  lettering(group,'22  BÍLÁ HORA',0,2.836,6.95,1.379,.269,'#22231f','#ffe5a7')
  lettering(group,'7246',0,1.19,6.972,.38,.133,'#a61d20','#ffeac6')
  disc(ivory,0,.939,6.957,.104,.032,true)
  disc(red,0,.939,6.98,.074,.022,true)
  rod(ivory,[-.061,.912,7.001],[.062,.968,7.001])
  // Roof vents, cable troughs, insulators and double diamond pantograph.
  for (const z of [-4.39,-1.47,1.47,4.39]){
    box(0x686661,0,3.19,z,1.04,.178,1.45,.058)
    for(let i=-5;i<6;i++) box(0x96948f,0,3.292,z+i*.106,.946,.044,.036)
  }
  for(const side of [-1,1]){
    const x=side*.473
    rod(0x3e3938,[x*1.48,3.18,-4.42],[x*1.48,3.18,4.42],.031)
    box(rubber,x,3.279,3,.14,.319,.14)
    box(0x413837,x,3.396,3,.111,.095,.786)
    for(const end of [-1,1]){
      const elbow = [x,4.533,3+end*1.04]
      rod(0x393133,[x,3.421,3+end*.36],elbow,.039)
      rod(0x463738,elbow,[x,5.66,3+end*.094],.029)
      rod(0x3e3836,elbow,[-x,4.533,3+end*1.04],.019)
    }
    rod(rubber,[side*.89,5.679,3],[side*1.084,5.516,3],.019)
  }
  box(0x403b38,0,5.669,3,1.8,.048,.246)
  finish()
  return group
}

export function makeCar(paint,estate,plate) {
  const car = new THREE.Group()
  car.name = estate ? 'Parked estate' : 'Parked saloon'
  const {box,disc,rod,quad,skin,finish} = coachwork(car)
  const flank = [[-.9,1.932],[-.831,2.104],[-.62,2.172],[0,2.199],[.62,2.172],[.831,2.104],[.9,1.932]]
  const line = [...flank,...flank.map(([x,z])=>[-x,-z])]
  const ring = (y,s,t) => line.map(([x,z])=>[x*s,y,z*t])
  const profile = [
    [.167,.904,.961,0x1e2227],[.246,.971,.993,paint],[.393,1,1,paint],
    [.585,.995,.983,paint],[.688,.98,.963,paint],[.761,.95,.901,paint],[.792,.906,.8]
  ]
  for(let i=0;i<profile.length-1;i++){
    const [y,s,t,tint] = profile[i]
    skin(tint,ring(y,s,t),ring(...profile[i+1]))
  }
  box(paint,0,.746,0,1.595,.09,3.713,.044)
  box(rubber,0,.201,0,1.579,.102,3.77)
  box(rubber,0,.34,2.184,1.18,.16,.042,.02)
  box(0x282725,0,.581,2.145,.753,.204,.128,.035)
  for(let i=-6;i<=6;i++) box(0x525657,i*.052,.581,2.218,.012,.177,.012)
  box(metal,0,.677,2.219,.733,.016,.018)
  disc(metal,0,.61,2.227,.059,.02,true)
  lettering(car,plate,0,.401,2.224,.502,.123,'#dcdacb','#343432')
  const rearPlate = car.children[0].clone()
  rearPlate.rotation.y = Math.PI
  rearPlate.position.z = -2.212
  car.add(rearPlate)
  // Cabin sections differ between roof and boot profiles.
  const rear = estate ? -1.926 : -1.622
  const rearRoof = estate ? -1.684 : -.941
  const yRoof = estate ? 1.482 : 1.379
  const cabin = (x,y,f,b) => [[-x,y,b],[-x,y,f],[x,y,f],[x,y,b]]
  skin(paint,cabin(.839,.767,1.244,rear),cabin(.828,.823,1.187,rear+.047))
  skin(0x101a24,cabin(.828,.823,1.187,rear+.047),cabin(.685,yRoof-.062,.341,rearRoof),0x6a8496)
  skin(paint,cabin(.685,yRoof-.062,.341,rearRoof),cabin(.601,yRoof,.23,rearRoof+.12))
  box(paint,0,yRoof-.01,(.35+rearRoof)/2,1.211,.035,.119-rearRoof,.017)
  for(const s of [-1,1]) {
    const pt=(t,z)=>[s*(.834-.143*t),.823+(yRoof-.885)*t,z]
    rod(paint,pt(0,1.187),pt(1,.341),.034)
    rod(paint,pt(0,rear+.047),pt(1,rearRoof),.049)
    quad(rubber,pt(0,-.294),pt(0,-.184),pt(1,-.221),pt(1,-.328))
    rod(metal,pt(0,rear+.06),pt(0,1.188),.012)
    rod(rubber,pt(1,rearRoof),pt(1,.341),.015)
    if(estate) {
      rod(rubber,pt(0,-1.23),pt(1,-1.18),.034)
      rod(metal,[s*.531,yRoof+.041,rearRoof+.25],[s*.531,yRoof+.041,.132],.024)
    }
    for(const z of [-1.418,1.418]) {
      disc(0x191918,s*.779,.304,z,.332,.267)
      disc(rubber,s*.817,.306,z,.303,.218)
      disc(0x44484b,s*.921,.306,z,.202,.022)
      disc(metal,s*.939,.306,z,.077,.022)
      for(let i=0;i<9;i++){
        const a = i*Math.PI*2/9
        rod(metal,[s*.938,.306,z],[s*.938,.306+.18*Math.cos(a),z+.18*Math.sin(a)],.023)
      }
    }
    for(const z of [-1.071,-.236,.977]) {
      rod(0x363539,[s*.883,.245,z],[s*.901,.579,z],.007)
      rod(0x363539,[s*.901,.579,z],[s*.848,.799,z],.007)
    }
    for(const z of [-.931,-.092]) box(metal,s*.89,.705,z,.034,.036,.158,.017)
    rod(rubber,pt(.041,.978),[s*.991,.925,.821],.038)
    box(paint,s*.977,.931,.845,.211,.116,.147,.05)
    box(0x333a43,s*.977,.931,.772,.167,.074,.024,.011)
    rod(rubber,[s*.893,.328,-1.065],[s*.893,.328,1.065],.015)
    for (const front of [-1,1]) {
      const corners = (x,y,z)=>[x*s,y,front*z]
      const tint = front>0 ? 0xb9c2c5 : 0x9e1312
      const glint = front>0 ? 0xf0f6fd : 0xf43728
      quad(tint,corners(.409,.511,2.202),corners(.773,.526,2.163),corners(.768,.664,2.105),corners(.409,.661,2.159),glint)
      quad(tint,corners(.773,.526,2.163),corners(.852,.531,2.099),corners(.833,.677,2.039),corners(.768,.664,2.105),glint)
      quad(tint,corners(.852,.531,2.099),corners(.909,.549,1.953),corners(.879,.696,1.896),corners(.833,.677,2.039),glint)
      if(front>0) {
        disc(0x7e8890,s*.543,.579,2.186,.066,.013,true)
        disc(0xe9e5d8,s*.543,.579,2.195,.049,.015,true)
      }
      box(0xc4843f,s*.765,.554,front*2.156,.061,.046,.039)
    }
  }
  finish()
  return car
}

export function contactTexture() {
  const c=document.createElement('canvas')
  c.width=c.height=64
  const ctx=c.getContext('2d')
  for(let i=0;i<=12;i++) {
    ctx.fillStyle='rgba(12,9,7,.089)'
    ctx.fillRect(i,i,64-i*2,64-i*2)
  }
  return new THREE.CanvasTexture(c)
}

export function buildTransit(scene,solids) {
  const shadowMat = new THREE.MeshBasicMaterial({map:contactTexture(),transparent:true,depthWrite:false})
  function register(group,x,z,hx,hz){
    const shadow = new THREE.Mesh(new THREE.PlaneGeometry(2.62*hx,2.217*hz),shadowMat)
    shadow.rotation.x=-Math.PI*.5
    shadow.position.y=.019
    group.add(shadow)
    group.position.set(x,0,z)
    scene.add(group)
    const solid={x,z,hx,hz}
    solids.push(solid)
    return solid
  }
  for(const [x,z,c,estate,id] of [
    [-4,50,0x283849,true,'6AA 3781'],
    [-4,1,0x74828a,false,'4AZ 1215'],
    [-4,-17,0x601e25,false,'8AK 3675'],
    [-4,-30,0x343a3b,true,'2AF 8763'],
    [-4,-52,0xcac1ab,true,'1AN 4184']
  ]) {
    const car = makeCar(c,estate,id)
    if(x>0) car.rotation.y=Math.PI
    register(car,x,z,1.01,2.22)
  }
  const tram = makeTram()
  const body = register(tram,0,-1,1.29,7.23)
  body.speed=0
  let dwell = 10, speed = 0, lastTime
  return (time,player,car) => {
    const dt = THREE.MathUtils.clamp(time-(lastTime??time),0,.25)
    lastTime = time
    if(dwell>0) {
      dwell-=dt
      return
    }
    // Approach the stop and any pedestrian crossing with a bounded braking distance.
    const stop = body.z < -1 ? -1-body.z : Infinity
    // Measure from the leading edge. Someone walking beside the front
    // doors is already behind the nose and shouldn't hold the tram there.
    const front = body.z + body.hz
    let clearance=Infinity
    for(const entity of [player,car]){
      if(!entity || Math.abs(entity.x-body.x)>=body.hx+(entity.hx??.29)+.24)continue
      const gap=entity.z-(entity.hz??0)-front
      if(gap>=-.001)clearance=Math.min(clearance,Math.max(0,gap-.97))
    }
    const gap = Math.min(stop,clearance)
    speed=Math.min(5.3,speed+1.55*dt,Math.sqrt(4*gap))
    body.z+=Math.min(gap,speed*dt)
    if(stop<Infinity && body.z>=-1) {
      body.z=-1
      dwell=10
      speed=0
    } else if (body.z>232) {
      body.z=-103
    }
    body.speed=speed
    tram.position.z=body.z
  }
}
