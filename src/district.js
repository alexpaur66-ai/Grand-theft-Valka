import * as THREE from 'three'
import { streets, avenues, segments } from './city.js'
import { shopRoom } from './window-rooms.js'
import { bluePlate, districtOrnaments, districtFixtures } from './district-ornament.js'
import { districtReflections, districtLight } from './district-glass.js'

// One set of reusable masonry, joinery and shop tiles for the streets beyond
// the original block. The shop names and architecture describe a fictional city.
const shops = [
  'HOTEL ORION', 'POŠTA', 'DIVADLO', 'KNIHKUPECTVÍ', 'KAVÁRNA', 'TRŽNICE',
  'PEKAŘSTVÍ', 'VINOTÉKA', 'HODINY', 'GALERIE', 'KINO SVĚT', 'HUDEBNINY',
  'U ZLATÉHO LVA', 'PAPÍRNICTVÍ', 'POTRAVINY', 'STAROŽITNOSTI', 'LÉKÁRNA', 'KVĚTINY',
  'CUKRÁRNA', 'RESTAURACE', 'ZLATNICTVÍ', 'ŘEZNICTVÍ', 'KREJČOVSTVÍ', 'OPTIKA'
]
// Other tenants reuse a compatible type of window display. This lets streets
// have their own identities without allocating another full set of atlas tiles.
const merchants = [
  ['PENZION IRIS',0],['DŮM KNIHY',3],['ČAJOVNA',4],['OBUV',22],
  ['TRADIČNÍ PEČIVO',6],['U RÉVY',7],['ČAS',8],['GRAFIKA',9],
  ['ČESKÉ SKLO',20],['PIANA',11],['CESTOVNÍ KANCELÁŘ',2],['NOVINY',13],
  ['U TŘÍ RŮŽÍ',19],['BAZAR',15],['KÁVA A ČOKOLÁDA',18],['ZAHRADNICTVÍ',17]
]
const shopName=id=>id<24 ? shops[id] : merchants[id-24][0]
const shopDisplay=id=>id<24 ? id : merchants[id-24][1]
const shopSign=id=>id<24 ? 72+id : 138+id-24
const shopWood=id=>['#32564b','#722b23','#574635','#2a4152','#553327','#2a4750',
  '#6c3128','#522a36','#334346','#544f40','#5a1921','#183e47','#6e4226','#4a4540',
  '#4a5e38','#533d25','#165d51','#3c5a44','#673742','#4a2020','#473737','#84331f',
  '#34373e','#193f47'][id]
const palettes = [
  ['#efb982','#ffe5bb','#ab6d4e'], ['#ffedcb','#fff2dc','#bca17c'],
  ['#efad96','#ffe7c0','#aa684f'], ['#e7d6aa','#ffffe9','#ac8c68'],
  ['#b2c4ac','#fcefd6','#637967'], ['#ecd2c3','#fff1d2','#ad7c60'],
  ['#f1ca74','#fff7db','#ae783e'], ['#c5c6bb','#f5eee7','#8f8678'],
  ['#e8c19c','#faf0cb','#946951'], ['#f3ded6','#f4e4cb','#b7947e'],
  ['#e7dfc8','#f4f3e5','#a08f79'], ['#cb886d','#f7ddbe','#884d34']
]
const timber = ['#493027','#1d4842','#522523','#373636','#284249','#683c25','#855335']
const cream='#f7e5c4', dark='#353136', copper='#538477', lead='#465053', gilt='#e0ab53'
const redTiles=['#c85b39','#b65333','#df7350','#b5442b','#bf5133']
const TAU=2*Math.PI
const tileSize=256, columns=12, rows=12
const blank=96, plaster=97, blocks=98, quoin=99, tiles=100, seams=101, wood=102, stone=103
const fence=104, dentil=105, flag=106, clock=107
const hotelSign=116, hotelDoors=117
const theatrePoster=128, concertPoster=129
const streetPlate=160, northStreet=streetPlate, southStreet=streetPlate+1
const labels=[
  ...streets.map(z=>segments.find(s=>!s.v&&s.a.z===z).name.toUpperCase()),
  ...avenues.map(x=>segments.find(s=>s.v&&s.a.x===x).name.toUpperCase())
]
const northernGate=132,southernGate=133,wing=134,marquee=135,tunnel=136
const ghostSign=154, numberPlate=200
const warm='#ffe3a3'
const white='#ffffff'
function randomSequence(seed) {
  return ()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
}

// IDs 0–35 are upper windows, 36–59 shop bays, 60–71 portals, 72–95 signs,
// 96–107 materials, 108–131 ornaments, rooftops and civic buildings.
function districtAtlas(){
  const rnd=randomSequence(5927)
  const canvas=document.createElement('canvas')
  canvas.width=columns*tileSize
  canvas.height=rows*tileSize
  const p=canvas.getContext('2d')
  const bounds=[]
  function tile(id,paint){
    const shop=(id>=72 && id<96)||id>=138
    const index=id>=138?id-138+24:id-72
    const strip=id>=132 && id<138
    const w=shop?384:strip?512:256, h=shop?96:strip?128:256
    const x=shop?index%8*w:strip?(id-132)*w:id%columns*256
    const y=shop?1536+Math.floor(index/8)*h:strip?2816:Math.floor(id/columns)*256
    p.save()
    p.translate(x,y)
    p.beginPath()
    p.rect(0,0,w,h)
    p.clip()
    if(shop)p.scale(.75,.75)
    paint()
    p.restore()
    bounds[id]=[(x+2)/canvas.width,1-(y+h-2)/canvas.height,(w-4)/canvas.width,(h-4)/canvas.height]
  }
  function rect(c,x=0,y=0,w=256,h=256){
    p.fillStyle=c
    p.fillRect(x,y,w,h)
  }
  function line(c,width,...points){
    p.strokeStyle=c
    p.lineWidth=width
    p.beginPath()
    for (let i=0;i<points.length;i+=2) p.lineTo(points[i],points[i+1])
    p.stroke()
  }
  function polygon(c,...points) {
    p.beginPath()
    for(let i=0;i<points.length;i+=2) p.lineTo(points[i],points[i+1])
    p.fillStyle=c
    p.fill()
  }
  function circle(c,x,y,r) {
    p.fillStyle=c
    p.beginPath()
    p.arc(x,y,r,0,TAU)
    p.fill()
  }
  function label(c,text,x,y,size,maxWidth,font='Georgia') {
    p.fillStyle=c
    p.textAlign='center'
    p.textBaseline='middle'
    p.font='bold '+size+'px '+font+',serif'
    p.fillText(text,x,y,maxWidth)
  }
  function fade(x,y,w,h,a,b,across=false){
    const g=p.createLinearGradient(x,y,across?x+w:x,across?y:y+h)
    g.addColorStop(0,a)
    g.addColorStop(1,b)
    rect(g,x,y,w,h)
  }
  function molding(x,y,w,h,c,edge=3){
    rect(c,x,y,w,h)
    rect('#ffffff65',x,y,w,edge)
    rect('#ffffff43',x,y,edge,h)
    rect('#40200759',x+w-edge,y,edge,h)
    rect('#40200786',x,y+h-edge,w,edge)
  }
  function light(x,y,r){
    const g=p.createRadialGradient(x,y,0,x,y,r)
    g.addColorStop(0,'#fffae5')
    g.addColorStop(.12,'#ffd77fdf')
    g.addColorStop(.5,'#ff9b3b64')
    g.addColorStop(1,'#ff7b1300')
    rect(g,x-r,y-r,2*r,2*r)
  }
  function stained(x,y,w,h,count){
    for(let i=0;i<count;i++){
      const left=x+w*rnd(), top=y+h*rnd()
      fade(left,top,1+rnd()*11,rnd()*54,'#441f0e1e','#58351200')
    }
  }
  // Store light behind the glass in the unused upper half of the opacity
  // channel. Even the brightest pane remains above the alpha cutout at .47.
  // Painting the joinery afterwards restores opaque, unlit mullions.
  function lightBehindGlass(x,y,w,h){
    p.save()
    p.globalCompositeOperation='destination-out'
    const falloff=p.createLinearGradient(x,y,x,y+h)
    for (const [t,a] of [[0,.21],[.23,.47],[.46,.39],[.83,.24],[1,.11]])
      falloff.addColorStop(t,'rgba(0,0,0,'+a+')')
    rect(falloff,x,y,w,h)
    p.restore()
  }
  function glazing(x,y,w,h,on){
    const gradient=p.createLinearGradient(x,y,x+w*.23,y+h)
    const colors=on ? ['#693e2f','#fbb059','#f9d79d','#673a24'] :
      rnd()>.42 ? ['#354655','#a2b3b1','#544e4c','#191d28'] : ['#212b36','#556470','#403932','#12202a']
    colors.forEach((v,i)=>gradient.addColorStop([0,.27,.68,1][i],v))
    rect(gradient,x,y,w,h)
    // Reflected roofs, chimneys, rows of lit windows and occasional drapes.
    for(let i=0;i<4;i++){
      const left=x+i*w/4, top=y+h*(.16+.28*rnd())
      polygon('#1b1b2659',left,y+h,left,top,left+w/8,top-h*.092,left+w/4,top,left+w/4,y+h)
      rect('#24202955',left+w/6,top-18,5,20)
      for(let j=0;j<3;j++)
        for(let k=0;k<2;k++){
          const base=top+h*(.04+j*.15)
          if(base+14<y+h)rect(rnd()<.16?'#ffcd657c':'#10132457',left+(k+.33)*w/8,base,w/20,14)
        }
    }
    if(rnd()<.73) {
      for (const dir of [-1,1]) {
        const ox=dir<0?x:x+w
        for(let j=0;j<10;j++){
          const a=j*w*.023*dir
          polygon(j%2?'#fff5dc44':'#e7d4be80',ox+a,y,ox+a+dir*6,y,ox+a*.53+dir*5,y+h*.68,ox+a*.97,y+h,ox+a*.8-dir*2,y+h,ox+a*.48,y+h*.68)
        }
      }
      rect('#ecd9ba88',x,y,w,13)
    }
    fade(x,y,w,31,'#15141cbd','#15141c00')
    fade(x,y,17,h,'#211613a0','#21161300',true)
    lightBehindGlass(x,y,w,h)
  }

  for (let i=0;i<36;i++) tile(i,()=>{
    const shape=Math.floor(i/6), divided=i%3, on=i%7===1
    const frame=['#694330','#ede7d6','#55372b','#f2e3cc','#a4846a','#f7ead4'][shape]
    const trim=['#f0dab4','#e7d8c6','#ffe8d0','#f1e2c0','#efe3d5','#e7e1d0'][shape]
    rect(trim)
    molding(2,2,252,252,trim,5)
    molding(11,10,234,238,'#ab9073',4)
    molding(15,13,226,228,trim)
    rect('#473124',24,20,208,215)
    glazing(32,26,192,200,on)
    if (shape===1 || shape===4) {
      for (const cx of [32,224]) {
        const d=cx<128?1:-1
        polygon(trim,cx,26,cx+d*92,26,cx+d*64,30,cx+d*35,39,cx+d*13,57,cx,84)
      }
      for(const a of [-.79,.79]){
        line(frame,5,128,81,128+Math.sin(a)*77,81-Math.cos(a)*53)
      }
      for (let j=0;j<22;j++){
        const a=j*Math.PI/21,b=(j+1)*Math.PI/21
        line(frame,8,128+95*Math.cos(a),83-56*Math.sin(a),128+95*Math.cos(b),83-56*Math.sin(b))
      }
    } else molding(34,24,188,7,frame,1)
    molding(28,26,7,201,frame,1)
    molding(221,26,7,201,frame,1)
    molding(124,26,8,201,frame,2)
    if(shape===5) for(const x of [78,175])molding(x,30,4,197,frame,1)
    molding(29,79,198,9,frame,2)
    if(divided===0 || shape===5)molding(29,151,198,5,frame,1)
    if(divided===1) for (const y of [134,180])molding(29,y,198,4,frame,1)
    molding(26,224,204,8,frame,2)
    molding(4,239,248,14,trim)
    for(const x of [12,237]){
      if(shape%2===0) {
        molding(x-6,32,14,188,trim,2)
        molding(x-9,24,20,13,trim,2)
        molding(x-9,217,20,11,trim,2)
      }
    }
    if(i===9 || i===18 || i===27 || i===31) {
      for(let k=0;k<145;k++) {
        const px=36+rnd()*184, py=195+rnd()*31
        circle(['#465b23','#334a26','#6a7b2c','#692c2f','#b82219','#f44a45'][k%6],px,py,2+rnd()*4)
      }
      molding(33,221,190,17,'#8b4429')
    }
    stained(0,0,256,256,42)
    fade(0,0,256,26,'#46220863','#35180d00')
  })

  for(let i=0;i<24;i++)tile(36+i,()=>{
    const color=shopWood(i)
    rect(color)
    fade(15,12,226,198,'#201e21','#774128')
    for(let k=0;k<10;k++) {
      const px=17+k*22
      fade(px,12,20,184,'#331e1840','#ce5d2f50',true)
    }
    for (const y of [104,143,181]){
      for(let k=0;k<16;k++){
        const x=24+k*13, h=8+18*rnd()
        const ink=['#743922','#805638','#c89f5b','#a4542c','#3e4835','#70433d'][Math.floor(rnd()*6)]
        rect(ink,x,y-h,11,h)
        rect('#eed888',x+2,y-h+3,7,3)
        if(i%3===0)rect(ink,x+4,y-h-5,4,6)
      }
      molding(15,y,226,5,'#6a3625',1)
      fade(15,y+6,226,12,'#190e0788','#190e0700')
    }
    for(const x of [62,195]){
      rect('#30170a',x-1,4,2,59)
      light(x,67,61)
      polygon('#5b3926',x-5,53,x+5,53,x+21,66,x-21,66)
      rect('#fff4bb',x-15,66,30,3)
    }
    if(i===3 || i===13) {
      for (let shelf=0;shelf<3;shelf++) {
        const y=104+shelf*38
        let x=18
        while(x<227){
          const w=4+Math.floor(rnd()*8),h=20+Math.floor(rnd()*14)
          rect(['#e4b176','#82472a','#c6742d','#743333','#301e18','#375346'][Math.floor(rnd()*6)],x,y-h,w,h)
          rect('#ffe5a7',x,y-h+6,w,2)
          rect('#1b1a1766',x,y-6,w,2)
          x+=w+1
        }
      }
    }else if(i===6 || i===18) {
      for(let shelf=0;shelf<2;shelf++){
        for(let k=0;k<6;k++){
          const x=37+36*k,y=135+shelf*39
          if(i===6) {
            p.fillStyle='#be6b2e'
            p.beginPath()
            p.ellipse(x,y,15,9,-.15,0,TAU)
            p.fill()
            for(let t=-1;t<=1;t++)line('#ffcc81',3,x-3+t*6,y-4,x+2+t*6,y-9)
          }else{
            molding(x-14,y-17,28,21,'#713826')
            rect('#fff2c9',x-14,y-11,28,4)
            rect('#ebc98e',x-14,y-20,28,5)
            for(const s of [-1,1])circle('#a11d2a',x+s*6,y-24,4)
          }
          rect('#ebd096',x-15,y+4,30,3)
        }
      }
    }else if(i===17) {
      for (let j=0;j<390;j++){
        const x=26+203*rnd()
        const y=105+65*rnd()+Math.sin(x*.09)*15
        circle(['#36552b','#1d3117','#759440','#f2ca7e','#d7623d','#eb8b6a'][j%6],x,y,3+rnd()*5)
      }
      for(let k=0;k<5;k++)molding(21+44*k,161,39,19,'#9b5133')
    }else if(i===8 || i===15) {
      for(let j=0;j<3;j++){
        const x=51+j*77,y=107+(j%2)*18
        molding(x-26,y-28,52,80,'#67351b')
        circle('#c9a067',x,y,23)
        circle('#f1d7a4',x,y,20)
        line('#321f17',3,x+11,y-6,x,y,x-5,y-14)
        rect('#d9b677',x-2,y+22,4,19)
        circle('#d9b677',x,y+41,6)
      }
    }else if(i===22){
      for(let k=0;k<3;k++){
        const x=51+k*77
        circle('#dfc29b',x,95,11)
        polygon(k%2?'#492826':'#352f23',x-8,103,x+8,103,x+19,113,x+28,171,x-28,171,x-19,113)
        polygon('#f6e1bf',x-9,105,x+9,105,x,129)
        rect('#824a36',x-2,129,4,41)
      }
    }else if(i===16){
      rect('#f1ebcf',90,108,76,25)
      rect('#f1ebcf',115,84,26,74)
      rect('#2b896e',95,113,66,15)
      rect('#2b896e',120,89,16,63)
    }else if(i===11) {
      rect('#201810',24,115,207,65)
      for(let k=0;k<31;k++){
        rect('#e7dbb2',34+k*6,140,5,21)
        if(k%7!==2 && k%7!==6)rect('#271b1c',37+k*6,140,3,14)
      }
      label('#cdab69','♫',128,93,52,67)
    }else if(i===23) {
      for (const x of [71,181]){
        circle('#c48843',x,119,51)
        circle('#251e1a',x,119,43)
        fade(x-26,89,52,59,'#5e6f74','#212320')
      }
      rect('#c48843',115,116,26,5)
    }else if(i===4 || i===10 || i===19) {
      molding(62,86,134,85,'#684926',5)
      rect('#132728',71,93,116,69)
      label(warm,i===10?'PROGRAM':'MENU',129,110,15,99)
      for(let k=0;k<3;k++){
        rect('#eacc9c',93,124+k*9,45+rnd()*24,2)
      }
    }
    if([0,2,9,20].includes(i)){
      for(const x of [65,124,186]) {
        const top=91+rnd()*20
        molding(x-20,top,40,67,'#ebd9b8',3)
        fade(x-17,top+4,34,53,'#344e5b','#f6ac65')
        for(let k=0;k<8;k++)rect('#453933',x-17+k*4,top+35-rnd()*9,4,20)
      }
    }
    // Keep the cabinet artwork uninterrupted for the parallax lookup.
    // The mullions stand in front of this plane as raised timber strips.
    for(let k=0;k<6;k++)rnd()
    lightBehindGlass(13,11,230,182)
    for(const x of [3,245])molding(x,4,10,207,color,2)
    for(const y of [4,194,249])molding(4,y,248,8,color,2)
    for(const x of [12,131]) {
      molding(x,207,111,37,'#231512',2)
      molding(x+5,212,101,28,color,3)
      rect('#f8dfbe33',x+8,213,94,2)
    }
    fade(0,0,256,42,'#110e0eb5','#1a0e1200')
  })

  for(let i=0;i<12;i++)tile(60+i,()=>{
    const color=timber[i%timber.length]
    rect('#181012')
    molding(4,0,248,256,color,5)
    if(i%2===0) {
      fade(12,9,231,173,'#54392a','#4d2b19')
      lightBehindGlass(12,9,231,173)
      molding(120,4,16,197,color,2)
      molding(11,55,238,8,color,2)
      molding(11,173,238,11,color,2)
      rect('#e6d6ad',46,84,55,15)
      label('#392013','OTEVŘENO',73,92,9,50)
    } else {
      for(const x of [18,141]) {
        molding(x,9,97,163,'#201715',4)
        molding(x+7,15,83,151,color,6)
        molding(x+15,24,67,133,'#ffdfb516',4)
      }
    }
    for(const x of [18,141]){
      molding(x,185,97,56,'#31180f',4)
      molding(x+6,190,85,46,color,4)
    }
    rect('#251207',127,52,2,205)
    fade(0,0,256,45,'#0e0704bb','#0e070400')
    fade(0,0,26,256,'#0e07049e','#0e070400',true)
  })

  for(let i=0;i<40;i++)tile(shopSign(i),()=>{
    const name=shopName(i)
    const color=shopWood(shopDisplay(i))
    rect(color,0,0,512,128)
    for(let k=0;k<700;k++)rect(rnd()<.5?'#12060325':'#e99e7016',rnd()*512,rnd()*128,rnd()*48,1)
    rect('#dba763',7,11,498,106)
    rect(color,9,14,494,99)
    const letters=name.length>11?name:name.split('').join(' ')
    const size=name.length>11?53:61
    label('#20130c',letters,257,69,size,428)
    label('#ffda93',letters,256,65,size,428,i%4===0?'Arial':'Georgia')
    for(const x of [24,488])label('#f3c476','✦',x,64,28,21)
    fade(0,0,512,35,'#20150fac','#24160900')
  })
  // The spare strip below the five rows of shop signs holds the worn lettering
  // of the old roastery. Its unpainted areas reveal the underlying plaster.
  const lettering=['P R A Ž S K Á','K Á V A','✦    O D   R O K U   1 8 9 2    ✦']
  lettering.forEach((text,k)=>{
    const x=384*k
    p.save()
    p.translate(x,2016)
    p.scale(1,.25)
    p.beginPath()
    p.rect(0,0,384,128)
    p.clip()
    const c=k===1?'#984d35':'#635444'
    label('#f5debb',text,195,74,91,328)
    label(c,text,192,70,91,328)
    if(k===2)line(c,3,14,24,370,24)
    p.globalCompositeOperation='destination-out'
    const random=randomSequence(911+k)
    for(let i=0;i<1230;i++)
      rect('#261c0ebe',random()*377,random()*117,1+random()*2,random()*13)
    p.restore()
    bounds[ghostSign+k]=[(x+2)/canvas.width,1-2046/canvas.height,380/canvas.width,28/canvas.height]
  })

  tile(blank,()=>rect(white))
  tile(plaster,()=>{
    rect('#f7f5f2')
    stained(0,0,256,256,92)
    for(let i=0;i<215;i++)circle('#755d4009',rnd()*256,rnd()*256,rnd()*6)
    for(let j=0;j<5;j++) {
      let x=rnd()*256,y=rnd()*256
      for(let i=0;i<15;i++) {
        const dx=rnd()*7-3,dy=rnd()*6
        line('#57453230',.6,x,y,x+dx,y+dy)
        x+=dx
        y+=dy
      }
    }
    fade(0,0,256,29,'#321a1538','#321a1500')
  })
  tile(blocks,()=>{
    rect('#725f50')
    for(let j=0;j<8;j++){
      const shift=j%2?32:0
      for(let i=-1;i<4;i++){
        const x=64*i+shift
        molding(x+.5,j*32,63,32,'#f4f1ed',1.45)
        fade(x+1,j*32+2,61,24,'#83665722','#83665700')
      }
    }
    stained(0,0,256,256,116)
    fade(0,0,256,52,'#341d1358','#341d1300')
    fade(0,156,256,100,'#341d1300','#341d1354')
  })
  tile(quoin,()=>{
    rect('#7e6a51')
    for(let j=0;j<7;j++){
      molding(1,j*36.6,254,36.1,'#fcf8f2',3)
      fade(5,j*36.6+3,247,24,'#8f766328','#8f766300')
    }
  })
  tile(tiles,()=>{
    rect('#735146')
    for(let y=0;y<256;y+=16) for(let x=0;x<256;x+=12) {
      fade(x,y,12,14,'#968780','#fdfaf7',true)
      fade(x,y,12,14,'#311a0f26','#311a0f00')
      rect('#e8ebee',x+7,y,2,14)
    }
  })
  tile(seams,()=>{
    rect('#fdfdfd')
    for(let x=0;x<256;x+=26){
      fade(x,0,26,256,'#251d1a42','#21161105',true)
      rect('#786d58',x,0,2,256)
    }
    stained(0,0,256,256,240)
  })
  tile(wood,()=>{
    rect('#ebdfd4')
    for(let j=0;j<650;j++)rect('#9b67471b',rnd()*256,rnd()*256,1,rnd()*90)
  })
  tile(stone,()=>{
    rect('#ded8cc')
    for(let x=0;x<256;x+=64)molding(x,0,64,256,'#e5e0dc',2)
    stained(0,0,256,256,330)
    fade(0,93,256,163,'#24130e00','#24130e5c')
  })
  tile(fence,()=>{
    for(const y of [4,17,220,244])rect('#251e1a',0,y,256,7)
    for(let x=6;x<258;x+=30){
      rect('#251e1a',x,5,4,241)
      circle('#2c2119',x+2,118,6)
      for(const d of [-1,1]) {
        p.strokeStyle='#271f1a'
        p.lineWidth=3
        p.beginPath()
        p.ellipse(x+d*5,122,12,80,d*.076,0,TAU)
        p.stroke()
      }
    }
  })
  tile(dentil,()=>{
    rect('#9e836c')
    for(let x=0;x<256;x+=32)molding(x,0,23,240,'#f5eee4',4)
  })
  tile(flag,()=>{
    rect('#f6f3eb')
    rect('#c22131',0,128,256,128)
    polygon('#1c4271',0,0,129,128,0,256)
    for(let x=0;x<256;x++)rect('rgba(26,12,9,'+(.11+.105*Math.sin(x*.078))+')',x,0,1,256)
  })
  tile(clock,()=>{
    circle('#584737',128,128,127)
    circle('#ecc46a',128,128,117)
    circle('#182429',128,128,111)
    for(let k=1;k<=12;k++)label('#fbd895',String(k),128+86*Math.sin(k*TAU/12),128-86*Math.cos(k*TAU/12),26,41)
    line('#efd197',6,71,81,128,128,198,80)
    circle('#f1c775',128,128,11)
  })
  for(let i=0;i<12;i++)tile(108+i,()=>{
    if(108+i===hotelSign){
      p.scale(4,.5)
      rect('#142732',0,0,64,512)
      rect('#f1ca98',3,6,58,500)
      rect('#253c46',4,9,56,494)
      for(const [i,ch] of [...'HOTEL'].entries())label('#ffefbb',ch,32,93+i*80,65,41)
      for(const y of [35,469])label('#edbb6b','✦',32,y,36,25)
      return
    }
    if(108+i===hotelDoors){
      rect('#322621')
      fade(8,4,240,240,'#5b402c','#251c15')
      for(const x of [37,95,160,219]){
        light(x,48,70)
        line('#472919',2,x,0,x,38)
        rect('#fff4ab',x-11,39,22,6)
      }
      lightBehindGlass(7,4,242,242)
      for(const y of [136,184,223]){
        rect('#ad7e43',8,y,240,8)
        rect('#e6c386',8,y,240,2)
      }
      for(const x of [10,61,125,189,238])molding(x,3,7,246,'#af8448',1)
      for(const x of [111,140])molding(x,108,5,50,'#e3bf71',1)
      rect('#f3c477',2,244,252,11)
      label('#f9d79c','ORION',128,82,20,99)
      return
    }
    const trim=i%2?'#f7e8ce':'#ebd7b8'
    // Round-headed windows and tympana.
    for(const [r,c] of [[126,'#a18369'],[122,trim],[109,'#d7be98'],[104,'#46332a'],[98,'#293133']]){
      circle(c,128,128,r)
      rect(c,128-r,128,r*2,128)
    }
    p.save()
    p.beginPath()
    p.arc(128,128,94,Math.PI,TAU)
    p.lineTo(222,256)
    p.lineTo(34,256)
    p.clip()
    glazing(32,28,192,242,i%3===0)
    p.restore()
    for(let k=0;k<=8;k++){
      const a=k*Math.PI/8
      line('#443329',4,128,128,128+97*Math.cos(a),128-97*Math.sin(a))
    }
    for(const x of [71,125,179])molding(x,128,6,128,'#49362d',1)
    molding(28,124,200,11,'#664933',1)
    molding(28,183,200,7,'#664933',1)
    molding(110,1,36,26,'#f8e3b2',2)
    if(i>7) {
      for(let j=0;j<8;j++)molding(37,148+j*13,180,11,'#443531',2)
    }
  })
  for(let i=0;i<8;i++)tile(120+i,()=>{
    const c=['#d79460','#61796e','#be7c49','#c59473'][i%4]
    molding(0,0,256,256,'#fae8c2',10)
    molding(9,9,238,238,c,6)
    for(let j=0;j<8;j++){
      const a=j*TAU/8
      circle('#f6d79d',128+65*Math.sin(a),128+65*Math.cos(a),26)
      circle(c,128+67*Math.sin(a),128+67*Math.cos(a),18)
    }
    circle('#f5dfb1',128,128,67)
    circle('#6c4938',128,128,61)
    label('#ffe3a8',['✦','♜','☼','♛','♬','✧'][i%6],128,133,86,106)
  })
  for(const id of [theatrePoster,concertPoster])tile(id,()=>{
    const ochre=id===theatrePoster
    const ink=ochre?'#682c22':'#003d47'
    const paper=ochre?'#ffd88c':'#d6e5cb'
    rect(paper)
    rect(ink,7,5,242,246)
    rect(paper,10,7,236,242)
    label(ink,ochre?'D I V A D L O':'K O N C E R T',128,30,31,214)
    circle(ink,128,134,91)
    circle(paper,128,134,89)
    circle(ink,128,134,84)
    const sun=ochre?'#f68441':'#8fc2b0'
    circle(sun,128,112,52)
    for(let i=0;i<26;i++){
      const a=i/26*TAU
      line(sun,2,128+53*Math.cos(a),112+53*Math.sin(a),128+61*Math.cos(a),112+61*Math.sin(a))
    }
    if(ochre){
      for (let j=0;j<7;j++){
        const x=61+j*20,y=120+Math.sin(j*4)*12
        polygon(ink,x,y,x+10,y-9,x+20,y,x+20,169,x,169)
        if(j===1||j===4){
          rect(ink,x,y-21,16,49)
          polygon(ink,x-3,y-20,x+8,y-51,x+19,y-20)
          circle(paper,x+8,y-12,3)
        }
        for(let k=0;k<4;k++)rect(paper,x+3+4*k,y+4,2,5)
      }
      label(paper,'P R A H A',128,180,22,121)
    }else{
      label(ink,'♫',128,112,82,94)
      label(paper,'V L T A V A',128,182,21,111)
    }
    label(ink,ochre?'MALÁ STRANA':'VEČERNÍ HUDBA',128,234,16,196)
  })
  // Six red enamel street names share the same two tiles previously
  // reserved for the north and south tram-street turns.
  for(let col=0;col<2;col++)tile(130+col,()=>{
    const h=256/3
    for(let i=0;i<3;i++){
      const index=col*3+i
      const y=i*h
      rect('#731a1b',0,y,256,h)
      rect('#ffefce',6,y+5,244,h-10)
      fade(9,y+8,238,h-16,'#a72823','#7f1518')
      label('#f7dfb3','PRAHA 1',128,y+19,13,166)
      label(white,labels[index],128,y+43,31,218)
      label('#f7dfb3','MALÁ STRANA',128,y+67,13,166)
      for(const x of [14,242]){
        circle('#502417',x,y+43,3.8)
        circle('#ebcd8e',x-1,y+42,2.4)
      }
      bounds[streetPlate+index]=[((10+col)*256+2)/canvas.width,
        1-(2560+y+h-2)/canvas.height,252/canvas.width,(h-4)/canvas.height]
    }
  })
  for(const id of [northernGate,southernGate,marquee])tile(id,()=>{
    const field=id===southernGate?'#562229':id===marquee?'#733426':'#153935'
    rect(field,0,0,512,128)
    rect('#ffd999',6,7,500,114)
    rect(field,9,10,494,108)
    const title=id===northernGate?'MALÁ STRANA':id===southernGate?'Ú J E Z D':'D I V A D L O'
    label('#f5d894',title,256,50,59,432)
    label('#f5d894',id===marquee?'V E Č E R N Í   P R A H A':'E L E K T R I C K É   D R Á H Y',256,96,23,404)
    for (const x of [25,487])circle('#fed991',x,64,5)
  })
  tile(wing,()=>{
    // Winged wheel, the traditional emblem of the electric railway.
    for(const d of [-1,1]) {
      for (let j=0;j<4;j++){
        const x=256+d*32,y=30+j*19
        polygon('#f9d080',x,y,x+d*(217-j*28),y-23,x+d*(186-j*28),y-5,x,y+14)
      }
    }
    circle('#f1c067',256,64,57)
    circle('#382c23',256,64,44)
    circle('#f1c067',256,64,13)
    for(let i=0;i<8;i++)line('#f1c067',6,256,64,256+46*Math.cos(TAU*i/8),64+46*Math.sin(TAU*i/8))
  })
  tile(tunnel,()=>{
    // Distant end of the covered tram approach. Keep the centre dark, with
    // just enough grazing light to separate the vaults at street level.
    rect('#100f12',0,0,512,128)
    for(let i=0;i<6;i++) {
      const factor=.8**i,r=238*factor
      const y=91-65*factor
      p.strokeStyle=['#50403a','#46332a','#382821','#2f261e','#211c19','#1e1917'][i]
      p.lineWidth=7*factor
      p.beginPath()
      p.moveTo(256-r,92+36*factor)
      p.lineTo(256-r,y)
      p.bezierCurveTo(256-r,y-19*factor,256+r,y-19*factor,256+r,y)
      p.lineTo(256+r,92+36*factor)
      p.stroke()
      if(i===1||i===3)for (const d of [-1,1]) {
        const x=256+d*r*.94
        p.save()
        p.translate(x,91-42*factor)
        p.scale(1,.226)
        light(0,0,56*factor)
        p.restore()
      }
    }
    fade(148,106,210,22,'#1c181500','#463431')
    for(const d of [-1,1])line('#655347',1.8,256+d*82,128,256+d*22,105)
  })
  tile(137,()=>{
    const cell=512/6
    for(let i=0;i<18;i++) {
      const x=i%6*cell,y=Math.floor(i/6)*42.666
      rect('#8c2024',x,y,cell,43)
      rect('#f6e8cd',x+3,y+3,cell-6,37)
      rect('#9d2124',x+5,y+5,cell-10,33)
      label('#fff3dc',String(124+i*23),x+cell/2,y+22,28,cell-17)
      bounds[numberPlate+i]=[(2560+x+1)/canvas.width,1-(2816+y+41)/canvas.height,(cell-2)/canvas.width,40/canvas.height]
    }
  })
  districtOrnaments(p,bounds)
  // Grain is generated once and reused over large and small tiles alike.
  const grain=document.createElement('canvas')
  grain.width=grain.height=256
  const g=grain.getContext('2d')
  const noise=g.createImageData(256,256)
  for(let i=0;i<noise.data.length;i+=4){
    noise.data[i]=noise.data[i+1]=noise.data[i+2]=rnd()*256
    noise.data[i+3]=255
  }
  g.putImageData(noise,0,0)
  p.globalCompositeOperation='source-atop'
  p.globalAlpha=.088
  rect(p.createPattern(grain,'repeat'),0,0,canvas.width,canvas.height)
  const map=new THREE.CanvasTexture(canvas)
  map.colorSpace=THREE.SRGBColorSpace
  map.anisotropy=4
  return {map,bounds}
}

// Each batch is a few consecutive façades. Every quad has its own normals,
// local color, UV rectangle and ambient-darkening weights. A whole street
// can use a single material, and the renderer can cull it in sections.
function makeBatch(group,material,bounds,originX,originZ,dx,dz,colors,projection) {
  const pos=[],rgb=[],uv=[],indices=[],lights=[]
  const random=randomSequence(Math.round(originX*9823+originZ*19493)+group.children.length*7331)
  const tenant=randomSequence(Math.round(originX*3143+originZ*14293))
  let start=0
  function illumination(id,vertices,height,width=0){
    let glow=0,sign=0
    if(id<36){
      const on=id%7===1
      if(on || random()<.236)glow=(on?118:87)+136*random()
    }else if(id<60){
      glow=132+random()*84
      sign=116+random()*75
    }else if(id<72){
      glow=id%2===0?142:0
    }else if(id<96 || (id>=138 && id<ghostSign)){
      sign=146
    }else if(id===hotelDoors){
      glow=239
      sign=126
    }else if(id===hotelSign||id===clock||id===marquee){
      sign=242
    }else if((id>=108&&id<116)||id===118){
      // The public halls light all their tall arches together at night.
      if(height>4.9)glow=id%3===0?161:244
      else if(id===118 || id%3===0 || random()<.36)glow=98+random()*139
    }else if((id>=120&&id<=129)||id===northernGate||id===southernGate||id===wing){
      sign=88
    }else if(id===tunnel)sign=252
    else if(id>=streetPlate&&id<streetPlate+6)sign=102
    const flat=id<36||(id>=108&&id<116)
    const shop=(id>=36&&id<72)||id===hotelDoors||id===118
    const display=id>=36&&id<60
    const door=id>=60&&id<72&&id%2===0
    const type=!projection?0:flat?1+Math.floor(tenant()*6):display?
      16+Math.min(239,Math.round(width*32)):door?8+(id-60)/2:shop?7:0
    if(flat&&id>=108&&height<3.25)glow=tenant()<.36?84+158*tenant():0
    for(let i=0;i<vertices;i++)lights.push(glow,sign,projection?.other??0,type)
  }
  function tint(c) {
    if(!colors.has(c))colors.set(c,new THREE.Color(c))
    return colors.get(c)
  }
  function vertex(v,col,u,t,l) {
    const x=v[0]+start,z=v[2]
    pos.push(originX+dx*x-dz*z,v[1],originZ+dz*x+dx*z)
    rgb.push(col.r*l,col.g*l,col.b*l)
    uv.push(u,t)
  }
  function quad(a,b,c,d,ink,id=blank,l=1,r=l,top=r,lt=top) {
    const [u,v,w,h]=bounds[id],color=tint(ink),n=pos.length/3
    illumination(id,4,c[1]-a[1],Math.abs(b[0]-a[0]))
    vertex(a,color,u,v,l)
    vertex(b,color,u+w,v,r)
    vertex(c,color,u+w,v+h,top)
    vertex(d,color,u,v+h,lt)
    indices.push(n,n+1,n+2,n,n+2,n+3)
  }
  function tri(a,b,c,ink,id=blank){
    const [u,v,w,h]=bounds[id],color=tint(ink),n=pos.length/3
    illumination(id,3,c[1]-a[1])
    vertex(a,color,u,v,1)
    vertex(b,color,u+w,v,1)
    vertex(c,color,u+w*.5,v+h,1)
    indices.push(n,n+1,n+2)
  }
  function face(x,y,z,w,h,c,id=blank,low=1,high=low) {
    const a=x-w/2,b=x+w/2
    projection?.stamp(x+start,y,z,w,h,c,id)
    quad([a,y,z],[b,y,z],[b,y+h,z],[a,y+h,z],c,id,low,low,high,high)
    if(id>=36&&id<60){
      const timber=shopWood(id-36)
      const bars=id%2?[.331,.664]:[.5]
      for(const u of bars){
        const xx=a+w*u
        const bar=Math.min(.078,w*.033)
        face(xx,y+.2*h,z+.071,bar,h*.781,timber,wood,.74,1)
        for(const d of [-1,1])side(xx+d*bar/2,y+.2*h,z+.071,.071,.781*h,timber)
      }
      ledge(x,y+h*.788,z,w*.94,.078,.081,timber,wood,false)
      ledge(x,y+h*.199,z,w*.974,.068,.087,timber,wood,false)
      face(x,y+h*.181,z+.012,w*.923,.014,gilt)
    }
  }
  function side(x,y,z,d,h,c,id=blank,reverse=false) {
    const a=reverse?z:z-d,b=reverse?z-d:z
    quad([x,y,a],[x,y,b],[x,y+h,b],[x,y+h,a],c,id,.75,1,1,.75)
  }
  // An open-backed ledge, with a bright front lip and a recessed soffit.
  function ledge(x,y,z,w,h,d,c,id=blank,ends=true) {
    const a=x-w/2,b=x+w/2,tip=z+d
    face(x,y,tip,w,h,c,id,.79,1.08)
    quad([a,y+h,tip],[b,y+h,tip],[b,y+h,z],[a,y+h,z],c,blank,1,1,.65,.65)
    quad([a,y,z],[b,y,z],[b,y,tip],[a,y,tip],c,blank,.36,.36,.76,.76)
    if(ends){
      side(a,y,tip,d,h,c)
      side(b,y,tip,d,h,c)
    }
  }
  function bevel(x,y,z,w,h,size,d,c){
    const a=x-w/2,b=x+w/2,t=y+h,m=size
    const l=[a-m,y-m,z],r=[b+m,y-m,z],p=[b+m,t+m,z],q=[a-m,t+m,z]
    const ll=[a,y,z+d],rr=[b,y,z+d],pp=[b,t,z+d],qq=[a,t,z+d]
    quad(l,r,rr,ll,c,blank,.43,.43,.82,.82)
    quad(rr,r,p,pp,c,blank,1,.59,.59,1)
    quad(qq,pp,p,q,c,blank,1,1,.73,.73)
    quad(l,ll,qq,q,c,blank,.65,1,1,.65)
  }
  function ring(x,z,y,r,Y,R,c,n=12,id=blank) {
    const at=i=>TAU*(i-.5)/n
    const pt=(i,h,b)=>[x+Math.sin(at(i))*b,h,z+Math.cos(at(i))*b]
    for(let i=0;i<n;i++) {
      quad(pt(i,y,r),pt(i+1,y,r),pt(i+1,Y,R),pt(i,Y,R),c,id,.78,.85,1.06,1)
    }
  }
  function finish() {
    if(!pos.length)return
    const geo=new THREE.BufferGeometry()
    geo.setAttribute('position',new THREE.Float32BufferAttribute(pos,3))
    geo.setAttribute('color',new THREE.Float32BufferAttribute(rgb,3))
    geo.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2))
    geo.setAttribute('interior',new THREE.Uint8BufferAttribute(lights,4,true))
    geo.setIndex(indices)
    geo.computeVertexNormals()
    geo.computeBoundingSphere()
    const mesh=new THREE.Mesh(geo,material)
    mesh.castShadow=mesh.receiveShadow=true
    group.add(mesh)
  }
  return {move:x=>{start=x},quad,tri,face,side,ledge,bevel,ring,finish}
}

function facadeDetails(batch,rnd) {
  const {quad,tri,face,side,ledge,bevel,ring}=batch
  const fixtures=districtFixtures(batch)
  function balcony(x,y,w,trim,stoneColor){
    ledge(x,y-.22,.043,w+.31,.19,.96,stoneColor)
    ledge(x,y-.067,.056,w+.34,.06,1.01,trim)
    for (const dir of [-1,1]) {
      const px=x+dir*w/2
      tri([px,y-.71,.05],[px,y-.21,.05],[px,y-.21,.97],trim)
      side(px,y,1,.97,.92,white,fence)
      ledge(px,y+.91,0,.052,.059,1.036,dark)
    }
    const panels=Math.max(1,Math.trunc(w/1.5))
    for (let j=0;j<panels;j++)
      face(x-w/2+w*(j+.5)/panels,y,1,w/panels,.93,white,fence)
    face(x,y+.91,1.02,w+.07,.064,dark)
    if(w>3)fixtures.planter(x+w*.23,y+.561,.975,1.76,Math.floor(w*4))
  }
  function czechFlag(x,y,spread=.55) {
    // Two perpendicular faces keep the staff visible from either direction.
    const tip=[x+spread,y+1.66,2.51]
    quad([x,y,.04],tip,[tip[0],tip[1]+.052,tip[2]],[x,y+.067,.04],lead)
    quad([x,y+.05,.04],tip,[tip[0]+.046,tip[1],tip[2]],[x+.046,y+.05,.04],lead)
    quad([x+spread*.23,y-.82,.63],[x+spread*.961,y+.18,2.44],
      [x+spread*.96,y+1.616,2.44],[x+spread*.23,y+.446,.63],white,flag)
    ring(tip[0],tip[2],tip[1]-.02,.088,tip[1]+.13,.027,gilt,6)
  }
  function gable(x,y,z,w,h,trim,shade){
    const a=x-w/2,b=x+w/2
    tri([a,y,z],[b,y,z],[x,y+h,z],shade)
    tri([a+w*.131,y+.06,z+.008],[b-w*.131,y+.06,z+.008],[x,y+h*.8,z+.008],trim)
    for (const dir of [-1,1]){
      const xx=x+w*.5*dir
      quad([xx,y,z],[x,y+h,z],[x,y+h+.115,z+.09],[xx,y+.115,z+.09],trim)
      quad([xx,y+.115,z+.09],[x,y+h+.115,z+.09],[x,y+h+.115,0],[xx,y+.115,0],trim)
    }
  }
  function shopfront(w,s,corner=0,streetId=0) {
    const {name,colors,style}=s
    const [paint,trim,accent]=colors
    const hasShop=name!==null
    const display=hasShop?shopDisplay(name):null
    const base=hasShop?shopWood(display):accent
    const door=hasShop?1.83:2.16
    const bays=Math.max(1,Math.round((w-door-2.6)/5.7))
    const panel=(w-door-2.24)/(2*bays)
    const doorTop=hasShop?3.14:3.34
    for(let side=0;side<2;side++) {
      const dir=side?1:-1
      const x=dir*(door*.5+(w-door)*.25)
      face(x,0,0,(w-door)*.5,4.7,style===0?paint:trim,blocks,.84,1)
      ledge(x,.02,.004,(w-door)*.5,.51,.099,accent,stone,false)
      ledge(x,.53,.003,(w-door)*.5,.104,.152,trim,blank,false)
      for(let j=0;j<bays;j++){
        const px=dir*(door*.5+.71+panel*(j+.5))
        const bay=panel-(hasShop ? .12 : .49)
        const h=hasShop?2.765:2.41
        const y=hasShop ? .434 : .947
        const z=hasShop ? .161 : .068
        if(hasShop){
          face(px,y,z,bay,h,white,36+display)
          bevel(px,y,.026,bay,h,.082,.135,base)
          ledge(px,y-.085,.027,bay+.22,.094,.253,base,wood)
          ledge(px,y+h,.025,bay+.17,.115,.201,base)
          if(display===10){
            // Cinema vitrine with a fresh double bill.
            const poster=dir<0?theatrePoster:concertPoster
            ledge(px,1.203,.163,1.009,1.389,.029,gilt)
            face(px,1.235,.202,.944,1.335,white,poster)
          }
        } else {
          const arched=style%2===1
          face(px,y,z,bay,h,white,arched?108+(style%8):style*6+Math.floor(rnd()*6))
          if(!arched)bevel(px,y,.009,bay,h,.127,.059,trim)
          ledge(px,y-.106,0,bay+.29,.133,.28,trim)
          if(!arched)ledge(px,y+h+.01,0,bay+.26,.16,.17,trim)
          face(px,y+.004,.106,bay*.87,.766,white,fence)
        }
      }
      if(hasShop && s.awning){
        fixtures.canopy(dir*(door*.5+.71+bays*panel/2),3.29,bays*panel+.18,base)
      }
    }
    face(0,0,0,door,4.7,trim,blocks)
    const entry=hasShop?(shopRoom(shopName(name))-6)*2:style*2+1
    face(0,.14,.026,door,doorTop-.14,white,60+entry)
    fixtures.portal(door,doorTop,hasShop,timber[entry%timber.length])
    for (const d of [-1,1]) {
      ledge(d*(door*.5+.126),.137,.01,.229,doorTop,.214,hasShop?base:trim,hasShop?wood:quoin)
      for(const y of [.22,doorTop-.183]){
        ledge(d*(door*.5+.126),y,.109,.346,.175,.183,hasShop?base:trim)
      }
    }
    ledge(0,.09,.04,door+.42,.111,.402,accent)
    ledge(0,doorTop,.019,door+.673,.202,.286,hasShop?base:trim)
    // Street number plaques and a small enamelled municipal district panel.
    face(door*.5+.48,2.258,.075,.345,.238,white,numberPlate+(Math.round(w*71)+style)%18)
    face(door*.5+.48,2.054,.075,.24,.185,white,bluePlate+(Math.round(w*71)+style)%18)
    if(hasShop) {
      const signWidth=w-1.07
      const nameWidth=Math.min(6.72,Math.max(4.05,name===0?6.6:shopName(name).length*.57))
      ledge(0,3.376,.043,signWidth,.752,.189,base,wood)
      face(0,3.399,.241,nameWidth,.689,white,shopSign(name))
      for(const y of [3.349,4.121])ledge(0,y,.098,signWidth+.142,.079,.226,base)
      for(const d of [-1,1]) {
        const px=d*(signWidth*.25+nameWidth*.25)
        face(px,3.537,.238,.41,.42,white,120+name%8)
        for(const y of [3.5,4.018])
          face(px,y,.239,(signWidth-nameWidth)*.5-.19,.015,gilt)
      }
      if(w>12 && rnd()<.5){
        const d=rnd()<.5?-1:1
        const x=d*(w/2-(d===corner?2.834:.945))
        ledge(x,4.277,.03,.079,.067,1.26,dark)
        side(x,3.281,1.18,.87,.82,base)
        side(x+.013,3.312,1.146,.806,.754,white,120+name%8)
        side(x-.013,3.312,1.146,.806,.754,white,120+name%8)
        for(const z of [.43,1.09])face(x,4.093,z,.027,.217,dark)
      }
    } else {
      gable(0,3.6,.141,door+.73,.61,trim,accent)
      fixtures.shell(0,3.614,.255,1.398,.559)
    }
    if(corner){
      const x=corner*(w/2-1.446)
      const z=hasShop ? .231 : .032
      const y=hasShop?3.447:3.629
      ledge(x,y,z,1.756,.586,.051,dark)
      face(x,y+.008,z+.055,1.735,.569,white,streetId)
    }
  }

  function upperFloor(w,s,j,end=0) {
    const {n,step,style,colors,floors}=s
    const [paint,trim,accent]=colors
    const base=4.62+j*step, bay=(w-.737)/n
    const premier=j===0, last=j===floors-1
    const arch=style===4 && premier
    const windows=style===0||style===2||style===4
    for(let k=0;k<n;k++){
      const x=bay*(k-(n-1)*.5)
      const central=Math.abs(x)<bay*.71
      face(x,base,0,bay,step,paint,plaster,.98,.92)
      const balconyHere=premier && central && s.balcony
      const sill=base+(balconyHere ? .277 : .581)
      const h=base+step-sill-(last ? .637 : .59)
      const width=Math.min(bay*.712,style===1?2.24:1.885)
      const id=arch?108+Math.floor(rnd()*8):style*6+Math.floor(rnd()*6)
      if(s.oriel && central)continue
      const surface=arch ? .086 : .123
      face(x,sill,surface,width,h,white,id)
      if(!arch){
        bevel(x,sill,.01,width,h,.096,.113,trim)
        if(premier&&windows){
          gable(x,sill+h+.19,.163,width+.42,.354,trim,accent)
          fixtures.shell(x,sill+h+.123,.269,.926,.351)
        }
        if(!last||premier||style%2===0)ledge(x,sill+h+.012,.04,width+.328,.126,.237,trim,blank,false)
      }
      ledge(x,sill-.109,.072,width+.343,.132,.224,trim,blank,false)
      if(!balconyHere&&(Math.round(w*4)+k*5+j*7+style)%(premier?4:11)===0)
        fixtures.planter(x,sill,.181,width,k+j+style)
      if(!premier && windows)face(x,base+.075,.036,width-.063,.337,accent,quoin)
    }
    for (const d of [-1,1]) {
      ledge(d*(w/2-.207),base,.001,.413,step,.111,trim,style%2?quoin:plaster,d===end)
    }
    if(!last) {
      if(style%3!==0)ledge(0,base+step-.065,.082,w,.103,.071,trim,blank,false)
      else face(0,base+step-.074,.056,w,.074,accent)
    }
    if(premier && s.balcony)balcony(0,base+.208,n%2===1?2.456:bay+2.32,trim,accent)
  }

  // Three-sided projecting bay on selected late nineteenth-century houses.
  function oriel(s) {
    const {step,floors,colors:[paint,trim,accent]}=s
    const points=[[-1.4,.001],[-.896,.932],[.896,.932],[1.4,.001]]
    for(let i=0;i<3;i++){
      const [x0,z0]=points[i], [x1,z1]=points[i+1]
      const pt=(t,y,scale)=>[(x0+(x1-x0)*t)*scale,y,(z0+(z1-z0)*t)*scale]
      function wall(low,high,from,to,c,id,scale=1){
        quad(pt(from,low,scale),pt(to,low,scale),pt(to,high,scale),pt(from,high,scale),c,id)
      }
      quad(pt(0,4.481,.65),pt(1,4.481,.65),pt(1,4.777,1),pt(0,4.777,1),accent)
      for(let j=0;j<floors;j++){
        const base=4.62+j*step
        wall(base+.08,base+step+.08,0,1,paint,plaster)
        wall(base+.708,base+step-.305,.049,.951,white,6+(i+j)%6,1.03)
        wall(base+.623,base+.756,0,1,trim,blank,1.095)
        wall(base+.085,base+.214,0,1,accent,blank,1.074)
        for(const t of [0,.935])wall(base+.217,base+step+.086,t,t+.065,trim,blank,1.064)
      }
      wall(s.h-.453,s.h-.178,0,1,trim,blank,1.119)
      tri(pt(0,s.h-.173,1.185),pt(1,s.h-.173,1.185),[0,s.h+1.11,-.691],copper,seams)
    }
  }

  function roof(w,s,hipLeft,hipRight) {
    const {h,rise,roofColor,style,n}=s
    const [paint,trim]=s.colors
    const a=-w/2,b=w/2,depth=5.44
    const sheet=s.copper?seams:tiles
    // Hipped ends meet at a common ridge height on the two corner façades.
    const left=hipLeft?depth:0,right=hipRight?depth:0
    const slope=(x,d)=>[x,h+rise*d,d*(-depth)+(1-d)*.229]
    const count=Math.max(1,Math.round(w/5))
    for(let i=0;i<count;i++){
      const x=a+i*w/count
      const u=a+left+i*(w-left-right)/count
      quad(slope(x,0),slope(x+w/count,0),slope(u+(w-left-right)/count,1),slope(u,1),roofColor,sheet)
    }
    const ra=a+left,rb=b-right
    quad([ra,h+rise,-depth],[rb,h+rise,-depth],[rb,h+rise-.48,-10.65],[ra,h+rise-.48,-10.65],roofColor,sheet)
    face(0,h-.028,.263,w,.114,lead)
    for (const d of [-1,1]) {
      const x=d*w*.5
      if(d<0?hipLeft:hipRight)continue
      side(x,h-.1,-depth,5.174,rise,paint,plaster)
      tri([x,h-.1,.22],[x,h+rise,-depth],[x,h-.1,-depth],paint,plaster)
    }
    // Place dormers far enough in from each end that their hoods don't
    // collide at a hip. A different rhythm on the ridge keeps roofs varied.
    const bay=(w-.737)/n
    for (let i=0;i<n;i++) {
      const x=bay*(i-(n-1)*.5)
      if((hipLeft&&x<a+2.1)||(hipRight&&x>b-2.1))continue
      if(i%2!==style%2 || s.flat)continue
      ledge(x,h+.465,-3.64,1.45,1.41,3,paint)
      face(x,h+.548,-.617,1.003,1.264,white,style*6)
      ledge(x,h+1.869,-3.71,1.617,.156,3.211,lead)
      if(style%2===1)gable(x,h+2.002,-.556,1.647,.47,trim,roofColor)
    }
    for (const dir of [-1,1]){
      const x=dir*(w/2-2.916)
      if(dir<0?hipLeft:hipRight)continue
      const y=h+rise+.754+rnd()*.594
      ledge(x,y-2.14,-5.875,.858,2.18,1.09,paint,blocks)
      ledge(x,y,-6.022,1.122,.194,1.388,lead)
      if(style%2)for (const k of [-1,1])
        ring(x+k*.209,-5.362,y+.158,.157,y+.536,.147,'#9b4931',6)
    }
  }

  function house(w,s,left,right,corner,streetId){
    const [,trim,accent]=s.colors
    if((s.style===2||s.style===5) && s.n%2===1 && !left && !right) {
      s.oriel=true
      s.balcony=false
    }
    for(const dir of [-1,1]) {
      if(dir<0?left:right)continue
      side(dir*(w/2-.014),0,-.026,10.627,s.h,s.colors[0],plaster)
    }
    if(s.roastery){
      for(const [k,base,size] of [[0,1.788,1.68],[1,3.717,2.021],[2,4.764,1.049]])
        side(-w/2-.037,s.h-base,-.245,8.086,size,white,ghostSign+k)
    }
    shopfront(w,s,corner,streetId)
    for(let j=0;j<s.floors;j++)upperFloor(w,s,j,left?-1:right?1:0)
    if(s.oriel)oriel(s)
    for(const [y,h,d,c] of [
      [4.292,.171,.124,accent],[4.469,.232,.311,trim],
      [s.h-.515,.185,.199,accent],[s.h-.174,.185,.451,trim]
    ])ledge(0,y,0,w,h,d,c,blank,left||right)
    if(s.style%2===1) {
      for(let k=0;k<s.n;k++) {
        const x=w*((k+.5)/s.n-.5)
        face(x,s.h-.333,.179,w/s.n,.166,trim,dentil)
      }
    } else ledge(0,s.h-.33,.04,w,.156,.238,trim,blank,false)
    if(s.flag)czechFlag(-w*.26,5.55)
    if(!left)ledge(-w/2+.065,.1,.132,.107,s.h-.49,.101,lead)
    roof(w,s,left,right)
  }
  return {house,shopfront,upperFloor,czechFlag,gable,balcony}
}

// Distinct roof silhouettes above longer sight lines. The broad lantern of
// the theatre, pointed market spires and hotel belvedere have separate profiles.
function cupola(batch,x,y,z,r,kind) {
  const {ring,quad}=batch
  const seg=kind===1?8:16
  const color=kind===1?lead:copper
  const axis=(bottom,r0,top,r1,c,id)=>ring(x,z,y+bottom*r,r*r0,y+top*r,r*r1,c,seg,id)
  axis(-.67,.91,.08,.91,cream,quoin)
  // Clerestory openings follow the facets of the drum.
  for(let i=0;i<seg;i++) {
    const theta=i*TAU/seg
    const c=Math.cos(theta),s=Math.sin(theta)
    const dis=.914*r*Math.cos(Math.PI/seg)
    const span=.594*r*Math.sin(Math.PI/seg)
    const point=(u,v)=>[x+dis*s+u*c,y+r*v,z+dis*c-u*s]
    quad(point(-span,-.476),point(span,-.476),point(span,.037),point(-span,.037),white,118)
    if(i%2===0) {
      const sx=x+.91*r*Math.sin(theta+Math.PI/seg)
      const sz=z+.91*r*Math.cos(theta+Math.PI/seg)
      ring(sx,sz,y-.534*r,.037*r,y+.066*r,.032*r,'#e1c49a',5)
    }
  }
  axis(.08,.91,.145,.98,cream)
  axis(.145,.98,.226,.98,lead)
  const profile=[
    [[.23,1],[.52,.982],[.79,.856],[1.016,.604],[1.18,.295],[1.32,.204]],
    [[.23,1.08],[.38,.814],[.62,.655],[1.982,.097]],
    [[.23,1.04],[.432,.967],[.9,.624],[1.1,.633],[1.28,.725],[1.51,.448],[1.645,.182]]
  ][kind]
  for(let i=1;i<profile.length;i++) {
    const [a,b]=profile[i-1],[c,d]=profile[i]
    axis(a,b,c,d,i===1?lead:color,seams)
  }
  const cap=profile.at(-1)[0]
  if(kind!==1) {
    axis(cap,.186,cap+.229,.186,'#564638')
    axis(cap+.229,.239,cap+.44,.051,color)
  }
  const spike=kind===1?cap:cap+.4
  axis(spike,.085,spike+.126,.091,gilt)
  axis(spike+.126,.03,spike+.512,.004,gilt)
}

// Faceted corner turrets straddle two perpendicular house fronts. The
// corbel starts above the shop sign, keeping the pavement unobstructed.
function cornerBay(batch,s) {
  const {quad,ring}=batch
  const [paint,trim,shade]=s.colors
  const centre=-s.w/2+1.04
  const point=(k,y,r)=>{
    const a=TAU*(k-4.25)/10
    return [centre+Math.sin(a)*r,y,-1.04+Math.cos(a)*r]
  }
  for(let i=0;i<6;i++) {
    function band(y,r,top,R,c,id=blank,a=i,b=i+1){
      quad(point(a,y,r),point(b,y,r),point(b,top,R),point(a,top,R),c,id,.788,.794,1,1)
    }
    band(3.185,1.176,3.737,1.46,shade)
    band(3.737,1.46,3.838,1.545,trim)
    band(3.838,1.545,4.154,1.669,shade)
    band(4.154,1.669,4.388,1.94,trim)
    band(4.388,1.94,4.717,2.526,shade)
    band(4.717,2.526,4.859,2.548,trim)
    band(4.859,2.548,4.947,2.421,trim)
    for(let j=0;j<s.floors;j++){
      const base=4.62+j*s.step
      band(base+.32,2.421,base+s.step+.323,2.421,paint,plaster)
      band(base+.817,2.469,base+s.step-.126,2.469,white,s.style*6+(i+j)%6,i+.051,i+.949)
      band(base+.664,2.506,base+.837,2.506,trim)
      band(base+.355,2.51,base+s.step+.284,2.51,trim,blank,i-.044,i+.044)
      band(base+s.step+.136,2.426,base+s.step+.341,2.534,shade)
    }
    band(s.h-.12,2.528,s.h+.084,2.791,trim)
    band(s.h+.084,2.791,s.h+.233,2.81,lead)
    band(s.h+.233,2.81,s.h+.686,2.291,copper,seams)
    band(s.h+.686,2.291,s.h+3.377,.246,copper,seams)
    band(s.h+3.377,.246,s.h+3.664,.052,gilt)
  }
  ring(centre,-1.04,s.h+3.55,.081,s.h+4.537,.006,gilt,6)
}

function civicBuilding(batch,facades,w,type) {
  const {quad,face,ledge,side,bevel,ring}=batch
  const {gable,czechFlag,balcony}=facades
  const theater=type===2,market=type===5,hotel=type===0
  const height=theater?21.2:market?15.7:hotel?19.9:17.1
  const [main,trim,shade]=palettes[theater?6:market?4:hotel?1:3]
  const bays=theater?7:market?9:7
  const bay=w/bays
  const sideWing=hotel?1:2
  const centre=w-sideWing*bay*2
  const ground=theater?5.61:4.89
  const cornice=height-2.336
  const darkStone='#806a5a'
  const finish=theater?'#75332c':market?'#18534e':hotel?'#2a3445':'#3c4745'
  for (const dir of [-1,1]) {
    side(dir*w/2,0,-.013,11.31,height,main,blocks)
    quad([0,height+2.7,-6],[w*dir/2,height+2.7,-6],[w*dir/2,height,.14],[0,height,.14],copper,seams)
    const wingX=dir*(w/2-sideWing*bay*.5)
    const wingWidth=sideWing*bay
    ledge(wingX,height-.65,-7.143,wingWidth,.95,7.598,trim,blocks)
    ledge(wingX,height+.269,-7.22,wingWidth+.58,.32,7.743,lead)
    if(!hotel) {
      const domeY=height+(market?3.9:1.9)
      const r=wingWidth*.417
      ring(wingX,-3.28,height-.1,r,domeY,r,main,8,plaster)
      for(let j=0;j<8;j++){
        const a=j*TAU/8,s=Math.sin(a),c=Math.cos(a)
        const x=wingX+s*r*.94,z=-3.28+c*r*.94
        const l=domeY-height-.506
        quad([x-.76*c,height+.228,z+.76*s],[x+.76*c,height+.228,z-.76*s],
          [x+.76*c,height+.228+l,z-.76*s],[x-.76*c,height+.228+l,z+.76*s],white,118)
      }
      cupola(batch,wingX,domeY,-3.28,r*1.087,market?1:2)
    }
  }
  for(let j=0;j<bays;j++){
    const x=(j-(bays-1)/2)*bay
    const wing=j<sideWing||j>=bays-sideWing
    const reach=wing ? .24 : 0
    face(x,0,reach,bay,ground,trim,blocks)
    face(x,ground,reach,bay,height-ground,main,plaster)
    const portal=bay*.678
    face(x,.119,reach+.041,portal,ground-.319,white,108+j%4)
    if(hotel) {
      if(Math.abs(x)<bay*1.1) {
        face(x,.132,reach+.119,portal*.77,3.319,white,hotelDoors)
        ledge(x,.119,reach+.074,portal*.89,.151,.428,darkStone)
      } else {
        face(x,.519,reach+.078,portal*.72,2.917,white,36)
        ledge(x,.411,reach+.072,portal*.82,.125,.195,shade)
        ledge(x,3.462,reach+.092,portal*.821,.154,.242,trim)
      }
    }else if(!wing || j%2===0) {
      face(x,.139,reach+.089,portal*.721,3.349,white,(j%3)*2+60)
      ledge(x,.107,reach+.077,portal*.92,.178,.501,darkStone)
    } else if(theater) {
      ledge(x,.767,reach+.045,1.756,2.498,.159,'#4e3428',wood)
      face(x,.836,reach+.21,1.625,2.354,white,j===1?theatrePoster:concertPoster)
    } else {
      face(x,.58,reach+.1,portal*.702,2.44,white,36+(j%8))
    }
    ledge(x,ground-.231,reach,bay,.397,.71,shade)
    if(wing || hotel) {
      const floors=hotel?4:3
      const step=(cornice-ground)/floors
      for(let k=0;k<floors;k++){
        const y=ground+.489+k*step
        const count=bay>4.5?2:1
        for(let m=0;m<count;m++){
          const px=x+(m-(count-1)/2)*bay/count
          const width=count===2?1.69:2.021
          const size=step-.729
          face(px,y,reach+.172,width,size,white,18+(k+j)%5)
          bevel(px,y,reach+.023,width,size,.121,.149,trim)
          ledge(px,y-.115,reach,width+.312,.16,.29,trim)
          ledge(px,y+size+.049,reach,width+.399,.177,.344,trim)
        }
        if(k===0&&hotel) balcony(x,y-.05,bay-.568,trim,shade)
      }
    } else {
      const h=cornice-ground-1.812
      face(x,ground+1.063,.137,bay*.831,h,white,109+j%6)
      ledge(x,ground+.838,.11,bay*.87,.214,.346,trim)
      for(const d of [-1,1]){
        const px=x+d*bay*.325
        face(px,ground+1.237,.146,.069,h*.435,gilt)
      }
      face(x,ground+.94,.23,bay*.76,.739,white,fence)
      face(x,cornice-.616,.062,.61,.61,white,121+type)
    }
    face(x,cornice,reach,bay,1.866,trim,quoin)
    face(x,cornice+1.42,.482+reach,bay,.292,trim,dentil)
    const col=x-bay/2
    const side=wing ? .317 : .06
    if(!wing || j===bays-sideWing) {
      const r=market ? .289 : .424
      const colZ=.593
      ring(col,colZ,ground+.177,r*1.23,ground+.458,r*1.21,shade,8)
      ring(col,colZ,ground+.458,r, cornice-.46,r*.811,trim,10)
      ring(col,colZ,cornice-.46,r*.839,cornice-.234,r*1.32,trim,8)
      ledge(col,cornice-.249,.013,r*2.88,.251,colZ+r*1.383,trim)
      ledge(col,.18,0,r*2.3,ground-.1,.88,trim,quoin)
    } else ledge(col+.176,.197,side,.695,cornice,.42,trim,quoin)
  }
  for(const [y,h,reach,c] of [
    [ground+.072,.337,1.218,cream],[cornice,.255,1.097,shade],
    [cornice+.243,.12,1.235,trim],[height-.618,.232,1.05,shade],[height-.386,.37,1.345,trim]
  ])ledge(0,y,-.014,w+.055,h,reach,c)
  // Large gilded frieze, overhanging marquee and stone parapet.
  ledge(0,cornice+.387,.037,centre+.096,1.038,.78,finish)
  face(0,cornice+.392,.845,Math.min(centre*.932,7.23),1.032,white,theater?marquee:72+type)
  for(const d of [-1,1]){
    const off=centre/2-3.601
    for (const y of [cornice+.461,cornice+1.348])
      face(d*(3.6+off/2),y,.837,off-.145,.031,gilt)
    face(d*(3.6+off/2),cornice+.597,.845,.636,.636,white,122+type)
  }
  ledge(0,ground-.654,.05,centre+.45,.127,2.117,lead)
  ledge(0,ground-.608,1.944,centre+.39,.238,.23,finish)
  for(const dir of [-1,1]) {
    const x=dir*(centre*.5-.88)
    ring(x,1.96,.14,.121,ground-.59,.074,lead,8)
    ring(x,1.96,.157,.21,.692,.187,shade,8)
    czechFlag(dir*(centre/2+.874),ground+1.1,dir*1.533)
  }
  gable(0,height,.856,centre+1.11,theater?3.94:2.84,trim,shade)
  if(theater || market){
    const r=theater?6.961:4.191
    cupola(batch,0,height+1.4,-7.209,r,0)
    const size=theater?2.798:1.915
    face(0,height+.259,1.08,size,size,white,clock)
  } else if(hotel) {
    cupola(batch,0,height+1.194,-6.585,5.935,2)
    for (const d of [-1,1])cupola(batch,d*(w/2-2.654),height+1.091,-2.628,2.584,1)
    ledge(0,3.572,.681,bay*3.13,.862,1.644,finish)
    face(0,3.603,2.335,6.879,.828,white,72)
    for(const dir of [-1,1]){
      for(let j=0;j<5;j++)face(dir*(4.08+.651*j),3.798,2.338,.438,.462,white,120)
      ring(dir*bay*1.476,2.034,.13,.099,3.591,.086,lead,8)
      ring(dir*bay*1.476,2.034,.159,.178,.839,.164,shade,8)
      for(const y of [.859,3.426])ring(dir*bay*1.476,2.034,y,.161,y+.097,.158,gilt,8)
    }
    for(const y of [3.483,4.413])ledge(0,y,2.217,bay*3.171,.091,.171,gilt)
    const sx=w*.429
    for(const y of [7.386,12.516])ledge(sx,y,.017,.127,.13,1.719,lead)
    ledge(sx,6.832,.981,.16,6.417,1.059,finish)
    const low=6.869,top=13.209
    side(sx-.089,low,2.026,.981,top-low,white,hotelSign)
    quad([sx+.089,low,2.026],[sx+.089,low,1.045],[sx+.089,top,1.045],[sx+.089,top,2.026],white,hotelSign)
  } else {
    face(0,height+.318,1.048,1.51,1.51,white,123)
  }
}

// The rail roadbed, structural walls and clearance are defined in roads.js.
// The dressed arch fits the existing opening and deliberately clears the
// pantograph, including the shoulders of its collector, by over 20 cm.
function tramGateway(batch,north) {
  const {face,quad,ring,ledge,side,bevel}=batch
  const stoneColor=north?'#dbc5a0':'#e2bf8e'
  const edging=north?'#cab18d':'#b99075'
  const panel=north?'#24423e':'#542626'
  const chalk='#ffedcd'
  const iron='#302d29'
  const opening=2.302, spring=4.96
  // Dark depth, recessed soffit and two narrow highlights on the reveal.
  face(0,.002,-1.544,5.17,6.182,white,tunnel,1.08,.94)
  for(const d of [-1,1]){
    const pier=d*4.454
    face(pier,.08,.096,4.272,7.823,stoneColor,blocks,.69,1)
    side(d*opening,.004,.279,1.999,spring,'#4e453b',blocks)
    side(d*6.534,.124,.099,3.126,7.748,stoneColor,blocks)
    ledge(pier,.13,.079,4.302,.722,.256,'#927967',stone)
    ledge(pier,.854,.109,4.31,.137,.263,chalk)
    const width=1.896,height=2.81
    ledge(pier,1.335,.098,width+.096,height+.093,.127,iron)
    face(pier,1.389,.231,width,height,white,d<0?theatrePoster:concertPoster)
    bevel(pier,1.389,.119,width,height,.092,.116,'#946d42')
    ledge(pier,1.235,.123,width+.33,.138,.23,edging)
    ledge(pier,4.225,.101,width+.34,.116,.209,chalk)
    for (const x of [d*2.675,d*6.157]) {
      ledge(x,.166,.089,.641,6.212,.267,chalk,quoin)
      for(const [y,h,reach] of [[.155,.791,.362],[.942,.119,.403],[4.756,.173,.389],[4.926,.138,.342],[6.201,.181,.386]]){
        ledge(x,y,.115,.793,h,reach,y<.5?edging:chalk)
      }
    }
    ledge(pier,6.484,.109,3.684,1.078,.211,panel)
    face(pier,6.622,.333,3.265,.84,white,wing)
    face(pier,4.779,.201,1.147,1.159,white,north?125:122)
    // The top moulding returns around the sides of each masonry abutment.
    for(const y of [6.353,7.66])side(d*6.673,y,.37,4.161,.184,cream)
    ring(d*6.101,-.262,8.302,.377,8.559,.377,edging,8)
    ring(d*6.101,-.262,8.559,.328,8.812,.413,chalk,8)
    ring(d*6.101,-.262,8.812,.413,9.253,.014,chalk,8)
    if(north) {
      // Recessed side walls close the 4.5 m setback from the shop row.
      ledge(d*6.085,0,4.16,.232,8.314,.394,chalk,quoin)
      if(d<0) {
        ledge(d*6.085,8.303,4.16,.232,7.078,.394,stoneColor,plaster)
        for(const y of [8.698,12.137]) {
          side(d*5.985,y,4.436,4.638,3.588,cream,plaster)
          side(d*5.895,y+.352,3.346,2.079,2.514,white,9)
        }
        // A public clock on the old gable looks out over the tram tracks.
        side(-5.914,8.37,-.089,5.697,6.43,stoneColor,plaster)
        side(-5.887,8.521,-.252,5.397,5.974,chalk)
        side(-5.863,8.689,-.415,5.071,5.643,edging,plaster)
        quad([-5.817,9.757,-.831],[-5.817,9.757,-5.079],
          [-5.817,14.005,-5.079],[-5.817,14.005,-.831],white,clock)
        quad([-5.815,8.956,-.857],[-5.815,8.956,-5.051],
          [-5.815,9.616,-5.051],[-5.815,9.616,-.857],white,wing)
      }
      for(let j=0;j<2;j++) {
        side(d*5.976,4.164*j,4.511,4.729,4.166,stoneColor,blocks)
        side(d*5.949,4.164*j+3.985,4.531,4.729,.166,chalk)
        side(d*5.931,4.164*j+.63,3.421,2.463,3.191,white,j===0?119:113)
        side(d*5.89,4.164*j+.482,3.576,2.729,.131,edging)
      }
    }
  }
  // Segmented sandstone voussoirs follow a shallow elliptical intrados.
  const point=(a,k,z)=>[(opening+.428*k)*Math.cos(a),spring+(1.096+.309*k)*Math.sin(a),z]
  for(let i=0;i<17;i++){
    const start=i*Math.PI/17,end=(i+1)*Math.PI/17
    const depth=i===8 ? .525 : .408
    const a=point(start,0,depth),b=point(end,0,depth)
    const c=point(end,1,depth),d=point(start,1,depth)
    quad(a,b,c,d,i%2?stoneColor:chalk,plaster)
    quad(a,b,point(end,0,-1.583),point(start,0,-1.583),'#514437',blank,1,1,.21,.21)
    quad(d,c,point(end,1,.088),point(start,1,.088),edging)
    // Fill the spandrel behind each cut stone, including the two ends.
    quad(point(start,0,.151),point(end,0,.151),[b[0],6.41,.151],[a[0],6.41,.151],stoneColor)
  }
  for(const y of [6.37,7.563,7.855,8.216]){
    ledge(0,y,.121,13.438,.148,.356,y===8.216?lead:chalk)
  }
  ledge(0,7.683,.103,13.274,.185,.287,edging)
  ledge(0,6.47,.084,5.397,1.103,.22,iron)
  face(0,6.485,.312,5.308,1.065,white,north?northernGate:southernGate)
  ledge(0,7.925,.126,13.232,.244,.268,chalk,dentil)
}

// Plan a row as a run of individually surveyed parcels. A corner's two walls
// share the same height, trim and roof pitch, even across a batch boundary.
export function buildDistrict(scene) {
  const group=new THREE.Group()
  group.name='Malá Strana – outer district'
  const {bounds,map}=districtAtlas()
  const reflections=districtReflections(map,bounds)
  const material=new THREE.MeshLambertMaterial({
    map,vertexColors:true,side:THREE.DoubleSide,alphaTest:.47
  })
  const colors=new Map()
  const rand=randomSequence(753623)
  let merchantIndex=0
  const tenants=[11,16,19,4,8,7,10,26,34,17,15,32,14,9,38,28,21,6,36,23,
    20,37,29,25,13,35,3,27,18,31,22,12,24,39,33,30]
  const pick=list=>list[Math.floor(rand()*list.length)]
  const batch=(x,z,dx,dz)=>makeBatch(group,material,bounds,x,z,dx,dz,colors,reflections.projection(x,z,dx,dz))
  function parcel(w,forced={}) {
    const floors=forced.floors??pick([2,3,3,3,4,4])
    const step=forced.step??(3.287+rand()*.526)
    const style=forced.style??Math.floor(rand()*6)
    const h=4.62+step*floors+.39
    const n=Math.max(3,Math.round((w-.736)/(2.657+rand()*.715)))
    const sign=rand()>.452?5+Math.floor(rand()*19):null
    const metal=rand()<.181
    const s={floors,step,n,style,h,rise:3.251+rand()*2.147,copper:metal,
      roofColor:metal?pick([copper,lead,'#7f8479']):pick(redTiles),
      colors:pick(palettes),name:sign,flag:rand()<.084,
      awning:rand()>.54,balcony:rand()>.47,flat:rand()>.939}
    return {...s,...forced,w}
  }
  function corner(palette,style,options={}){
    return parcel(14.5,{colors:palettes[palette],style,...options})
  }
  function row(x,z,X,Z,first,last,special=[],key=0) {
    const length=Math.hypot(X-x,Z-z)
    const dx=(X-x)/length,dz=(Z-z)/length
    const parcels=[]
    const coordinates=dx?streets:avenues
    const distanceTo=axis=>Math.abs(axis-(dx?z:x))
    const nearest=coordinates.reduce((a,b)=>distanceTo(a)<distanceTo(b)?a:b)
    const streetId=streetPlate+(dx?0:streets.length)+coordinates.indexOf(nearest)
    if(first)parcels.push(first)
    let cursor=first?.w??0
    function fill(to){
      const size=to-cursor
      const count=Math.max(1,Math.round(size/14.42))
      if(size<.01)return
      for(let i=0;i<count;i++){
        const width=(to-cursor)/(count-i)+(i===count-1?0:(rand()-.5)*Math.min(size*.063,3))
        const s=parcel(width)
        if(parcels.at(-1)?.colors===s.colors)s.colors=palettes[(palettes.indexOf(s.colors)+3)%palettes.length]
        if(parcels.at(-1)?.name===s.name)s.name=null
        parcels.push(s)
        cursor+=width
      }
    }
    for(const [position,width,type] of special){
      fill(position-width/2)
      parcels.push({w:width,civic:type})
      cursor=position+width/2
    }
    // Fit the southwest corner and the Újezd tram shed to party walls so
    // that neither cuts through a display window or a shopkeeper's name.
    if(key===12)fill(z-223.5)
    if(key===15) {
      fill(x-6.55)
      fill(x+9.5)
    }
    fill(length-(last?.w??0))
    if(last)parcels.push(last)
    if(key===12)parcels[0].name=null
    if(key===15) {
      const shed=parcels.at(-2)
      Object.assign(shed,{name:null,balcony:false,flag:false,style:1})
    }
    if(key===14){
      // Lower the first eave to preserve the view of the existing dome.
      const p=parcels[0]
      parcels[1].roastery=true
      Object.assign(p,{floors:1,h:p.step+5.01,rise:2.51,style:4,colors:palettes[3],
        roofColor:copper,copper:true,name:4,awning:true,balcony:false})
    }
    let offset=0,chunkWidth=0
    let mesh,detail
    for (const [i,s] of parcels.entries()){
      if(!mesh||chunkWidth+s.w>76) {
        mesh?.finish()
        mesh=batch(x,z,dx,dz)
        detail=facadeDetails(mesh,randomSequence(928047+key*653+i))
        chunkWidth=0
      }
      mesh.move(offset+s.w*.5)
      const left=i===0&&!!first,right=i===parcels.length-1&&!!last
      if(s.name!=null && !left && !right && !(key===14&&i===0))
        s.name=tenants[merchantIndex++%tenants.length]
      if(s.civic!=null)civicBuilding(mesh,detail,s.w,s.civic)
      else {
        const atStart=left||(!i&&(key===14||key===15))||(key===12&&i===1)
        const atEnd=right||(i===parcels.length-1&&key===14)||(key===12&&i===parcels.length-2)
        detail.house(s.w,s,left,right,atStart?-1:atEnd?1:0,streetId)
      }
      if(left && s.tower!==undefined) {
        cupola(mesh,-s.w/2+3.99,s.h+3.172,-3.99,4.163,s.tower)
      }else if(left && s.turret)cornerBay(mesh,s)
      offset+=s.w
      chunkWidth+=s.w
    }
    mesh.finish()
  }

  // The original 130-metre tram street is retained. Add the previously
  // invisible end elevations, adapting to the existing façades' heights.
  const original=scene.getObjectByName('Malá Strana – townhouses')
  for(const side of [-1,1])for(const direction of [-1,1]){
    const height=original?.userData.eaves?.[side+':'+direction]??15.3
    const s=parcel(12,{style:3,step:(height-5.01)/3,floors:3,colors:palettes[2],name:side<0?null:20})
    const end=batch(side*14.405,direction*65.036,direction,0)
    const details=facadeDetails(end,randomSequence(2731+side+direction*3))
    // The west exterior row begins immediately behind the south corner.
    if(side<0 && direction>0) {
      end.face(0,0,0,12,height,cream,blocks)
    } else {
      details.shopfront(12,s)
      for(let j=0;j<3;j++)details.upperFloor(12,s,j)
      for (const y of [4.34,height-.266])end.ledge(0,y,.04,12,.276,.243,cream)
    }
    end.tri([-6,height,0],[6,height,0],[0,height+4.31,0],cream,plaster)
    end.face(0,height+.617,.048,1.398,1.553,white,112)
    if(side>0) {
      // The short setback where the traditional narrow street widens.
      const xx=direction*6.539
      const edge=direction*7.071
      for (let j=0;j<4;j++)end.face(xx,j*height/4,0,1.102,height/4,cream,quoin)
      end.side(edge,0,3.492,3.514,4.442,cream,blocks)
      end.side(edge-direction*.015,.028,3.5,3.514,.578,'#968674',stone)
      end.side(edge-direction*.033,.893,2.831,2.041,2.567,'#755742',wood)
      end.side(edge-direction*.063,.953,2.771,1.931,2.427,white,direction<0?theatrePoster:concertPoster,direction<0)
      const sx=edge-direction*.027
      const ends=direction<0?[2.67,.96]:[.96,2.67]
      const [u,v]=ends
      end.quad([sx,3.653,u],[sx,3.653,v],[sx,4.212,v],[sx,4.212,u],
        white,direction<0?northStreet:southStreet)
      for(let j=0;j<2;j++){
        const y=4.442+3.374*j
        end.side(edge,y,3.493,3.514,3.375,'#e6bb96',plaster)
        end.side(edge-direction*.107,y+.505,2.79,1.977,2.491,white,18+j)
        end.side(edge-direction*.122,y+.416,2.93,2.258,.105,cream)
        end.side(edge-direction*.025,y+.029,3.514,3.51,.138,cream)
      }
    }
    end.finish()
  }

  // Northwest, northeast and southwest blocks. The fourth block is a park.
  const a=corner(6,1,{name:18,awning:true,floors:3})
  const b=corner(4,4,{tower:2,floors:4,flag:true,name:9})
  row(96.5,-68.5,21.5,-68.5,a,null,[],1)
  row(96.5,68.5,96.5,-68.5,b,a,[],2)
  row(21.5,68.5,96.5,68.5,null,b,[],3)
  const c=corner(2,3,{name:6,awning:true,floors:3,turret:true})
  const d=corner(8,5,{name:7,floors:4,tower:1})
  const e=corner(1,0,{name:17,floors:3})
  const f=corner(9,2,{name:19,awning:true,floors:4,tower:0})
  row(202.5,-68.5,115.5,-68.5,d,c,[],4)
  row(115.5,-68.5,115.5,68.5,c,e,[],5)
  row(115.5,68.5,202.5,68.5,e,f,[],6)
  row(202.5,68.5,202.5,-68.5,f,d,[[68.5,33.8,0]],7)

  const g=corner(5,2,{name:8,floors:3,tower:1})
  const h=corner(0,0,{name:12,floors:4,turret:true})
  const i=corner(11,4,{name:15,floors:3,turret:true})
  const j=corner(3,5,{name:4,floors:3,awning:true,tower:2})
  row(96.5,87.5,9.5,87.5,h,g,[],8)
  row(9.5,87.5,9.5,204.5,g,i,[],9)
  row(9.5,204.5,96.5,204.5,i,j,[],10)
  row(96.5,204.5,96.5,87.5,j,h,[[54.5,28.5,1]],11)

  // Exterior street walls. Leave the tram approach open in front of the
  // existing belfry and terminate the east end before the embankment.
  row(-9.5,230,-9.5,65,null,null,[],12)
  row(-20,-87.5,-6,-87.5,null,null,[],13)
  row(6,-87.5,219,-87.5,null,null,[[100,36.194,2]],14)
  row(219,223.5,-20,223.5,null,null,[[113,36.513,5]],15)
  // Western return at the end of Mostecká. It meets both end elevations
  // beyond the playable pavement, leaving the full road width available.
  row(-20.06,-64.962,-20.06,-87.5,null,null,[],16)
  for(const north of [true,false]){
    const portal=batch(0,north?-92:221.3,north?1:-1,0)
    tramGateway(portal,north)
    portal.finish()
  }
  scene.add(group)
  return districtLight(material,reflections.map,columns,rows)
}
