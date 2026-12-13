import * as T from 'three'

const iron='#382f2a'
const brass='#bb8c52'
const ochre='#e0b471'
const chalk='#ffe4a8'
const shadow='#4c2b21'
const tau=2*Math.PI

function circle(c,x,y,r){
  c.beginPath()
  c.arc(x,y,r,0,tau)
  c.fill()
}

// Shopkeepers use small gold-leaf emblems to advertise to approaching
// traffic. All paths are in the same 256-square sign painter's scale.
function emblem(c,name,ink,gold){
  c.fillStyle=c.strokeStyle=gold
  c.lineWidth=6
  c.lineCap=c.lineJoin='round'
  const fill=d=>c.fill(new Path2D(d))
  const line=d=>c.stroke(new Path2D(d))
  if(name==='FOTOGRAFIE'){
    fill('M48 139 L48 69 84 69 97 51 149 51 162 69 204 69 204 150 48 150Z')
    c.fillRect(174,58,18,8)
    c.fillStyle=ink
    circle(c,124,111,40)
    c.fillRect(62,78,21,11)
    c.fillStyle=gold
    circle(c,124,111,33)
    c.fillStyle=ink
    circle(c,124,111,26)
    c.fillStyle=gold
    circle(c,115,101,8)
    circle(c,127,99,3)
  }else if(name==='KAVÁRNA'){
    line('M169 96 C205 72 219 128 165 130')
    fill('M64 85 H179 Q178 135 151 145 L91 145 Q68 130 64 85 M43 148 H203 L189 155 H57Z')
    c.lineWidth=4
    for(const x of [92,120,148]){
      c.save()
      c.translate(x,0)
      line('M0 75 C19 54 -11 64 2 43')
      c.restore()
    }
    c.fillStyle=ink
    fill('M72 91 Q88 131 103 138 Q75 133 72 91')
  }else if(name==='CUKRÁRNA'){
    fill('M48 113 Q52 99 68 99 Q58 88 77 80 Q113 61 174 93 L205 113Z M48 118 H205 V149 H48Z M40 153 H216 L200 158 H56Z')
    circle(c,125,74,16)
    c.lineWidth=4
    line('M125 68 Q127 46 150 41')
    c.fillStyle=ink
    c.fillRect(53,130,148,5)
    for(const x of [61,82,103,124,145,166,187])circle(c,x,121,4)
  }else if(name==='KNIHY'||name==='ANTIKVARIÁT'){
    for(let i=0;i<2;i++){
      c.save()
      c.translate(128,0)
      if(i)c.scale(-1,1)
      fill('M-3 146 Q-24 132 -72 133 L-72 60 Q-30 58 -3 73Z')
      line('M-82 74 L-82 145 Q-34 143 -1 156')
      c.lineWidth=3
      c.strokeStyle=ink
      for(const y of [81,94,107,120])line('M-60 '+y+' q24 0 42 7')
      c.restore()
    }
  }else if(name==='PEKAŘSTVÍ'){
    fill('M41 128 Q41 76 129 76 Q215 76 215 128 Q209 153 126 152 Q42 153 41 128')
    c.fillStyle=ink
    for(const x of [74,108,142,176]){
      c.save()
      c.translate(x,0)
      fill('M-9 85 Q4 83 11 123 Q-11 110 -9 85')
      c.restore()
    }
    c.lineWidth=4
    for(const x of [103,126,150]){
      c.save()
      c.translate(x,0)
      line('M0 64 C15 45 -11 55 2 37')
      c.restore()
    }
  }else if(name==='LÉKÁRNA'){
    fill('M103 39 H153 V76 H193 V126 H153 V165 H103 V126 H63 V76 H103Z')
    c.strokeStyle=ink
    c.lineWidth=5
    line('M128 145 L128 94 M106 138 L150 138 M92 94 Q128 123 164 94 H92 M133 86 C172 67 95 35 116 71 C122 83 129 70 132 79')
  }else if(name==='VINÁRNA'){
    c.save()
    c.translate(-18,0)
    line('M130 81 C122 27 188 38 166 62 Q153 74 152 51')
    fill('M129 75 Q100 28 62 52 Q61 80 129 75 M130 75 Q155 46 192 74 Q182 99 130 75')
    for(let i=0;i<4;i++)for(let j=0;j<4-i;j++)circle(c,97+i*10+j*21,88+i*20,10)
    c.restore()
  }else{
    c.save()
    c.translate(128,99)
    c.rotate(-.64)
    circle(c,-43,0,31)
    c.fillRect(-21,-7,91,14)
    c.fillRect(42,0,9,24)
    c.fillRect(60,0,10,32)
    c.fillStyle=ink
    circle(c,-43,0,15)
    c.restore()
  }
}

function merchantSign(c,name,paint){
  const cut=name==='VINÁRNA'||name==='KAVÁRNA'?63:29
  const path=new Path2D()
  path.roundRect(3,3,250,250,cut)
  const tone=c.createLinearGradient(0,0,66,256)
  tone.addColorStop(0,paint)
  tone.addColorStop(1,'#241c18')
  c.fillStyle=tone
  c.fill(path)
  c.strokeStyle='#bd914e'
  c.lineWidth=6
  c.stroke(path)
  const edge=new Path2D()
  edge.roundRect(14,14,228,228,cut-10)
  c.strokeStyle=chalk
  c.lineWidth=2
  c.stroke(edge)
  c.textAlign='center'
  c.font='bold 30px Georgia, serif'
  c.fillStyle=chalk
  const word=name==='FOTOGRAFIE'?'F O T O':name
  c.fillText(word,128,203,180)
  for(const x of [39,217])circle(c,x,36,3)
  emblem(c,name,paint,chalk)
}

function smallPlate(c,ink,number){
  const {width:w,height:h}=c.canvas
  c.fillStyle='#522d23'
  c.fillRect(0,0,w,h)
  const shade=c.createLinearGradient(0,0,w,h)
  shade.addColorStop(0,ink)
  shade.addColorStop(.47,ink)
  shade.addColorStop(1,'#1c1c25')
  c.fillStyle=shade
  c.fillRect(3,3,w-6,h-6)
  c.strokeStyle=c.fillStyle='#f9eddb'
  c.lineWidth=2
  c.strokeRect(7,7,w-14,h-14)
  c.textAlign='center'
  c.font='bold 74px Georgia, serif'
  c.fillText(number,w/2,h*.718,w-31)
  c.fillStyle='#f7b371'
  for(const x of [11,w-11]){
    circle(c,x,h/2,3.8)
    c.fillStyle='#ac7944'
    circle(c,x,h/2,1.35)
    c.fillStyle='#f7b371'
  }
}

function openSign(c,paint,left){
  c.fillStyle=paint
  c.fillRect(0,0,266,114)
  c.fillStyle=c.strokeStyle='#ffdda5'
  c.lineWidth=2
  c.strokeRect(6,6,254,102)
  c.textAlign='center'
  c.font='bold 36px Georgia, serif'
  c.fillText(left?'OTEVŘENO':'09 – 18',133,64,218)
  c.font='17px Georgia, serif'
  c.fillText(left?'✦    P R A H A    ✦':'PO – SO',133,92)
}

function valance(c,name,timber,back){
  const {width:w,height:h}=c.canvas
  c.beginPath()
  c.moveTo(0,0)
  c.lineTo(0,h-19)
  for(let i=0;i<12;i++){
    const pitch=w/12
    c.quadraticCurveTo(pitch*(i+.5),h+9,pitch*(i+1),h-19)
  }
  c.lineTo(w,0)
  c.closePath()
  c.fillStyle=back?'#ae9b7d':'#fae1b5'
  c.fill()
  c.lineWidth=3
  c.strokeStyle=back?'#826345':timber
  c.stroke()
  c.clip()
  for(let i=0;i<12;i++){
    const x=i*w/12,pitch=w/12
    const stripe=c.createLinearGradient(x,0,x+pitch,0)
    stripe.addColorStop(0,'#1e120d3b')
    stripe.addColorStop(.17,'#69532711')
    stripe.addColorStop(.82,'#e1bd7814')
    stripe.addColorStop(1,'#32160830')
    c.fillStyle=stripe
    c.fillRect(x,0,pitch,h)
  }
  if(back)return
  c.fillStyle=timber
  c.fillRect(0,6,w,2)
  c.textAlign='center'
  c.font='bold 34px Georgia,serif'
  c.fillText([...name].join(' '),w*.5,h*.65,w*.65)
  for(const d of [-1,1])c.fillText('✦',w*(.5+.392*d),h*.66)
}

function fabric(canvas){
  const ctx=canvas(64,160)
  const g=ctx.createLinearGradient(0,0,64,0)
  for(const [t,col] of [[0,'#8e7757'],[.047,'#fff7e2'],[.62,'#fbedd9'],[.97,'#e2d4bf'],[1,'#826449']])
    g.addColorStop(t,col)
  ctx.fillStyle=g
  ctx.fillRect(0,0,64,160)
  for(let y=0;y<160;y+=3){
    ctx.fillStyle=y%2?'#4331240d':'#3e2e1919'
    ctx.fillRect(0,y,64,1)
    ctx.fillStyle='#61411d'
    ctx.fillRect(2,y,1,1)
  }
  const map=new T.CanvasTexture(ctx.canvas)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  const material=new T.MeshLambertMaterial({side:T.DoubleSide,map})
  material.userData.shadow=true
  // Follow the sag of cloth over its curved supporting hoops, including
  // the smaller scallop between two seams.
  const geometry=new T.PlaneGeometry(1,1,2,4)
  const points=geometry.attributes.position
  for(let i=0;i<points.count;i++){
    const u=points.getX(i)+.5,v=points.getY(i)+.5
    points.setZ(i,-(.074+.015*Math.sin(u*Math.PI))*Math.sin(v*Math.PI))
  }
  geometry.computeVertexNormals()
  return {material,geometry}
}

function raisedPanel(solid,timber,x,y,width,height){
  // Stepped mouldings on the solid oak doors of the residential houses.
  const a=width/2,b=height/2
  solid.box(shadow,x,y,.011,width,height,.019)
  solid.box(timber,x,y,.033,width-.098,height-.089,.047)
  for(const d of [-1,1]){
    solid.box('#8d7259',x+d*(a-.014),y,.042,.026,height,.041)
    solid.box(d===1?'#806343':'#493220',x,y+d*(b-.015),.042,width,.03,.042)
  }
}

export function townhouseJoinery(canvas){
  const {material,geometry}=fabric(canvas)
  const figures=new Map()
  function figure(id,w,h,paint){
    if(!figures.has(id)){
      const c=canvas(w,h)
      paint(c)
      figures.set(id,c)
    }
    return figures.get(id)
  }
  function house({solid,panel,shape,box,shade,shop,timber}){
    function address(x,number,streetNo){
      for(const [n,y,w,h,ink] of [
        [number,2.58,.454,.318,'#9b251e'],[streetNo,2.264,.326,.266,'#184b78']
      ]){
        const c=figure(ink+n,Math.round(354*w),112,c=>smallPlate(c,ink,n))
        solid.box('#4e3827',x,y,.015,w,h,.03)
        panel(c,x,y,.033,w,h,0,.172)
      }
    }
    function leaf(dir,centre,width,detailed){
      if(shop){
        const color=shop==='FOTOGRAFIE'?'#173a38':timber
        const c=figure(color+dir,266,114,c=>openSign(c,color,dir<0))
        panel(c,centre,1.871,.044,.482,.207,0,.48)
        const clipY=2.156
        for(const s of [-1,1])solid.strip(ochre,centre+s*.182,1.957,centre,clipY,.043,.007)
        solid.box(brass,centre,clipY,.039,.025,.025,.014)
        if(!detailed)raisedPanel(solid,timber,centre,.656,width,.64)
      }else{
        raisedPanel(solid,timber,centre,.684,width,.659)
        raisedPanel(solid,timber,centre,1.512,width,.582)
        raisedPanel(solid,timber,centre,2.512,width,1.068)
        solid.box(ochre,centre,1.55,.071,.366,.096,.025)
        solid.box('#39251a',centre+.007,1.534,.084,.296,.035,.026)
        solid.box(brass,centre,.262,.026,width+.022,.083,.045)
        // Brass knocker against the upper recessed panel.
        solid.box(brass,centre,2.429,.071,.072,.161,.048)
        for(let i=0;i<9;i++){
          const a=i/9*tau,b=(i+1)/9*tau
          solid.strip(ochre,centre+.084*Math.sin(a),2.352+.084*Math.cos(a),
            centre+.084*Math.sin(b),2.352+.084*Math.cos(b),.105,.019)
        }
      }
      if(!detailed){
        const x=dir*.103
        const bar=shop ? .081 : .14
        for(const y of [1.207,1.454])solid.box(brass,x,y,bar-.035,.052,.054,.084)
        solid.vessel(ochre,x,1.167,bar,[[0,.022],[.298,.022]],5)
        solid.box(iron,x,1.093,.049,.043,.065,.028)
        solid.box(brass,x,1.091,.066,.015,.037,.005)
      }
    }
    function canopy(xc,w){
      const pitch=w/12,cream=shop==='KAVÁRNA'||shop==='PEKAŘSTVÍ'
      const linen=cream?'#ffe9c2':'#fff4d9'
      const stripe=cream?'#ead3ae':timber
      const x=xc-w/2
      for(let i=0;i<12;i++){
        shape(geometry,material,i%2?linen:stripe,x+pitch*(i+.5),3.058,.694,pitch+.001,1.34,1,-1.167)
      }
      for(const d of [1,-1]){
        const back=d<0
        const c=figure(shop+d,552,74,c=>valance(c,shop,timber,back))
        panel(c,xc,2.661,1.31+d*.008,w,.277,back?Math.PI:0,-1)
      }
      // Hinged arms from the wall to each end of the front roller.
      for(const d of [-1,1]){
        const end=xc+d*(w*.5-.041)
        const hinge=[end,2.717,.132],elbow=[end,2.652,.705],edge=[end,2.795,1.308]
        for(const [a,b] of [[hinge,elbow],[elbow,edge]]){
          solid.quad(iron,a,b,[b[0],b[1]+.025,b[2]],[a[0],a[1]+.025,a[2]])
          solid.quad(iron,a,b,[b[0]+.018,b[1],b[2]],[a[0]+.018,a[1],a[2]])
        }
        solid.box(brass,end,2.661,.705,.052,.041,.045)
        solid.box(brass,end,2.791,1.314,.064,.045,.053)
      }
      solid.box(iron,xc,2.793,1.301,w,.032,.041)
      shade(x,3.18,w,.73)
    }
    function plaque(x){
      box(iron,x,4.534,.719,.047,.061,1.49)
      box(iron,x,4.534,.076,.157,.486,.157)
      for(const z of [.61,1.15])solid.box(brass,x,4.381,z,.032,.271,.034)
      const sign=figure(shop,256,256,c=>merchantSign(c,shop,timber))
      // Polygon edge around the gently rounded enamel plaque.
      const cut=shop==='VINÁRNA'||shop==='KAVÁRNA' ? .229 : .108
      const outline=[]
      for(let i=0;i<4;i++)for(let k=0;k<=4;k++){
        const angle=(i+k/4)*Math.PI*.5
        const u=(i===0||i===3?1:-1)*(.473-cut)
        const v=(i<2?1:-1)*(.473-cut)
        outline.push([3.81+u+cut*Math.cos(angle),.88+v+cut*Math.sin(angle)])
      }
      for(let i=0;i<outline.length;i++){
        const a=outline[i],b=outline[(i+1)%outline.length]
        solid.quad(brass,[x-.043,...a],[x+.043,...a],[x+.043,...b],[x-.043,...b],.66,.89)
      }
      for(const d of [-1,1])panel(sign,x+d*.044,3.81,.88,.95,.95,d*Math.PI/2,.84)
    }
    function plinth(x,w){
      const section=w/3
      solid.box(timber,x,.491,.149,w-.015,.482,.047)
      for(let i=-1;i<=1;i++){
        const col=x+i*section
        solid.box('#22190f',col,.493,.176,section-.072,.346,.026)
        solid.box(timber,col,.493,.193,section-.121,.307,.029)
      }
      solid.box('#a27e4f',x,.705,.188,w,.016,.028)
      solid.box(timber,x,.212,.152,w+.116,.083,.083)
    }
    return {address,leaf,canopy,plaque,plinth}
  }
  return {house}
}
