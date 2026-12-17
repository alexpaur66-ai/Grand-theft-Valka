import { carLamps, enamel, vehicleSky, watchSky } from './vehicle-finish.js'
import { makePortrait } from './citizens/portrait.js'
import { liveries } from './liveries.js'
import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { bladeAngle, exteriorWipers } from './windscreen.js'
import { coupeLamps } from './vehicle-optics.js'
import { distantCar, indexed, vehicleLevels } from './vehicle-geometry.js'

// Vltava GT · dimensions in metres. The pivot sits on the pavement, halfway
// between the axles. Local -Z is forward, +X is the passenger side.
const AXLE = 1.24, TRACK = .766, TIRE = .309, CUTOUT = .369
const TAU = Math.PI * 2
const { sin, cos, abs, exp, max } = Math
const { lerp, clamp, damp } = THREE.MathUtils
const sides = [-1, 1]
const silver = 0xfffdf4, black = 0x141619, rubber = 0x222325, gunmetal = 0x393e40
const white = 0xffffff
const vec = a => new THREE.Vector3(...a)
const between = (a,b,t) => a.map((v,i)=>lerp(v,b[i],t))

// Precompute every rigid part, then render once per finish instead of once
// per component. Vertex colours supply the individual shades within a finish.
class Batch {
  constructor() { this.parts = [] }

  add(geometry, tint = white, at = [0,0,0], rotation = [0,0,0]) {
    const g = indexed(geometry)
    g.deleteAttribute('uv')
    const rgb = new Float32Array(3*g.attributes.position.count)
    const col = new THREE.Color(tint)
    for (let i=0;i<rgb.length;i+=3) col.toArray(rgb,i)
    g.setAttribute('color',new THREE.BufferAttribute(rgb,3))
    if (rotation.some(Boolean)) g.applyQuaternion(new THREE.Quaternion().setFromEuler(new THREE.Euler(...rotation)))
    this.parts.push(g.translate(...at))
  }

  surface(nx,ny,sample,tint=white) {
    const points = [], indices = []
    for (let j=0;j<=ny;j++) for (let i=0;i<=nx;i++) {
      points.push(...sample(i/nx,j/ny,i,j))
      if (i<nx && j<ny) {
        const a = i+(nx+1)*j, b = a+nx+1
        indices.push(a,a+1,b,b,a+1,b+1)
      }
    }
    const g = new THREE.BufferGeometry()
    g.setAttribute('position',new THREE.Float32BufferAttribute(points,3))
    g.setIndex(indices)
    g.computeVertexNormals()
    this.add(g,tint)
  }

  box(tint,at,size,r=0,rotation) {
    this.add(r ? new RoundedBoxGeometry(...size,1,r) : new THREE.BoxGeometry(...size),tint,at,rotation)
  }

  oval(tint,at,radii,rotation,n=12) {
    this.add(new THREE.SphereGeometry(1,n,Math.ceil(n*.6)).scale(...radii),tint,at,rotation)
  }

  // Cylinders and rings face +Z before rotation.
  disc(tint,at,r,depth,n=24,rotation) {
    this.add(new THREE.CylinderGeometry(r,r,depth,n).rotateX(Math.PI/2),tint,at,rotation)
  }

  ring(tint,at,r,gauge,n=24,rotation) {
    this.add(new THREE.TorusGeometry(r,gauge,5,n),tint,at,rotation)
  }

  pipe(tint,path,r,steps=path.length-1,radial=5) {
    const points=path.map(vec)
    const curve = points.length===2 ? new THREE.LineCurve3(...points) : new THREE.CatmullRomCurve3(points)
    this.add(new THREE.TubeGeometry(curve,steps,r,radial,false),tint)
  }

  mesh(material,name) {
    const geometry = mergeGeometries(this.parts)
    this.parts.length = 0
    const mesh = new THREE.Mesh(geometry,material)
    mesh.name = name
    mesh.castShadow = name==='paint'
    mesh.receiveShadow = !material.transparent
    return mesh
  }
}

function path(n,fn) {
  return Array.from({length:n+1},(_,i)=>fn(i/n))
}

function finishes(lights) {
  const lit={side:THREE.DoubleSide, vertexColors:true}
  const paint=enamel('paint',{color:0xff870e,roughness:.27,metalness:.16},lights)
  const chrome=enamel('chrome',{roughness:.194,metalness:.85},lights)
  const trim=new THREE.MeshStandardMaterial({...lit,roughness:.68,metalness:.09})
  const glass=enamel('glass',{color:0x142935,roughness:.192,opacity:.478},lights)
  return {paint, chrome, trim, glass}
}

function groups(names) {
  return Object.fromEntries(names.map(k=>[k,new Batch()]))
}
function assemble(parent,batches,materials) {
  for (const [finish,batch] of Object.entries(batches)) {
    if(batch.parts.length) parent.add(batch.mesh(materials[finish],finish))
  }
}

// Cross sections run along Z. Wheel arches interrupt the bottom edge of the
// stamped side panels rather than covering the tyres with black decals.
const belt = z => .794+.032*z-.043*(z/2.06)**4 + .022*exp(-((z-1.42)**2)/.26)
const haunch = z => exp(-((abs(z)-1.24)**2)/.185)
const waist = z => .857+.040*haunch(z)-.093*(z/2.065)**10
const ledge = z => waist(z)-.097-.017*haunch(z)
const crown = (z,u) => belt(z)+.022*(1-u*u)
const edgeY = z => belt(z)-.116+.066*exp(-((z+AXLE)**2)/.13)
const lowerX = (z,y) => {
  const t=clamp((edgeY(z)-y)/(edgeY(z)-.165),0,1)
  return waist(z)-.021*t-.092*t**4-.017*sin(Math.PI*t)**2
}

// These coach lines follow exactly the same profiles as the stamped panels.
// Both special finishes use the original body and share a single draw for
// all of their stripes. Their hidden meshes are excluded from the lap ghost.
function specialFinish(body,scheme,lights){
  const kit=new THREE.Group()
  kit.name='Limited edition'
  const stripes=new Batch()
  const color=new THREE.Color(scheme.ink)
  for(const s of sides){
    for(const [offset,width] of scheme.bands){
      for(const [from,to] of [[-2.052,-1.022],[1.545,2.008],[-.348,.622]]){
        const roof=from>-.5&&from<0
        stripes.surface(4,26,(u,v)=>{
          const x=s*(offset+(u-.5)*width),z=lerp(from,to,v)
          const y=roof?roofCrown(z,x/roofWidth(z)):crown(z,x/ledge(z))
          return [x,y+.003,z]
        })
      }
    }
    for(const y of [.309,.336]){
      stripes.surface(20,1,(u,v)=>{
        const z=lerp(-.802,.81,u),h=y+v*(y===.309?.016:.006)
        return [s*(lowerX(z,h)+.006),h,z]
      })
    }
  }
  const coat=enamel('paint',{color,roughness:.36,metalness:.18},lights)
  kit.add(stripes.mesh(coat,'Coach lines'))
  const c=document.createElement('canvas')
  c.width=c.height=256
  const p=c.getContext('2d')
  p.fillStyle=scheme.ink
  p.fillRect(0,0,256,256)
  p.fillStyle=p.strokeStyle=scheme.mark==='K'?scheme.color:'#10233e'
  p.lineWidth=7
  p.beginPath()
  p.arc(128,128,116,0,TAU)
  p.stroke()
  p.textAlign='center'
  p.font=scheme.mark==='K'?'bold 165px serif':'italic bold 135px sans-serif'
  p.fillText(scheme.mark,124,179,187)
  const map=new THREE.CanvasTexture(c)
  map.colorSpace=THREE.SRGBColorSpace
  map.anisotropy=4
  const decal=enamel('paint',{map,roughness:.36,vertexColors:false},lights)
  const radius=scheme.mark==='K'?.115:.165
  for(const s of sides){
    const geometry=new THREE.CircleGeometry(radius,40)
    // Bend each roundel to fit the door instead of hovering over the sill.
    const attr=geometry.attributes.position
    for(let i=0;i<attr.count;i++){
      const y=.516+attr.getY(i),z=-.11-s*attr.getX(i)
      attr.setXYZ(i,s*(lowerX(z,y)+.007),y,z)
    }
    geometry.computeVertexNormals()
    const door=new THREE.Mesh(geometry,decal)
    kit.add(door)
  }
  kit.traverse(o=>{o.userData.cosmetic=true})
  kit.visible=false
  body.add(kit)
  return kit
}

function bodywork({paint,trim,chrome}) {
  const rows=[]
  function straight(a,b,count) {
    for(let j=0;j<=count;j++) rows.push([lerp(a,b,j/count),.165])
  }
  straight(-2.055,-AXLE-CUTOUT,8)
  for(const axle of sides) {
    for(let k=0;k<=24;k++) {
      const t=k*Math.PI/24
      rows.push([axle*AXLE-CUTOUT*cos(t),TIRE+CUTOUT*sin(t)])
    }
    if(axle<0) straight(-AXLE+CUTOUT,AXLE-CUTOUT,18)
  }
  straight(AXLE+CUTOUT,2.055,8)

  for(const side of sides) {
    paint.surface(rows.length-1,10,(_,v,i)=>{
      const [z,low]=rows[i], y=lerp(low,edgeY(z),v)
      return [side*lowerX(z,y),y,z]
    })
    // Shoulder crease transitioning smoothly into the bonnet and rear deck.
    paint.surface(rows.length-1,7,(_,v,i)=>{
      const z=rows[i][0], a=v*Math.PI/2
      return [side*lerp(ledge(z),waist(z),cos(a)),lerp(edgeY(z),belt(z),sin(a)),z]
    })
    for(const axle of sides) {
      const arc=(t,r) => {
        const a=clamp(t,0,1)*Math.PI
        const z=axle*AXLE-r*cos(a)
        const y=TIRE+r*sin(a)-max(0,abs(t-.5)-.5)*1.42
        return [side*(lowerX(z,y)+.002),y,z]
      }
      const samples=[-.1,...path(24,t=>t),1.1]
      // Roll each fender lip into its wheel well and taper it into the panel.
      paint.surface(26,3,(_,v,i,j)=>{
        const [x,y,z]=arc(samples[i],CUTOUT+.031*v)
        return [x+side*[.008,.011,.007,0][j],y,z]
      })
      trim.surface(26,1,(_,v,i)=>{
        const [,y,z]=arc(samples[i],CUTOUT+.02*v)
        const [lip]=arc(samples[i],CUTOUT)
        return [lerp(lip+side*.008,side*(axle<0?.455:.56),v),y,z]
      },black)
      trim.box(black,[side*(axle<0?.467:.57),.41,axle*AXLE],[.025,.607,.739])
    }

    // Sill, mechanical shut lines, door pulls and side air inlets.
    trim.box(black,[side*.786,.176,0],[.052,.065,1.688],.019)
    chrome.box(silver,[side*.81,.201,0],[.018,.017,1.67])
    for(const [height,w] of [[.251,.039],[.286,.009]]) {
      paintStripe(trim,side,height,w,-.808,.807)
    }
    const seam = [[-.789,0],[-.779,.082],[-.765,.19],[-.751,.28],
      [-.723,.35],[-.668,.381],[-.372,.37],[.102,.378],[.405,.385],[.511,.349],
      [.549,.256],[.56,.14],[.566,.063],[.566,0]]
    trim.pipe(black,seam.map(([z,d])=>{
      const y=edgeY(z)-d
      return [side*(lowerX(z,y)+.003),y,z]
    }),.0035,38,5)
    for(const z of [-.789,.566]) {
      trim.pipe(black,path(8,t=>{
        const a=t*Math.PI/2
        return [side*(lerp(ledge(z),waist(z),cos(a))+.001),
          lerp(edgeY(z),belt(z),sin(a))+.001,z]
      }),.0032,8,4)
    }
    const x=side*lowerX(.394,.602)
    trim.box(black,[x,.608,.394],[.028,.051,.172],.013)
    chrome.box(silver,[x+side*.017,.618,.394],[.037,.024,.153],.01)
    chrome.disc(silver,[x+side*.012,.57,.45],.015,.009,12,[0,Math.PI/2,0])
    for(let k=0;k<4;k++) {
      const y=.542+k*.032
      trim.surface(8,1,(t,h)=>{
        const z=.614+.225*t, py=y+.018*h+.018*t
        return [side*(lowerX(z,py)+.004),py,z]
      },black)
    }
    const repeater=lowerX(-1.757,.541)
    trim.box(black,[side*repeater,.541,-1.757],[.026,.061,.118],.011,[0,side*.174,0])
    chrome.box(0xff9827,[side*(repeater+.014),.541,-1.757],[.017,.041,.093],.008,[0,side*.174,0])
  }
  // Body caps and horizontal deck. No opaque top spans the glazed cabin.
  for (const end of sides) {
    const tip=end*2.055
    paint.surface(4,10,(u,t)=>{
      const y=lerp(.165,edgeY(tip),t)
      return [(2*u-1)*lowerX(tip,y),y,tip]
    })
    paint.surface(22,7,(u,v)=>{
      const q=2*u-1,a=v*Math.PI/2
      const w=lerp(ledge(tip),waist(tip),cos(a))
      return [q*w,lerp(edgeY(tip),crown(tip,q),sin(a)),tip]
    })
    paint.surface(22,18,(u,t)=>{
      const q=2*u-1
      const z=lerp(end<0 ? -1.02 : 1.54,end*2.055,t)
      return [q*ledge(z),crown(z,q),z]
    })
    trim.box(black,[0,.184,end*1.831],[1.315,.096,.409])
  }
  trim.box(black,[0,.198,0],[.96,.096,3.55])
  trim.box(black,[0,.188,0],[1.577,.093,1.651])
}

function paintStripe(trim,side,y,w,start,end) {
  trim.surface(14,1,(u,v)=>{
    const z=lerp(start,end,u), h=y+(v-.5)*w
    return [side*(lowerX(z,h)+.004),h,z]
  },0x2d2722)
}

const roofWidth = z => .618+.014*cos(4*(z-.11))
const roofHeight = z => 1.249+.035*cos(4.4*(z-.11))
const roofCrown = (z,u) => roofHeight(z)+.05*(1-u*u)
const windshieldZ = (end,t,q=1) => end<0
  ? lerp(-1.02+.075*q*q,-.352+.027*q*q,t)
  : lerp(1.54-.068*q*q,.627-.034*q*q,t)

function glassPoint(end,q,t,offset=0,out=[]){
  const bottom=windshieldZ(end,0,q), top=windshieldZ(end,1,q)
  const w=lerp(ledge(bottom),roofWidth(top),t)
  const y=lerp(crown(bottom,q),roofCrown(top,q),t)
  const bulge=sin(t*Math.PI)*(1-q*q)*.029
  out[0]=q*w
  out[1]=y+offset*.67+bulge
  out[2]=windshieldZ(end,t,q)+end*(offset+bulge)
  return out
}

function greenhouse({paint,trim,chrome,glass}) {
  paint.surface(20,14,(u,v)=>{
    const q=2*u-1, z=lerp(windshieldZ(-1,1,q),windshieldZ(1,1,q),v)
    return [q*roofWidth(z),roofCrown(z,q),z]
  })
  for(const end of sides) {
    // A broad curved windscreen sits flush in the painted pillars.
    const screen=glassPoint.bind(null,end)
    const borders=[-1,-.913,.913,1], thresholds=[0,.052,.933,1]
    for(let i=0;i<3;i++) for(let j=0;j<3;j++){
      const pane=i===1&&j===1
      const skin=pane?glass:paint
      skin.surface(i===1?20:2,j===1?7:1,(u,v)=>
        screen(lerp(borders[i],borders[i+1],u),lerp(thresholds[j],thresholds[j+1],v)))
    }
    // Cowl and rear parcel deck close the curved lower edges.
    paint.surface(24,2,(u,v)=>{
      const q=2*u-1, z=windshieldZ(end,0,q*v)
      return [q*ledge(z),crown(z,q),z]
    })
    for(const t of [.052,.933]){
      trim.pipe(black,path(20,u=>screen(-.92+1.84*u,t)),.016)
      chrome.pipe(silver,path(20,u=>screen(-.92+1.84*u,t,.014)),.004)
    }
    for(const s of sides){
      trim.pipe(black,path(9,v=>screen(s*.913,lerp(.052,.937,v))),.015)
      chrome.pipe(silver,path(9,v=>screen(s*.913,lerp(.052,.937,v),.014)),.005)
    }
    if(end>0){
      for(let j=1;j<=7;j++){
        trim.pipe(0x86522d,path(12,u=>screen(1.74*u-.87,.052+.101*j,.002)),.00125,12,3)
      }
    }
  }

  for(const s of sides){
    const lower = t => windshieldZ(-1,t)
    const upper = t => windshieldZ(1,t)
    const sidePane=(z,t,d=0)=>{
      const ratio=(z-lower(t))/(upper(t)-lower(t))
      const a=lerp(lower(0),upper(0),ratio), b=lerp(lower(1),upper(1),ratio)
      const x=lerp(ledge(a),roofWidth(b),t)+.017*sin(t*Math.PI)*sin(ratio*Math.PI)
      return [s*(x+d),lerp(belt(a),roofHeight(b),t),z]
    }
    const front = t=>lower(t)+.064
    const rear = t=>upper(t)-lerp(.312,.092,t)
    for(const [a,b] of [[lower,front],[rear,upper]]) {
      paint.surface(4,9,(u,t)=>sidePane(lerp(a(t),b(t),u),t))
    }
    glass.surface(22,9,(u,t)=>sidePane(lerp(front(t),rear(t),u),t))
    for(const t of [0,1]) {
      const rail=u=>lerp(front(t),rear(t),u)
      trim.pipe(black,path(20,u=>sidePane(rail(u),t)),.016)
      chrome.pipe(silver,path(20,u=>sidePane(rail(u),t,.014)),.007)
    }
    for(const line of [front,rear]){
      trim.pipe(black,path(9,t=>sidePane(line(t),t)),.017)
      chrome.pipe(silver,path(9,t=>sidePane(line(t),t,.016)),.006)
    }
    // Quarter glass, door divider and sail panel louvres.
    const pillar=t=>lerp(.565,.292,t)
    trim.surface(1,10,(u,t)=>sidePane(pillar(t)+.046*(u-.5),t,.005),rubber)
    chrome.pipe(silver,path(10,t=>sidePane(pillar(t),t,.013)),.006)
    trim.pipe(black,path(8,u=>sidePane(-.478,.642*u,.004)),.011)
    for(let k=0;k<4;k++){
      const t=.148+k*.092
      trim.surface(4,1,(u,v)=>{
        const h=t+v*.035
        return sidePane(lerp(rear(h),upper(h),.177+.65*u),h,.004)
      },black)
    }
    // Bullet mirror on a short metal stalk.
    chrome.pipe(silver,[[s*.763,.769,-.656],[s*.86,.815,-.65],[s*.933,.892,-.637]],.016,4,8)
    chrome.oval(silver,[s*.943,.907,-.642],[.091,.055,.083],[0,-s*.174,0])
    trim.oval(black,[s*.943,.907,-.595],[.084,.05,.024],[0,-s*.174,0])
    chrome.oval(0xc3d3de,[s*.943,.907,-.58],[.077,.044,.017],[0,-s*.174,0])
  }
}

function interior({trim,chrome}) {
  const hide=0x5b3625, leather=0x3f261e
  trim.box(black,[0,.512,.245],[1.381,.364,2.526])
  trim.box(black,[0,.783,1.14],[1.404,.075,.767],.03,[.038,0,0])
  trim.box(gunmetal,[0,.727,-.717],[1.385,.106,.535],.049)
  trim.box(hide,[0,.685,-.445],[1.24,.117,.034],.014)
  trim.box(black,[-.365,.772,-.55],[.424,.162,.26],.069)
  for(const x of [-.455,-.323]) {
    chrome.disc(silver,[x,.769,-.412],.052,.023)
    trim.disc(black,[x,.769,-.399],.046,.009)
  }
  trim.pipe(black,[[0,1.237,-.327],[0,1.17,-.322]],.009)
  trim.box(black,[0,1.159,-.328],[.25,.069,.036],.016)
  chrome.box(silver,[0,1.159,-.31],[.218,.05,.007])
  for(const side of sides){
    const x=side*.361
    // Upholstered doors shield the stamped panels from the passenger cabin.
    trim.box(leather,[side*.728,.5605,.0626],[.048,.431,1.616],0,[-.031,0,0])
    trim.box(black,[side*.702,.769,.23],[.046,.029,1.952],0,[-.031,0,0])
    chrome.box(silver,[side*.698,.68,-.19],[.018,.021,.135])
    trim.box(leather,[x,.798,.298],[.496,.518,.127],.063,[.231,0,0])
    trim.box(hide,[x,.882,.248],[.398,.309,.114],.053,[.231,0,0])
    for(let i=-3;i<=3;i++) {
      trim.box(0x382924,[x+.047*i,.865,.185],[.006,.222,.019],0,[.231,0,0])
    }
    for(const dx of [-.08,.08]) {
      chrome.pipe(silver,[[x+dx,1.027,.357],[x+dx,1.129,.385]],.009)
    }
    trim.box(leather,[x,1.109,.382],[.294,.134,.116],.051,[.102,0,0])
    trim.oval(0x313334,[x,.828,1.069],[.151,.019,.082])
    trim.box(leather,[x,.706,.764],[.519,.362,.165],.056,[.341,0,0])
  }
  const hub=[-.361,.819,-.296]
  trim.ring(black,hub,.158,.014,24,[-.406,0,0])
  trim.disc(black,hub,.041,.093,18,[-.406,0,0])
  for(const angle of [0,Math.PI,1.5*Math.PI]){
    chrome.pipe(silver,[hub,[hub[0]+.157*cos(angle),hub[1]+.144*sin(angle),hub[2]-.062*sin(angle)]],.013)
  }
}

function makeDriver(materials) {
  const group = new THREE.Group()
  group.name = 'Driver'
  const {trim}=groups(['trim'])
  const fabric=0x202c33, skin=0xc28b6a
  trim.oval(fabric,[-.361,.807,.068],[.227,.254,.141],[.171,0,0],16)
  trim.oval(skin,[-.361,1.006,.076],[.062,.101,.065])
  for(const s of sides) {
    const x=-.361, hand=[x+s*.138,.893,-.323]
    trim.pipe(fabric,[[x+s*.115,.932,.036],[x+s*.219,.873,.014],[x+s*.215,.741,-.088],
      [x+s*.157,.863,-.29]],.051,8,7)
    trim.oval(0x653a2b,hand,[.039,.042,.044])
    trim.pipe(0x3f5159,[[x+s*.092,.971,.005],[x+s*.053,.933,-.044],[x,.894,-.054]],.017,4)
  }
  trim.pipe(black,[[-.538,.953,.064],[-.50,.922,-.011],[-.391,.827,-.07],[-.189,.678,-.07]],.019,8)
  group.add(trim.mesh(materials.trim,'Pilot'))

  // The driver shares the portrait rig of the on-foot cast. A lighter
  // version is enough behind the rear windscreen in the chase view.
  const head=new THREE.Group()
  const face=vehicleLevels(makePortrait(2,true),makePortrait(2,false),5.2)
  face.traverse(o=>{o.userData.cosmetic=true})
  face.rotation.y=Math.PI
  face.position.y=.097
  head.position.set(-.361,.999,.076)
  head.add(face)
  group.add(head)
  return {group,head}
}

function badgeMap(plate) {
  const canvas=document.createElement('canvas')
  canvas.width=plate?768:1024
  canvas.height=plate?176:160
  const p=canvas.getContext('2d')
  if(plate) {
    // Pressed ivory enamel, dark rolled edge and two inspection stamps.
    // Keep the GT's original registration, without a modern EU band.
    const ivory=p.createLinearGradient(0,0,0,176)
    for(const [t,col] of [[0,'#908266'],[.11,'#e1dccc'],[.4,'#fffbee'],[1,'#c7c1ad']]){
      ivory.addColorStop(t,col)
    }
    p.fillStyle=ivory
    p.fillRect(0,0,768,176)
    p.lineWidth=7
    p.strokeStyle='#282931'
    p.strokeRect(7,7,754,162)
    p.strokeStyle='#f9f8eb'
    p.lineWidth=2
    p.strokeRect(15,15,738,146)
    p.font='bold 142px sans-serif'
    p.textAlign='left'
    for(const [colour,dy] of [['#fffdeb',4],['#858474',-3],['#171818',0]]){
      p.fillStyle=colour
      p.fillText('1AV',48,138+dy,272)
      p.fillText('1974',394,138+dy,326)
    }
    for(const y of [55,121]){
      p.beginPath()
      p.arc(357,y,20,0,TAU)
      p.fillStyle=y<60?'#aa4138':'#5f795b'
      p.fill()
      p.strokeStyle='#efeada'
      p.stroke()
      for(let i=0;i<12;i++){
        p.fillStyle='#eee4c9'
        p.fillRect(356+16*cos(TAU*i/12),y-1+16*sin(TAU*i/12),2,2)
      }
    }
    p.font='bold 15px sans-serif'
    p.fillStyle='#eee4c9'
    p.fillText('74',349,60)
    p.fillText('75',349,126)
  } else {
    p.fillStyle='#16191a'
    p.fillRect(0,0,1024,160)
    const metal=p.createLinearGradient(0,18,0,142)
    for(const [t,col] of [[0,'#ffffff'],[.46,'#dedede'],[.5,'#8e8d89'],[1,'#fbedd5']]) metal.addColorStop(t,col)
    p.fillStyle=metal
    p.font='bold 134px sans-serif'
    p.fillText('V L T A V A',16,132,733)
    p.fillStyle='#aa1708'
    p.fillRect(774,12,244,138)
    p.fillStyle='#fff3d4'
    p.font='italic bold 133px sans-serif'
    p.fillText('GT',795,130,202)
  }
  const map=new THREE.CanvasTexture(canvas)
  map.colorSpace=THREE.SRGBColorSpace
  map.anisotropy=4
  return map
}

function lettering(body,{chrome,trim}) {
  const map=badgeMap(true)
  const registration=new THREE.MeshStandardMaterial({map,bumpMap:map,bumpScale:.0011,roughness:.48})
  const back=registration.clone()
  back.emissiveMap=map
  watchSky(back,(index)=>{
    const glow=[0,.18,.43][index]
    back.emissive.setRGB(glow,glow*.84,glow*.52)
  })
  const badge=new THREE.MeshStandardMaterial({map:badgeMap(false),roughness:.26})
  for(const end of sides){
    const y=end>0?.505:.274, z=end>0?2.104:2.129
    trim.box(black,[0,y,(z-.013)*end],[.552,.137,.021],.009)
    const plate=new THREE.Mesh(new THREE.PlaneGeometry(.526,.121),end>0?back:registration)
    plate.position.set(0,y,z*end)
    if(end<0)plate.rotation.y=Math.PI
    body.add(plate)
    for(const side of sides){
      chrome.disc(silver,[.243*side,y,(z+.002)*end],.0058,.005,8)
      trim.box(rubber,[.243*side,y,(z+.005)*end],[.006,.0016,.0012])
    }
  }
  for(const s of sides){
    chrome.box(silver,[s*.218,.586,2.095],[.051,.023,.034],.008)
    trim.box(0xdac6a0,[s*.218,.578,2.105],[.044,.008,.021])
  }
  chrome.box(silver,[0,.631,2.088],[.396,.061,.021],.009)
  const wordmark=new THREE.Mesh(new THREE.PlaneGeometry(.382,.053),badge)
  wordmark.position.set(0,.631,2.1)
  body.add(wordmark)
}

function fixtures({paint,trim,chrome}) {
  // Thin wraparound brightwork with two rubber over-riders on each bumper.
  for(const end of sides){
    const y=end<0?.321:.337
    chrome.box(silver,[0,y,2.061*end],[1.571,.091,.115],.039)
    trim.box(rubber,[0,y,2.115*end],[1.493,.03,.021],.008)
    for(const s of sides){
      trim.box(black,[s*.354,y,end*2.08],[.06,.139,.096],.019)
      chrome.box(silver,[s*.778,y,1.995*end],[.077,.091,.205],.033,[0,-s*end*.335,0])
      trim.box(rubber,[s*.812,y,1.999*end],[.023,.031,.194],0,[0,-s*end*.335,0])
    }
  }
  // The Kamm tail combines four individually bevelled lenses with a recessed
  // black surround, twin reversing lamps and horizontal reflector ribs.
  chrome.box(silver,[0,.558,2.044],[1.509,.263,.061],.029)
  trim.box(black,[0,.557,2.063],[1.483,.241,.042],.019)
  for(const s of sides){
    for(const x of [.431,.635]) {
      const centre=x*s
      chrome.disc(silver,[centre,.558,2.084],.098,.023,28)
      trim.disc(black,[centre,.558,2.097],.089,.014,28)
      chrome.ring(0xece6d0,[centre,.558,2.108],.085,.0027,24)
    }
    for(let i=0;i<5;i++){
      trim.box(gunmetal,[s*.303,.498+i*.03,2.085],[.034,.009,.012])
    }
    // Small side repeaters remain visible when turning.
    const x=lowerX(1.849,.586)
    chrome.box(silver,[s*x,.586,1.849],[.029,.064,.175],.011,[0,-s*.208,0])
    trim.box(0xd64917,[s*(x+.013),.586,1.849],[.02,.049,.156],.009,[0,-s*.208,0])
  }
  // Mechanical filler cap on the left quarter, with a folded thumb tab.
  const flap=-lowerX(1.746,.707)
  const axis=[0,-1.34,.0]
  trim.disc(black,[flap-.002,.707,1.746],.046,.009,30,axis)
  chrome.disc(silver,[flap-.008,.707,1.746],.042,.011,30,axis)
  trim.disc(gunmetal,[flap-.014,.707,1.746],.035,.004,30,axis)
  chrome.box(silver,[flap-.018,.707,1.746],[.014,.016,.06],.006,[0,.23,0])
  // A shallow kick along the trailing edge catches light from above.
  paint.surface(24,5,(u,v)=>{
    const x=2*u-1, h=.034*(1-x**6)
    return [x*.66,crown(2.04,x)+h*sin(v*Math.PI)-.004,2.008+.06*v]
  })
  trim.pipe(black,path(24,u=>[(2*u-1)*.612,.787-.015*(2*u-1)**2,2.056]),.0035)
  chrome.disc(silver,[0,.741,2.061],.021,.009,14)
  trim.box(black,[0,.741,2.066],[.004,.021,.004])
  // Dark rear valance with a pair of flared exhaust tips.
  trim.box(black,[0,.178,2.01],[1.255,.084,.103],.034)
  for(const x of [-.54,-.434]) {
    const tip=(r,z,u)=>[x+r*cos(TAU*u),.157+r*sin(TAU*u),z]
    chrome.surface(24,2,(u,v)=>tip(.044+.004*v,1.936+.19*v,u),0xe0dcd1)
    chrome.ring(silver,[x,.157,2.125],.045,.004,24)
    trim.surface(24,1,(u,v)=>tip(.041,2.032+.094*v,u),0x1e1d1b)
    trim.disc(0x08090a,[x,.157,2.029],.041,.01,24)
  }

  // Twin headlamps inset into a narrow dark radiator grille.
  chrome.box(silver,[0,.506,-2.047],[1.495,.25,.06],.025)
  trim.box(black,[0,.506,-2.064],[1.465,.23,.041],.02)
  for(let i=-5;i<=5;i++) {
    chrome.box(0x96948f,[0,.507+i*.019,-2.084],[.713,.005,.014])
  }
  for(const s of sides) {
    for(const x of [.436,.627]){
      const r=x<.5?.078:.096
      chrome.disc(silver,[s*x,.506,-2.089],r,.038,24)
      trim.disc(rubber,[s*x,.506,-2.108],r-.007,.009,24)
      chrome.ring(0xece6d0,[s*x,.506,-2.114],r-.011,.0024,24)
    }
    chrome.box(silver,[s*.546,.241,-2.057],[.231,.059,.044],.013)
    trim.box(0xff841b,[s*.546,.241,-2.081],[.209,.043,.018],.008)
  }
  chrome.disc(silver,[0,.51,-2.092],.066,.022)
  trim.disc(black,[0,.51,-2.105],.053,.009)
  for(const s of sides) chrome.pipe(silver,[[s*.039,.536,-2.112],[0,.481,-2.112]],.007)
  trim.box(black,[0,.166,-2.028],[1.47,.051,.137],.024)

  // Rear-engine cooling slots and body seams follow the shape of the deck.
  const deck=(u,z,h=0)=>[u*ledge(z),crown(z,u)+h,z]
  for(const s of sides) {
    for(let i=0;i<8;i++){
      const z=1.612+i*.039
      trim.surface(7,1,(t,h)=>deck(s*(.055+.666*t),z+h*.027,.006),black)
      paint.surface(7,1,(t,h)=>deck(s*(.055+.666*t),z-.012+h*.012,.004+.007*h))
    }
    trim.pipe(black,path(20,t=>deck(s*.768,1.57+t*.427,.002)),.0035,16,4)
    trim.pipe(black,path(24,t=>deck(s*.69,-2.003+t*.983,.003)),.004,24,4)
    paint.surface(16,3,(u,v)=>deck(s*(.603+.058*v),-1.955+.866*u,.015*sin(Math.PI*v)*sin(Math.PI*u)))
    for(let i=0;i<7;i++){
      const x=.265+.037*i
      trim.pipe(black,[deck(s*x,-1.185,.004),deck(s*x,-1.064,.004)],.007,1,5)
    }
  }
  for(const z of [-2.003,1.57,1.997]) {
    trim.pipe(black,path(22,t=>deck((t*2-1)*(z<0?.69:.768),z,.003)),.003,22,4)
  }
}

// Raised lettering on the sidewall follows the tyre around the axle. A
// single greyscale relief is reused for every wheel, including both sides.
function sidewall(){
  const c=document.createElement('canvas')
  c.width=c.height=512
  const p=c.getContext('2d')
  p.fillStyle='#353638'
  p.fillRect(0,0,512,512)
  p.translate(256,256)
  p.textAlign='center'
  function ring(text,at,r,step,size){
    p.font='bold '+size+'px sans-serif'
    for(let i=0;i<text.length;i++){
      p.save()
      p.rotate(at+(i-(text.length-1)/2)*step)
      p.fillStyle='#191b1d'
      p.fillText(text[i],0,2-r)
      p.fillStyle='#757473'
      p.fillText(text[i],0,-r)
      p.restore()
    }
  }
  ring('VLTAVA TOURING',0,209,.087,23)
  ring('205/60 R15',Math.PI,209,.084,22)
  ring('RADIAL',Math.PI/2,212,.057,13)
  ring('TUBELESS',-Math.PI/2,212,.057,13)
  for(const [r,w,ink] of [[191,2,'#78787a'],[194,1,'#151616'],[238,4,'#545558'],[241,2,'#1c1e1f']]){
    p.beginPath()
    p.arc(0,0,r,0,TAU)
    p.lineWidth=w
    p.strokeStyle=ink
    p.stroke()
  }
  for(let i=0;i<144;i++){
    p.rotate(TAU/144)
    p.fillStyle=i%6?'#1e2021':'#67696a'
    p.fillRect(-1,238,2,6)
  }
  const map=new THREE.CanvasTexture(c)
  map.colorSpace=THREE.SRGBColorSpace
  map.anisotropy=4
  const finish=new THREE.MeshStandardMaterial({map,bumpMap:map,bumpScale:.0013,roughness:.72})
  const width=.286
  const profile=[[.107,.203],[.11,.212],[.113,.23],[.114,.246],[.11,.265],[.104,.278]]
  const geometry=new THREE.LatheGeometry(profile.reverse().map(([x,r])=>new THREE.Vector2(r,x)),56)
  geometry.rotateZ(-Math.PI/2)
  const {position,uv}=geometry.attributes
  for(let i=0;i<position.count;i++){
    uv.setXY(i,.5-position.getZ(i)/(2*width),.5+position.getY(i)/(2*width))
  }
  const mesh=new THREE.Mesh(geometry,finish)
  mesh.receiveShadow=true
  mesh.name='Vltava touring radial'
  mesh.userData.cosmetic=true
  return mesh
}

// A wheel is modelled once around its X axle. The five machined spokes,
// pressed rim, brake disc and tyre rotate as a unit. The caliper follows
// the steering knuckle. Beyond five metres a lighter assembly takes over.
function wheelTemplate(materials,detailed) {
  const {chrome,trim}=groups(['chrome','trim'])
  const rotation=[0,Math.PI/2,0]
  const radial=(x,r,t)=>[x,r*cos(t),r*sin(t)]
  const n=detailed?56:24
  function revolve(batch,tint,profile,steps=n) {
    batch.surface(steps,profile.length-1,(u,v,i,j)=>radial(...profile[j],TAU*u),tint)
  }
  const wheel=new THREE.Group()
  if(detailed){
    wheel.add(sidewall())
    revolve(trim,0x353639,[[-.093,.165],[-.112,.226],[-.103,.278],[-.079,.305],
      [-.043,.307],[-.038,.3],[-.034,.307],[.034,.307],[.038,.3],[.043,.307],
      [.079,.305],[.103,.278],[.108,.239],[.103,.204],[.09,.164]])
    for(const s of sides)for(let j=0;j<42;j++){
      trim.surface(4,1,(u,v,i)=>radial(
        s*[.006,.034,.045,.079,.095][i],
        [.309,.309,.309,.307,.292][i],TAU*j/42+.069*u+.025*v
      ),0x191b1d)
    }
  }else{
    revolve(trim,0x343638,[[-.103,.212],[-.097,.279],[-.077,.307],
      [.077,.307],[.102,.277],[.112,.243],[.106,.201]])
  }
  revolve(chrome,silver,[[.092,.207],[.113,.202],[.11,.191],[.085,.18],[.055,.165]])
  trim.disc(black,[.026,0,0],.185,.045,n,rotation)
  chrome.disc(0x646565,[.051,0,0],.148,.008,n,rotation)
  if(detailed){
    revolve(trim,0x262a2b,[[.087,.186],[.088,.18],[.076,.174]])
    revolve(chrome,0xb7b5b2,[[.056,.114],[.056,.131],[.056,.148]],36)
    for(const r of [.119,.143])revolve(trim,0x444444,[[.057,r-.001],[.057,r+.001]],36)
    const v=-TAU/10
    trim.disc(rubber,radial(.107,.183,v),.006,.034,8,rotation)
    chrome.disc(silver,radial(.124,.183,v),.005,.009,8,rotation)
  }
  for(let i=0;i<5;i++){
    const a=TAU*i/5
    const spoke=(t,v,d)=>radial(
      .091+.012*cos(v*TAU)+.011*sin(t*Math.PI)-d,.044+.145*v,a+(t-.5)*lerp(.96,.333,v))
    chrome.surface(detailed?6:3,detailed?5:3,(t,v)=>spoke(t,v,0),0xebe6d9)
    for(const edge of [0,1]) {
      chrome.surface(1,detailed?5:2,(t,v)=>spoke(edge,v,t*.019),0x838486)
    }
    if(detailed) {
      trim.surface(4,5,(t,v)=>spoke(.5+(t-.5)*(.46+.09*sin(Math.PI*v)),.16+.77*v,-.00285),gunmetal)
      trim.disc(black,radial(.11,.042,a),.012,.013,8,rotation)
      chrome.disc(silver,radial(.119,.042,a),.007,.014,6,rotation)
    }else{
      trim.surface(2,3,(t,v)=>spoke(.25+t*.5,.16+.77*v,-.004),gunmetal)
    }
  }
  chrome.disc(silver,[.084,0,0],.056,.035,16,rotation)
  trim.disc(gunmetal,[.104,0,0],.031,.01,16,rotation)
  trim.disc(0x991514,[.111,0,0],.022,.008,16,rotation)
  if(detailed){
    chrome.ring(silver,[.114,0,0],.024,.002,24,rotation)
    for(const s of sides)chrome.pipe(silver,[[.116,.008,.012*s],[.116,-.011,0]],.0019,1,5)
  }
  assemble(wheel,{chrome,trim},materials)
  return wheel
}

function brakeCaliper(materials){
  const caliper=new Batch()
  caliper.box(0x984121,[.055,.02,.137],[.034,.092,.057],.011,[-.14,0,0])
  caliper.box(0x743121,[.069,.021,.133],[.011,.032,.048],.005,[-.14,0,0])
  for(const y of [-.012,.053])caliper.disc(0x9b9793,[.073,y,.132],.006,.005,6,[0,Math.PI/2,0])
  const part=caliper.mesh(materials.trim,'Brake caliper')
  part.userData.cosmetic=true
  return part
}

function contactShadow() {
  // Smooth, rounded ambient shadow under the sill and denser contact
  // directly below each tyre. This also anchors the car in building shade.
  const pixels=new Uint8Array(128*256*4)
  for(let y=0;y<256;y++) for(let x=0;x<128;x++) {
    const dx=abs(x-63.5), dy=abs(y-127.5)
    const edge=Math.hypot(max(0,dx-23),max(0,dy-71))
    const falloff=.69*exp(-((edge/24)**2))
    const tire=.9*exp(-(((dx-36)/7)**2+((dy-59)/10)**2))
    pixels[(128*y+x)*4+3]=255*Math.min(.92,falloff+tire)
  }
  const map=new THREE.DataTexture(pixels,128,256)
  map.minFilter=map.magFilter=THREE.LinearFilter
  map.needsUpdate=true
  const mesh=new THREE.Mesh(
    new THREE.PlaneGeometry(2.72,5.38).rotateX(-Math.PI/2),
    new THREE.MeshBasicMaterial({map,depthWrite:false,transparent:true})
  )
  mesh.name='Contact shadow'
  mesh.userData.cosmetic=true
  mesh.position.y=.019
  return mesh
}

export function buildCoupe(scene,solids=[]) {
  const full=new THREE.Group()
  const thin=distantCar(0xff870e,'gt')
  const root=vehicleLevels(full,thin.mesh,23)
  watchSky(thin.mesh.material,(_,level)=>{
    root.levels[1].distance=level==='low'?14:level==='medium'?18:23
  })
  root.name='Vltava GT · 1974'
  const lights=carLamps(solids)
  const materials=finishes(lights)
  let weather=0,quality='high'
  const suspension=new THREE.Group(), body=new THREE.Group()
  suspension.position.y=.508
  body.position.y=-.508
  body.name='Coachwork'
  full.add(suspension)
  const shadow=contactShadow()
  full.add(shadow)
  const distantShadow=shadow.clone()
  thin.mesh.add(distantShadow)
  suspension.add(body)
  const parts=groups(Object.keys(materials))
  bodywork(parts)
  greenhouse(parts)
  interior(parts)
  fixtures(parts)
  lettering(body,parts)
  assemble(body,parts,materials)
  const {group:driver,head}=makeDriver(materials)
  body.add(driver)

  const lamps=coupeLamps(body)
  const blades=exteriorWipers(body,materials.trim,glassPoint.bind(null,-1))

  const model=wheelTemplate(materials,true)
  const simple=wheelTemplate(materials,false)
  const caliper=brakeCaliper(materials)
  const wheels=[]
  for(const side of sides)for(const end of sides){
    const steering=new THREE.Group(), hub=new THREE.Group()
    const spin=model.clone(), distant=simple.clone(), jaw=caliper.clone()
    const detail=vehicleLevels(hub,distant,5.25)
    steering.position.set(side*TRACK,TIRE,end*AXLE)
    steering.name=(end<0?'Front':'Rear')+(side<0?' left':' right')+' wheel'
    spin.name='Wheel rotation'
    if(side<0){
      spin.rotation.y=distant.rotation.y=Math.PI
      jaw.scale.x=-1
    }
    hub.add(spin,jaw)
    steering.add(detail)
    full.add(steering)
    wheels.push({steering,spin,distant,front:end<0,side})
  }

  let clock=0
  function update(dt,state,time=clock+dt) {
    clock=time
    const {speed=0,steer=0,
      acceleration=0,lateral=0,active=false}=state
    lights.move(state)
    let glow=0
    if(weather)for(const lamp of lights.positions){
      if(!lamp.w)continue
      const d=(lamp.x-state.x)**2+(lamp.z-state.z)**2
      glow+=15/(18+d)
    }
    materials.paint.userData.warmth=Math.min(1,glow)*[0,.49,1][weather]
    thin.lights(active,state.brake,weather>0)
    driver.visible=active
    blades(active&&weather===2?bladeAngle(time):0)
    const glance=.032*sin(time*.8)+.026*sin(time*1.63)
    head.rotation.y=damp(head.rotation.y,-.69*steer+glance,5.4,dt)
    head.rotation.z=damp(head.rotation.z,clamp(-lateral*.009,-.1,.1)+.012*sin(time*.7),6,dt)
    head.rotation.x=damp(head.rotation.x,.016*sin(time*1.87)+clamp(acceleration*.006,-.07,.05),5,dt)
    materials.paint.userData.signal=lamps(dt,state,time)

    const turn=Math.tan(steer)/(2*AXLE)
    for(const {steering,spin,distant,front,side} of wheels) {
      // The inside wheels travel a shorter path in a bend. Their steering
      // angles differ slightly too, so both tyres turn about one centre.
      const ratio=1-side*TRACK*turn
      const angle=front ? Math.atan2(Math.tan(steer),ratio) : 0
      steering.rotation.y=-angle
      distant.rotation.x=spin.rotation.x=(spin.rotation.x-dt*speed*ratio/(TIRE*cos(angle)))%TAU
    }
    const r=suspension.rotation
    r.x=damp(r.x,clamp(acceleration*.003,-.023,.014),8,dt)
    r.z=damp(r.z,clamp(lateral*.006,-.047,.047),7,dt)
  }
  const kits=new Map()
  let studio=null
  function applyStudio(o){
    if(o.isLOD)o.userData.studio=Boolean(studio)
    o.material?.setStudio?.(studio)
  }
  function setStudio(cubeTexture){
    studio=cubeTexture
    root.traverse(applyStudio)
  }
  function setColor(hex,edition) {
    materials.paint.color.set(hex)
    thin.setColor(hex)
    materials.paint.userData.edition=edition
    if(edition&&!kits.has(edition)){
      const kit=specialFinish(body,liveries[edition],lights)
      kit.traverse(applyStudio)
      vehicleSky(kit,weather,quality)
      kits.set(edition,kit)
    }
    for(const [key,kit] of kits)kit.visible=key===edition
  }
  update(0,{})
  scene.add(root)
  function setWeather(index){
    weather=index
    blades(driver.visible&&weather===2?bladeAngle(clock):0)
    vehicleSky(scene,weather,quality)
  }
  function setQuality(value){
    quality=value
    vehicleSky(scene,weather,quality)
  }
  return {root,update,setColor,setWeather,setQuality,setStudio}
}
