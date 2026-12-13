import * as T from 'three'
import { pavingRandom } from '../paving-materials.js'

// A single print sheet for the club's painted boards, cotton and road chalk.
// Coordinates here are paint pixels. Each tile has its own inset for mipmaps.
const red='#ba3023', cream='#ffecca', ink='#122938', gold='#f1b459', blue='#184865'
const seal='#361e15', paper='#f9e9c4'
const rect=(p,c,x,y,w,h)=>{p.fillStyle=c;p.fillRect(x,y,w,h)}
function line(p,c,r,points) {
  p.beginPath()
  p.moveTo(...points[0])
  for(let i=1;i<points.length;i++)p.lineTo(...points[i])
  p.lineWidth=r
  p.strokeStyle=c
  p.stroke()
}
function shape(p,c,points) {
  p.beginPath()
  p.moveTo(...points[0])
  for(let i=1;i<points.length;i++)p.lineTo(...points[i])
  p.closePath()
  p.fillStyle=c
  p.fill()
}
function spot(p,c,x,y,r) {
  p.beginPath()
  p.arc(x,y,r,0,Math.PI*2)
  p.fillStyle=c
  p.fill()
}
function checks(p,x,y,w,h,nx,ny,c0=cream,c1=ink) {
  for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){
    rect(p,(i+j)%2?c1:c0,x+w*i/nx,y+h*j/ny,Math.ceil(w/nx),Math.ceil(h/ny))
  }
}

// Size by ink bounds, including the Czech diacritics. A slightly leaning
// cut and a second, offset strike imitate a sign painter's broad brush.
function word(p,text,x,y,w,h,c,shadow=0,slant=.09) {
  p.save()
  p.font='700 96px "Barlow Condensed",sans-serif'
  p.textAlign='left'
  p.textBaseline='alphabetic'
  const m=p.measureText(text)
  const width=m.actualBoundingBoxLeft+m.actualBoundingBoxRight
  const height=m.actualBoundingBoxAscent+m.actualBoundingBoxDescent
  p.translate(x-h*slant*.5,y+h)
  p.transform(1,0,-slant,1,0,0)
  p.scale(w/(width||m.width),h/(height||78))
  if(shadow){
    p.fillStyle=seal
    p.fillText(text,m.actualBoundingBoxLeft+shadow,-m.actualBoundingBoxDescent+shadow)
  }
  p.fillStyle=c
  p.fillText(text,m.actualBoundingBoxLeft,-m.actualBoundingBoxDescent)
  p.restore()
}

// The V, a low bridge deck and paired ripples are the rally's own mark.
function badge(p,x,y,r) {
  p.save()
  p.translate(x,y)
  p.scale(r/100,r/100)
  for(const [s,c] of [[100,cream],[94,red],[89,cream],[82,ink]])spot(p,c,0,0,s)
  line(p,gold,5,[[-78,-31],[78,-31]])
  for(const s of [-1,1]){
    const u=48*s
    line(p,gold,6,[[u,-56],[u,-10]])
    line(p,gold,4,[[u-9,-49],[u,-61],[u+9,-49]])
  }
  for(const y of [44,60]){
    line(p,cream,7,[[-46,y-5],[-32,y+1],[-16,y-5],[0,y+1],[16,y-5],[32,y+1],[46,y-5]])
  }
  shape(p,cream,[[-45,-53],[-13,-53],[2,-1],[25,-53],[60,-53],[12,32],[-12,32]])
  shape(p,red,[[-35,-45],[-19,-45],[1,16],[33,-45],[47,-45],[8,24],[-7,24]])
  p.restore()
}

// A connected, locally painted "Vltava" signature for the low rail banners.
function riverScript(p) {
  p.save()
  p.translate(37,0)
  p.transform(1,0,-.23,1,0,0)
  p.lineJoin=p.lineCap='round'
  p.beginPath()
  p.moveTo(27,46)
  p.bezierCurveTo(5,23,44,17,57,37)
  p.lineTo(93,95)
  p.bezierCurveTo(107,69,138,29,168,24)
  p.moveTo(125,87)
  p.bezierCurveTo(157,73,224,28,200,25)
  p.bezierCurveTo(175,24,142,92,170,92)
  p.quadraticCurveTo(187,93,235,28)
  p.quadraticCurveTo(180,119,249,80)
  p.moveTo(197,54)
  p.lineTo(261,49)
  for(const x of [248,369]){
    p.moveTo(x+45,66)
    p.bezierCurveTo(x+24,36,x-25,107,x+11,91)
    p.lineTo(x+48,61)
    p.quadraticCurveTo(x+16,112,x+68,79)
  }
  p.moveTo(317,59)
  p.quadraticCurveTo(299,119,354,71)
  p.quadraticCurveTo(391,33,357,59)
  p.quadraticCurveTo(337,92,375,78)
  p.moveTo(442,104)
  p.bezierCurveTo(335,99,166,115,111,111)
  p.lineWidth=12
  p.strokeStyle=seal
  p.stroke()
  p.translate(0,-2)
  p.lineWidth=8
  p.strokeStyle=paper
  p.stroke()
  p.restore()
}

function fastener(p,x,y) {
  spot(p,'#38271f99',x+1,y+2,6)
  spot(p,'#c0ab85',x,y,6)
  spot(p,'#574633',x+.8,y+.8,4)
  spot(p,'#e2d5b7',x-1,y-2.1,2)
}
function sew(p,w,h) {
  for(const y of [4,h-6]){
    rect(p,'#24100955',0,y,w,2)
    for(let x=0;x<w;x+=9)rect(p,'#fff6df66',x,y+2,5.4,1.3)
  }
  for(const x of [13,w-13])for(const y of [14,h-14])fastener(p,x,y)
}
function board(p,w,h,title,field,text) {
  rect(p,field,0,0,w,h)
  rect(p,text,0,0,w,7)
  rect(p,text,0,h-7,w,7)
  checks(p,12,17,72,h-34,3,4)
  word(p,title,104,18,w-139,h-39,text,field===red?3:0,.042)
  for(const x of [7,w-9])fastener(p,x,h/2)
}

function cloth(p,w,h,field) {
  rect(p,field,0,0,w,h)
  badge(p,w/2,h*.344,59)
  checks(p,0,159,w,48,7,2,cream,field===red?ink:red)
  for(const y of [152,210])rect(p,cream,0,y,w,3)
  for(const x of [7,w-9])rect(p,cream,x,0,2,h*.574)
  sew(p,w,h)
}

function stagePrints(tile) {
  tile('race',0,0,1024,160,(p,w,h)=>{
    rect(p,cream,0,0,w,h)
    for(const y of [7,143])rect(p,red,0,y,w,10)
    for(const x of [0,w-125]){
      rect(p,ink,x,0,125,h)
      checks(p,x,19,124,124,4,4)
    }
    word(p,'VLTAVSKÝ OKRUH',147,22,625,109,ink,0,.06)
    badge(p,839,81,49)
    sew(p,w,h)
  })
  tile('club',0,160,640,128,(p,w,h)=>{
    rect(p,ink,0,0,w,h)
    for(const y of [12,112])rect(p,gold,0,y,w,4)
    badge(p,75,63,50)
    word(p,'AUTOKLUB',138,31,293,63,cream)
    word(p,'PRAHA',448,31,149,63,gold)
    sew(p,w,h)
  })
  tile('welcome',640,160,384,128,(p,w,h)=>{
    rect(p,cream,0,0,w,h)
    word(p,'VÍTÁ VÁS',118,13,135,33,ink)
    word(p,'KAMPA',77,49,211,58,red)
    for(const x of [0,339])checks(p,x,0,45,128,2,6,blue,cream)
    sew(p,w,h)
  })
  tile('river',0,288,512,128,(p,w,h)=>{
    rect(p,red,0,0,w,h)
    for(const y of [22,33,44])rect(p,gold,415,y,97,5)
    for(const y of [80,91,102])rect(p,gold,0,y,74,5)
    riverScript(p)
    sew(p,w,h)
  })
  tile('fans',512,288,512,128,(p,w,h)=>{
    rect(p,'#e9d4ac',0,0,w,h)
    for(const x of [0,430])checks(p,x,0,82,h,3,5,red,cream)
    word(p,'DO TOHO!',102,26,283,75,ink,0,.08)
    sew(p,w,h)
  })
  tile('start',0,416,384,128,board,'START',red,paper)
  tile('finish',384,416,384,128,board,'CÍL',ink,paper)
  tile('turn',768,416,256,128,(p,w,h)=>{
    rect(p,ink,0,0,w,h)
    rect(p,cream,4,4,w-8,h-8)
    for(const x of [7,89,171]){
      shape(p,red,[[x,5],[x+39,5],[x+75,64],[x+39,123],[x,123],[x+36,64]])
    }
    for(const x of [20,w-20])fastener(p,x,h/2)
  })
  tile('red',0,544,160,256,cloth,red)
  tile('navy',160,544,160,256,cloth,blue)
  for(let i=0;i<2;i++)tile(i?'fifty':'hundred',320+i*160,544,160,192,(p,w,h)=>{
    rect(p,ink,0,0,w,h)
    rect(p,paper,4,4,w-8,h-8)
    checks(p,5,6,150,42,7,2)
    word(p,i?'50':'100',i?30:14,62,i?88:121,81,ink,0,.021)
    word(p,'m',58,153,39,22,red,0,.01)
  })
  tile('warning',640,544,160,192,(p,w,h)=>{
    rect(p,red,0,0,w,h)
    rect(p,cream,7,7,w-14,h-14)
    shape(p,ink,[[34,121],[34,46],[93,46],[93,18],[143,61],
      [93,104],[93,76],[64,76],[64,121]])
    word(p,'40 m',25,138,107,34,red,0,.01)
    fastener(p,17,93);fastener(p,w-17,93)
  })
  tile('timber',800,544,224,192,(p,w,h)=>{
    const r=pavingRandom(19482)
    rect(p,'#8c603e',0,0,w,h)
    for(let i=0;i<340;i++){
      rect(p,i%2?'#e9ca9033':'#42291536',r()*w-36,r()*h,13+68*r(),.31+1.64*r())
    }
    for(const y of [59,129]){
      rect(p,'#48321f',0,y,w,3)
      rect(p,'#bc9261',0,y+3,w,2)
    }
    for(const x of [38,w-38]){
      rect(p,'#3f2413aa',x-4,6,15,h-8)
      rect(p,'#675645',x-6,4,12,h-8)
      for(const y of [25,98,h-25])fastener(p,x,y)
    }
  })
  tile('check',1024,512,256,160,p=>checks(p,0,0,256,160,8,5))
  tile('czech',1024,672,256,170,(p,w,h)=>{
    rect(p,'#fff3dd',0,0,w,h)
    rect(p,'#c82822',0,h/2,w,h/2)
    shape(p,'#10376b',[[0,0],[w/2,h/2],[0,h]])
  })
  tile('clubFlag',1024,842,256,166,(p,w,h)=>{
    rect(p,red,0,0,w,h)
    for(const y of [39,74,109])rect(p,cream,0,y,w,15)
    badge(p,w*.444,h*.5,69)
  })
}

function chalk(tile,rand) {
  // The same wear passes across both grid positions and the finish stripe.
  const damage=document.createElement('canvas')
  damage.width=271
  damage.height=141
  const mask=damage.getContext('2d')
  for(let i=0;i<2314;i++){
    mask.globalAlpha=.15+rand()*.84
    mask.fillRect(damage.width*rand(),damage.height*rand(),rand()**3*4+1,rand()**4*7+.9)
  }
  function weather(p,w,h) {
    p.save()
    p.globalCompositeOperation='destination-out'
    p.fillStyle=p.createPattern(damage,'repeat')
    p.fillRect(0,0,w,h)
    p.fillStyle='#000'
    for(let i=0;i<36;i++) {
      p.globalAlpha=.25+rand()*.45
      const x=rand()*w
      p.fillRect(x,0,.25+rand()*2,h)
    }
    p.restore()
  }
  tile('line',0,800,1024,105,(p,w,h)=>{
    rect(p,paper,0,0,w,h)
    checks(p,0,5,w,94,32,3,'#f5ecd6','#1b1b1c')
    weather(p,w,h)
  })
  tile('slot',1024,0,256,512,(p,w,h)=>{
    const c='#fcf3d8'
    rect(p,c,0,0,w,14)
    for(const x of [0,w-11]){
      rect(p,c,x,0,11,113)
      rect(p,c,x,220,11,72)
      rect(p,c,x,h-70,11,70)
      rect(p,c,x?x-57:0,h-11,68,11)
    }
    weather(p,w,h)
  })
}

export function printSheet() {
  const canvas=document.createElement('canvas'), w=1280,h=1024
  canvas.width=w;canvas.height=h
  const p=canvas.getContext('2d',{willReadFrequently:true})
  const rand=pavingRandom(32861), tiles={}
  function tile(name,x,y,b,d,draw,...args) {
    p.save()
    p.beginPath()
    p.rect(x,y,b,d)
    p.clip()
    p.translate(x,y)
    draw(p,b,d,...args)
    p.restore()
    const pad=1.6
    tiles[name]=[(x+pad)/w,1-(y+d-pad)/h,(b-2*pad)/w,(d-2*pad)/h]
  }
  stagePrints(tile)
  // Lay the same weave over every printed cloth, before adding the two
  // transparent road stencils. A little repeat tile avoids a full readback.
  const weave=document.createElement('canvas')
  weave.width=192
  weave.height=144
  const texture=weave.getContext('2d')
  const sheet=texture.createImageData(weave.width,weave.height)
  const pixels=sheet.data
  for(let y=0;y<weave.height;y++)for(let x=0;x<weave.width;x++) {
    const n=(y*weave.width+x)*4
    const thread=(x%2?19:-22)+(y%3?16:-32)
    const grain=rand()>.987?0:128+thread+135*(rand()-.5)
    pixels[n]=pixels[n+1]=pixels[n+2]=grain
    pixels[n+3]=255
  }
  texture.putImageData(sheet,0,0)
  p.save()
  p.globalCompositeOperation='overlay'
  p.globalAlpha=.52
  p.fillStyle=p.createPattern(weave,'repeat')
  p.fillRect(0,0,1024,800)
  p.fillRect(1024,512,256,496)
  p.restore()
  chalk(tile,rand)
  rect(p,'#ffffff',0,905,1024,119)
  tiles.plain=[.39,.055,0,0]
  const map=new T.CanvasTexture(canvas)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  return {map,tiles}
}
