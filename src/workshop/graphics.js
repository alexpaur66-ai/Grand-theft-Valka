import { pavingRandom } from '../paving-materials.js'
import { line, pool, patina, type, gradient } from './paint.js'

function disc(p,x,y,r,col) {
  p.fillStyle=col
  p.beginPath()
  p.arc(x,y,r,0,Math.PI*2)
  p.fill()
}

// A pegboard with increasing key sizes. Shadows, hooks and hand tools are
// part of this single sheet; the worktop and power tools remain fully 3D.
function board(p,w,h) {
  p.fillStyle=gradient(p,0,0,0,h,[[0,'#383c36'],[.11,'#677068'],[1,'#243534']])
  p.fillRect(0,0,w,h)
  for(let y=8;y<h;y+=17) for(let x=8;x<w;x+=17) {
    disc(p,x,y,2.2,'#192324')
  }
  for(let i=0;i<9;i++) {
    const x=52+i*53,y=57,r=20-i*.85,len=223-i*16
    p.save()
    p.translate(x,y)
    p.rotate(Math.PI*.019)
    for(const pass of [0,1]) {
      const col=pass?'#b9b69f':'#17201f'
      const dx=pass?0:-7,dy=pass?0:8
      p.fillStyle=col
      p.fillRect(dx-r*.33,dy,r*.66,len)
      disc(p,dx,dy+len,r*.85,col)
      disc(p,dx,dy+len,r*.51,'#263232')
      disc(p,dx,dy,r,col)
      p.fillStyle='#293733'
      p.fillRect(dx-r*.51,dy-r,r*1.02,r*1.23)
    }
    line(p,'#eeecd6',3,[[r*.25,16],[r*.25,len-r]])
    line(p,'#675f53',2,[[-r*.19,20],[-r*.19,len-r]])
    disc(p,0,-3,5,'#c7a361')
    p.restore()
  }
  for(let i=0;i<6;i++) {
    const x=523+i*38,y=43+i*7
    p.fillStyle='#1f2c2c'
    p.fillRect(x-14,y+3,23,73)
    p.fillStyle=i%2?'#8f341c':'#d39239'
    p.fillRect(x-9,y,20,68)
    p.fillStyle='#d2c49c'
    p.fillRect(x-5,y+4,4,52)
    p.fillStyle='#191d1f'
    p.fillRect(x-12,y+54,24,7)
    line(p,'#b3b0a1',5,[[x,y+68],[x,y+194]])
  }
  p.fillStyle='#222b27'
  p.fillRect(482,283,259,76)
  for(let i=0;i<13;i++) {
    const x=492+i*19,d=13+i*2
    p.fillStyle='#8c8f89'
    p.fillRect(x,346-d,12,d)
    p.fillStyle='#e3dbbe'
    p.fillRect(x+3,346-d,4,d)
  }
  line(p,'#b48b57',13,[[60,338],[224,316]])
  line(p,'#172021',27,[[205,287],[217,353]])
  line(p,'#9b9686',17,[[211,287],[223,353]])
  for(let i=0;i<3;i++) {
    const x=279+i*64
    line(p,'#121918',15,[[x-15,356],[x+10,256]])
    line(p,'#ad3c1f',14,[[x-18,351],[x+3,298]])
    line(p,'#c4b498',7,[[x-10,258],[x+12,302],[x+19,354]])
    disc(p,x,296,8,'#9f956f')
  }
  pool(p,w*.55,0,w*.7,h*.77,'rgba(249,231,173,.34)')
  patina(p,w,h,523,[[25,.19],[396,.178]])
}

function coupeOutline(p,color) {
  // Profile drawn directly from the proportions of the Vltava.
  const path=[[24,133],[19,95],[41,84],[184,75],[245,28],[379,23],[521,72],
    [580,85],[590,113],[575,132],[505,132],[489,112],[463,105],[435,117],
    [422,139],[177,139],[161,115],[133,107],[104,115],[94,137],[24,133]]
  line(p,color,3,path)
  line(p,color,3,[[200,75],[253,36],[377,33],[477,73],[200,75]])
  line(p,color,3,[[308,33],[321,74],[325,130]])
  line(p,color,2,[[201,75],[201,132],[328,132]])
  line(p,color,2,[[21,111],[96,108],[107,94],[561,91]])
  line(p,color,6,[[289,87],[308,87]])
  line(p,color,7,[[506,84],[548,84]])
  line(p,color,6,[[27,96],[53,96]])
  for(const x of [133,463]) for(const radius of [34,24,15,4]) {
    p.beginPath()
    p.arc(x,139,radius,0,Math.PI*2)
    p.lineWidth=radius===34?4:2
    p.strokeStyle=color
    p.stroke()
  }
}

function blueprint(p,w,h) {
  const cream='#e5e3d1'
  p.fillStyle='#22455b'
  p.fillRect(0,0,w,h)
  for(let i=0;i<w;i+=16) {
    line(p,'rgba(197,235,243,.14)',1,[[i,0],[i,h]])
    if(i<h) line(p,'rgba(197,235,243,.14)',1,[[0,i],[w,i]])
  }
  p.strokeStyle='#eddfbf'
  p.lineWidth=3
  p.strokeRect(12,12,w-24,h-24)
  type(p,'VLTAVA  GT',129,46,34,cream,210)
  type(p,'KAROSERIE   /   KÓTY',605,43,22,cream,249)
  p.translate(80,61)
  coupeOutline(p,cream)
  for(const x of [19,133,463,590]) line(p,cream,1,[[x,159],[x,244]])
  for(const [a,b,y,n] of [[19,590,239,'4 240'],[133,463,198,'2 480']]) {
    line(p,cream,1,[[a,y],[b,y]])
    for(const x of [a,b])line(p,cream,2,[[x-5,y+6],[x+5,y-6]])
    type(p,n,(a+b)*.5,y-14,18,cream,100)
  }
  p.strokeRect(384,261,288,39)
  type(p,'KONTROLA   •   1 : 20',529,281,18,cream,253)
}

function shiftBoard(p,w,h) {
  p.fillStyle='#24342d'
  p.fillRect(0,0,w,h)
  const ink='#dacfa6'
  p.strokeStyle='#937a52'
  p.lineWidth=15
  p.strokeRect(4,4,w-8,h-8)
  type(p,'ZAKÁZKY  /  DÍLNA 03',w*.5,49,42,ink,w*.86,'italic serif')
  line(p,ink,3,[[18,86],[w-18,86]])
  line(p,ink,2,[[88,95],[88,h-21]])
  const jobs=['výměna oleje','karoserie','lakovna','kontrola']
  for(let j=0;j<4;j++) {
    const y=128+j*65
    type(p,'0'+(j+1),52,y,27,ink,53,'italic serif')
    type(p,jobs[j],211,y,40,'#cec9ac',206,'italic serif')
    if(j<2) line(p,'#c89e4a',6,[[318,y+1],[332,y+16],[354,y-23]])
    line(p,'#837d61',2,[[24,y+31],[w-25,y+31]])
  }
  patina(p,w,h,176,[[12,.17],[152,.25]])
}

function calendar(p,w,h) {
  const ink='#172e30', cream='#e8cc90'
  p.fillStyle=cream
  p.fillRect(0,0,w,h)
  p.fillStyle='#b84823'
  p.fillRect(0,0,w,237)
  disc(p,273,104,75,'#e79e3f')
  p.fillStyle=ink
  p.fillRect(0,158,w,85)
  for(const x of [30,164,203,296,344]) {
    p.fillStyle=ink
    p.fillRect(x-16,127,33,36)
    line(p,ink,18,[[x-9,127],[x,95],[x+10,127]])
    line(p,ink,4,[[x,109],[x,69]])
  }
  type(p,'VLTAVA',103,39,41,cream,185,'italic serif')
  p.save()
  p.translate(5,145)
  p.scale(.58,.6)
  coupeOutline(p,cream)
  p.restore()
  p.fillStyle=ink
  p.fillRect(0,233,w,33)
  type(p,'Ř Í J E N',w/2,249,24,cream,232)
  for(let i=0;i<31;i++) {
    const n=i+1
    type(p,String(n),42+(n%7)*50,298+Math.floor(n/7)*45,24,n%7===6?'#ac3a1c':ink,34)
  }
  patina(p,w,h,283,[[42,.133],[235,.16]])
}

function notices(p,w,h) {
  const r=pavingRandom(410)
  p.fillStyle='#805f41'
  p.fillRect(0,0,w,h)
  for(let i=0;i<7;i++) {
    const x=20+(i%2)*166+r()*15, y=18+Math.floor(i/2)*113+r()*17
    p.save()
    p.translate(x,y)
    p.rotate((r()-.5)*.24)
    p.fillStyle='rgba(28,16,10,.5)'
    p.fillRect(-6,7,141,137)
    p.fillStyle=['#aba68d','#c4bc9b','#9dafaa','#d9cdad'][i%4]
    p.fillRect(0,0,141,137)
    type(p,i===4?'ROZPIS SMĚN':i%2?'ZAKÁZKA':'PROVOZ',70,21,17,'#243837',124)
    for(let j=0;j<10;j++) {
      p.fillStyle='#504938'
      p.fillRect(14,39+j*8,46+r()*63,2)
    }
    disc(p,70,6,5,'#932e1a')
    p.restore()
  }
  patina(p,w,h,813,[[27,.21],[227,.2]])
}

function meter(p,w,h) {
  p.fillStyle='#d8d1b3'
  p.fillRect(0,0,w,h)
  p.translate(w/2,h/2)
  p.rotate(Math.PI*1.25)
  for(let i=0;i<=36;i++){
    p.fillStyle=i>30?'#962b18':'#18221f'
    p.fillRect(-2,-122,5,i%6===0?32:17)
    p.rotate(Math.PI/24)
  }
  line(p,'#232a22',6,[[0,0],[-45,-79]])
  disc(p,0,0,12,'#423625')
  type(p,'bar',0,62,24,'#795745',63)
}

function fan(p,w,h) {
  p.fillStyle='#232b28'
  p.fillRect(0,0,w,h)
  p.translate(w/2,h/2)
  for(let i=0;i<5;i++){
    p.rotate(Math.PI*.4)
    p.fillStyle='#616867'
    p.beginPath()
    p.ellipse(0,62,32,55,.24,0,Math.PI*2)
    p.fill()
  }
  for(let i=0;i<13;i++){
    line(p,'#1c1e19',5,[[0,-127],[0,127]])
    p.rotate(Math.PI/13)
  }
  disc(p,0,0,29,'#3f453e')
}

export function printDetails(tile,enamel) {
  tile('tools',0,1280,768,384,board)
  tile('manual',0,1664,384,384,p=>{
    p.scale(.5,1)
    blueprint(p,768,384)
  })
  tile('jobs',384,1664,384,384,shiftBoard)
  tile('calendar',768,1280,384,512,calendar)
  tile('papers',1152,1280,384,512,notices)
  tile('meter',768,1792,256,256,meter)
  tile('fan',1024,1792,256,256,fan)
  const words=['OLEJ','VZDUCH','VLTAVA','NÁŘADÍ','KONTROLA','220 V']
  words.forEach((s,i)=>tile('tab'+i,1280+256*(i%3),1792+128*Math.floor(i/3),256,128,
    enamel,s,i%2?'#bdb595':'#8c331d',i%2?'#252f2c':'#e9d8a2'))
}
