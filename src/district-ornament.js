import { flowerBox, crest } from './facade-ornament.js'

export const bluePlate=218
const basket=236,stucco=239,awning=240
const white='#ffffff'
const brass='#e3b46c'

// An extra half row in the same texture carries all the upper-storey
// ornaments, flower boxes, cloth and the blue street numbers at the doors.
export function districtOrnaments(c,bounds){
  const y=c.canvas.height-128
  function chart(id,x,top,w,h,margin=1){
    const W=c.canvas.width,H=c.canvas.height
    bounds[id]=[(x+margin)/W,1-(y+top+h-margin)/H,(w-margin*2)/W,(h-margin*2)/H]
  }
  for(let i=0;i<18;i++){
    const x=i%9*70,v=Math.floor(i/9)*61
    c.save()
    c.translate(x,y+v)
    c.fillStyle='#153865'
    c.fillRect(0,0,70,61)
    c.lineWidth=2
    c.fillStyle=c.strokeStyle='#ffeed1'
    c.strokeRect(5,5,60,51)
    c.font='bold 34px Georgia, serif'
    c.textAlign='center'
    c.fillText(String(4+(i*7)%53),35,41,46)
    c.restore()
    chart(bluePlate+i,x,v,70,61)
  }
  for(let i=0;i<3;i++){
    const x=634+i*128
    c.save()
    c.translate(x,y)
    c.beginPath()
    c.rect(0,0,128,128)
    c.clip()
    c.scale(.396,.396)
    flowerBox(c,[0,3,5][i])
    c.restore()
    chart(basket+i,x,0,128,128)
  }
  c.save()
  c.translate(1023,y)
  c.scale(.736,.73)
  crest(c)
  c.restore()
  chart(stucco,1023,0,278,127)

  // Each canopy is a continuous piece of cloth. Four narrow strips bend
  // over the supporting arms and the last chart cuts out its scalloped hem.
  for(let i=0;i<4;i++){
    const x=1308+i*440
    c.save()
    c.translate(x,y)
    const dye=['#83413b','#385f58','#e8d0a6','#465560'][i]
    c.beginPath()
    c.moveTo(0,0)
    c.lineTo(0,117)
    for(let k=0;k<16;k++)c.quadraticCurveTo(27*(k+.5),134,27*(k+1),117)
    c.lineTo(432,0)
    c.closePath()
    c.clip()
    for(let j=0;j<16;j++){
      c.fillStyle=j%2?'#f7e3bb':dye
      c.fillRect(j*27,0,27,128)
      const g=c.createLinearGradient(j*27,0,(j+1)*27,0)
      g.addColorStop(0,'#2c1e1852')
      g.addColorStop(.134,'#d7c79826')
      g.addColorStop(.9,'#744a2218')
      g.addColorStop(1,'#29131140')
      c.fillStyle=g
      c.fillRect(j*27,0,27,128)
      for(let v=1;v<116;v+=5){
        c.fillStyle='#503e2352'
        c.fillRect(j*27+2,v,1,2.4)
      }
    }
    c.fillStyle='#33221733'
    c.fillRect(0,96,432,3)
    c.restore()
    for(let j=0;j<5;j++)chart(awning+i*5+j,x,j*24,432,j<4?24:32,.38)
  }
}

export function districtFixtures(batch){
  const {face,side,quad,tri,ledge}=batch

  function planter(x,y,z,width,index){
    const w=Math.min(1.34,width*.74)
    ledge(x,y,z,w,.135,.173,'#99482f')
    face(x,y+.103,z+.185,w+.068,.061,'#c57344')
    face(x,y-.496,z+.204,w*1.14,1.249,white,basket+index%3)
  }
  function shell(x,y,z,w,h){
    face(x,y,z,w,h,white,stucco)
  }
  function portal(w,h,shop,color){
    // Twin turned pulls on small rectangular escutcheons. Deep jambs
    // and a brass sill keep the door from reading as a flat painted sheet.
    for(const dir of [-1,1]){
      const x=dir*w*.06
      face(x,1.169,.065,.081,.394,'#684123')
      for(const y of [1.209,1.487])face(x,y,.103,.071,.047,brass)
      face(x,1.203,.132,.029,.332,brass)
      for(const d of [-1,1])side(x+d*.014,1.203,.132,.039,.332,'#997445')
      if(!shop){
        const center=dir*w*.251
        face(center,.721,.064,.339,.067,brass)
        face(center,.747,.069,.271,.022,'#37261f')
      }
    }
    face(0,.202,.084,w-.04,.046,brass)
    face(0,.238,.053,.048,h-.254,color)
    if(shop)ledge(0,2.438,.026,w,.065,.057,color,undefined,false)
  }
  function canopy(x,y,w,color){
    const [r,g,b]=[1,3,5].map(i=>parseInt(color.slice(i,i+2),16))
    const index=r>g*1.65?0:g>r&&g>b?1:r>g?2:3
    const base=awning+5*index
    const point=(d,j)=>[x+d*w*.5,y-.1375*j-.068*Math.sin(j*Math.PI/4),.09+.33*j]
    for(let j=0;j<4;j++)quad(point(-1,j+1),point(1,j+1),point(1,j),point(-1,j),
      white,base+j,.71+j*.085,.71+j*.085,.68+j*.078,.68+j*.078)
    face(x,y-.773,1.41,w,.228,white,base+4,.72,.92)
    for(const d of [-1,1]){
      const hinge=[x+d*w*.5,y-.572,.09]
      for(let j=0;j<4;j++)tri(hinge,point(d,j+1),point(d,j),color)
    }
  }
  return {planter,shell,portal,canopy}
}
