import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { indexed, vehicleLevels } from '../vehicle-geometry.js'
import { makePortrait } from '../citizens/portrait.js'
import { enamel } from '../vehicle-finish.js'
import { bladeAngle, exteriorWipers } from '../windscreen.js'

// Radlice RS, a compact 1976 rally coupé. The origin is at road height
// halfway between the axles, with the nose along local -Z.
const { PI,cos,sin,abs,exp }=Math
const { lerp }=T.MathUtils
const sides=[-1,1]
export const blue=0x087fa4,ivory=0xffeed0,scarlet=0xe03a26
export const rubber=0x191c21,chrome=0xe2ded0
const grey=0x606465,navy=0x082b3a
export const axle=1.19,track=.766,tyre=.304
const radius=.363

// Flatten fixed components per finish. Curved panels keep shared normals
// and indices, while folds have separate vertices to retain their edge.
export class Batch {
  parts=[]
  add(g,color,at=[0,0,0],angles){
    g.deleteAttribute('uv')
    const rgb=new Float32Array(g.attributes.position.count*3)
    const dye=new T.Color(color)
    for(let i=0;i<rgb.length;i+=3)dye.toArray(rgb,i)
    g.setAttribute('color',new T.BufferAttribute(rgb,3))
    if(angles)g.applyQuaternion(new T.Quaternion().setFromEuler(new T.Euler(...angles)))
    this.parts.push(indexed(g.translate(...at)))
  }
  grid(color,n,m,point,flip=false){
    const positions=[],indices=[]
    for(let j=0;j<=m;j++)for(let i=0;i<=n;i++){
      positions.push(...point(i/n,j/m,i,j))
      if(i<n&&j<m){
        const a=i+j*(n+1),b=a+n+1
        if(flip)indices.push(a,b,a+1,b,b+1,a+1)
        else indices.push(a,a+1,b,b,a+1,b+1)
      }
    }
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(positions,3))
    g.setIndex(indices)
    g.computeVertexNormals()
    this.add(g,color)
  }
  box(tint,at,size,r=0,angles){
    this.add(r?new RoundedBoxGeometry(...size,1,r):new T.BoxGeometry(...size),tint,at,angles)
  }
  disc(tint,at,r,d,n=16,angles){
    this.add(new T.CylinderGeometry(r,r,d,n).rotateX(PI/2),tint,at,angles)
  }
  oval(tint,at,radii,n=12){
    this.add(new T.SphereGeometry(1,n,Math.ceil(n*.545)).scale(...radii),tint,at)
  }
  tube(tint,points,size,n=points.length-1,radial=5){
    const line=points.map(p=>new T.Vector3(...p))
    const path=line.length===2?new T.LineCurve3(...line):new T.CatmullRomCurve3(line)
    this.add(new T.TubeGeometry(path,n,size,radial),tint)
  }
  mesh(material,name){
    const m=new T.Mesh(mergeGeometries(this.parts),material)
    m.name=name
    m.receiveShadow=!material.transparent
    return m
  }
}

const span=z=>.854+.035*exp(-((abs(z)-1.19)**2)/.26)-.078*(z/2.008)**10
const waist=z=>.781+.044*z-.022*(z/2.008)**4
const deck=(u,z,h=.0)=>[u*(span(z)-.072),waist(z)+.017*(1-u*u)+h,z]
const path=(n,point)=>Array.from({length:n+1},(_,i)=>point(i/n))
const sill=(z,y)=>span(z)-.069*Math.max(0,(.405-y)/.242)**2

function shell({paint,trim,metal}){
  const rows=[]
  const sideHeight=[0,.15,.36,.91,1]
  const shoulder=[[0,.03],[.007,.019],[.039,.005],[.072,0]]
  for(const s of sides){
    const c=s*axle
    const a=s<0?[-2.008,-1.96,-1.837,-1.703]:[.017,.31,.52,.728]
    const b=s<0?[-.728,-.52,-.31,-.017]:[1.703,1.837,1.96,2.008]
    for(const z of a)rows.push([z,.163])
    rows.push([c-radius,.163])
    for(let j=0;j<=16;j++){
      const angle=PI*j/16
      rows.push([c-radius*cos(angle),tyre+radius*sin(angle)])
    }
    rows.push([c+radius,.163])
    for(const z of b)rows.push([z,.163])
  }
  for(const s of sides){
    const point=(z,y,w=0)=>[s*(sill(z,y)+w),y,z]
    paint.grid(blue,rows.length-1,4,(_,v,i,j)=>{
      const [z,floor]=rows[i],top=waist(z)-.03
      return point(z,lerp(floor,top,sideHeight[j]))
    },s>0)
    paint.grid(blue,rows.length-1,3,(_,v,i,j)=>{
      const z=rows[i][0]
      return [s*(span(z)-shoulder[j][0]),waist(z)-shoulder[j][1],z]
    },s>0)
    for(const a of sides){
      const arch=(u,lift,d)=>{
        const angle=u*PI
        const z=a*axle-cos(angle)*(radius+lift)
        return point(z,tyre+sin(angle)*(radius+lift),d)
      }
      trim.grid(rubber,16,1,(u,v)=>arch(u,0,-.254*v),s<0)
      trim.box(rubber,[s*.566,.417,a*axle],[.044,.562,.744])
      paint.grid(blue,16,3,(u,v,i,j)=>arch(u,[.001,.008,.024,.042][j],[.013,.019,.014,-.006][j]),s>0)
      trim.tube(rubber,path(16,u=>arch(u,.001,.012)),.007)
      trim.box(rubber,[s*.778,.171,a*axle+.364],[.166,.239,.023],0,[.084,0,0])
      trim.box(scarlet,[s*.778,.095,a*axle+.384],[.148,.016,.005])
    }
    // Ivory rising waist stripe, fine red keyline and satin black sill.
    const band=(z,t,d=.0)=>point(z,.626+.067*z+t,.005+d)
    paint.grid(ivory,22,1,(u,v)=>band(lerp(-.797,1.847,u),.084*v),s>0)
    paint.grid(scarlet,22,1,(u,v)=>band(lerp(-.796,1.846,u),-.034+v*.025),s>0)
    trim.box(rubber,[s*.804,.196,0],[.052,.088,1.668])
    paint.box(ivory,[s*.832,.211,0],[.011,.023,1.628])
    const seam=([z,y])=>point(z,y,.009)
    const shut=[[-.733,waist(-.733)-.036],[-.769,.372],[-.687,.271],[.484,.271],[.574,.334],[.589,waist(.589)-.036]]
    for(let i=1;i<shut.length;i++)trim.tube(rubber,[seam(shut[i-1]),seam(shut[i])],.004)
    trim.box(rubber,point(.431,.593,.009),[.026,.061,.177])
    metal.box(chrome,point(.431,.606,.022),[.026,.021,.148])
    for(let j=0;j<4;j++){
      const z=.773+.093*j
      trim.tube(rubber,[point(z,.696,.011),point(z+.067,.768,.012)],.014)
    }
    const side=point(-1.759,.558,.003)
    trim.box(rubber,side,[.032,.046,.138],.008,[0,.149*s,0])
    trim.box(0xf19e32,[side[0]+s*.017,side[1],side[2]],[.015,.031,.102],0,[0,.149*s,0])
    if(s<0){
      const f=point(1.718,.674,.009)
      trim.disc(navy,f,.052,.016,24,[0,-1.43,0])
      metal.disc(chrome,[f[0]-.009,f[1],f[2]],.045,.014,24,[0,-1.43,0])
    }
  }
  trim.box(rubber,[0,.214,.019],[1.29,.116,3.892])
  for(const s of sides){
    const z=s*2.008
    // Match the side and shoulder samples exactly at both curved corners.
    // The last ring is also the edge of the bonnet or boot lid.
    paint.grid(blue,12,7,(u,v,i,j)=>{
      const across=2*u-1
      const y=j<4?lerp(.163,waist(z)-.03,sideHeight[j]):waist(z)-shoulder[j-4][1]
      const x=j<4?sill(z,y):span(z)-shoulder[j-4][0]
      const crown=1-across*across
      return [across*x,y+.017*crown*v,z+s*.012*crown*Math.min(1,(1-v)*2.33)]
    },s<0)
  }
  for(const [a,b] of [[-2.008,-.922],[1.385,2.008]]){
    paint.grid(blue,12,14,(u,v)=>deck(u*2-1,lerp(a,b,v)),true)
    for(const s of sides){
      trim.tube(rubber,path(14,t=>deck(s*.807,lerp(a+.043,b-.044,t),.003)),.004)
    }
    for(const [offset,w,color] of [[.23,.201,ivory],[.358,.036,scarlet]]){
      paint.grid(color,4,14,(u,v)=>{
        const z=lerp(a,b,v)
        return deck((offset+(u-.5)*w)/(span(z)-.072),z,.0038)
      },true)
    }
  }
  for(const s of sides){
    for(let k=0;k<8;k++){
      const u=s*(.295+k*.047)
      trim.tube(rubber,[deck(u,-1.148,.006),deck(u,-1.013,.006)],.008)
    }
    const pin=deck(s*.654,-1.871,.007)
    metal.disc(chrome,pin,.022,.007,12,[-PI/2,0,0])
    trim.tube(rubber,[pin,[pin[0]+.018*s,pin[1]+.007,pin[2]-.051]],.003)
  }
}

const roof=(u,t,lift=0)=>{
  const z=lerp(-.346,.651,t)
  return [u*(.618+.017*sin(t*PI)),1.29+.045*(1-u*u)+.022*sin(t*PI)+lift,z]
}
// The glass and moving blades follow the same crown. Sample the two
// edges once so the wipers need no temporary vectors on each sweep.
const panes=sides.map((s,i)=>{
  const z=s<0?-.922:1.385
  const a=deck(1,z),b=roof(1,i)
  return {a,b,lower:deck(0,z)[1]-a[1],upper:roof(0,i)[1]-b[1]}
})
function screen(end,u,t,lift=0,out=[]){
  const {a,b,lower,upper}=panes[end<0?0:1]
  const shape=1-u*u,curve=.034*shape*sin(t*PI)
  out[0]=u*lerp(a[0],b[0],t)
  out[1]=lerp(a[1]+lower*shape,b[1]+upper*shape,t)+lift*.68+curve
  out[2]=lerp(a[2],b[2],t)+end*(lift+curve)
  return out
}

export const profile={span,waist,roof,deck,screen}

function greenhouse({paint,trim,metal,glass}){
  paint.grid(ivory,14,9,(u,t)=>roof(2*u-1,t),true)
  paint.grid(scarlet,2,9,(u,t)=>roof(.563+.051*u,t,.003),true)
  for(const end of sides){
    glass.grid(0x1e3540,14,7,(u,v)=>screen(end,lerp(-.916,.916,u),v),end<0)
    for(const s of sides){
      paint.grid(blue,3,7,(u,v)=>screen(end,s*(.916+.084*u),v),s!==end)
      trim.tube(rubber,path(8,t=>screen(end,.916*s,t)),.019)
      trim.tube(rubber,path(14,t=>screen(end,2*t-1,s<0?0:1)),.021)
    }
    if(end>0){
      for(let j=1;j<=6;j++){
        trim.tube(0x814725,path(10,u=>screen(1,1.684*u-.842,j*.118,.003)),.00195,10,3)
      }
    }
  }
  for(const s of sides){
    const side=(u,t,w=0)=>{
      const a=screen(-1,s,t),b=screen(1,s,t)
      return [lerp(a[0],b[0],u)+s*(w+.011*sin(u*PI)),lerp(a[1],b[1],u),lerp(a[2],b[2],u)]
    }
    paint.grid(blue,16,1,(u,t)=>{
      const p=side(u,0)
      return t===0?deck(s,p[2]):p
    },s>0)
    const corner=t=>.827+.133*t
    glass.grid(0x29414a,9,6,(u,t)=>side(.034+u*(corner(t)-.034),t),s>0)
    paint.grid(blue,1,7,(u,t)=>side(.034*u,t),s>0)
    paint.grid(blue,4,7,(u,t)=>side(lerp(corner(t),1,u),t),s>0)
    for(const rail of [0,1]){
      trim.tube(rubber,path(12,u=>side(u,rail)),.023)
      metal.tube(chrome,path(12,u=>side(u,rail,.019)),.005)
    }
    for(const u of [.035,.636])trim.tube(rubber,path(7,t=>side(u,t)),u===.035?.019:.028)
    trim.tube(rubber,path(7,t=>side(corner(t),t)),.018)
    metal.tube(chrome,path(7,t=>side(.636,t,.027)),.007)
    for(let i=0;i<3;i++){
      const t=.26+.087*i
      trim.tube(rubber,[side(corner(t)+.029,t,.007),side(.991,t,.007)],.012)
    }
    const edge=side(.145,.075)
    trim.tube(rubber,[edge,[.951*s,.873,-.591]],.018)
    trim.box(rubber,[.945*s,.899,-.591],[.137,.079,.123],.033)
    metal.box(chrome,[.945*s,.899,-.536],[.108,.061,.017],.007)
  }
}

function trimExterior({paint,trim,metal,lamps}){
  for(const s of sides){
    trim.box(rubber,[0,.301,s*2.011],[1.633,.107,.099],.038)
    metal.box(0xdcd9cc,[0,.328,s*2.062],[1.566,.018,.012])
    for(const x of [-.672,.672])trim.box(rubber,[x,.293,s*2.058],[.068,.15,.057],.024)
  }
  // Flat black tail panel below a short ducktail spoiler.
  trim.box(rubber,[0,.543,2.009],[1.487,.247,.067],.028)
  trim.box(rubber,[0,.885,1.921],[1.649,.082,.226],.033,[-.144,0,0])
  trim.box(grey,[0,.934,2.029],[1.624,.029,.045],.008)
  trim.box(rubber,[0,.502,-2.015],[1.471,.236,.057],.026)
  for(let i=-4;i<=4;i++)trim.box(0x67696a,[0,.511+.022*i,-2.048],[.703,.006,.014])
  for(const side of sides){
    trim.box(rubber,[side*.588,.843,1.915],[.048,.05,.149],0,[-.08,0,0])
    for(const [x,w,channel] of [[.437,.202,0xff0000],[.591,.087,0x0000ff],[.687,.078,0x99a3aa]]){
      const lens=channel===0x99a3aa?trim:lamps
      lens.box(channel,[side*x,.548,2.052],[w,.143,.029],.012)
    }
    for(let i=0;i<5;i++)trim.box(0x52595d,[side*.687,.503+.024*i,2.067],[.067,.006,.003])
    trim.box(rubber,[side*.435,.548,2.069],[.204,.006,.003])
    metal.box(chrome,[side*.528,.639,2.048],[.415,.011,.014])
    for(const x of [.433,.625]){
      metal.disc(chrome,[side*x,.508,-2.048],.092,.043,22)
      trim.disc(rubber,[side*x,.508,-2.066],.081,.018,22)
      lamps.disc(0x00ff00,[side*x,.508,-2.077],.075,.012,22)
    }
    trim.disc(rubber,[side*.449,.291,-2.056],.089,.061,22)
    lamps.disc(0x0000ff,[side*.449,.291,-2.091],.074,.016,22)
    trim.box(rubber,[side*.526,.702,2.029],[.067,.041,.039])
  }
  trim.box(0x1d2123,[0,.177,-1.998],[1.451,.074,.163],.028)
  paint.box(scarlet,[0,.146,-2.069],[1.434,.023,.037])
  paint.box(scarlet,[0,.503,-2.056],[.108,.059,.02])
  metal.disc(chrome,[-.56,.166,2.008],.054,.151,18)
  trim.disc(rubber,[-.56,.166,2.085],.046,.009,18)
  trim.add(new T.TorusGeometry(.051,.012,6,16),scarlet,[.547,.167,2.018])
}

// The roundels, windscreen banner, registration and driver strip are
// printed on one small sheet. Decals conform to the door and roof curves.
function sheet(){
  const c=document.createElement('canvas')
  c.width=1024
  c.height=640
  const p=c.getContext('2d')
  const paper='#fff0d3',dark='#13202c',red='#c43629',teal='#076b8d'
  function rect(color,x,y,w,h){
    p.fillStyle=color
    p.fillRect(x,y,w,h)
  }
  function text(color,string,x,y,font,w){
    p.fillStyle=color
    p.font=font
    p.textAlign='center'
    p.textBaseline='middle'
    p.fillText(string,x,y,w)
  }
  for(const [r,color] of [[253,paper],[241,dark],[232,paper],[215,red],[210,paper]]){
    p.beginPath()
    p.arc(256,256,r,0,PI*2)
    p.fillStyle=color
    p.fill()
  }
  text(dark,'22',243,253,'italic 900 301px sans-serif',362)
  text(teal,'P R A H A',254,401,'bold 38px sans-serif',219)
  rect(dark,512,0,512,128)
  rect(paper,520,8,496,112)
  text(dark,'4AR  7622',768,70,'bold 94px sans-serif',448)
  rect(red,740,43,12,12)
  rect('#526f4c',740,76,12,12)
  rect(dark,512,128,512,108)
  rect(red,894,133,126,97)
  text(paper,'R A D L I C E',698,187,'bold 65px sans-serif',342)
  text(paper,'RS',952,189,'italic 900 72px sans-serif',108)
  rect(dark,512,240,512,91)
  rect(red,521,250,42,70)
  rect(paper,563,250,39,70)
  rect(teal,602,250,39,70)
  text(paper,'I. ČERNÁ',828,295,'bold 72px sans-serif',324)
  rect(paper,512,336,512,171)
  text(dark,'22',762,438,'italic 900 174px sans-serif',276)
  for(const x of [512,923])for(let i=0;i<5;i++)for(let j=0;j<3;j++){
    if((i+j)%2===0)rect(dark,x+33*j,337+i*34,34,34)
  }
  rect(teal,0,516,1024,124)
  rect(red,0,516,1024,13)
  text(paper,'R A D L I C E',511,594,'italic 900 105px sans-serif',784)
  const map=new T.CanvasTexture(c)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  return new T.MeshStandardMaterial({map,emissiveMap:map,alphaTest:.49,roughness:.36,side:T.DoubleSide})
}

function markings(mat,simple=false){
  const c=mat.map.image
  const patches=[]
  function patch(region,cols,rows,point){
    if(simple){
      cols=Math.min(cols,3)
      rows=Math.min(rows,2)
    }
    const g=new T.PlaneGeometry(1,1,cols,rows)
    const {position,uv}=g.attributes
    const [x,y,w,h]=region
    for(let i=0;i<position.count;i++){
      const u=uv.getX(i),v=uv.getY(i)
      position.setXYZ(i,...point(u,v))
      uv.setXY(i,(x+u*w)/c.width,1-(y+h*(1-v))/c.height)
    }
    g.computeVertexNormals()
    patches.push(g)
  }
  const number=[1,1,510,510],plate=[514,1,507,125]
  for(const s of sides){
    patch(number,8,9,(u,v)=>{
      const y=.516+(v-.5)*.443,z=-.103-s*(u-.5)*.443
      return [s*(sill(z,y)+.013),y,z]
    })
    patch([514,242,508,86],5,1,(u,v)=>{
      const z=.279-s*(u-.5)*.373
      return [s*(span(z)+.014),.695+v*.061,z]
    })
    patch(plate,1,1,(u,v)=>[s*(u-.5)*.508,(s<0?.287:.541)+(v-.5)*.117,s*(s<0?2.079:2.049)])
  }
  patch(number,9,8,(u,v)=>roof((u-.5)*1.003,.822-.656*v,.005))
  patch([514,129,508,105],1,1,(u,v)=>[(u-.5)*.446,.694+v*.077,2.029])
  patch([897,134,122,94],1,1,(u,v)=>[(.5-u)*.103,.475+v*.056,-2.068])
  patch([514,338,507,166],1,1,(u,v)=>[(u-.5)*.232,.855+v*.072,2.047])
  patch([2,517,1020,121],14,2,(u,v)=>screen(-1,.872-1.744*u,.804+.164*v,.007))
  const geometry=mergeGeometries(patches)
  const m=new T.Mesh(geometry,mat)
  m.receiveShadow=true
  m.name=simple?'Distant rally markings':'No. 22 · I. Černá'
  return m
}

function cabin({trim,metal}){
  // Touring seats, a cross-braced roll cage and a spare in the hatch.
  trim.box(rubber,[0,.592,.148],[1.405,.051,2.254])
  trim.box(rubber,[0,.729,-.653],[1.367,.157,.298],.035)
  trim.box(grey,[0,.769,-.516],[1.134,.064,.039])
  for(const s of sides){
    trim.box(0x262b36,[s*.351,.782,.315],[.491,.462,.119],.036,[.212,0,0])
    trim.box(0x2d3539,[s*.351,1.049,.366],[.228,.152,.116],.036)
    trim.box(rubber,[s*.701,.657,.041],[.064,.203,1.65])
    trim.tube(ivory,[[s*.612,.589,.582],[s*.566,1.192,.601],[s*.482,1.244,.59],[0,1.271,.598]],.021,8)
    trim.tube(ivory,[[s*.559,.598,.682],[-s*.52,1.21,.648]],.017)
    trim.tube(ivory,[[s*.553,1.198,.672],[s*.609,.71,1.298]],.019)
  }
  trim.add(new T.TorusGeometry(.196,.081,6,24),rubber,[0,.698,.968],[PI/2,0,0])
  metal.disc(grey,[0,.733,.968],.149,.033,24,[PI/2,0,0])
  trim.oval(0xf0dec0,[-.343,.795,.12],[.197,.248,.135])
  trim.oval(0xd0a47d,[-.343,1.004,.116],[.061,.087,.059])
  for(const s of sides){
    trim.tube(scarlet,[[-.343+s*.136,.921,.146],[-.343+s*.104,.962,.03],[-.343+s*.095,.745,-.021]],.023,8)
  }
}

// The hands stay on the rim. Solve each elbow from the shoulder and wrist
// so the sleeves keep their lengths through a turn or a replay camera cut.
function steering(body,material){
  const wheel=new Batch()
  wheel.add(new T.TorusGeometry(.153,.015,5,26),rubber)
  wheel.disc(grey,[0,0,0],.042,.078)
  wheel.disc(scarlet,[0,0,.043],.021,.008)
  for(const angle of [0,PI,1.5*PI])wheel.tube(grey,[[0,0,0],[.153*cos(angle),.153*sin(angle),0]],.011)
  for(const side of sides){
    wheel.oval(0x393634,[side*.14,.064,0],[.039,.044,.052])
    wheel.oval(0x48413b,[side*.116,.062,.025],[.023,.022,.035],8)
    wheel.disc(0x3f3931,[side*.14,.063,.047],.043,.043,12)
    wheel.disc(scarlet,[side*.14,.063,.062],.044,.007,12)
  }
  const rim=wheel.mesh(material,'Steering wheel and gloves')
  rim.position.set(-.344,.819,-.259)
  rim.rotation.x=-.31
  const sleeve=new Batch()
  sleeve.add(new T.CapsuleGeometry(.051,.16,3,9),0xece1cf)
  const arms=new T.InstancedMesh(sleeve.parts[0],material,4)
  arms.name='Racing suit'
  arms.instanceMatrix.setUsage(T.DynamicDrawUsage)
  arms.boundingSphere=new T.Sphere(new T.Vector3(-.343,.816,-.076),.53)
  body.add(rim,arms)
  const link=new T.Object3D(),up=new T.Vector3(0,1,0)
  const shoulder=new T.Vector3(),wrist=new T.Vector3(),elbow=new T.Vector3()
  const axes=new T.Vector3(),bend=new T.Vector3(),line=new T.Vector3()
  const upper=.214,fore=.215
  function segment(i,a,b){
    link.position.lerpVectors(a,b,.5)
    line.subVectors(b,a)
    link.scale.y=(line.length()+.051)/.262
    link.quaternion.setFromUnitVectors(up,line.normalize())
    link.updateMatrix()
    arms.setMatrixAt(i,link.matrix)
  }
  let last
  return angle=>{
    if(angle===last)return
    last=angle
    rim.rotation.z=T.MathUtils.clamp(-angle*2.72,-1.18,1.18)
    rim.updateMatrix()
    let i=0
    for(const side of sides){
      shoulder.set(-.343+side*.131,.912,.069)
      wrist.set(side*.14,.063,.057).applyMatrix4(rim.matrix)
      axes.subVectors(wrist,shoulder)
      const d=axes.length(),along=(upper*upper-fore*fore+d*d)/(2*d)
      axes.normalize()
      bend.set(side*.48,-1,.07)
      bend.addScaledVector(axes,-bend.dot(axes)).normalize()
      elbow.copy(shoulder).addScaledVector(axes,along).addScaledVector(bend,Math.sqrt(Math.max(0,upper*upper-along*along)))
      segment(i++,shoulder,elbow)
      segment(i++,elbow,wrist)
    }
    arms.instanceMatrix.needsUpdate=true
  }
}

function irena(parent,materials){
  const head=new T.Group()
  head.name='Irena Černá'
  head.position.set(-.343,1.099,.116)
  const portrait=vehicleLevels(makePortrait(1,true),makePortrait(1,false),5.78)
  portrait.position.z=.007
  portrait.rotation.y=PI
  head.add(portrait)
  // Open-face ivory helmet with the scarlet wick carried over from the roof.
  const hat=new Batch()
  function dome(u,v,lift=0){
    const a=2*PI*u
    const rise=lerp(.042-.386*Math.max(0,sin(a)),1.568,v)
    return [(.123+lift)*cos(a)*cos(rise),.015+(.149+lift)*sin(rise),.003+(.141+lift)*sin(a)*cos(rise)]
  }
  hat.grid(ivory,28,8,(u,v)=>dome(u,v),true)
  hat.tube(rubber,path(28,t=>dome(t,0,.002)),.006)
  for(const s of sides){
    hat.oval(ivory,[s*.103,-.012,.025],[.026,.082,.078])
    hat.oval(0x232b34,[s*.124,-.026,.023],[.009,.044,.044])
    hat.tube(scarlet,path(10,t=>dome(.25*s,t,.003)),.009)
  }
  head.add(hat.mesh(materials.trim,'Rally helmet'))
  parent.add(head)
  return head
}

function wheels(parent,material){
  const w=new Batch()
  const polar=(x,r,t)=>[x,r*cos(t),r*sin(t)]
  const ring=(color,profile,n=28)=>w.grid(color,n,profile.length-1,
    (u,v,i,j)=>polar(...profile[j],u*2*PI))
  ring(0x303133,[[-.093,.165],[-.106,.227],[-.097,.278],[-.071,tyre],[.073,tyre],
    [.099,.274],[.108,.239],[.101,.191]])
  // Raised tread blocks, two moulded sidewall rings and a narrow forged lip.
  for(let i=0;i<34;i++){
    const theta=i*2*PI/34
    w.grid(0x202124,4,1,(u,v)=>polar((u-.5)*.151,tyre+.001,
      theta+.029*v+.063*Math.abs(2*u-1)),true)
  }
  ring(0x47484a,[[.104,.219],[.112,.224],[.109,.229]])
  ring(0x4d4e51,[[.105,.25],[.11,.254],[.105,.26]])
  ring(chrome,[[.108,.201],[.117,.198],[.113,.193]])
  ring(ivory,[[.107,.197],[.116,.188],[.101,.155],[.086,.143],[.074,.136]])
  const angle=[0,PI/2,0]
  w.disc(0x36383a,[.049,0,0],.166,.021,24,angle)
  for(let i=0;i<8;i++){
    const a=i*PI/4
    w.grid(ivory,3,3,(u,v)=>polar(.101+.006*cos(v*PI*2),.043+.122*v,
      a+(u-.5)*lerp(.69,.248,v)),true)
  }
  w.disc(ivory,[.103,0,0],.068,.022,18,angle)
  for(let i=0;i<4;i++){
    const t=.125*PI+i*PI*.5
    w.disc(grey,polar(.118,.049,t),.009,.013,6,angle)
    w.disc(chrome,polar(.125,.049,t),.006,.006,6,angle)
  }
  w.disc(navy,[.119,0,0],.035,.012,16,angle)
  w.disc(scarlet,[.126,0,0],.022,.008,12,angle)
  const mesh=new T.InstancedMesh(mergeGeometries(w.parts),material,4)
  mesh.name='Magnesium wheels'
  mesh.boundingSphere=new T.Sphere(new T.Vector3(),1.968)
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage)
  mesh.receiveShadow=true
  parent.add(mesh)
  const hub=new T.Object3D()
  return rival=>{
    let i=0
    for(const s of sides)for(const e of sides){
      hub.position.set(s*track,tyre,e*axle)
      hub.rotation.set(-rival.wheelTravel/tyre,e<0?-rival.steer:0,s<0?PI:0,'YXZ')
      hub.updateMatrix()
      mesh.setMatrixAt(i++,hub.matrix)
    }
    mesh.instanceMatrix.needsUpdate=true
  }
}

export function buildBody(parent,lights){
  const body=new T.Group()
  body.name='Radlice coachwork'
  body.position.y=-.513
  const suspension=new T.Group()
  suspension.position.y=.513
  suspension.add(body)
  parent.add(suspension)
  const materials={
    paint:enamel('paint',{roughness:.285,metalness:.155},lights),
    trim:new T.MeshStandardMaterial({vertexColors:true,side:T.DoubleSide,roughness:.653,metalness:.074}),
    metal:enamel('chrome',{roughness:.217,metalness:.784},lights),
    glass:enamel('glass',{roughness:.166,opacity:.358},lights)
  }
  const parts={paint:new Batch(),trim:new Batch(),metal:new Batch(),glass:new Batch(),lamps:new Batch()}
  shell(parts)
  greenhouse(parts)
  trimExterior(parts)
  cabin(parts)
  for(const [name,mat] of Object.entries(materials)){
    const mesh=parts[name].mesh(mat,name)
    mesh.castShadow=name==='paint'
    body.add(mesh)
  }
  const labels=markings(sheet())
  body.add(labels)
  const head=irena(body,materials),roll=wheels(parent,materials.trim)
  const grip=steering(body,materials.trim)
  const blades=exteriorWipers(body,materials.trim,screen.bind(null,-1))
  function animate(r,time,night){
    const lean=T.MathUtils.clamp
    suspension.rotation.x=lean(.0032*r.acceleration,-.025,.022)
    suspension.rotation.z=lean(.0053*r.lateral,-.058,.058)
    head.rotation.y=-r.steer*.66+.018*sin(time*.8)
    head.rotation.z=lean(-r.lateral*.009,-.105,.105)
    head.rotation.x=lean(r.acceleration*.01,-.065,.044)
    labels.material.emissive.setRGB(.28*night,.232*night,.147*night)
    grip(r.steer)
    blades(night>.8?bladeAngle(time+.217):0)
    roll(r)
  }
  return {body,animate,lamps:parts.lamps,stickers:markings(labels.material,true)}
}
