// Lettering, cast medallions and fixtures for the four municipal entrances.
// The chart reuses the outgoing ornament slots on the district sheet.
const title=260,seal=264,office=268,box=269,soffit=270,bracket=271,stamp=272
const names=['H O T E L   O R I O N','P O Š T A','D I V A D L O','T R Ž N I C E']
const enamels=['#172c41','#263f43','#702926','#25463d']
const brass='#c08c46',light='#ffe9a5',copper='#835731',dark='#402b23'
const white='#ffffff',tau=Math.PI*2

export function civicSeal(type){
  return seal+(type===5?3:type)
}

export function civicLight(id){
  if(id===soffit)return 236
  if(id>=title&&id<title+4)return 166
  if(id>=seal&&id<seal+4)return 91
  return 0
}

export function civicCharts(p,bounds){
  const W=p.canvas.width,H=p.canvas.height
  const solid=(c,x,y,w,h)=>{p.fillStyle=c;p.fillRect(x,y,w,h)}
  function grad(x,y,w,h,a,b,across=false){
    const g=p.createLinearGradient(x,y,x+(across?w:0),y+(across?0:h))
    g.addColorStop(0,a)
    g.addColorStop(1,b)
    solid(g,x,y,w,h)
  }
  function oval(c,x,y,w,h=w,angle=0){
    p.fillStyle=c
    p.beginPath()
    p.ellipse(x,y,w,h,angle,0,tau)
    p.fill()
  }
  function word(c,s,x,y,size,w,font='Georgia'){
    p.font='bold '+size+'px '+font+',serif'
    p.fillStyle=c
    p.textAlign='center'
    p.textBaseline='middle'
    p.fillText(s,x,y,w)
  }
  function path(c,w,...points){
    p.strokeStyle=c
    p.lineWidth=w
    p.beginPath()
    p.moveTo(points[0],points[1])
    for(let i=2;i<points.length;i+=2)p.lineTo(points[i],points[i+1])
    p.stroke()
  }
  function chart(id,x,y,w,h,draw){
    y+=2560
    p.save()
    p.translate(x,y)
    p.beginPath()
    p.rect(0,0,w,h)
    p.clip()
    draw()
    p.restore()
    bounds[id]=[(x+2)/W,1-(y+h-2)/H,(w-4)/W,(h-4)/H]
  }
  for(let i=0;i<4;i++){
    const hue=enamels[i]
    chart(title+i,512,i*64,512,64,()=>{
      solid(copper,0,0,512,64)
      grad(4,4,504,56,'#ffd291',brass)
      grad(7,6,498,52,hue,'#131414')
      word('#100d0d',names[i],258,36,43,429)
      word(copper,names[i],256,34,43,429)
      word(light,names[i],256,32,43,429)
      for(const x of [22,490]){
        oval(copper,x,32,7)
        oval(light,x,30,4.5)
        solid(hue,x-3,31,6,1.4)
      }
    })
    chart(seal+i,1024+i%2*128,Math.floor(i/2)*128,128,128,()=>{
      oval(copper,64,64,61)
      oval(light,64,62,59)
      oval('#784c2c',64,63,56)
      oval(brass,64,64,54)
      oval(hue,64,64,49)
      for(let j=0;j<24;j++)oval('#d1ae65',64+45*Math.sin(tau*j/24),64+45*Math.cos(tau*j/24),1.65)
      if(i===0){
        for(let k=0;k<8;k++){
          p.save()
          p.translate(64,64)
          p.rotate(k*tau/8)
          oval(brass,0,-17,4.9,k%2?11:19)
          oval(light,-1,-16,2.4,k%2?10:17)
          p.restore()
        }
        oval(light,64,64,9)
      }else if(i===1){
        // The coiled post horn is legible even on the roadside sign.
        oval(brass,57,69,20)
        oval(light,57,68,18)
        oval(hue,57,68,13.5)
        path(light,5,44,53,74,55,88,49)
        path(light,7,66,84,78,77,91,69)
        oval(brass,90,66,6.9,16.8,-.29)
        oval(light,92,64,4.2,15,-.29)
        oval('#654126',93,64,2.4,12,-.29)
        path(light,3.5,44,56,36,49,43,41)
      }else if(i===2){
        for(const d of [-1,1]){
          p.save()
          p.translate(64+14*d,64+7*d)
          p.rotate(.31*d)
          oval(d>0?brass:light,0,0,20,25.5)
          solid(d>0?brass:light,-20,-19,40,18)
          for(const m of [-1,1])oval(hue,8*m,-7,6,2.9,d*m*.37)
          path(hue,4,-10,8+d*3,0,7-d*2,10,8+d*3)
          p.restore()
        }
      }else{
        for(const d of [-1,1]){
          path(brass,2.3,64,96,64+d*15,44)
          for(let k=0;k<4;k++){
            const x=64+d*(5+k*3),y=76-k*9
            oval(light,x+d*6,y+4,7,2.8,-d*.56)
            oval(brass,x-d*4,y-1,3,7,-d*.31)
          }
          oval(light,64+d*17,39,3,8,d*.26)
        }
      }
    })
  }
  chart(office,1280,0,256,256,()=>{
    solid('#d2bb8c',0,0,256,256)
    solid('#163339',6,6,244,244)
    grad(10,10,236,236,'#f5e7c2','#d9bf8e')
    word('#864223','PRAHA 1',128,39,33,199)
    word('#25434a','M A L Á   S T R A N A',128,68,14,204)
    for(const [i,s] of ['Listovní zásilky','Balíky a poukázky','Telefon • Telegramy'].entries()){
      word('#263531',s,128,106+i*26,19,204)
    }
    for(const y of [81,184,230])solid('#81432c',24,y,208,2)
    word('#863c29','P O  –  P Á     8   –   1 8',128,208,18,200)
  })
  chart(box,1536,0,128,160,()=>{
    grad(0,0,128,160,'#bc4616','#842603',true)
    grad(4,3,120,152,'#ffab44','#ec5117')
    for(const y of [12,142])solid('#a5340a',9,y,110,4)
    solid('#772905',11,28,106,21)
    solid('#342019',14,32,100,14)
    solid('#fcd79e',13,26,102,3)
    word('#572e18','POŠTA',64,72,20,106)
    solid('#783305',25,91,78,39)
    solid('#fff3d5',27,93,74,34)
    word('#462f17','8   12   16',64,111,14,69)
  })
  chart(bracket,1536,160,128,96,()=>{
    path('#202023',6,4,7,120,7,4,90,4,7)
    for(const d of [-1,1]){
      p.beginPath()
      p.moveTo(9,85)
      p.bezierCurveTo(81,30,18+d*6,7,12,49)
      p.strokeStyle=brass
      p.lineWidth=4
      p.stroke()
    }
    oval(copper,26,38,8)
    oval(light,26,37,5)
  })
  chart(soffit,1664,0,128,256,()=>{
    grad(0,0,128,256,'#45301e','#231811',true)
    solid(brass,5,4,118,248)
    grad(7,6,114,244,'#443021','#261912')
    for(let i=-3;i<=3;i++)solid('#8b6245',64+15*i,7,1.6,241)
    for(const y of [61,195]){
      const g=p.createRadialGradient(64,y,2,64,y,54)
      g.addColorStop(0,'#fffcc9')
      g.addColorStop(.4,'#fda953a6')
      g.addColorStop(1,'#e5771900')
      solid(g,6,y-50,116,100)
      oval('#45311e',64,y,20)
      oval(brass,64,y,18)
      oval('#fffad2',64,y,14.5)
    }
  })
  chart(stamp,1792,0,256,256,()=>{
    const green='#1f5855',paper='#f6deb0'
    solid(paper,0,0,256,256)
    solid(green,8,8,240,240)
    for(let i=0;i<15;i++)for(const d of [8,248]){
      oval(paper,17+i*16,d,5)
      oval(paper,d,17+i*16,5)
    }
    solid(paper,17,17,222,222)
    solid(green,20,20,216,216)
    word(paper,'Č E S K O S L O V E N S K O',128,38,16,194)
    oval('#a65436',131,120,64)
    for(let i=0;i<9;i++){
      const x=35+i*21,y=146+13*Math.sin(i*13.6)
      solid(green,x,y,21,42)
      path(paper,2,x,y,x+11,y-14,x+21,y)
      for(let k=0;k<3;k++)solid(paper,x+1+7*k,y+4,4,9)
    }
    for(const x of [77,153]){
      solid(paper,x,91,23,87)
      oval(green,x+11,91,12,19)
      path(paper,4,x+11,53,x+11,90)
      for(const off of [3,11,17])solid(green,x+off,117,3,24)
    }
    solid(green,24,171,208,29)
    for(let k=0;k<3;k++)solid(paper,32,177+k*6,192,2)
    word(paper,'P R A H A',103,213,24,118)
    word(paper,'1 Kčs',196,213,20,52)
  })
}

export function hallEntrance(batch,x,z,w,h,hotel){
  const {face,ledge}=batch
  const frame=hotel?'#a0713b':'#44291e'
  for(const d of [-1,1]){
    const center=x+d*w*.066
    face(center,1.061,z+.019,.06,.519,frame)
    for(const y of [1.107,1.5])ledge(center,y,z+.018,.053,.051,.093,brass)
    ledge(center,1.106,z+.101,.029,.434,.043,light)
    ledge(x+d*w*.476,.16,z,w*.041,h,.095,frame)
  }
  ledge(x,.169,z+.022,w,.081,.095,brass)
  face(x,.245,z+.014,.033,h-.065,frame)
  ledge(x,.14+h,z-.021,w+.131,.103,.162,frame)
}

export function portico(batch,type,ground,centre,bay){
  const {face,ledge,side,quad}=batch
  const i=type===5?3:type
  const hotel=i===0
  const w=hotel?bay*3.13:centre+.28
  const z=hotel?2.335:2.234
  const y=hotel?3.583:ground-1.084
  const h=hotel ? .827 : .702
  const letters=Math.min(w*.66,hotel?7.35:6.27)
  if(!hotel){
    ledge(0,y,z-.491,w,h,.471,enamels[i])
    for(const d of [-1,1])side(d*w/2,y,z-.493,z-1.193,.467,enamels[i])
    face(0,y,.7,w,.443,dark)
  }
  face(0,y+.019,z,letters,h-.05,white,title+i)
  for(const Y of [y-.018,y+h-.028])ledge(0,Y,z-.051,w+.122,.055,.099,brass,undefined,false)
  for(const d of [-1,1]){
    const sideWidth=(w-letters)*.5
    const x=d*(letters*.5+sideWidth*.5)
    face(x,y+.058,z,.96*h,.89*h,white,seal+i)
    for(const span of [-1,1]){
      face(x+span*(.21*h+sideWidth*.25),y+.47*h,z,sideWidth*.49-.526*h,.029,brass)
    }
    side(d*(w*.5-.145),y-.862,z-.151,1.986,.905,white,bracket)
  }
  const lamps=Math.round(w/1.607)
  const bottom=y-.017
  for(let k=0;k<lamps;k++){
    const x=w*(k/lamps-.5),X=x+w/lamps
    quad([x,bottom,.7],[X,bottom,.7],[X,bottom,z-.102],[x,bottom,z-.102],white,soffit)
  }
  if(type!==1)return
  for(const d of [-1,1]){
    const x=d*bay*.5
    ledge(x,1.094,.883,.551,.713,.292,'#aa411b')
    face(x,1.095,1.18,.547,.705,white,box)
    ledge(x,1.809,.861,.578,.068,.361,'#753110')
    ledge(x,1.649,1.19,.484,.035,.11,'#793017')
    const px=d*(bay*2)
    ledge(px,.761,.305,1.735,2.347,.11,'#784721')
    face(px,.81,.421,1.64,2.249,white,d<0?office:stamp)
  }
}
