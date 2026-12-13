// The townhouses reuse the same plaster casts, balcony railings and flower
// boxes in different combinations. Their profiles are solid geometry. Thin
// leaves, iron curls and the bright edges of the carving use cutout prints.
const tau=2*Math.PI
const iron='#322f2c'

function random(seed){
  return ()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
}

function ellipse(c,x,y,rx,ry,angle,color){
  c.beginPath()
  c.ellipse(x,y,rx,ry,angle,0,tau)
  c.fillStyle=color
  c.fill()
}

export function flowerBox(c,seed){
  const rand=random(8094+seed*83721)
  const leaves=['#334829','#395d2e','#577038','#849646','#5c823a','#8e993a']
  const petals=seed===3?['#aa303c','#df5263','#fe897b','#ffbd97']:
    seed===5?['#7c2933','#a9475a','#db6790','#ffaeab']:
    ['#81211a','#c32818','#f33622','#ff6248']
  // Paint from the longest hanging stems towards flowers at the top.
  function leaf(x,y,angle,size,index){
    const color=leaves[index]
    ellipse(c,x,y,size,size*.71,angle,'#192417')
    ellipse(c,x-.5,y-1,size*.97,size*.66,angle,color)
    if(size>=5)ellipse(c,x,y-2,size*.64,size*.15,angle,'#e3cf711f')
  }
  for(let i=0;i<34;i++){
    let x=25+rand()*269,y=134-rand()*29
    const fall=i<9,allot=fall?7+Math.floor(rand()*21):6+Math.floor(rand()*10)
    const vx=(x-160)*(.024+rand()*.015)

    for(let j=0;j<allot;j++){
      const sign=j%2?1:-1
      const step=fall?6.6:-3.8
      const drift=Math.sin(i+.58*j)*3
      const x0=x,y0=y
      x+=vx*Math.exp(-j*.22)+drift
      y+=step
      c.lineWidth=2
      c.strokeStyle='#373e1d'
      c.beginPath()
      c.moveTo(x0,y0)
      c.lineTo(x,y)
      c.stroke()
      const size=(1-j/(allot+4))*(10+rand()*7)
      leaf(x+sign*.82*size,y,sign*(rand()*1.4-.54),size,Math.floor(rand()*4)+(fall?0:1))
    }
  }
  for(let k=0;k<110;k++){
    const x=29+rand()*257,y=121+rand()*31
    leaf(x,y,rand()*tau,6+rand()*12,Math.floor(rand()*3))
  }
  for(let i=0;i<22;i++){
    const x=32+rand()*248,y=39+rand()*83,r=6+rand()*10
    c.lineWidth=1.6
    c.strokeStyle='#5d712c'
    c.beginPath()
    c.moveTo(x,y)
    c.lineTo(x-9+rand()*18,y+28)
    c.stroke()
    ellipse(c,x,y,r,r*.79,0,petals[0])
    for(let j=0;j<11;j++){
      const a=rand()*tau,d=rand()*r
      const px=x+d*Math.cos(a),py=y+d*Math.sin(a)-3
      const t=py<y-6?2:1
      const n=rand()*2.9+1.6
      for(let f=0;f<5;f++){
        const s=tau*f/5
        ellipse(c,px+n*Math.cos(s),py+n*Math.sin(s),n,n*.81,s,petals[t+(rand()>.79?1:0)])
      }
      if(rand()>.46)ellipse(c,px,py,n*.43,n*.43,0,'#ffb665')
    }
  }
}

function wrought(c,bays){
  const w=c.canvas.width,h=c.canvas.height,pitch=(w-6)/bays
  const glint=c.createLinearGradient(0,0,0,h)
  for(const [t,col] of [[0,'#86715a'],[.11,'#211d1a'],[.48,'#493f39'],[1,'#211c19']])glint.addColorStop(t,col)
  c.lineCap=c.lineJoin='round'
  c.lineWidth=6
  c.fillStyle=c.strokeStyle=glint
  for(const y of [2,164])c.fillRect(0,y,w,7)
  for(let i=0;i<bays;i++){
    c.save()
    c.translate(i*pitch+pitch/2+3,0)
    c.fillRect(-3,4,6,164)
    for(const dir of [-1,1]){
      c.save()
      c.scale(dir*pitch/98,1)
      c.stroke(new Path2D('M0 64 C1 37 47 53 42 23 C39 5 7 11 15 26 Q21 36 27 23 M0 127 Q14 88 35 108 Q51 129 25 134 Q12 132 21 121 M0 52 C18 86 52 49 49 84 C47 112 6 84 1 124'))
      c.lineWidth=3.5
      c.stroke(new Path2D('M0 95 Q9 82 18 93 Q21 86 25 77 Q4 79 0 68 M0 147 Q36 136 49 146 L49 160'))
      c.restore()
    }
    ellipse(c,0,83,10,14,0,'#30231b')
    ellipse(c,-1,81,6,9,0,'#ad8249')
    ellipse(c,-3,79,2,4,0,'#ebcc8d')
    for(const y of [11,154])c.fillRect(-7,y,14,6)
    c.restore()
  }
}

// A repeating shell and acanthus cast above the more ornate windows.
export function crest(c){
  c.translate(187,103)
  const path=new Path2D('M9 33 C22 -15 75 -5 72 -40 C68 -76 24 -64 36 -39 Q46 -30 53 -44 C67 -25 36 -20 17 -18 Q34 -31 21 -57 Q20 -27 13 -25 M28 33 Q44 29 69 11 Q93 -7 104 3 Q112 14 100 19 Q93 15 93 23 Q111 31 122 9 Q124 -14 89 -14 Q124 -31 173 18 Q146 -17 118 -26 Q80 -39 65 -9 Q64 0 28 33')
  for(const dir of [-1,1]){
    c.save()
    c.scale(dir,1)
    c.lineJoin='round'
    c.lineWidth=4
    for(const [y,color] of [[5,'#8e6241'],[-4,'#fff8dd'],[4,'#dfc39d']]){
      c.translate(0,y)
      c.fillStyle=c.strokeStyle=color
      c.fill(path)
      c.stroke(path)
    }
    c.restore()
  }
  for(const [dx,dy,w,h,ink] of [[0,2,27,39,'#9b7955'],[0,-6,26,38,'#fff4d7'],[0,-3,20,33,'#c7a781'],[-1,0,16,29,'#f1dab9']])
    ellipse(c,dx,dy,w,h,0,ink)
  for(let k=-3;k<=3;k++){
    ellipse(c,k*10,-46+Math.abs(k)*2,6,26,k*.24,'#ae8b63')
    ellipse(c,k*10-1,-49+Math.abs(k)*2,5,24,k*.24,'#ffedd0')
  }
  ellipse(c,0,42,8,7,0,'#bea47a')
}

export function townhouseOrnaments(canvas){
  const plates=new Map()
  function plate(id,w,h,fn){
    if(!plates.has(id)){
      const ctx=canvas(w,h)
      fn(ctx)
      plates.set(id,ctx)
    }
    return plates.get(id)
  }
  function house({solid,panel,box,shade,trim,accent,palette,mid,photo}){
    function plants(x,y,z,seed){
      const variety=Math.abs(Math.floor(seed*173+mid*35))%6
      const flowers=plate('box'+variety,320,322,c=>flowerBox(c,variety))
      box('#965436',x,y+.10,z,1.08,.177,.22)
      box('#c17a4d',x,y+.19,z,1.14,.055,.26)
      // One layer behind the blooms makes the end of the planting meet
      // the wall even when viewed nearly edge-on.
      panel(flowers,x+.04,y+.15,z-.049,1.27,1.16,.093,-1)
      panel(flowers,x,y+.094,z+.148,1.36,1.35,-.061,-1)
    }
    function balcony(x,y,i){
      const depth=palette%2 ? .87 : .65
      const rail=plate('rail',510,173,c=>wrought(c,5))
      const side=plate('return',198,173,c=>wrought(c,2))
      box('#9e8774',x,y-.163,depth*.5,2.24,.15,depth+.093)
      box(trim,x,y-.088,depth*.5,2.32,.08,depth+.183)
      panel(rail,x,y+.373,depth,2.16,.81,0,-1)
      box(iron,x,y+.813,depth,2.22,.056,.06)
      box(iron,x,y+.39,depth,.028,.87,.027)
      for(const dir of [-1,1]){
        const end=x+dir*1.082
        box(iron,end,y+.41,depth,.042,.92,.043)
        box(iron,end,y+.81,depth*.5,.048,.057,depth)
        panel(side,end,y+.372,depth*.5,depth,.812,dir*Math.PI/2,-1)
        panel(side,end,y+.372,depth*.5,depth,.812,-dir*Math.PI/2,-1)
        box(trim,x+dir*.84,y-.316,.27,.198,.16,.54)
        box('#ba986f',end,y+.879,depth,.068,.052,.061)
      }
      if(photo||Math.round(mid+i)%3!==0){
        const fx=x+(i%2 ? .38 : -.38)
        plants(fx,y+.434,depth+.055,i+4)
        for(const a of [-.4,.4])solid.box(iron,fx+a,y+.54,depth+.212,.029,.21,.059)
      }
    }
    function curvedLintel(x,top){
      const depth=.275,m=10
      const crown=t=>top+.09+.302*(1-t*t)
      for(let i=0;i<m;i++){
        const a=i*2/m-1,b=(i+1)*2/m-1
        const l=x+a,r=x+b,h=crown(a),k=crown(b)
        for(const [color,y0,y1,z0,z1] of [
          [trim,.105,.105,.008,depth],[trim,.025,.105,depth,depth],
          [trim,-.05,.025,.133,depth],[accent,-.075,-.05,.133,.133]
        ])solid.quad(color,[l,h+y0,z0],[r,k+y0,z0],[r,k+y1,z1],[l,h+y1,z1],y0>0?1:.53,y1>0?1.06:.68)
      }
      for(const dir of [-1,1]){
        const end=x+dir
        solid.quad(trim,[end,top+.011,.01],[end,top+.011,.132],[end,top+.114,.274],[end,top+.196,.274])
        solid.quad(trim,[end,top+.011,.01],[end,top+.196,.274],[end,top+.196,.01])
        const sx=x+dir*.825
        solid.box(trim,sx,top-.036,.131,.292,.134,.222)
        solid.box('#d0b38c',sx,top-.188,.107,.166,.207,.185)
        solid.box(trim,sx,top-.312,.104,.18,.071,.157)
      }
      box(trim,x,top+.038,.149,.209,.266,.263)
      const plaster=plate('stucco',374,170,crest)
      panel(plaster,x,top+.008,.291,1.29,.552,0,-1)
    }

    function upper(x,y,w,top,i,j,hasBalcony,pediment){
      const ornate=j===0 && (palette===0||palette===2||palette===4)
      if(ornate){
        curvedLintel(x,top)
      }else if(j===0&&pediment){
        for(const dir of [-1,1])box(trim,x+dir*.445,top+.29,.134,.99,.123,.27,-dir*.31)
        panel(plate('stucco',374,170,crest),x,top+.125,.269,1.14,.423,0,-1)
      }else{
        box(trim,x,top+.17,.133,w+.58,.087,.27)
        if(palette%2===0)box(trim,x,top+.21,.121,.24,.25,.25)
      }
      if(hasBalcony)balcony(x,y,i)
      else if((j===0&&(photo||Math.abs(i*17+mid)%3<1))||
        ((i*11+j*7+Math.floor(mid))%8===0))plants(x,y,.185,i+10*j)
      for(const dir of [-1,1])shade(x+dir*(w/2+.102)-.064,y-.141,.126,.42+.33*Math.abs(Math.sin(mid+x+dir)))
    }

    function downspout(x,height){
      // Copper flares under the gutter and turns in toward the drain at
      // the pavement. Brass compression bands pick up the afternoon sun.
      const tone=palette%3===0?'#4c5751':palette%3===1?'#5e493d':'#5f5a51'
      solid.vessel(tone,x,.09,.253,[
        [0,.088],[.19,.088],[.21,.071],[height-.67,.071],
        [height-.57,.134],[height-.41,.134],[height-.39,.152],[height-.35,.152]
      ],8)
      for(let y=.62;y<height-.65;y+=2.63){
        solid.vessel('#86735b',x,y,.253,[[0,.079],[.055,.079],[.071,.071]],7)
        solid.box(iron,x,y+.025,.119,.192,.041,.219)
      }
    }
    return {upper,downspout}
  }
  return {house}
}
