// Foundry and paper details specific to Prague 5. All maps are generated
// offline. Keep the delivery free of downloaded imagery or external fonts.
function canvas(w,h) {
  const c=document.createElement('canvas')
  c.width=w
  c.height=h
  return c.getContext('2d',{willReadFrequently:true})
}

function noise(seed) {
  return ()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296)
}

function rect(ctx,fill,x,y,w,h) {
  ctx.fillStyle=fill
  ctx.fillRect(x,y,w,h)
}

function text(ctx,s,x,y,color,font,width){
  ctx.textAlign='center'
  ctx.textBaseline='middle'
  ctx.font=font
  ctx.fillStyle=color
  ctx.fillText(s,x,y,width)
}

function stud(ctx,x,y,r) {
  for(const [color,off] of [['#340d11',.4],['#e1c4a0',-.17],['#8f8277',0]]) {
    ctx.fillStyle=color
    ctx.beginPath()
    ctx.arc(x,y+r*off,r,0,Math.PI*2)
    ctx.fill()
  }
  ctx.save()
  ctx.translate(x,y)
  ctx.rotate(x%3?.53:-.33)
  rect(ctx,'#514738',-r*.64,-r*.12,r*1.28,r*.24)
  ctx.restore()
}

export function plaque() {
  const p=canvas(768,256)
  const gradient=p.createLinearGradient(0,0,6,256)
  gradient.addColorStop(0,'#651d21')
  gradient.addColorStop(.24,'#ad3c36')
  gradient.addColorStop(.53,'#9b2b2b')
  gradient.addColorStop(1,'#611a21')
  rect(p,gradient,0,0,768,256)
  for(const [gap,w,color] of [[5,5,'#4e1318'],[12,5,'#fff1d2'],[22,2,'#ffefe0']]) {
    p.strokeStyle=color
    p.lineWidth=w
    p.strokeRect(gap,gap,768-gap*2,256-gap*2)
  }
  for(const [s,y,font] of [
    ['PRAHA 5',55,'bold 38px serif'],['RADLICKÁ',123,'bold 98px serif'],['SMÍCHOV',205,'bold 38px serif']
  ]) {
    text(p,s,385,y+2,'#57191b',font,670)
    text(p,s,384,y,'#fff5dc',font,670)
  }
  for(const x of [44,724])for(const y of [42,212])stud(p,x,y,8)
  const rnd=noise(1142)
  for(let i=0;i<5800;i++)rect(p,i%2?'#260f061b':'#f1e4c331',rnd()*768,rnd()*256,rnd()*3,1)
  return p.canvas
}

// The gables can be exposed at a corner or when two neighbours have
// different heights. The narrow attic window and paint scar sit below the
// roofline, with a damp stone plinth at the bottom of the party wall.
function plaster(p,x,y,w,h,variant) {
  const rnd=noise(56731+variant)
  p.save()
  p.translate(x,y)
  p.beginPath()
  p.rect(0,0,w,h)
  p.clip()
  p.scale(w/768,h/1024)
  const wall=p.createLinearGradient(0,0,0,1024)
  for(const [t,col] of [[0,'#816e5c'],[.11,'#ebddcc'],[.67,'#e1d4c1'],[.94,'#c7b7a3'],[1,'#544b44']])wall.addColorStop(t,col)
  rect(p,wall,0,0,768,1024)
  for(let k=0;k<2000;k++){
    const w=2+rnd()*24,h=9+rnd()*189
    const u=rnd()*768,v=rnd()*1044
    rect(p,k%2?'#fcfcf315':'#3927190c',u,v,w,h)
  }
  for(let i=0;i<3;i++){
    const x=52+rnd()*693
    rect(p,'#19130913',x,0,38+rnd()*28,869)
    rect(p,'#1913091b',x+11,0,4+rnd()*8,897)
  }
  const sill=(x,y,w,h)=>{
    rect(p,'#71594553',x-11,y-4,w+28,h+36)
    rect(p,'#eee2cb',x-10,y-10,w+20,h+20)
    rect(p,'#9d876f',x-4,y-4,w+8,h+8)
    rect(p,'#2c2723',x,y,w,h)
    rect(p,rnd()>.25?'#525a5b':'#d1945b',x+5,y+5,w-10,h-10)
    rect(p,'#201e1c62',x+5,y+15,w-10,h*.54)
    rect(p,'#e7d4be',x+w*.5-2,y+2,4,h-4)
    rect(p,'#f3d9b8',x+2,y+h*.38-2,w-4,4)
    rect(p,'#897361',x-12,y+h+10,w+25,6)
    rect(p,'#ddd1bb',x-12,y+h+7,w+25,5)
  }
  if(variant===0){
    for(let i=0;i<4;i++){
      const y=79+i*224
      sill(101,y,60,101)
      sill(574,y,62,99)
    }
    rect(p,'#25160e18',263,336,231,324)
    rect(p,'#fff5da47',267,337,222,316)
    text(p,'P R A H A',379,391,'#77503c94','bold 34px serif',201)
    text(p,'5',377,493,'#685c4d9e','bold 167px serif',151)
    rect(p,'#7f564391',295,574,166,2)
    text(p,'SMÍCHOV',378,607,'#8e391f92','bold 37px serif',203)
  }else{
    for(let i=0;i<3;i++)sill(218,160+i*245,92,141)
    for(let i=0;i<3;i++)sill(455,160+i*245,92,141)
    rect(p,'#1512101f',689,0,26,1024)
    rect(p,'#42362e',687,0,13,1024)
    rect(p,'#b4977c',689,0,5,1024)
    for(let i=0;i<8;i++)rect(p,'#563c31',684,60+117*i,19,6)
  }
  for(let i=0;i<40000;i++)rect(p,i%2?'#160a0719':'#fffbe61e',rnd()*768,rnd()*1024,1+rnd()*2,1+rnd())
  rect(p,'#6f6356',0,972,768,52)
  for(let i=0;i<12;i++){
    rect(p,i%2?'#897c6c':'#8c7c69',64*i+1,975,63,38)
    rect(p,'#15110b47',64*i+1,1014,63,4)
  }
  rect(p,'#b2a08c',0,967,768,7)
  p.restore()
}

const w=1560,h=1560
export const finishRegions={
  tile:[5,5,1024,512],
  canopy:[1040,5,120,316],
  attic:[1172,5,383,316],
  first:[6,526,768,1024],
  second:[784,526,768,1024]
}

export function makeFinishes(roof,cloth){
  const c=canvas(w,h)
  rect(c,'#b58158',0,0,w,h)
  const [x,y]=finishRegions.tile
  c.drawImage(roof,x,y,512,512)
  c.drawImage(roof,x+512,y,512,512)
  c.drawImage(cloth,...finishRegions.canopy)
  const [u,v,a,b]=finishRegions.attic
  rect(c,'#decbb5',u,v,a,b)
  for(let i=0;i<3;i++){
    const x=u+142+39*i, dy=i===1?10:29
    rect(c,'#a89170',x-5,v+105+dy,33,133-dy)
    rect(c,'#f2dfc5',x-4,v+102+dy,31,127-dy)
    rect(c,'#38332d',x,v+106+dy,22,121-dy)
    for(let j=0;j<7;j++)rect(c,'#847365',x,v+111+dy+j*12,22,3)
  }
  plaster(c,...finishRegions.first,0)
  plaster(c,...finishRegions.second,1)
  for(const [x,y,width,height] of Object.values(finishRegions)){
    for(const dir of [0,1]){
      const u=x+dir*width,v=y+dir*height
      c.drawImage(c.canvas,x,v-dir,width,1,x,v-(1-dir)*4,width,4)
      c.drawImage(c.canvas,u-dir,y,1,height,u-(1-dir)*4,y,4,height)
    }
  }
  return c.canvas
}

export function finishUV(tile,u,v){
  const [x,y,width,height]=finishRegions[tile]
  return [(x+u*width)/w,1-(y+(1-v)*height)/h]
}

// Extract a neutral varnish value from the original fine-grained scan. UV
// scale follows each timber rail's long side instead of stretching with it.
export async function lacquer(source) {
  const image=new Image()
  image.src=source
  await image.decode()
  const ctx=canvas(768,768)
  ctx.drawImage(image,0,0,768,768)
  const pixels=ctx.getImageData(0,0,768,768)
  const data=pixels.data
  for(let i=0;i<data.length;i+=4){
    const value=Math.min(255,131+data[i]*.85)
    data[i]=value
    data[i+1]=value*.98
    data[i+2]=value*.96
  }
  const tile=pixelsToCanvas(pixels)
  ctx.scale(.5,.5)
  for(let i=0;i<2;i++)for(let j=0;j<2;j++){
    ctx.save()
    ctx.translate(1536*i,1536*j)
    ctx.scale(1-2*i,1-2*j)
    ctx.drawImage(tile,0,0)
    ctx.restore()
  }
  return ctx.canvas
}

function pixelsToCanvas(pixels){
  const c=canvas(pixels.width,pixels.height)
  c.putImageData(pixels,0,0)
  return c.canvas
}
