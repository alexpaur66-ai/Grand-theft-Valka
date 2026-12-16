// Painted glazing, shop back walls and lettering for the Anděl corner.
// These are new drawings. No camera photographs or third-party marks.
const size=2048
function sheet(){
  const c=document.createElement('canvas')
  c.width=c.height=size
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
  const image=c.getImageData(0,0,size,size),data=image.data
  for(let i=0;i<data.length;i+=4){
    const value=(random()-.5)*range
    for(let k=i;k<i+3;k++)data[k]+=value
  }
  c.putImageData(image,0,0)
}

// Sky, plaster façades, tram supports and window bands reflected in a panel.
// The two rows share their skyline. The lower row carries the corner's
// original copper-gold screen print, an abstraction of a river bend.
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
  const gold=fade(c,0,0,0,1030,'#f1b94fa6','#ffa716d7','#facf74c6','#fe951e9a','#ffec9872')
  const shine=fade(c,0,0,0,1030,'#fffae5cb','#fba322c2','#f9de8d9c','#ce7c299a','#fef1d786')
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

// Neutral category lettering. Where OpenStreetMap names a tenant, only its
// category is shown. No brand names, logos or claims of an exact shop match.
// [lettering, fascia ink, accent, display type, back wall tone]
export const shops=[
  ['PEKÁRNA','#3b2a20','#e2b46a','bread','#c9a57a'],
  ['TISK · NOVINY','#1f2c3a','#d9c27c','press','#a89a86'],
  ['OPTIKA','#24303a','#9fc2c8','optics','#d7d6cf'],
  ['POTRAVINY','#21392f','#d7a35a','fruit','#c4b79c'],
  ['MÓDA','#2c2526','#cfa487','fashion','#bba596'],
  ['DROGERIE','#203445','#e6eef0','bottles','#e1e3df'],
  ['RESTAURACE','#3a2420','#d9a05a','dining','#a3684a'],
  ['OBCHOD','#2a2f31','#c9b38a','generic','#b9ad98'],
  ['PRODEJNA','#30292f','#c8a0a8','shoes','#c3b4aa'],
  ['BANKA','#1d2b33','#b8c7cf','counter','#c9c6bd'],
  ['OBCHOD','#332b22','#c69a62','homeware','#b49c80'],
  ['PRODEJNA','#262d2a','#a9bea6','fashion','#a9b3a7']
]

const product=['#926844','#716788','#cfc0ac','#a55b3d','#828e80','#bea550','#af634e','#476273','#d8d2c4','#5d7f8e']
// A flat elevation of the back wall, about 118 px per metre. The geometry
// supplies the real side walls, ceiling and floor; the left 20 px hold a
// plain wall tone that those surfaces sample.
function interior(c,rnd,[,deep,warm,type,wall]){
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
    rect(c,W+20,40,220,140,'#7b3d2b')
    c.strokeStyle='#e2b46a';c.lineWidth=4
    c.beginPath();c.moveTo(W+40,160);c.bezierCurveTo(W+90,40,W+160,200,W+220,60);c.stroke()
    rect(c,280,60,200,120,'#2a2422')
    for(let i=0;i<6;i++)oval(c,300+i*32,120,9,22,pick(['#3b6d4a','#7a2f2f','#d9c47a']))
    for(const x of [70,210,350]){
      rect(c,x,330,90,8,'#d9c7a8')
      rect(c,x+40,338,10,70,'#3a2a22')
      rect(c,x-16,320,12,96,'#5a3a2a');rect(c,x+94,320,12,96,'#5a3a2a')
    }
  }else if(type==='counter'){
    rect(c,W+30,50,180,200,'#3f5866')
    rect(c,W+50,70,140,6,'#b8c7cf')
    rect(c,260,50,220,200,'#d8d4ca')
    for(let i=0;i<4;i++)rect(c,280,80+i*40,170,14,'#b9b4a8')
    counter(W+20,500,'#5d6b72')
    for(const x of [140,300,440])rect(c,x,300,60,12,'#c9d4d8')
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
  const x=index%4*512,y=Math.floor(index/4)*432
  return part?[(x+5)/size,1-(y+300)/size,(x+15)/size,1-(y+40)/size]
    :[(x+26)/size,1-(y+429)/size,(x+509)/size,1-(y+3)/size]
}
// Pixel insets protect the edges of the individual drugstore panels.
export const drugstoreUV=(index,part)=>{
  const [l,t,r,b]=[[34,3,259,429],[270,3,401,429],[413,20,507,198],[413,228,507,406]][part]
  const x=index%4*512,y=Math.floor(index/4)*432
  return [(x+l)/size,1-(y+b)/size,(x+r)/size,1-(y+t)/size]
}
export const labelUV=index=>{
  const x=index%4*512,y=1296+Math.floor(index/4)*128
  return [(x+2)/size,1-(y+124)/size,(x+2+labelWidth[index])/size,1-(y+4)/size]
}
export const titleUV=[5/size,211/size,1020/size,358/size]
export const metroUV=[1029/size,211/size,2043/size,358/size]
export const plaqueUV=i=>[(i*256+4)/size,9/size,(i*256+252)/size,192/size]
export const lineUV=[1745/size,10/size,2039/size,193/size]
export const metroLetterUV=[1540/size,8/size,1730/size,196/size]

export function stores(){
  const c=sheet()
  const rnd=randomSequence(2296)
  rect(c,0,0,size,size,'#231f18')
  shops.forEach((item,i)=>{
    const x=i%4*512,y=Math.floor(i/4)
    c.save()
    c.translate(x,y*432)
    c.beginPath()
    c.rect(0,0,512,432)
    c.clip()
    interior(c,rnd,item)
    c.restore()
    // Cut letters on a plain fascia. The sign geometry uses the measured
    // width so letters keep their drawn proportions on every bay.
    c.save()
    c.translate(x,1296+y*128)
    const [title,ink,warm]=item
    rect(c,0,0,512,128,ink)
    c.font='bold 66px "DejaVu Sans"'
    const tw=Math.min(456,Math.ceil(c.measureText(title).width))
    labelWidth[i]=tw+44
    rect(c,2,10,tw+44,4,warm)
    rect(c,2,114,tw+44,4,warm)
    c.textAlign='left'
    c.textBaseline='middle'
    c.fillStyle='#00000066'
    c.fillText(title,26,69,456)
    c.fillStyle='#fff4df'
    c.fillText(title,24,66,456)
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
