import { liveries } from './liveries.js'
import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { addHalo, warmHaloMaterial } from './street.js'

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
    const g = geometry.index ? geometry.toNonIndexed() : geometry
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
    mesh.castShadow = mesh.receiveShadow = !material.transparent
    return mesh
  }
}

function path(n,fn) {
  return Array.from({length:n+1},(_,i)=>fn(i/n))
}

// Local light probe. Two continuous rows of windows, roof lines and a bright
// strip of sky give curved metal clear moving reflections as the car turns.
// The engine prefilters the probe once and reuses it across materials.
function streetProbe() {
  const c=document.createElement('canvas')
  c.width=1024
  c.height=512
  const p=c.getContext('2d')
  const sky=p.createLinearGradient(0,0,0,512)
  for(const [y,color] of [[0,'#83bcff'],[.18,'#c4defd'],[.33,'#fffef5'],[.49,'#ffdea6'],
    [.5,'#56493a'],[.63,'#9b8a73'],[.84,'#413e39'],[1,'#211d1e']]) sky.addColorStop(y,color)
  p.fillStyle=sky
  p.fillRect(0,0,1024,512)
  for(let i=0;i<36;i++){
    const x=i*1024/36, along=abs(sin(TAU*i/36))
    const y=76+Math.pow(along,4)*153+cos(i*13.9)*10
    p.fillStyle='#81472b'
    p.fillRect(x,y-9,30,13)
    p.fillStyle=['#d7c2a4','#bc9e81','#f5d6a1','#7e7267'][i%4]
    p.fillRect(x,y,30,250-y)
    p.fillStyle='#ffffe4'
    p.fillRect(x,y,30,3)
    p.fillStyle=i%3?'#3e4246':'#76604c'
    p.fillRect(x,222,31,34)
    for(let k=0;k<2;k++) for(let h=y+11;h<233;h+=24){
      p.fillStyle=(i+k)%7?'#252830':'#fcebc9'
      p.fillRect(x+k*14+3,h,7,15)
    }
  }
  p.fillStyle='#312e2b'
  p.fillRect(0,253,1024,9)
  p.fillStyle='#fff7e2'
  p.fillRect(0,265,1024,3)
  // Sunlit cornices and a dark pavement horizon create a narrow highlight.
  const ledges=p.createLinearGradient(0,193,0,292)
  for(const [t,col] of [[0,'#fcfff000'],[.47,'#ffffe974'],[.61,'#fffff8'],
    [.62,'#312a25'],[.65,'#352f2d'],[.79,'#433c35'],[1,'#63544a00']]) {
    ledges.addColorStop(t,col)
  }
  p.fillStyle=ledges
  p.fillRect(0,193,1024,99)
  const map=new THREE.CanvasTexture(c)
  map.colorSpace=THREE.SRGBColorSpace
  map.mapping=THREE.EquirectangularReflectionMapping
  return map
}

function finishes() {
  const envMap=streetProbe()
  const lit={side:THREE.DoubleSide, vertexColors:true}
  const reflected={...lit,envMap,envMapIntensity:1.55}
  const paint=new THREE.MeshPhysicalMaterial({
    ...reflected, color:0xff870e, roughness:.181, metalness:.49, envMapIntensity:2.14,
    clearcoat:1, clearcoatRoughness:.073
  })
  const chrome=new THREE.MeshStandardMaterial({...reflected,roughness:.165,metalness:.91})
  const trim=new THREE.MeshStandardMaterial({...lit,roughness:.68,metalness:.09})
  const glass=new THREE.MeshPhysicalMaterial({
    ...reflected, color:0x142935, roughness:.103, metalness:.104,
    transparent:true, opacity:.54, depthWrite:false, clearcoat:1, clearcoatRoughness:.04
  })
  glass.forceSinglePass=true
  const lens=(color,emissive)=>new THREE.MeshStandardMaterial({
    ...reflected,color,emissive,roughness:.23,metalness:.22
  })
  return {
    paint, chrome, trim, glass,
    stop:lens(0x70030a,0xff0f04), backup:lens(0x929999,0xdfedff), low:lens(0xc9be9e,0xffd898)
  }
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
function specialFinish(body,scheme){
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
  const enamel=new THREE.MeshStandardMaterial({color,side:THREE.DoubleSide,roughness:.36,metalness:.18})
  kit.add(stripes.mesh(enamel,'Coach lines'))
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
  const decal=new THREE.MeshStandardMaterial({map,roughness:.36})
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
        const [x,y,z]=arc(samples[i],CUTOUT)
        return [lerp(x+side*.008,side*.56,v),y,z]
      },black)
      trim.box(black,[side*.57,.375,axle*AXLE],[.025,.51,.73])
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
  trim.box(black,[0,.198,0],[1.224,.096,3.55])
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

function greenhouse({paint,trim,chrome,glass}) {
  paint.surface(20,14,(u,v)=>{
    const q=2*u-1, z=lerp(windshieldZ(-1,1,q),windshieldZ(1,1,q),v)
    return [q*roofWidth(z),roofCrown(z,q),z]
  })
  for(const end of sides) {
    // A broad curved windscreen sits flush in the painted pillars.
    const screen=(q,t,offset=0)=>{
      const bottom=windshieldZ(end,0,q), top=windshieldZ(end,1,q)
      const w=lerp(ledge(bottom),roofWidth(top),t)
      const y=lerp(crown(bottom,q),roofCrown(top,q),t)
      const bulge=sin(t*Math.PI)*(1-q*q)*.029
      return [q*w,y+offset*.67+bulge,windshieldZ(end,t,q)+end*(offset+bulge)]
    }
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
    if(end<0){
      for(const q of [-.35,.49]){
        trim.pipe(black,[screen(q,.063,.008),screen(q-.286,.088,.024)],.009)
        trim.pipe(black,path(8,t=>screen(q-.428+t*.694,.097+.037*t,.018)),.008)
      }
    } else {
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
    trim.box(leather,[side*.728,.566,.24],[.048,.431,1.971],0,[-.031,0,0])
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
  const fabric=0x202c33, skin=0xac7551, hair=0x211c19
  trim.oval(fabric,[-.361,.807,.068],[.227,.254,.141],[.171,0,0],16)
  trim.oval(skin,[-.361,1.006,.076],[.062,.101,.065])
  for(const s of sides) {
    const x=-.361, hand=[x+s*.138,.893,-.323]
    trim.pipe(fabric,[[x+s*.115,.932,.036],[x+s*.219,.873,.014],[x+s*.215,.741,-.088],
      [x+s*.157,.863,-.29]],.051,8,7)
    trim.oval(skin,hand,[.039,.042,.044])
    trim.pipe(0x3f5159,[[x+s*.092,.971,.005],[x+s*.053,.933,-.044],[x,.894,-.054]],.017,4)
  }
  trim.pipe(black,[[-.538,.953,.064],[-.50,.922,-.011],[-.391,.827,-.07],[-.189,.678,-.07]],.019,8)
  group.add(trim.mesh(materials.trim,'Pilot'))

  // The head pivots at the neck to glance into a bend.
  const face=new Batch()
  face.oval(skin,[0,.096,-.019],[.087,.121,.102],[-.098,0,0],16)
  face.oval(hair,[0,.156,.003],[.094,.083,.115],[.193,0,0],16)
  face.oval(hair,[0,.101,.067],[.084,.089,.056])
  face.oval(skin,[0,.082,-.119],[.014,.028,.017],[-.3,0,0],8)
  face.pipe(0x683c31,[[-.02,.049,-.11],[0,.047,-.114],[.02,.049,-.11]],.0033,4)
  for(const s of sides){
    face.oval(skin,[s*.086,.095,-.022],[.014,.026,.016],undefined,8)
    face.oval(hair,[s*.077,.129,-.006],[.016,.046,.048],undefined,8)
    face.oval(0x101316,[s*.039,.109,-.117],[.035,.023,.009],[0,-s*.31,0],10)
    face.pipe(hair,[[s*.064,.106,-.113],[s*.084,.11,-.086],[s*.087,.115,-.019]],.004,4)
  }
  face.pipe(hair,[[-.054,.116,-.123],[.054,.116,-.123]],.003)
  const head=face.mesh(materials.trim,'Head')
  head.position.set(-.361,.999,.076)
  group.add(head)
  return {group,head}
}

function badgeMap(plate) {
  const canvas=document.createElement('canvas')
  canvas.width=plate?768:1024
  canvas.height=plate?176:160
  const p=canvas.getContext('2d')
  if(plate) {
    p.fillStyle='#efeada'
    p.fillRect(0,0,768,176)
    p.lineWidth=7
    p.strokeStyle='#282931'
    p.strokeRect(7,7,754,162)
    p.fillStyle='#164481'
    p.fillRect(12,12,76,152)
    p.fillStyle='#fff9ed'
    p.font='bold 34px sans-serif'
    p.textAlign='center'
    p.fillText('CZ',50,147)
    for(let i=0;i<12;i++){
      p.fillStyle='#f9d782'
      p.fillRect(46+24*cos(TAU*i/12),51+24*sin(TAU*i/12),7,7)
    }
    p.font='bold 142px sans-serif'
    p.textAlign='left'
    p.fillStyle='#16171d'
    p.fillText('1AV',101,138,252)
    p.fillText('1974',425,138,312)
    for(const y of [45,123]){
      p.beginPath()
      p.arc(388,y,17,0,TAU)
      p.fillStyle=y===45?'#aa4138':'#5f795b'
      p.fill()
    }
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
  const registration=new THREE.MeshStandardMaterial({map:badgeMap(true),roughness:.48})
  const badge=new THREE.MeshStandardMaterial({map:badgeMap(false),roughness:.26})
  for(const end of sides){
    const y=end>0?.505:.274, z=end>0?2.104:2.129
    trim.box(black,[0,y,(z-.013)*end],[.552,.137,.021],.009)
    const plate=new THREE.Mesh(new THREE.PlaneGeometry(.526,.121),registration)
    plate.position.set(0,y,z*end)
    if(end<0) plate.rotation.y=Math.PI
    body.add(plate)
  }
  chrome.box(silver,[0,.631,2.088],[.396,.061,.021],.009)
  const wordmark=new THREE.Mesh(new THREE.PlaneGeometry(.382,.053),badge)
  wordmark.position.set(0,.631,2.1)
  body.add(wordmark)
}

function fixtures({paint,trim,chrome,stop,backup,low}) {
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
      stop.oval(white,[centre,.558,2.104],[.083,.083,.021],undefined,16)
      stop.ring(0xe18b7e,[centre,.558,2.121],.049,.004,20)
      if(x===.431){
        chrome.disc(silver,[centre,.558,2.12],.037,.013,20)
        backup.disc(white,[centre,.558,2.128],.032,.006,20)
      } else {
        stop.disc(0xf8885a,[centre,.558,2.123],.029,.009,18)
      }
    }
    for(let i=0;i<5;i++){
      trim.box(gunmetal,[s*.303,.498+i*.03,2.085],[.034,.009,.012])
    }
    // Small side repeaters remain visible when turning.
    const x=lowerX(1.849,.586)
    chrome.box(silver,[s*x,.586,1.849],[.029,.064,.175],.011,[0,-s*.208,0])
    trim.box(0xd64917,[s*(x+.013),.586,1.849],[.02,.049,.156],.009,[0,-s*.208,0])
  }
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
    chrome.disc(silver,[x,.157,2.016],.048,.216,18)
    trim.disc(0x08090a,[x,.157,2.125],.041,.006,18)
    chrome.ring(silver,[x,.157,2.125],.045,.004,18)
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
      low.oval(white,[s*x,.506,-2.107],[r-.012,r-.012,.021],undefined,14)
      for(let j=-2;j<=2;j++){
        const w=Math.sqrt((r-.017)**2-(j*.021)**2)
        chrome.box(0xc3b89f,[s*x,.506+.021*j,-2.127],[w*1.6,.002,.003])
      }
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

// A wheel is modelled once around its X axle. The inner face of each outer
// rim is stepped to catch the highlights even in the overhead chase view.
function wheelTemplate(materials) {
  const {chrome,trim}=groups(['chrome','trim'])
  const rotation=[0,Math.PI/2,0]
  const radial=(x,r,t)=>[x,r*cos(t),r*sin(t)]
  function revolve(batch,tint,profile,n=32) {
    batch.surface(n,profile.length-1,(u,v,i,j)=>radial(...profile[j],TAU*u),tint)
  }
  revolve(trim,0x353639,[[-.093,.165],[-.112,.226],[-.103,.278],[-.079,.305],
    [-.043,.307],[-.038,.3],[-.034,.307],[.034,.307],[.038,.3],[.043,.307],
    [.079,.305],[.103,.278],[.112,.236],[.106,.201],[.09,.164]])
  revolve(trim,0x4c4946,[[.109,.25],[.114,.254],[.109,.258]])
  // The tread follows the curved shoulders of the tyre, including when
  // exposed by turning the front wheels to full lock.
  for(const s of sides) for(let j=0;j<34;j++){
    trim.surface(4,1,(u,v,i)=>radial(
      s*[.006,.034,.045,.079,.095][i],
      [.309,.309,.309,.307,.292][i],TAU*j/34+.069*u+.021*v
    ),0x191b1d)
  }
  revolve(chrome,silver,[[.092,.207],[.113,.202],[.11,.191],[.085,.18],[.055,.165]])
  trim.disc(black,[.026,0,0],.185,.045,24,rotation)
  chrome.disc(0x646565,[.051,0,0],.148,.008,24,rotation)
  for(let i=0;i<5;i++){
    const a=TAU*i/5
    const spoke=(t,v,d)=>radial(
      .091+.012*cos(v*TAU)+.011*sin(t*Math.PI)-d,.044+.145*v,a+(t-.5)*lerp(.96,.333,v))
    chrome.surface(4,4,(t,v)=>spoke(t,v,0),0xebe6d9)
    for(const edge of [0,1]) {
      chrome.surface(1,4,(t,v)=>spoke(edge,v,t*.019),0x838486)
    }
    trim.disc(black,radial(.11,.042,a),.012,.013,8,rotation)
    chrome.disc(silver,radial(.119,.042,a),.007,.014,6,rotation)
  }
  chrome.disc(silver,[.084,0,0],.056,.035,16,rotation)
  trim.disc(gunmetal,[.104,0,0],.031,.01,16,rotation)
  trim.disc(0x991514,[.111,0,0],.022,.008,12,rotation)
  const wheel=new THREE.Group()
  assemble(wheel,{chrome,trim},materials)
  return wheel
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
  mesh.position.y=.019
  return mesh
}

export function buildCoupe(scene) {
  const root=new THREE.Group()
  root.name='Vltava GT · 1974'
  const materials=finishes()
  const suspension=new THREE.Group(), body=new THREE.Group()
  suspension.position.y=.508
  body.position.y=-.508
  body.name='Coachwork'
  root.add(suspension,contactShadow())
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

  const rearGlow=warmHaloMaterial(0), frontGlow=warmHaloMaterial(0)
  rearGlow.color.set(0xff1710)
  frontGlow.color.set(0xffdc90)
  for(const s of sides) {
    for(const x of [.431,.635]) addHalo(body,rearGlow,s*x,.558,2.135,.58)
    addHalo(body,frontGlow,s*.627,.506,-2.131,.77)
  }

  const model=wheelTemplate(materials), wheels=[]
  for(const side of sides) for(const end of sides) {
    const steering=new THREE.Group(), spin=new THREE.Group()
    const wheel=model.clone()
    steering.position.set(side*TRACK,TIRE,end*AXLE)
    if(side<0) wheel.rotation.y=Math.PI
    root.add(steering)
    steering.add(spin)
    spin.add(wheel)
    wheels.push({steering,spin,front:end<0,side})
  }

  function update(dt,state) {
    const {speed=0,steer=0,brake=false,reversing=false,
      acceleration=0,lateral=0,active=false}=state
    driver.visible=active
    head.rotation.y=damp(head.rotation.y,-.56*steer,5.4,dt)
    materials.stop.emissiveIntensity=brake ? .94 : active ? .083 : .01
    rearGlow.opacity=brake ? .73 : active ? .086 : 0
    frontGlow.opacity=active ? .38 : 0
    materials.backup.emissiveIntensity=reversing ? 1.65 : .02
    materials.low.emissiveIntensity=active ? .97 : .07

    const turn=Math.tan(steer)/(2*AXLE)
    for(const {steering,spin,front,side} of wheels) {
      // The inside wheels travel a shorter path in a bend. Their steering
      // angles differ slightly too, so both tyres turn about one centre.
      const ratio=1-side*TRACK*turn
      const angle=front ? Math.atan2(Math.tan(steer),ratio) : 0
      steering.rotation.y=-angle
      spin.rotation.x=(spin.rotation.x-dt*speed*ratio/(TIRE*cos(angle)))%TAU
    }
    const r=suspension.rotation
    r.x=damp(r.x,clamp(acceleration*.003,-.023,.014),8,dt)
    r.z=damp(r.z,clamp(lateral*.006,-.047,.047),7,dt)
  }
  const kits=new Map()
  function setColor(hex,edition) {
    materials.paint.color.set(hex)
    materials.paint.userData.edition=edition
    if(edition&&!kits.has(edition))kits.set(edition,specialFinish(body,liveries[edition]))
    for(const [key,kit] of kits)kit.visible=key===edition
  }
  update(0,{})
  scene.add(root)
  return {root,update,setColor}
}
