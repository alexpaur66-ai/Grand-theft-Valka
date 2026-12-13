import * as T from 'three'
import { printDetails } from './graphics.js'
import { pavingRandom } from '../paving-materials.js'
import { paper, printMap, gradient, line, pool, patina, type } from './paint.js'

function plaster() {
  const size=768, p=paper(size), r=pavingRandom(183987)
  p.fillStyle=gradient(p,0,0,0,size,[[0,'#766a54'],[.11,'#aba393'],[.65,'#c4bca7'],[.77,'#aaa28e'],[1,'#615f51']])
  p.fillRect(0,0,size,size)
  // Limewash over brick and oil-resistant paint on the lower walls.
  for(let i=0;i<920;i++) {
    const x=r()*size,y=r()*size,w=26+r()*24
    p.fillStyle=i%3?'rgba(85,62,46,.021)':'rgba(250,239,210,.047)'
    p.fillRect(Math.floor(x/w)*w,Math.floor(y/14)*14,w-1,13)
  }
  p.fillStyle='#314d48'
  p.fillRect(0,527,size,241)
  p.fillStyle='#385c56'
  p.fillRect(0,535,size,195)
  p.fillStyle='#244441'
  p.fillRect(0,535,size,5)
  p.fillStyle='#bfad80'
  p.fillRect(0,545,size,4)
  p.fillStyle='#252e2e'
  p.fillRect(0,734,size,34)
  for(let i=0;i<1350;i++) {
    const x=r()*size, y=r()>.5?525+r()*20:730+r()*22
    p.fillStyle=r()>.5?'rgba(205,187,154,.37)':'rgba(44,40,26,.35)'
    p.fillRect(x,y,r()*5,r()*4)
  }
  for(let i=0;i<280;i++) {
    const x=r()*size, y=r()>.5?0:700+r()*65
    p.fillStyle='rgba(50,41,26,.093)'
    p.fillRect(x,y,1+r()*5,r()*(y===0?122:46))
  }
  for(let i=0;i<19;i++) {
    let x=r()*size,y=r()*650
    const points=[[x,y]]
    for(let n=0;n<11;n++) points.push([x+=r()*13-7,y+=r()*11])
    line(p,'rgba(39,29,25,.32)',.86,points)
  }
  for(let i=0;i<155;i++) {
    const x=r()*size,y=r()*size
    pool(p,x,y,20+r()*41,23+r()*53,i%2?'rgba(63,47,37,.16)':'rgba(234,216,184,.08)')
  }
  patina(p,size,size,8404,[[17,.071],[71,.083],[198,.098],[672,.111]])
  return printMap(p,true)
}

function skylight(p,w,h,amber) {
  const r=pavingRandom(amber?8157:9126)
  p.fillStyle=gradient(p,0,0,0,h,amber?
    [[0,'#91afb6'],[.43,'#e1d4ae'],[.7,'#f1bb73'],[1,'#a7916c']]:
    [[0,'#6e91af'],[.43,'#a3bbca'],[.77,'#dfd5ba'],[1,'#6d7170']])
  p.fillRect(0,0,w,h)
  pool(p,w*.61,h*.4,w*.76,h*.53,amber?'#ffeaba':'#cad4d5')
  // An indistinct line of chimney pots and pitched roofs behind old glass.
  for(let row=0;row<2;row++) {
    p.fillStyle=amber?['#c9ac85','#9a8268'][row]:['#93a2a3','#627580'][row]
    for(let x=-30;x<w;) {
      const width=72+r()*92, y=h*(.52+.22*row+r()*.115)
      p.fillRect(x,y,width,h-y)
      p.beginPath()
      p.moveTo(x,y)
      p.lineTo(x+width*.28,y-32)
      p.lineTo(x+width*.64,y-32)
      p.lineTo(x+width,y)
      p.fill()
      if(r()>.44) p.fillRect(x+32,y-53,15,34)
      x+=width-2
    }
  }
  if(amber) pool(p,w*.53,h*.24,w*.7,h*.77,'#fff6d8')
  for(let i=0;i<180;i++){
    p.fillStyle='rgba(48,45,38,.061)'
    p.fillRect(r()*w,0,r()*4,h*r())
  }
  for(let j=0;j<6;j++) for(let i=0;i<8;i++){
    const x=w*i/8,y=h*j/6,d=w/8,e=h/6
    p.fillStyle=r()>.48?'rgba(73,65,58,.12)':'rgba(244,239,211,.07)'
    p.fillRect(x,y,d,e)
    p.fillStyle=gradient(p,x,y,x,y+e,[[0,'rgba(32,27,17,.42)'],[.09,'rgba(65,49,20,0)'],[.85,'rgba(77,42,29,0)'],[1,'rgba(65,46,16,.47)']])
    p.fillRect(x,y,d,e)
    p.strokeStyle='rgba(55,41,32,.42)'
    p.lineWidth=7
    p.strokeRect(x,y,d,e)
  }
  patina(p,w,h,1132,[[31,.12],[139,.15],[529,.19]])
}

function shutter(p,w,h) {
  p.fillStyle=gradient(p,0,0,0,h,[[0,'#25443d'],[.42,'#52706a'],[1,'#294139']])
  p.fillRect(0,0,w,h)
  const r=pavingRandom(852)
  for(let i=0;i<w;i+=40) {
    p.fillStyle='#1b2b25'
    p.fillRect(i,0,5,h)
    p.fillStyle='#718174'
    p.fillRect(i+6,0,3,h)
    p.fillStyle='rgba(27,25,24,.24)'
    p.fillRect(i+35,0,4,h)
  }
  for(let i=0;i<4500;i++) {
    const y=h-r()*r()*h
    p.fillStyle=i%2?'rgba(51,25,8,.5)':'rgba(194,122,77,.48)'
    p.fillRect(r()*w,y,r()*8,r()*8)
  }
  patina(p,w,h,112,[[21,.28],[140,.22],[512,.24]])
}

function enamel(p,w,h,text,color,ink,sub) {
  p.fillStyle=color
  p.fillRect(0,0,w,h)
  p.strokeStyle=ink
  p.lineWidth=4
  p.strokeRect(8,8,w-16,h-16)
  type(p,text,w/2,sub?h*.416:h*.532,Math.round(h*(sub?.611:.82)),ink,w*.91)
  if(sub)type(p,sub,w/2,h*.812,h*.184,ink,w*.84)
  p.fillStyle='#796954'
  for(const x of [18,w-18]) for(const y of [16,h-16]) p.fillRect(x-3,y-3,6,6)
  patina(p,w,h,720,[[33,.21],[256,.19]])
}

function atelierClock(p,w,h) {
  const b=w/2
  p.translate(b,b)
  p.fillStyle='#ddd0ac'
  p.fillRect(-b,-b,w,h)
  for(let i=1;i<=60;i++) {
    p.rotate(Math.PI/30)
    p.fillStyle='#252728'
    p.fillRect(i%5?-2:-6,-b+5,i%5?4:12,i%5?17:39)
  }
  for(let i=1;i<=12;i++) {
    const a=i*Math.PI/6
    type(p,String(i),.71*b*Math.sin(a),-.71*b*Math.cos(a),57,'#252728',78)
  }
  line(p,'#1e2d30',19,[[0,0],[44,124]])
  line(p,'#1e2d30',13,[[0,0],[151,-107]])
  line(p,'#a43d24',5,[[-134,151],[41,-45]])
  pool(p,0,-184,250,151,'rgba(255,235,199,.39)')
}

function atlas() {
  const size=2048, p=paper(size)
  const tiles={}
  function tile(id,x,y,w,h,fn,...params) {
    p.save()
    p.beginPath()
    p.rect(x,y,w,h)
    p.clip()
    p.translate(x,y)
    fn(p,w,h,...params)
    p.restore()
    tiles[id]=[(x+1.5)/size,1-(y+h-1.5)/size,(x+w-1.5)/size,1-(y+1.5)/size]
  }
  tile('sun',0,0,1024,768,skylight,true)
  tile('sky',1024,0,1024,768,skylight,false)
  tile('door',0,768,1024,512,shutter)
  tile('service',1024,768,1024,216,enamel,'AUTOOPRAVNA','#72291d','#f3d9aa','S E R V I S   •   P R A H A')
  tile('office',1024,984,512,128,enamel,'PŘÍJEM VOZŮ','#253e3c','#f0dfb6')
  tile('spares',1536,984,512,128,enamel,'NÁHRADNÍ DÍLY','#2e4545','#f0dfb6')
  tile('stop',1024,1112,512,168,enamel,'ZÁKAZ KOUŘENÍ','#dbcfb6','#832511')
  tile('bay',1536,1112,512,168,enamel,'DÍLNA 03','#30464b','#e6ce91')
  tile('clock',1536,1280,512,512,atelierClock)
  printDetails(tile,enamel)
  return {map:printMap(p),tiles}
}

export function finishes() {
  const {map,tiles}=atlas()
  const color={vertexColors:true}
  const brick=plaster()
  const shade=paper(96)
  pool(shade,48,48,48,48,'rgba(252,248,241,.87)')
  const materials={
    glass:new T.MeshStandardMaterial({...color,transparent:true,opacity:.235,depthWrite:false,roughness:.27,metalness:.1}),
    shade:new T.MeshBasicMaterial({...color,map:printMap(shade),transparent:true,depthWrite:false}),
    wall:new T.MeshStandardMaterial({...color,map:brick,bumpMap:brick,bumpScale:.036,roughness:.95}),
    solid:new T.MeshStandardMaterial({...color,roughness:.84}),
    cast:new T.MeshStandardMaterial({...color,roughness:.76}),
    metal:new T.MeshStandardMaterial({...color,roughness:.43,metalness:.36}),
    labels:new T.MeshStandardMaterial({...color,map,roughness:.61}),
    window:new T.MeshBasicMaterial({...color,map}),
    lamp:new T.MeshBasicMaterial(color)
  }
  materials.lamp.color.setRGB(3.7,3.55,3.4)
  materials.wall.shadowSide=materials.cast.shadowSide=T.DoubleSide
  return {tiles,materials}
}
