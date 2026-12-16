// Painted glazing, shop interiors and lettering for the Anděl corner.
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

export const shops=[
  ['PEKÁRNA','#563522','#e4aa59','bread'],
  ['KÁVA','#293d3d','#ab7751','coffee'],
  ['NOVINY   •   TABÁK','#6d2529','#eac779','books'],
  ['KVĚTINY','#3b4839','#c47a61','flowers'],
  ['MÓDA','#452e2c','#ab8877','fashion'],
  ['POTRAVINY','#28483e','#db9d5a','fruit'],
  ['KNIHKUPECTVÍ','#173644','#b29170','books'],
  ['OPTIKA','#344656','#7299a0','optics'],
  ['BISTRO','#954e31','#d4a759','coffee'],
  ['ATELIÉR','#4b4d43','#ab8563','fashion'],
  ['CUKRÁRNA','#694549','#cc966e','bread'],
  ['PAPÍRNICTVÍ','#3c4248','#987a60','books']
]

const product=['#926844','#716788','#cfc0ac','#a55b3d','#828e80','#bea550','#af634e','#476273']
function interior(c,rnd,[title,deep,warm,type]){
  const pick=q=>q[Math.floor(rnd()*q.length)]
  const stock=()=>pick(product)
  rect(c,0,0,512,432,fade(c,0,0,0,432,'#292928',deep,warm,'#523826','#242223'))
  // Receding ceiling beams, pendant lights and lit cases.
  for(let j=0;j<14;j++){
    const x=j*44
    c.strokeStyle='#d5bc8e3a'
    c.lineWidth=4
    c.beginPath()
    c.moveTo(x,0)
    c.lineTo(x*.62+100,104)
    c.stroke()
  }
  rect(c,0,94,512,7,'#231d18')
  rect(c,0,100,512,4,'#ffdeb2')
  rect(c,26,111,460,196,'#2c2521')
  for(let j=0;j<5;j++)rect(c,27+j*113,111,8,198,'#6d4730')
  for(let row=0;row<4;row++){
    const y=160+row*46
    rect(c,26,y,460,5,'#47342a')
    rect(c,26,y-3,460,3,'#e7b776')
    for(let x=38;x<460;x+=12){
      const h=12+rnd()*22
      if(type==='fashion')continue
      if(type==='bread'||type==='fruit'){
        const tone=type==='bread'?pick(['#c4762b','#ddaf5e','#f2ca8b']):pick(['#ac4643','#c76e22','#afae4b'])
        oval(c,x+3,y-11,9,7,tone,-.3)
        oval(c,x+2,y-14,4,2,'#ffe9b563',-.4)
      }else if(type==='optics'){
        if(x%24>12)continue
        for(const z of [-4,5])oval(c,x+z,y-9,3.8,3,'#968e71')
      }else{
        rect(c,x,y-3-h,10,h,stock())
        rect(c,x+2,y-8,6,1.8,'#eadfbf98')
        rect(c,x,y-3-h,1,h,'#ebd1b3a0')
      }
    }
  }
  if(type==='fashion'){
    rect(c,26,112,460,8,'#dca36d')
    for(let i=0;i<15;i++){
      const x=64+i*27
      oval(c,x,197,25,66,stock())
      rect(c,x-12,123,20,7,'#efd2ad')
      rect(c,x+6,172,3,68,'#edc0b078')
    }
    for(const x of [144,360]){
      oval(c,x,173,20,27,'#f4dbc3')
      rect(c,x-18,274,12,105,'#ecdaba')
      rect(c,x+5,276,12,105,'#ecdaba')
      oval(c,x,247,40,65,x===144?'#497080':'#c6a37c')
      rect(c,x-31,254,62,7,'#5b402c')
    }
  }else{
    rect(c,38,280,433,93,fade(c,0,280,0,93,'#c38d53','#573427','#3e2720'))
    for(let j=0;j<24;j++)rect(c,38+j*18,282,3,89,'#271a1878')
    rect(c,27,269,455,9,'#462e24')
    rect(c,27,266,455,4,'#ffd392')
    if(type==='flowers'){
      for(let j=0;j<75;j++){
        const x=42+rnd()*421,y=184+rnd()*75
        rect(c,x,y,3,268-y,'#506c3d')
        oval(c,x,y,15,12,pick(['#e58673','#b34639','#eab580','#b19159','#588753']))
      }
    }else if(type==='bread'||type==='fruit'){
      for(let j=0;j<5;j++){
        const x=79+j*88
        for(let i=0;i<7;i++)oval(c,x-29+j+rnd()*60,240+rnd()*14,8,27,stock(),rnd())
        rect(c,x-40,246,80,23,'#965831')
        rect(c,x-40,249,80,3,'#db9247')
      }
    }else{
      rect(c,316,208,93,58,'#292d2e')
      rect(c,321,214,77,18,'#848284')
      rect(c,77,194,88,68,'#ceb080')
      rect(c,80,195,82,63,'#2d3431')
      for(let i=0;i<6;i++)rect(c,87,206+i*8,22+47*rnd(),2,'#f8eaca')
    }
  }
  for(let j=0;j<3;j++){
    const x=97+j*154
    rect(c,x-1,0,3,74,'#242325')
    oval(c,x,75,27,18,'#26201f')
    c.shadowBlur=27
    c.shadowColor='#ffc466'
    oval(c,x,83,24,8,'#ffedbd')
    c.shadowBlur=0
  }
  rect(c,0,0,512,432,fade(c,0,0,0,432,'#2d383e82','#28394332','#17333821','#261f2058'))
  rect(c,0,0,512,432,fade(c,0,0,512,0,'#162024bc','#fff2c809','#25394100','#eee5d309','#162024bc'))
}

export const shopUV=index=>{
  const x=index%4*512,y=Math.floor(index/4)*432
  return [(x+3)/size,1-(y+429)/size,(x+509)/size,1-(y+3)/size]
}
export const labelUV=index=>{
  const x=index%4*512,y=1296+Math.floor(index/4)*128
  return [(x+4)/size,1-(y+124)/size,(x+508)/size,1-(y+4)/size]
}
export const titleUV=[5/size,211/size,1020/size,358/size]
export const metroUV=[1029/size,211/size,2043/size,358/size]
export const plaqueUV=i=>[(i*384+4)/size,9/size,(i*384+380)/size,192/size]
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
    c.save()
    c.translate(x,1296+y*128)
    const [title,ink,warm]=item
    rect(c,0,0,512,128,ink)
    rect(c,13,14,486,100,warm)
    rect(c,15,16,482,96,ink)
    caption(c,256,66,title,437,(i%3===0?'bold 68px "DejaVu Serif"':'bold 59px "DejaVu Sans"'),'#fff2dc')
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
  for(const i of [0,1,2,3]){
    const x=i*384
    const tone=i%2===0?'#971f24':'#174574'
    rect(c,x,1844,384,204,tone)
    rect(c,x+17,1864,350,164,'#ffefdf')
    rect(c,x+23,1870,338,152,tone)
    caption(c,x+192,1953,['344','1','344','25'][i],322,'bold 139px "DejaVu Sans"','#ffefdf')
  }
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
