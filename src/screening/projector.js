import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { Batch, landscapeTexture } from '../landscape.js'
import { heading, onStand } from './layout.js'

const { PI,cos,sin }=Math
const black=0x1e2526,petrol=0x314b48,silver=0xafa998,ivory=0xded1ad,brass=0xc99c54
const jewel=new T.IcosahedronGeometry(1,1)
const barrel=new T.CylinderGeometry(1,1,1,22)
const ring=new T.TorusGeometry(1,.071,4,24)

function badges(p) {
  function text(color,font,value,x,y,width) {
    p.fillStyle=color
    p.textAlign='center'
    p.font=font
    p.fillText(value,x,y,width)
  }
  p.fillStyle='#213f40'
  p.fillRect(0,0,768,192)
  p.strokeStyle='#c9bc95'
  p.lineWidth=5
  p.strokeRect(10,10,748,172)
  text('#edd9a6','bold 92px Georgia, serif','KAMPA 75',384,108,635)
  text('#ddcfaa','bold 32px sans-serif','D I A    •    35  m m',384,156,502)
  p.fillStyle='#833c31'
  p.fillRect(0,192,422,320)
  p.strokeStyle='#d5a467'
  p.lineWidth=4
  p.strokeRect(16,208,390,288)
  text('#ffdf9c','bold 52px Georgia, serif','FOTOGRAFIE',211,297,355)
  text('#ffdf9c','29px Georgia, serif','P R A H A',211,349,297)
  p.fillStyle='#c5b194'
  p.fillRect(422,192,346,320)
  p.fillStyle='#171d1c'
  p.fillRect(433,205,324,294)
  for(let i=0;i<16;i++) {
    p.fillStyle='#46524c'
    p.fillRect(434,210+i*18,322,7)
    p.fillStyle='#736d5f'
    p.fillRect(434,210+i*18,322,2)
  }
}

function label(batch,rect,u,y,v,w,h,yaw,pitch=0) {
  const shape=new T.PlaneGeometry()
  const uv=shape.attributes.uv
  const [x0,y0,width,height]=rect
  for(let i=0;i<4;i++) {
    const x=(x0+1+uv.getX(i)*(width-2))/768
    const z=1-(y0+1+(1-uv.getY(i))*(height-2))/512
    uv.setXY(i,x,z)
  }
  batch.add(shape,0xffffff,...onStand(u,y,v),w,h,1,heading+yaw,pitch)
}

function faceplate(group,night) {
  const art=new Batch()
  label(art,[0,0,768,192],-.179,.209,.029,.252,.063,-PI/2)
  label(art,[0,0,768,192],.179,.197,-.037,.22,.055,PI/2)
  label(art,[422,192,346,320],-.18,.127,-.101,.102,.084,-PI/2)
  label(art,[0,192,422,320],-.258,.014,.026,.172,.122,0,-PI/2)
  const map=landscapeTexture(768,512,badges)
  const material=new T.MeshLambertMaterial({map,emissiveMap:map})
  art.build(group,'Kampa · enamel badge and slide wallet',material,false)
  return ()=>material.emissive.setRGB(.143+night.value*.709,.126+night.value*.364,.078+night.value*.194)
}

function slideMounts(group,frame,projection) {
  const views=[]
  for(let i=0;i<2;i++) {
    const angle=heading+(i?.23:-.17)
    const position=onStand(-.257,.019,-.079-i*.079)
    frame.box(i?0xe5dcca:0xe9c69e,...position,.078,.006,.071,angle)
    const stock=new T.MeshBasicMaterial({map:projection.leader})
    const strip=new T.Mesh(new T.PlaneGeometry(.061,.039),stock)
    strip.rotation.set(-PI/2,angle,0,'YXZ')
    strip.position.set(...position)
    strip.position.y+=.00342
    strip.name='Kampa · 35 mm positive '+(i+1)
    group.add(strip)
    views.push(strip)
  }
  return camera=>{
    for(const [i,strip] of views.entries()) {
      strip.visible=!camera||strip.position.distanceToSquared(camera.position)<6*6
      strip.material.map=projection.frames[i].texture??projection.leader
    }
  }
}

function slideChanger(group,frame,material) {
  // A straight magazine. A sliding gate brings a mounted transparency
  // sideways into the lamp path while the mechanical shutter is closed.
  const gate=new Batch()
  function tray(color,u,y,v,w,h,d) {
    frame.box(color,...onStand(u,y,v),w,h,d,heading)
  }
  tray(black,.209,.151,-.016,.113,.034,.541)
  for(const s of [-1,1]) {
    tray(s>0?silver:petrol,.209+s*.048,.185,-.016,.009,.067,.541)
  }
  for(let i=0;i<14;i++) {
    const v=-.259+.025*i
    tray(black,.211,.201,v,.086,.074,.009)
    tray(i%4?ivory:0xcc8050,.211,.212,v+.009,.071,.071,.006)
    tray(0x43281e,.211,.213,v+.012,.045,.032,.001)
  }
  tray(petrol,.209,.224,.183,.116,.111,.023)
  tray(brass,.209,.278,.183,.123,.012,.021)
  gate.box(black,...onStand(.184,.227,.139),.214,.018,.076,heading)
  gate.box(ivory,...onStand(.218,.264,.141),.074,.073,.009,heading)
  gate.box(0x734423,...onStand(.218,.264,.146),.053,.032,.002,heading)
  gate.box(silver,...onStand(.289,.246,.14),.014,.054,.078,heading)
  const shuttle=gate.build(group,'Kampa · slide carrier',material,false)
  return travel=>shuttle.position.set(-.189*travel*cos(heading),0,.189*travel*sin(heading))
}

export function mountProjector(group,frame,material,projection) {
  const box=(c,u,y,v,w,h,d,yaw=0)=>frame.box(c,...onStand(u,y,v),w,h,d,heading+yaw)
  const rounded=(c,u,y,v,w,h,d,r)=>frame.add(new RoundedBoxGeometry(w,h,d,1,r),c,...onStand(u,y,v),1,1,1,heading)
  const bolt=(c,u,y,v,r)=>frame.add(jewel,c,...onStand(u,y,v),r,r,r)
  const tube=(c,y,v,r,h)=>frame.add(barrel,c,...onStand(0,y,v),r,h,r,heading,PI/2)
  const rim=(c,y,v,r)=>frame.add(ring,c,...onStand(0,y,v),r,r,r,heading)
  for(const u of [-.141,.141])for(const v of [-.158,.158])box(black,u,.016,v,.05,.032,.062)
  rounded(petrol,0,.076,0,.356,.104,.387,.019)
  rounded(ivory,0,.196,0,.35,.177,.379,.024)
  box(silver,0,.118,0,.357,.014,.384)
  rounded(black,0,.192,.189,.323,.126,.024,.012)
  rounded(black,0,.171,-.193,.302,.179,.023,.013)
  for(let i=0;i<15;i++) {
    box(steelTone(i),0,.098+i*.01,-.209,.271,.004,.014)
    box(black,.042,.286,-.162+.014*i,.154,.007,.006)
  }
  function steelTone(i) {return i%2?0x343b37:0x505751}
  for(const s of [-1,1]) {
    for(let i=0;i<8;i++)box(steelTone(i),s*.119,.149+i*.011,.205,.048,.004,.008)
    for(const v of [-.158,.151]) {
      bolt(silver,.176*s,.071,v,.006)
      bolt(silver,.17*s,.233,v,.005)
    }
  }
  // Focus barrel, engraved grip and optical coating.
  tube(black,.202,.225,.083,.061)
  tube(silver,.202,.267,.069,.056)
  tube(black,.202,.307,.071,.059)
  for(let i=0;i<32;i++) {
    const a=PI*i/16
    frame.box(i%2?0x343634:0x56574c,...onStand(.07*sin(a),.202+.07*cos(a),.304),
      .006,.007,.044,heading,0,-a)
  }
  rim(brass,.202,.277,.071)
  rim(silver,.202,.332,.069)
  tube(black,.202,.344,.064,.021)
  tube(0x2d464e,.202,.357,.051,.009)
  tube(new T.Color(3.12,2.573,1.694),.202,.361,.042,.004)
  rim(0x434c4c,.202,.362,.048)
  box(black,-.089,.289,-.09,.042,.012,.092)
  box(0x993627,-.089,.302,-.111,.036,.023,.044)
  bolt(new T.Color(1.81,.232,.023),-.09,.296,-.059,.011)
  frame.add(barrel,black,...onStand(-.09,.304,.083),.039,.042,.039)
  frame.add(barrel,silver,...onStand(-.09,.326,.083),.031,.003,.031)
  box(black,-.09,.329,.101,.006,.004,.021)

  // A coiled power lead drops below the back of the stand.
  const cable=[onStand(.062,.069,-.188),onStand(.062,.052,-.288),
    onStand(.068,.008,-.372),onStand(.091,-.08,-.421),onStand(.096,-.59,-.355)]
  for(let j=0;j<=16;j++) {
    const a=j*PI/6
    cable.push(onStand(.045+.12*sin(a),-.764+.106*cos(a),-.315+j*.002))
  }
  cable.push(onStand(-.143,-1.23,-.202),onStand(-.21,-1.386,-.292))
  for(let j=1;j<cable.length;j++)frame.rod(cable[j-1],cable[j],.006,black,1,5)

  box(0x782d22,-.258,.006,-.046,.18,.012,.271)
  frame.rod(onStand(-.309,.021,.134),onStand(-.207,.021,.133),.008,0xb2843c,1,7)
  const badge=faceplate(group,projection.uniforms.night)
  const cards=slideMounts(group,frame,projection)
  const feed=slideChanger(group,frame,material)
  return ({camera},travel)=>{
    badge()
    cards(camera)
    feed(travel)
  }
}
