import * as T from 'three'
import { Batch, landscapeTexture as texture, patinaMap, randomLandscape as random } from './landscape.js'

const { PI,cos,sin }=Math
const tau=2*PI
const walnut=0x6d391e,copper=0xb47d43,iron=0x2d3233,porcelain=0xfff5dc
const disk=new T.CylinderGeometry(1,1,1,18)
const bead=new T.IcosahedronGeometry(1)
const ring=new T.TorusGeometry(1,.058,4,22)
const hot=new T.Color(1.7,.913,.319)

// Woven parasol gores, a café menu and marble, leather and porcelain finishes
// use the same local sheet. Everything in the atlas is generated once at load.
function terraceArt(p) {
  const rand=random(5561)
  function circle(x,y,r,width,color) {
    p.beginPath()
    p.arc(x,y,r,0,tau)
    if(width) {
      p.strokeStyle=color
      p.lineWidth=width
      p.stroke()
    } else {
      p.fillStyle=color
      p.fill()
    }
  }
  function line(color,width,...points) {
    p.strokeStyle=color
    p.lineWidth=width
    p.beginPath()
    p.moveTo(...points[0])
    for(const pt of points.slice(1)) {
      if(pt.length===2)p.lineTo(...pt)
      else p.bezierCurveTo(...pt)
    }
    p.stroke()
  }
  p.fillStyle='#efe2c4'
  p.fillRect(0,0,1024,1024)
  for(let i=0;i<2;i++) {
    p.save()
    p.translate(0,i*256)
    const ink=i?'#5d2925':'#234941'
    const label=i?'KAVÁRNA':'CUKRÁRNA'
    const linen=p.createLinearGradient(0,0,0,256)
    linen.addColorStop(0,'#e3ce9c')
    linen.addColorStop(.51,'#f9eabc')
    linen.addColorStop(.63,'#a89070')
    linen.addColorStop(.71,'#ead3a6')
    linen.addColorStop(1,'#e5cd99')
    p.fillStyle=linen
    p.fillRect(0,0,1024,256)
    p.fillStyle=ink
    p.fillRect(0,148,1024,5)
    p.fillRect(0,238,1024,7)
    p.fillRect(0,249,1024,7)
    p.fillRect(0,0,9,147)
    p.fillRect(1015,0,9,147)
    p.textAlign='center'
    p.font='bold 64px Georgia, serif'
    p.fillText(label,512,222,426)
    for(const sign of [-1,1]) {
      p.save()
      p.translate(512,198)
      p.scale(sign,1)
      line(ink,4,[261,0],[451,0])
      line(ink,4,[286,0],[320,-29,337,-21,338,0],[339,24,370,23,388,0])
      circle(455,0,11,4,ink)
      circle(425,0,6,0,ink)
      p.restore()
    }
    for(let x=0;x<1024;x+=3) {
      p.fillStyle=x%2?'#7c674c24':'#fffae031'
      p.fillRect(x,0,1.1,256)
    }
    for(let y=0;y<256;y+=2) {
      p.fillStyle='#7553380b'
      p.fillRect(0,y,1024,1)
    }
    p.restore()
  }

  p.save()
  p.translate(256,768)
  circle(0,0,256,0,'#eee4ce')
  for(let i=0;i<123;i++) {
    const x=rand()*442-221,y=rand()*442-221
    const l=41+rand()*138
    line(i%2?'#967d5f31':'#ffffff81',rand()*2.2+.22,
      [x,y],[x+l*.331,y-l*.47,x+l*.61,y+l*.23,x+l,y-l*.192])
  }
  for(let i=0;i<10707;i++) {
    p.fillStyle=i%2?'#926a3d27':'#fffcf148'
    p.fillRect(rand()*512-256,rand()*512-256,rand()*1.43+.23,rand()*1.89+.44)
  }
  circle(0,0,244,3,'#b08147')
  circle(0,0,239,1,'#996935')
  for(const [x,y,r] of [[0,0,72],[-30,-165,74],[-30,165,74]]) {
    const ao=p.createRadialGradient(x,y,0,x,y,r)
    ao.addColorStop(0,'#321a0bd3')
    ao.addColorStop(.57,'#321a0b7a')
    ao.addColorStop(1,'#321a0b00')
    circle(x,y,r,0,ao)
  }
  p.restore()

  const leather=p.createRadialGradient(629,610,8,640,640,127)
  leather.addColorStop(0,'#ad6841')
  leather.addColorStop(.73,'#783623')
  leather.addColorStop(1,'#331610')
  circle(640,640,128,0,leather)
  for(let i=0;i<80;i++) {
    const t=i*tau/80
    line('#efd09f',1.72,[640+sin(t)*117,640+cos(t)*117],
      [640+sin(t+.046)*117,640+cos(t+.046)*117])
  }
  const crema=p.createRadialGradient(891,629,4,896,640,128)
  crema.addColorStop(0,'#67321b')
  crema.addColorStop(.68,'#8a4823')
  crema.addColorStop(.89,'#ba7139')
  crema.addColorStop(.944,'#efb567')
  crema.addColorStop(1,'#6b391c')
  circle(896,640,128,0,crema)
  for(let i=0;i<629;i++) {
    const a=rand()*tau,r=106+rand()*13
    circle(896+r*cos(a),640+r*sin(a),.31+rand()**3*3,0,i%3?'#f8cb8f97':'#591e0a68')
  }
  for(let i=0;i<8;i++) {
    const y=608+12*i,w=i<2?39+i*21:76-5*i
    for(const s of [-1,1]) {
      line('#f5deb3',8,[896,y+7],[896+s*w*.61,y+3,896+s*w,y-16,896+s*w*.923,y-37])
    }
  }
  line('#ffe5bc',8,[896,566],[896,710])
  for(const y of [768,1021])line('#2a463b',3,[512,y],[766,y])
  p.fillStyle='#27483f'
  p.fillRect(512,768,256,256)
  p.strokeStyle='#cfa463'
  p.lineWidth=3
  p.strokeRect(522,779,236,235)
  p.fillStyle='#f8deb4'
  p.textAlign='center'
  p.font='bold 29px Georgia, serif'
  p.fillText('K Á V A',640,822,183)
  p.font='21px Georgia, serif'
  for(const [i,name] of ['Espresso','Cappuccino','Vídeňská','Čaj'].entries()) {
    p.fillText(name,640,869+32*i,198)
  }
  circle(896,896,127,0,'#fff6df')
  circle(896,896,115,3,'#bc9354')
  circle(896,896,109,1,'#c49d61')
  const contact=p.createRadialGradient(896,896,34,896,896,77)
  contact.addColorStop(0,'#351400a7')
  contact.addColorStop(1,'#35140000')
  circle(896,896,76,0,contact)
}

function crop(shape,x,y,size) {
  const {uv}=shape.attributes
  for(let i=0;i<uv.count;i++) {
    uv.setXY(i,(x+.88+uv.getX(i)*(size-1.76))/1024,1-(y+.88+(1-uv.getY(i))*(size-1.76))/1024)
  }
  return shape
}

function parasol(row) {
  const positions=[],indices=[],uv=[]
  for(let panel=0;panel<8;panel++) {
    for(let s=0;s<=9;s++) {
      const t=s/9,sag=sin(t*PI),theta=(panel+.5)*PI/4
      const u=(2*t-1)*Math.tan(PI/8)
      const sections=[[0,2.544,2],[.49,2.424-sag*.019,74],
        [1,2.253-sag*.027,149],[1.012,2.119-sag*.058,254]]
      for(let j=0;j<4;j++) {
        const [r,h,v]=sections[j]
        const i=positions.length/3
        positions.push(r*(cos(theta)-u*sin(theta)),h,r*(sin(theta)+u*cos(theta)))
        uv.push(1-t,1-(row*256+v)/1024)
        if(s&&j)indices.push(i-5,i-1,i,i-5,i,i-4)
      }
    }
  }
  const shape=new T.BufferGeometry()
  shape.setAttribute('position',new T.Float32BufferAttribute(positions,3))
  shape.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
  shape.setIndex(indices)
  shape.computeVertexNormals()
  return shape
}

function terraceFinish(night,printed) {
  const mat=new T.MeshLambertMaterial({
    vertexColors:true,map:printed?texture(1024,1024,terraceArt):null,
    side:printed?T.DoubleSide:T.FrontSide
  })
  mat.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=night
    shader.uniforms.uPatina={value:patinaMap()}
    shader.vertexShader='varying vec3 tablePoint; varying vec3 localSurface;\n'+shader.vertexShader
      .replace('#include <begin_vertex>',`
        #include <begin_vertex>
        tablePoint=position;
        localSurface=vec3(dot(position.xz,vec2(1.,.79)),abs(normal.y)>.71?position.z:position.y,abs(normal.y));
      `)
    shader.fragmentShader=`
      varying vec3 tablePoint,localSurface;
      uniform float uTwilight;
      uniform sampler2D uPatina;
    `+shader.fragmentShader.replace('#include <opaque_fragment>',`
      vec2 offset=tablePoint.xz-vec2(7.16,tablePoint.z<0.?-31.:27.);
      float y=tablePoint.y;
      float lamp=exp(-2.51*dot(offset,offset))*smoothstep(.19,.89,y);
      vec3 wear=texture2D(uPatina,localSurface.xy*3.18).rgb-.5;
      float weathered=dot(wear,vec3(.113,.17,.082));
      vec3 c=diffuseColor.rgb;
      if(c.r>1.3)outgoingLight=c*(.62+uTwilight*1.63);
      else {
        outgoingLight+=c*vec3(1.,.62,.293)*uTwilight*(.103+1.39*lamp);
        float cream=smoothstep(.51,.91,c.g);
        float wood=step(c.g*2.39,c.r);
        float cloth=smoothstep(2.07,2.32,y);
        float warm=.23*cloth*(1.-uTwilight);
        float gleam=pow(abs(dot(normal,normalize(vec3(.25,.36,1.)))),27.);
        outgoingLight+=c*warm*vec3(1.,.816,.63);
        outgoingLight+=vec3(.446,.39,.33)*gleam*(.247+cream*.73)*(1.-cloth);
        outgoingLight*=.977+weathered+.082*wood*sin(localSurface.y*291.+wear.g*3.);
      }
      #include <opaque_fragment>`)
  }
  return mat
}

export function buildTerraces(scene,solids,terraces,shadow) {
  const frame=new Batch(),details=new Batch()
  const twilight={value:0}
  const tabletop=crop(new T.CircleGeometry(1,32),0,512,512)
  const seat=crop(new T.CircleGeometry(1,20),512,512,256)
  const coffee=crop(new T.CircleGeometry(1,18),768,512,256)
  const saucer=crop(new T.CircleGeometry(1,18),768,768,256)
  const menu=crop(new T.PlaneGeometry(),512,768,256)
  const halfHoop=new T.TorusGeometry(.181,.016,5,16,PI)
  const cup=new T.LatheGeometry([
    [.032,0],[.033,.008],[.041,.019],[.049,.074],[.048,.08],[.043,.08],[.042,.069]
  ].map(([x,y])=>new T.Vector2(x,y)),16)
  const orb=new T.IcosahedronGeometry(1,1)
  const cylinder=(color,x,y,z,r,h)=>frame.add(disk,color,x,y,z,r,h,r)
  function decorate(shape,x,y,z,r,tint=0xffffff) {
    details.add(shape,tint,x,y,z,r,r,1,0,-PI/2)
  }
  for(const [index,z] of terraces.entries()) {
    const x=7.16
    solids.push({x,z,hx:.432,hz:.92})
    shadow(x,z,1.27,2.65)
    cylinder(iron,x,.174,z,.262,.048)
    cylinder(iron,x,.533,z,.056,.689)
    cylinder(copper,x,.232,z,.091,.092)
    cylinder(walnut,x,.877,z,.401,.048)
    cylinder(0xe4c199,x,.902,z,.388,.013)
    decorate(tabletop,x,.9094,z,.388)
    frame.add(ring,copper,x,.877,z,.396,.396,.336,0,PI/2)
    cylinder(walnut,x,1.732,z,.022,1.697)
    cylinder(copper,x,.928,z,.043,.039)
    details.add(parasol(index),0xffffff,x,0,z)
    frame.add(bead,copper,x,2.559,z,.052,.038,.052)
    for(let i=0;i<8;i++) {
      const a=i*PI/4
      const end=[x+1.075*sin(a),2.251,z+1.075*cos(a)]
      frame.rod([x,2.533,z],end,.012,walnut,1,5)
      frame.rod([x,2.112,z],[x+.534*sin(a),2.388,z+.534*cos(a)],.009,copper,1,5)
      frame.add(bead,copper,...end,.023,.027,.023)
    }
    cylinder(iron,x,2.046,z,.081,.099)
    cylinder(copper,x,1.997,z,.096,.021)
    frame.add(orb,hot,x,1.922,z,.081,.091,.081)
    frame.add(bead,copper,x,1.836,z,.058,.044,.058)
    // An enamel menu easel tucked behind the central mast.
    frame.box(walnut,x+.224,1.016,z-.124,.019,.212,.167,0,0,-.196)
    frame.box(walnut,x+.277,1.016,z-.124,.019,.212,.167,0,0,.196)
    details.add(menu,0xffffff,x+.211,1.016,z-.124,.157,.198,1,-PI/2,-.196)
    for(const s of [-1,1]) {
      const cz=z+s*.623
      shadow(x,cz,.735,.71)
      for(const i of [-1,1]) {
        for(const j of [-1,1]) {
          const foot=[x+i*.172,.154,cz+j*.172]
          frame.rod(foot,[x+i*.131,.592,cz+j*.131],.013,walnut,1.19,7)
          cylinder(copper,foot[0],.169,foot[2],.016,.031)
        }
        frame.rod([x+i*.18,.569,cz+s*.144],[x+i*.18,.897,cz+s*.194],.016,walnut,1,7)
      }
      cylinder(copper,x,.596,cz,.217,.033)
      cylinder(0x592e21,x,.618,cz,.203,.022)
      decorate(seat,x,.6293,cz,.204)
      frame.add(ring,walnut,x,.383,cz,.211,.211,.211,0,PI/2)
      frame.add(halfHoop,walnut,x,.892,cz+s*.194,1,1,1,0,.18*s)
      frame.add(ring,copper,x,.864,cz+s*.187,.12,.188,.13,0,.18*s)
      frame.rod([x,.624,cz+s*.14],[x,.701,cz+s*.152],.012,walnut)
      const u=x-.046,v=z+s*.25
      cylinder(porcelain,u,.916,v,.085,.011)
      decorate(saucer,u,.922,v,.085)
      frame.add(cup,porcelain,u,.924,v)
      decorate(coffee,u,.997,v,.043,s>0?0xffffff:0xc38d66)
      frame.add(ring,porcelain,u-.054,.966,v,.026,.026,.077)
      frame.add(ring,0xc39046,u,1.002,v,.046,.046,.031,0,PI/2)
      // Polished teaspoon, folded linen and two almond biscuits.
      const linen=index?0x9f4d43:0x577d70
      frame.box(linen,u+.129,.912,v,.093,.003,.144)
      frame.box(0xe8cda3,u+.129,.914,v-.062,.092,.001,.005)
      frame.box(0xe8cda3,u+.129,.914,v+.062,.092,.001,.005)
      frame.add(orb,0xe7ddc9,u+.108,.92,v-.038,.014,.006,.021)
      frame.box(0xc9cbc5,u+.108,.917,v+.023,.007,.003,.091)
      for(const k of [-1,1]) {
        frame.add(bead,k>0?0xc17a40:0xd9a563,u+.153,.922,v+k*.027,.023,.012,.021)
      }
    }
  }
  frame.build(scene,'Café · bentwood chairs and porcelain',terraceFinish(twilight,false))
  details.build(scene,'Café · woven parasols and table settings',terraceFinish(twilight,true))
  return night=>{twilight.value=night}
}
