// Potter's ridge caps, slate dormers and mitred brick flues. Reuse a tile
// already reserved for the thin frieze, leaving the glass UV grid intact.
const brick=166,zinc=167
const lead='#50606a',patina='#598578',gutter='#3a4648',terracotta='#af5943'

function dye(p,x,y,w,h,a,b,across=false){
  const g=p.createLinearGradient(x,y,x+(across?w:0),y+(across?0:h))
  g.addColorStop(0,a)
  g.addColorStop(1,b)
  p.fillStyle=g
  p.fillRect(x,y,w,h)
}

export function pantiles(p,rand){
  const w=256/22,h=256/19
  p.fillStyle='#78645c'
  p.fillRect(0,0,256,256)
  for(let i=0;i<22;i++)for(let j=0;j<19;j++){
    const x=i*w,y=j*h,r=rand()
    p.fillStyle=r<.11?'#c6b6a9':r<.36?'#d9c8b5':r<.54?'#e3d6ca':'#f5eee6'
    p.fillRect(x,y,w-.48,h-.74)
    dye(p,x,y,w*.64,h-.78,'#41211973','#89716400',true)
    dye(p,x,y,w,h*.5,'#37190e5d','#37190e00')
    p.fillStyle='#fff2dc91'
    p.fillRect(x+w*.64,y+1,w*.144,h-2)
    if(rand()<.14){
      p.fillStyle='#553d2f42'
      p.fillRect(x+rand()*5,y+rand()*7,2.1,3.8)
    }
  }
  for(let i=0;i<30;i++)dye(p,rand()*249,rand()*228,rand()*8,rand()*75,'#5747362a','#70554700')
  dye(p,0,222,256,34,'#40201500','#3019113f')
}

export function roofCharts(p,bounds,dentil,rand){
  const W=p.canvas.width,H=p.canvas.height
  // One 256 px tile becomes a 64 px frieze and two vertical charts.
  const x=2304,y=2048
  function place(id,left,top,w,h){
    bounds[id]=[(x+left+2)/W,1-(y+top+h-2)/H,(w-4)/W,(h-4)/H]
  }
  place(dentil,0,0,256,64)
  place(brick,0,64,152,192)
  place(zinc,152,64,104,192)
  p.save()
  p.translate(x,y+64)
  p.beginPath()
  p.rect(0,0,152,192)
  p.clip()
  p.fillStyle='#917d69'
  p.fillRect(0,0,152,192)
  for(let row=0;row<12;row++){
    for(let j=-1;j<5;j++){
      const xx=(j+(row%2)*.5)*30.4,yy=row*16
      p.fillStyle=['#d5c1b6','#eedfcf','#e4cfbb','#f4e9d8','#bea791'][Math.floor(5*rand())]
      p.fillRect(xx+.65,yy+.85,29.3,14.8)
      dye(p,xx+1,yy+1,29,9,'#593e293e','#58352500')
      p.fillStyle='#fff3de80'
      p.fillRect(xx+1.32,yy+2,28,1.23)
    }
  }
  dye(p,0,0,152,63,'#352515d6','#3b231300')
  for(let n=0;n<23;n++)dye(p,rand()*148,0,rand()*13,rand()*136,'#32241854','#46352400')
  p.restore()
  p.save()
  p.translate(x+152,y+64)
  dye(p,0,0,104,192,'#b2b4b3','#f9faf7',true)
  for(let j=0;j<10;j++){
    const x=j*10.4
    p.fillStyle='#13273166'
    p.fillRect(x,0,.91,192)
    dye(p,x+1,0,3,192,'#ffffff96','#505a5b00',true)
  }
  for(let j=0;j<78;j++)dye(p,102*rand(),48*rand(),2+6*rand(),170*rand(),'#38494033','#6c736100')
  p.restore()
}

export function rooftop(batch){
  const {face,side,quad,tri,ring}=batch
  function ridge(x1,x2,y,z,hue){
    quad([x1,y-.083,z+.182],[x2,y-.083,z+.182],[x2,y+.117,z],[x1,y+.117,z],hue,zinc,.64,.64,1,1)
    quad([x1,y+.117,z],[x2,y+.117,z],[x2,y-.011,z-.174],[x1,y-.011,z-.174],hue,zinc)
  }
  function dormer(x,y,fall,s,i){
    const [paint,trim]=s.colors
    const kind=s.style%2?2:(Math.round(s.w*8)+s.style)%3
    const w=kind===0?1.594:1.387
    const h=kind===0?1.24:1.39
    const a=x-w*.5,b=x+w*.5,t=y+h,z=-.62
    const back=z-h/fall
    const metal=kind===1?patina:s.copper?gutter:lead
    // Two triangular cheeks sit on the pitch, instead of cutting the
    // window frame off where a steeper roof meets the base of the dormer.
    for(const xx of [a,b]){
      tri([xx,y,z],[xx,t,z],[xx,t,back],metal,zinc)
    }
    face(x,y,z,w,h,kind===2?paint:trim,undefined,.52,1)
    face(x,y+.109,z+.016,w-.31,h-.212,'#fff',s.style*6+(i%2))
    face(x,y+.037,z+.057,w-.136,.078,metal)
    if(kind===0){
      quad([a-.112,t,z+.11],[b+.112,t,z+.11],[b+.116,t+.19,back-.38],[a-.116,t+.19,back-.38],metal,zinc)
      face(x,t-.09,z+.109,w+.224,.102,metal)
      for(const xx of [a,b]){
        tri([xx,t-.01,z],[xx,t+.198,back-.38],[xx,t-.01,back-.38],metal)
      }
      return
    }
    const peak=t+.471
    const rear=back-.471/fall
    tri([a,t,z],[b,t,z],[x,peak,z],paint)
    tri([a+.15,t+.046,z+.017],[b-.15,t+.046,z+.017],[x,peak-.104,z+.017],metal)
    for(const d of [-1,1]){
      const end=x+d*(w*.5+.093)
      quad([end,t-.035,z+.102],[x,peak+.061,z+.102],[x,peak+.061,rear-.127],[end,t-.035,back-.112],metal,zinc)
      quad([end,t-.103,z+.103],[x,peak-.017,z+.103],[x,peak+.062,z+.103],[end,t-.034,z+.103],trim)
    }
  }
  function stack(x,y,z,s,dir){
    const mode=(Math.round(s.w*12)+s.style+(dir>0?1:4))%6
    const w=[.84,.721,1.13,.94,.732,1.27][mode],d=.791+.041*mode
    const front=z+d*.5,back=z-d*.5
    const bare=mode===1||mode===4
    const hue=bare?terracotta:mode===3?'#d9ba97':s.colors[1]
    const height=2.27
    for(const zz of [front,back])face(x,y-height,zz,w,height,hue,brick,.63,.99)
    for(const sign of [-1,1])side(x+sign*w*.5,y-height,front,d,height,hue,brick)
    const a=x-w*.5-.085,b=x+w*.5+.085
    const n=y+.158
    for(const xx of [a,b])side(xx,y,front+.093,d+.186,.158,lead)
    for(const zz of [front+.093,back-.093])face(x,y,zz,w+.17,.159,lead)
    quad([a,n,front+.093],[b,n,front+.093],[b,n,back-.093],[a,n,back-.093],lead)
    if(mode===0||mode===3){
      for(const xx of [x-.171,x+.171]){
        face(xx,y-.373,front+.014,.211,.215,'#2b2521')
        face(xx,y-.355,front+.017,.214,.026,lead)
      }
    }else{
      const count=mode===1?1:mode===5?3:2
      for(let i=0;i<count;i++){
        const center=x+(i-(count-1)/2)*.341
        const top=n+.254+(i%2)*.137+(bare ? .122 : 0)
        const pot=bare?'#594f49':'#984d34'
        ring(center,z,n,.132,top,.111,pot,6)
        ring(center,z,top,.143,top+.066,.128,pot,6)
        quad([center-.09,top+.064,z+.09],[center+.09,top+.064,z+.09],
          [center+.09,top+.064,z-.09],[center-.09,top+.064,z-.09],'#221a15')
      }
    }
    // A small number of period television aerials punctuate the skyline.
    if(dir>0&&Math.round(s.w*9)%8===0){
      const px=x+w*.5+.089
      face(px,y-.7,z,.033,2.805,gutter)
      side(px,y-.7,z+.016,.033,2.805,gutter)
      for(let k=0;k<4;k++){
        face(px,y+1.33+k*.215,z+.02,1.454-k*.223,.033,gutter)
      }
    }
  }
  return {ridge,dormer,stack}
}
