// Painted glazing, shop back walls and lettering for the Anděl corner.
// These are new drawings. No camera photographs or third-party marks.
const size=2048
// The AndelShops sheet is 512 px wider than it is tall. The extra strip on the
// right (x 2048 to 2560) holds the lettering for shops 12 and up, so no
// existing pixel row moves and the shader's V threshold stays where it is.
const shopWidth=2560
function sheet(width=size){
  const c=document.createElement('canvas')
  c.width=width
  c.height=size
  return c.getContext('2d')
}

export function randomSequence(seed){
  let state=seed
  return ()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)/4294967296)
}

function rect(ctx,x,y,w,h,fill){
  ctx.fillStyle=fill
  ctx.fillRect(x,y,w,h)
}

function fade(ctx,x,y,w,h,...colors){
  const g=ctx.createLinearGradient(x,y,x+w,y+h)
  colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v))
  return g
}

function oval(c,x,y,rx,ry,color,angle=0){
  c.fillStyle=color
  c.beginPath()
  c.ellipse(x,y,rx,ry,angle,0,Math.PI*2)
  c.fill()
}

function caption(c,x,y,text,width,font,color){
  c.font=font
  c.textAlign='center'
  c.textBaseline='middle'
  c.fillStyle=color
  c.fillText(text,x,y,width)
}

function speckle(c,seed,range){
  const random=randomSequence(seed)
  const image=c.getImageData(0,0,c.canvas.width,size),data=image.data
  for(let i=0;i<data.length;i+=4){
    const value=(random()-.5)*range
    for(let k=i;k<i+3;k++)data[k]+=value
  }
  c.putImageData(image,0,0)
}

// Sky, plaster façades, tram supports and window bands reflected in a panel.
// The two rows share their skyline. The lower row carries the corner's
// original screen print, an abstraction of a river bend, now in faint silver.
export function glass(){
  const c=sheet()
  const rnd=randomSequence(43742)
  rect(c,0,0,size,1024,fade(c,0,0,0,1024,'#407d99','#70a9c7','#a6c8d8','#e1d3bb','#829e9d','#454f53'))
  for(let j=0;j<90;j++){
    const x=rnd()*size,y=rnd()*490,w=rnd()*230+20
    const g=c.createRadialGradient(x,y,0,x,y,w)
    g.addColorStop(0,'#fffae928')
    g.addColorStop(1,'#fffae900')
    c.save()
    c.translate(x,y)
    c.rotate(.09)
    c.scale(1,.19)
    c.translate(-x,-y)
    rect(c,x-w,y-w,2*w,2*w,g)
    c.restore()
  }
  for(let x=-32;x<size;){
    const count=Math.floor(3+rnd()*6),width=count*42
    const y=550+rnd()*155
    rect(c,x,y,width,1024-y,['#897968','#927962','#627679','#9b9082','#74949e'][Math.floor(rnd()*5)])
    const apex=y-(38+rnd()*44)
    rect(c,x+12,apex-20,13,44,'#4e585b')
    rect(c,x+9,apex-15,19,3,'#63544e')
    c.fillStyle=['#7b5545','#704c42','#524f49'][Math.floor(rnd()*3)]
    c.beginPath()
    c.moveTo(x,y)
    c.lineTo(x+width,y)
    c.lineTo(x+width*.93,apex)
    c.lineTo(x+width*.08,apex)
    c.fill()
    rect(c,x,y,width,15,'#605e58')
    rect(c,x,y,width,4,'#cab59a')
    for(let row=0;row<5;row++){
      const top=y+18+row*79
      rect(c,x,top,width,3,'#b3a896')
      rect(c,x,top+4,width,4,'#454e51')
      for(let j=0;j<count;j++){
        const wx=x+j*42+8
        rect(c,wx-3,top+14,32,55,'#978d7f')
        rect(c,wx-4,top+15,34,4,'#cdc0a6')
        rect(c,wx+1,top+21,24,44,rnd()<.16?'#d7ad6d':'#3e4c54')
        rect(c,wx+12,top+21,2,44,'#94a7ab')
        rect(c,wx,top+34,24,2,'#acaa99')
      }
    }
    x+=width
  }
  rect(c,0,300,size,724,fade(c,0,300,0,724,'#4c6b7b00','#5a8b9960','#36657583','#203538cc'))
  c.strokeStyle='#1f3a466c'
  c.lineWidth=2.7
  for(let j=0;j<2;j++){
    c.beginPath()
    c.moveTo(0,676+j*22)
    c.quadraticCurveTo(1024,922+j*22,size,752+j*22)
    c.stroke()
  }
  for(let j=0;j<38;j++)rect(c,0,20+rnd()*928,size,rnd()*2,'#d7f4ff1a')
  // A soft pass avoids competing with the real geometry in front of it.
  c.filter='blur(1.7px)'
  c.drawImage(c.canvas,0,0)
  c.filter='none'
  c.drawImage(c.canvas,0,0,size,1024,0,1024,size,1024)
  c.translate(0,1024)
  // Present day: the dated photos show cool blue-grey glass, so the print
  // is now a faint silver frit instead of the earlier copper-gold sweep.
  const gold=fade(c,0,0,0,1030,'#dfe8ec38','#c9d6dc4a','#e8eef060','#b9c7ce40','#f2f6f730')
  const shine=fade(c,0,0,0,1030,'#ffffff70','#e3ecf060','#f4f8f950','#c6d3d950','#ffffff48')
  function flow(bias,width,ink){
    c.strokeStyle=ink
    c.lineWidth=width
    c.beginPath()
    c.moveTo(385+bias*1.68,1060)
    c.bezierCurveTo(655+bias*1.6,680,1380+bias*.47,532,702+bias*1.35,-90)
    c.stroke()
  }
  flow(0,196,gold)
  for(let j=-112;j<122;j+=5)flow(j,1+rnd()*4,j%3===0?shine:gold)
  for(const a of [-181,-161,-152,143,150,197,219])flow(a,3+rnd()*9,shine)
  c.translate(0,-1024)
  speckle(c,353,7)
  return c.canvas
}

// Present-day fascias. Every shop name below is FICTIONAL, made up for the
// game; none is a real tenant, brand or logo. The category under the name
// follows the OSM tenant category where one is mapped (see
// References/andel-bays.md, "Fascias"); otherwise it is a design choice.
// [name, panel, accent, display type, back wall tone, category, lettering, mark]
export const shops=[
  ['Zrnko','#2a211b','#e9b45c','bread','#d8c6a6','PEKÁRNA · KÁVA','#fbf1df','dot'],
  ['Trafika 24','#0f5c62','#ffd166','press','#d9d4c8','NOVINY · KÁVA · JÍZDENKY','#ffffff','square'],
  ['Jasný zrak','#f3f5f5','#25a89e','optics','#eef0ee','OPTIKA','#20303a','ring'],
  ['Sýkorka','#2e6a3b','#ffd23f','fruit','#e4e0d2','POTRAVINY','#ffffff','dot'],
  ['vlna','#121212','#ff5a5f','fashion','#e8e2dc','MÓDA','#ffffff','slash'],
  ['pěna','#fbfbfb','#8a2fc0','bottles','#e1e3df','DROGERIE','#5b1f80','dot'],
  ['Pizza Patro','#7a1f1f','#f4a259','dining','#b77452','PIZZERIE · 1. PATRO','#fff3d6','ring'],
  ['Mobil Hned','#16182a','#14c3ff','phones','#e9edf0','SERVIS · PŘÍSLUŠENSTVÍ','#ffffff','square'],
  ['Krok','#f1f1ef','#ff6b00','shoes','#e6e3de','OBUV · TENISKY','#141414','slash'],
  ['Lípa banka','#0d3b2e','#9be15d','counter','#e7ece8','BANKA · BANKOMAT','#ffffff','dot'],
  ['doma','#e7e0d5','#d07f52','homeware','#efe7da','BYTOVÉ DOPLŇKY','#3b3833','square'],
  ['ULICE','#ffd84a','#141414','fashion','#e5e1da','STREETWEAR','#141414','slash'],
  // Nádražní south frontage (NadrazniRow/). Also fictional. They share the
  // back wall of shop 6 and carry their own lettering in the right-hand strip.
  ['Řízkárna','#4a2e1b','#f2c14e','dining','#c9a77c','ČESKÁ · RAKOUSKÁ KUCHYNĚ','#fff3d6','ring'],
  ['Křupka','#173a63','#ffb703','dining','#d9d2c0','KUŘE · TAKE-AWAY','#ffffff','dot'],
  ['Grilovna','#2f4a2a','#ff8c42','dining','#cdb892','BULKY · TAKE-AWAY','#fff8e8','square']
]
// Shops 0 to 11 own a back-wall tile (4 by 3 tiles of 512 by 432 px). Later
// shops borrow the tile of shop 6 and have a label cell in the right-hand strip.
const tiles=12
const borrowed=6
const tileOf=index=>index<tiles?index:borrowed
const labelOrigin=index=>index<tiles?[index%4*512,1296+Math.floor(index/4)*128]:[size,1296+(index-tiles)*128]

const product=['#926844','#716788','#cfc0ac','#a55b3d','#828e80','#bea550','#af634e','#476273','#d8d2c4','#5d7f8e']
// A flat elevation of the back wall, about 118 px per metre. The geometry
// supplies the real side walls, ceiling and floor; the left 20 px hold a
// plain wall tone that those surfaces sample.
function interior(c,rnd,[,deep,warm,type,wall]){
  // The drugstore's shelf uprights keep their dark green, whatever the fascia.
  if(type==='bottles')deep='#203445'
  const pick=q=>q[Math.floor(rnd()*q.length)]
  const stock=()=>pick(product)
  rect(c,0,0,512,432,fade(c,0,0,0,432,'#d8c39f',wall,wall,'#5e4f42'))
  rect(c,0,0,20,432,wall)
  const W=24
  // Cove light along the top of the wall and a skirting at the floor.
  rect(c,W,0,488,10,'#fff2d6')
  rect(c,W,10,488,8,'#00000030')
  rect(c,W,418,488,14,'#2c2520')
  const shelves=(x0,x1,rows,top,gap,draw)=>{
    rect(c,x0-4,top-8,x1-x0+8,rows*gap+12,'#00000022')
    for(let r=0;r<rows;r++){
      const y=top+r*gap
      for(let x=x0+4;x<x1-10;)x+=draw(x,y+gap-8)
      rect(c,x0,y+gap-8,x1-x0,6,'#efe6d6')
      rect(c,x0,y+gap-2,x1-x0,3,'#00000055')
    }
  }
  const counter=(x0,x1,tone)=>{
    rect(c,x0,318,x1-x0,100,tone)
    rect(c,x0,312,x1-x0,8,'#ece3d0')
    rect(c,x0,330,x1-x0,3,'#ffffff33')
  }
  if(type==='bread'){
    shelves(W+16,330,3,58,64,(x,y)=>{
      rect(c,x,y-28,46,28,'#8a5a32')
      for(let k=0;k<3;k++)oval(c,x+10+k*13,y-30,10,8,pick(['#c4762b','#ddaf5e','#b66a2a']),-.3)
      return 54
    })
    rect(c,360,62,120,86,'#26302c')
    for(let i=0;i<5;i++)rect(c,372,78+i*13,50+40*rnd(),3,'#eadfc6')
    counter(W+10,500,'#7a5236')
    rect(c,W+30,250,300,62,'#f6efe0a0')
    for(let i=0;i<9;i++)oval(c,W+52+i*32,292,12,9,pick(['#e3b36d','#d68e4a','#f1d9a6','#a6603a']))
  }else if(type==='press'){
    for(let r=0;r<4;r++)for(let x=W+14;x<492;x+=38){
      rect(c,x,40+r*66,32,46,stock())
      rect(c,x+4,46+r*66,24,6,'#ffffffa0')
      rect(c,x,86+r*66,32,4,'#e7dccb')
    }
    counter(300,500,'#3b4148')
    // A lit drinks fridge and a coffee machine on the counter (design).
    rect(c,404,24,96,284,'#1f2327')
    rect(c,410,30,84,272,'#dfeef3')
    for(let r=0;r<5;r++){
      rect(c,410,82+r*54,84,3,'#9fb0b6')
      for(let x=414;x<488;x+=12)rect(c,x,58+r*54,9,24,['#e94f37','#3a86ff','#ffbe0b','#2ec4b6','#f4f4f4'][(r+x)%5])
    }
    rect(c,330,262,52,50,'#2d2f33')
    rect(c,338,270,36,8,'#7fd1ae')
  }else if(type==='optics'){
    rect(c,W+16,40,460,260,'#f3f1ea')
    for(let r=0;r<6;r++){
      rect(c,W+16,70+r*40,460,3,'#c8c4b8')
      for(let x=W+34;x<470;x+=44){
        c.strokeStyle=pick(['#2c2c2c','#7b4a2a','#3d5a73','#9a8a6a'])
        c.lineWidth=3
        c.beginPath();c.ellipse(x,62+r*40,8,6,0,0,7);c.ellipse(x+19,62+r*40,8,6,0,0,7);c.stroke()
      }
    }
    rect(c,200,314,120,104,'#cfd8da')
    counter(340,500,'#e8e4dc')
  }else if(type==='fruit'){
    shelves(W+10,500,4,36,58,(x,y)=>{
      const w=10+rnd()*10,h=14+rnd()*26
      rect(c,x,y-h,w,h,stock())
      rect(c,x+2,y-h+4,w-4,3,'#ffffff70')
      return w+3
    })
    for(let i=0;i<6;i++){
      const x=W+20+i*78
      rect(c,x,318,68,96,'#8a6236')
      for(let k=0;k<10;k++)oval(c,x+8+rnd()*52,326+rnd()*20,8,7,pick(['#be4837','#e29b49','#a9a342','#e7c84a']))
    }
  }else if(type==='fashion'||type==='shoes'){
    if(type==='fashion'){
      rect(c,W+20,78,460,6,'#c9a36b')
      for(let i=0;i<17;i++){
        const x=W+36+i*27
        rect(c,x-1,84,2,10,'#c9a36b')
        rect(c,x-12,94,24,120+rnd()*40,stock())
      }
      for(const x of [130,380]){
        oval(c,x,250,16,20,'#efe2cf')
        rect(c,x-28,272,56,100,stock())
        rect(c,x-4,372,8,44,'#5b4a3a')
      }
    }else{
      shelves(W+16,496,5,30,62,(x,y)=>{
        const tone=stock()
        rect(c,x,y-14,22,14,tone);rect(c,x+24,y-14,22,14,tone)
        rect(c,x+14,y-22,8,8,tone);rect(c,x+38,y-22,8,8,tone)
        return 62
      })
      rect(c,180,330,160,88,'#5c4c44')
    }
  }else if(type==='bottles'){
    // Two runs of stock, a dimmer aisle and two botanical posters
    // share this tile. Keep the same shelf pitch in X (and RNG draws)
    // so the goods on all subsequent tiles stay put.
    rect(c,W,12,488,408,fade(c,0,12,0,408,'#284040','#50605c','#222e30'))
    const palette=['#d99b60','#e2dece','#80aea5','#bd6e61','#5f7c96','#dac577']
    shelves(W+10,500,5,120,54,(x,y)=>{
      const w=8+rnd()*8,h=16+rnd()*18
      const group=Math.floor((x-34)/60)+2*Math.round(y/54)
      const tone=palette[(group+Math.floor(rnd()*1.25))%palette.length]
      rect(c,x+2,y-h+1,w,h,'#101d2270')
      rect(c,x,y-h,w,h,tone)
      rect(c,x+w*.25,y-h-5,w*.5,5,deep)
      rect(c,x+1,y-h*.72,w-2,h*.46,'#fff3dfc0')
      rect(c,x+1,y-h,2,h,'#ffffff50')
      return w+4
    })
    for(let i=0;i<5;i++){
      const y=120+i*54
      rect(c,34,y,466,46,fade(c,0,y,0,46,'#00000080','#06141000','#06141030'))
      for(let x=45;x<484;x+=41)rect(c,x,y+47,14,4,'#a46737')
    }
    for(const x of [30,143,258,397,485])rect(c,x,95,6,320,deep)
    rect(c,34,72,224,40,'#8eb6ad')
    rect(c,34,112,224,5,'#fff7ca')
    for(let x=48;x<254;x+=12)rect(c,x,76,2,32,'#31595380')
    // A lower, more distant run of shelves seen down the central aisle.
    rect(c,266,10,140,408,'#10263299')
    rect(c,266,20,140,185,fade(c,0,20,0,185,'#142527','#40575a'))
    for(let i=0;i<4;i++)rect(c,286+9*i,65+i*38-i*i*3,98-i*18,6-i,'#d7c498')
    rect(c,266,375,140,45,'#64605a')
    for(const x of [269,392])rect(c,x,20,10,398,deep)
    // Original cosmetics illustrations. The mesh hangs these in front
    // of the shelves, far enough back to leave room for the window goods.
    for(const [top,ink,paper,accent] of [[15,'#18483c','#e4c990','#b15135'],[223,'#522535','#d3908a','#377d7c']]){
      c.save()
      c.translate(408,top)
      rect(c,0,0,104,188,ink)
      oval(c,52,68,35,35,paper)
      for(let j=0;j<5;j++){
        oval(c,25,66+j*18,7,19,accent,-.85)
        oval(c,77,66+j*18,7,19,accent,.85)
      }
      rect(c,37,77,30,58,paper)
      rect(c,37,90,30,24,ink)
      oval(c,52,102,7,7,paper)
      rect(c,44,65,16,10,ink)
      rect(c,27,148,50,2,paper)
      rect(c,36,154,32,1,paper)
      c.restore()
    }
  }else if(type==='dining'){
    // A lit menu board with pizza photos drawn as simple discs (design).
    rect(c,W+20,40,220,140,'#1c1b1a')
    for(let i=0;i<6;i++){
      const x=W+50+(i%3)*72,y=78+Math.floor(i/3)*62
      oval(c,x,y,22,22,'#e9b46a');oval(c,x,y,17,17,'#c8432f')
      for(let k=0;k<3;k++)oval(c,x-8+k*8,y-4+(k%2)*8,3,3,'#f3e3b8')
      rect(c,x+26,y-6,28,4,'#f4efe6');rect(c,x+26,y+4,18,4,'#f4a259')
    }
    rect(c,280,60,200,120,'#2a2422')
    for(let i=0;i<6;i++)oval(c,300+i*32,120,9,22,pick(['#3b6d4a','#7a2f2f','#d9c47a']))
    for(const x of [70,210,350]){
      rect(c,x,330,90,8,'#d9c7a8')
      rect(c,x+40,338,10,70,'#3a2a22')
      rect(c,x-16,320,12,96,'#5a3a2a');rect(c,x+94,320,12,96,'#5a3a2a')
    }
  }else if(type==='counter'){
    // A present-day branch: a lit screen wall, two cash machines and a
    // low advice desk. Colours are design, not a real bank's livery.
    rect(c,W+20,40,250,170,'#14201c')
    rect(c,W+28,48,234,154,fade(c,W+28,48,234,154,'#2f7d5b','#9be15d'))
    rect(c,W+50,90,150,14,'#f4f7f5')
    rect(c,W+50,116,110,8,'#f4f7f5c0')
    for(const x of [310,410]){
      rect(c,x,96,80,322,'#2b3236')
      rect(c,x+6,104,68,52,'#bfe6f2')
      rect(c,x+12,176,56,26,'#3d474c')
      rect(c,x+16,226,48,6,'#0d1012')
      rect(c,x,96,80,8,'#9be15d')
    }
    counter(W+20,280,'#d9ddd9')
    for(const x of [70,190])rect(c,x,300,60,12,'#9aa5a9')
  }else if(type==='phones'){
    // Phone accessories and a repair counter: cases on a white pegboard,
    // a lit price strip and a bench with a lamp. All design.
    rect(c,W,20,488,290,'#f4f5f4')
    for(let y=34;y<300;y+=14)for(let x=W+8;x<500;x+=14)rect(c,x,y,2,2,'#c9cdcf')
    const tones=['#14c3ff','#ff5a5f','#ffd23f','#1b1d24','#7bd389','#c9b3f2','#f0a35e','#e6e7ea']
    for(let r=0;r<4;r++)for(let k=0;k<9;k++){
      const x=W+20+k*52,y=48+r*64
      rect(c,x+14,y-8,4,10,'#8d969a')
      rect(c,x,y,32,50,'#ffffffd0')
      rect(c,x+4,y+4,24,42,tones[(r*3+k*5)%tones.length])
      rect(c,x+8,y+8,7,7,'#00000055')
    }
    rect(c,W,304,488,10,'#14c3ff')
    counter(W+10,500,'#2a2f36')
    rect(c,300,262,140,50,'#1b1d24')
    rect(c,306,268,128,38,'#5fc9f0')
    rect(c,80,276,6,36,'#8d969a');rect(c,64,270,40,8,'#f2f2f2')
  }else{
    // Plinths and lit niches with ceramics or homeware.
    for(let i=0;i<4;i++){
      const x=W+26+i*118
      rect(c,x,46,92,150,'#00000026')
      rect(c,x+4,50,84,142,type==='homeware'?'#e4d4bc':'#d9d4c8')
      for(let k=0;k<3;k++){
        const h=24+rnd()*40
        rect(c,x+12+k*26,186-h,18,h,stock())
        oval(c,x+21+k*26,186-h,9,4,'#ffffff40')
      }
      rect(c,x+6,300,80,118,'#4b4440')
      rect(c,x+6,296,80,6,'#ece3d0')
      oval(c,x+46,282,22,14,stock())
    }
  }
  // Finish 13 lights every interior texel at dusk. Keep a bright cove
  // and shelf highlights, with shadows at the skirting and partitions.
  const span=type==='bottles'?384:488
  rect(c,W,12,span,420,fade(c,0,12,0,420,'#16202584','#1724312a','#18191814','#22191643','#160f10a0'))
  rect(c,W,0,span,432,fade(c,W,0,span,0,'#09162350','#09162300','#09162300','#09162300','#09162350'))
}

// Measured lettering widths in pixels per 128 px row, for sign proportions.
export const labelWidth=[]
export const shopUV=(index,part=0)=>{
  // part 0 is the back wall, part 1 the plain wall tone for the box.
  const tile=tileOf(index)
  const x=tile%4*512,y=Math.floor(tile/4)*432
  return part?[(x+5)/shopWidth,1-(y+300)/size,(x+15)/shopWidth,1-(y+40)/size]
    :[(x+26)/shopWidth,1-(y+429)/size,(x+509)/shopWidth,1-(y+3)/size]
}
// Pixel insets protect the edges of the individual drugstore panels.
export const drugstoreUV=(index,part)=>{
  const [l,t,r,b]=[[34,3,259,429],[270,3,401,429],[413,20,507,198],[413,228,507,406]][part]
  const x=index%4*512,y=Math.floor(index/4)*432
  return [(x+l)/shopWidth,1-(y+b)/size,(x+r)/shopWidth,1-(y+t)/size]
}
export const labelUV=index=>{
  const [x,y]=labelOrigin(index)
  return [(x+2)/shopWidth,1-(y+124)/size,(x+2+labelWidth[index])/shopWidth,1-(y+4)/size]
}
export const titleUV=[5/shopWidth,211/size,1020/shopWidth,358/size]
export const metroUV=[1029/shopWidth,211/size,2043/shopWidth,358/size]
export const plaqueUV=i=>[(i*256+4)/shopWidth,9/size,(i*256+252)/shopWidth,192/size]
export const lineUV=[1745/shopWidth,10/size,2039/shopWidth,193/size]
export const metroLetterUV=[1540/shopWidth,8/size,1730/shopWidth,196/size]

export function stores(){
  const c=sheet(shopWidth)
  const rnd=randomSequence(2296)
  rect(c,0,0,shopWidth,size,'#231f18')
  shops.forEach((item,i)=>{
    if(i<tiles){
      const x=i%4*512,y=Math.floor(i/4)
      c.save()
      c.translate(x,y*432)
      c.beginPath()
      c.rect(0,0,512,432)
      c.clip()
      interior(c,rnd,item)
      c.restore()
    }
    // A lit fascia box: a simple mark, the fictional name and a small
    // category line. The sign geometry uses the measured width so the
    // lettering keeps its drawn proportions on every bay.
    c.save()
    c.translate(...labelOrigin(i))
    const [name,ground,accent,,,category,ink,mark]=item
    c.textAlign='left'
    c.textBaseline='alphabetic'
    c.font='bold 60px "DejaVu Sans"'
    const nw=Math.ceil(c.measureText(name).width)
    c.font='bold 19px "DejaVu Sans"'
    c.letterSpacing='3px'
    const cw=Math.ceil(c.measureText(category).width)
    c.letterSpacing='0px'
    const tw=Math.min(500,112+Math.max(nw,cw)+26)
    labelWidth[i]=tw
    rect(c,0,0,512,128,ground)
    // Soft top light from the box's own LEDs and a thin edge.
    rect(c,2,0,tw,128,fade(c,0,0,0,128,'#ffffff1c','#ffffff00','#00000014'))
    rect(c,2,4,tw,2,'#ffffff30')
    rect(c,2,122,tw,2,'#00000030')
    c.fillStyle=accent
    c.strokeStyle=accent
    if(mark==='dot'){
      oval(c,58,64,38,38,accent)
      c.font='bold 46px "DejaVu Sans"'
      c.textAlign='center'
      c.fillStyle=ground
      c.fillText(name[0].toUpperCase(),58,81)
    }else if(mark==='ring'){
      c.lineWidth=11
      c.beginPath();c.arc(58,64,32,0,Math.PI*2);c.stroke()
      oval(c,58,64,11,11,accent)
    }else if(mark==='square'){
      c.beginPath();c.roundRect(22,28,72,72,14);c.fill()
      c.font='bold 44px "DejaVu Sans"'
      c.textAlign='center'
      c.fillStyle=ground
      c.fillText(name[0].toUpperCase(),58,80)
    }else{
      c.beginPath();c.moveTo(30,104);c.lineTo(62,24);c.lineTo(86,24);c.lineTo(54,104);c.fill()
    }
    c.textAlign='left'
    c.font='bold 60px "DejaVu Sans"'
    c.fillStyle='#00000040'
    c.fillText(name,113,74,Math.max(40,tw-136))
    c.fillStyle=ink
    c.fillText(name,112,72,Math.max(40,tw-136))
    c.font='bold 19px "DejaVu Sans"'
    c.letterSpacing='3px'
    c.fillStyle=ink===accent?ink:accent
    c.globalAlpha=.92
    c.fillText(category,114,106,Math.max(40,tw-136))
    c.globalAlpha=1
    c.letterSpacing='0px'
    c.restore()
  })
  rect(c,0,1680,1024,160,'#152c32')
  rect(c,32,1699,959,2,'#c69844')
  rect(c,32,1823,959,2,'#c69844')
  caption(c,512,1766,'Z L A T Ý    A N D Ě L',941,'bold 92px "DejaVu Sans"','#ffd88a')
  rect(c,1024,1680,1024,160,'#191e20')
  rect(c,1031,1682,162,154,'#f2bf25')
  caption(c,1110,1769,'B',138,'bold 134px "DejaVu Sans"','#171920')
  caption(c,1489,1767,'Anděl',504,'bold 117px "DejaVu Sans"','#f5f2e6')
  caption(c,1904,1764,'E6',124,'bold 89px "DejaVu Sans"','#f5f2e6')
  // Conscription (red) and orientation (blue) numbers: 344/1, 344/25, 344/27.
  ;['344','1','344','25','344','27'].forEach((n,i)=>{
    const x=i*256
    const tone=i%2===0?'#971f24':'#174574'
    rect(c,x,1844,256,204,tone)
    rect(c,x+12,1864,232,164,'#ffefdf')
    rect(c,x+18,1870,220,152,tone)
    caption(c,x+128,1953,n,206,'bold 120px "DejaVu Sans"','#ffefdf')
  })
  rect(c,1536,1844,200,204,'#161c20')
  caption(c,1636,1955,'M',162,'bold 154px "DejaVu Sans"','#ffcf33')
  rect(c,1736,1844,312,204,'#ecdcb8')
  rect(c,1738,1851,308,46,'#283035')
  caption(c,1892,1876,'Anděl',251,'bold 28px "DejaVu Sans"','#fafaef')
  rect(c,1765,1956,255,8,'#da9a22')
  for(let i=0;i<9;i++){
    const x=1765+i*31.85
    oval(c,x,1960,i===4?12:6,i===4?12:6,'#513519')
    oval(c,x,1960,i===4?8:4,i===4?8:4,i===4?'#ef7854':'#fff6d3')
  }
  caption(c,1822,1928,'ZLIČÍN',97,'bold 18px "DejaVu Sans"','#2b302d')
  caption(c,1969,1928,'ČERNÝ MOST',121,'bold 18px "DejaVu Sans"','#2b302d')
  caption(c,1892,2005,'PRAHA   •   METRO B',272,'bold 20px "DejaVu Sans"','#494231')
  speckle(c,9294,5)
  return c.canvas
}
