// Turn a cafe's second vitrine into a cake counter, the watchmaker's
// into an antique dealer's, etc. Both sides use the same timber and bars.
const other=[2,1,9,13,18,4,18,12,15,2,10,11,19,3,6,8,16,17,5,7,20,21,22,23]
export function cabinetStock(tile,alternate){
  if(!alternate)return tile
  const id=tile-36
  // A free bit reflects arrangements without any lettering.
  return other[id]===id&&id!==23?tile+64:36+other[id]
}

const ink='#281d1a',gilt='#d5a258',cream='#f6e5b8',china='#fff1d9'
const paper=['#c4733e','#6e9993','#e1ba7c','#a43d27','#8a3339','#40526a','#3d746a']
const fruit=['#a53927','#98a548','#df872b','#eac443']
const crystal=['#297974','#9e4844','#396085','#94b2b0','#dfab57']
const tau=2*Math.PI

// One painting inside each of the existing atlas cells. The shader looks
// up this layer at the back of the cabinet, independently of its front.
export function stockChart(p,id,{rect,fade,label,line,circle,molding,polygon,light},random){
  function oval(c,x,y,w,h,a=0){
    p.fillStyle=c
    p.beginPath()
    p.ellipse(x,y,w,h,a,0,tau)
    p.fill()
  }
  function shelf(y){
    fade(13,y-3,230,9,'#f3c891','#8d522b')
    rect('#522e1e',13,y+3,230,3)
    rect('#d99448',13,y+4,230,1)
    fade(13,y+6,230,14,'#130904a3','#13090400')
  }
  function shadow(x,y,w){
    oval('#160b0ca3',x,y,w,2.8)
  }
  function bottle(x,y,h,tint){
    const w=h*.164,t=y-h
    shadow(x,y,w+2)
    rect(tint,x-w*.42,t,w*.84,h*.38)
    oval(tint,x,y-h*.56,w,h*.18)
    rect(tint,x-w,t+.42*h,w*2,.58*h)
    fade(x-w,t+.42*h,w*2,.58*h,'#1c0e0c00','#1c0e0cc5',true)
    rect(gilt,x-w*.5,t-1,w,h*.1)
    rect(cream,x-w*.87,t+.51*h,w*1.66,h*.3)
    circle('#94452d',x,y-h*.35,w*.44)
    rect('#ffffff84',x-w*.7,t+.36*h,1.8,h*.51)
    rect('#ffffff90',x-w*.33,t+.115*h,1.4,h*.19)
  }
  function plate(x,y,w){
    shadow(x,y+2,w)
    oval('#bb8c51',x,y,w,3)
    oval(china,x,y-2,w,2)
  }
  function cup(x,y){
    plate(x,y,17)
    oval(china,x+10,y-10,5,5)
    oval('#835334',x+10,y-10,3,3)
    polygon(china,x-11,y-15,x+11,y-15,x+7,y-3,x-7,y-3)
    oval(gilt,x,y-15,11.6,3.8)
    oval('#522719',x,y-15,9.4,2.4)
    line('#6d989e',2,x-8,y-8,x,y-7,x+8,y-8)
  }
  function timepiece(x,y,r){
    shadow(x,y,r)
    molding(x-r,y-r*3.44,r*2,3.44*r,'#8c4e28')
    rect('#291d1b',x-r*.62,y-r*1.72,r*1.24,r*1.53)
    line('#daa459',2,x,y-r*1.6,x+3,y-r*.69)
    circle(gilt,x+3,y-r*.64,r*.34)
    oval(cream,x+1,y-r*.71,r*.1,r*.14)
    const t=y-2.64*r
    for(const [size,c] of [[1.13,'#64301e'],[1.045,gilt],[.964,ink],[.9,cream]])circle(c,x,t,r*size)
    for(let k=0;k<12;k++)circle(ink,x+Math.sin(k*.524)*r*.76,t+Math.cos(k*.524)*r*.76,1.3)
    line(ink,2.6,x+r*.42,t-r*.32,x,t,x-r*.29,t-r*.6)
    circle('#784623',x,t,2)
  }
  function poster(x,y,w,h,title,sunset,frame=false){
    p.save()
    p.translate(x,y)
    p.scale(w/64,h/86)
    rect('#180e0c91',-30,3,66,88)
    molding(-32,0,64,86,frame?gilt:cream,frame?4:1)
    fade(-27,5,54,76,sunset?'#ed965f':'#437ca1',sunset?'#fcd495':'#abdac8')
    circle(sunset?'#ffeead':'#fbd274',14,31,9)
    polygon('#544c62',-27,52,-4,30,9,45,27,38,27,63,-27,63)
    if(sunset){
      for(let j=-3;j<4;j++){
        const left=j*7,t=47+random()*12
        rect(j%2?'#ae5536':'#e3b372',left-4,t,8,65-t)
        polygon(ink,left-6,t,left,t-6,left+6,t)
      }
      rect('#3b3738',-17,32,8,35)
      polygon('#3b3738',-18,32,-13,16,-8,32)
    }else{
      polygon('#f5efda',-18,43,-4,30,7,43,-2,39,-6,42,-8,39)
      for(let j=0;j<7;j++){
        const x=7*j-21
        polygon('#1c4c52',x-6,64,x,43+random()*15,x+6,64)
      }
    }
    fade(-27,62,54,19,'#2c4e5a','#20262e')
    for(let i=0;i<7;i++)rect('#fef2c69c',random()*41-26,64+random()*15,8,1.5)
    if(title)label(china,title,0,15,13,50,'Arial')
    p.restore()
  }
  function menu(x,y,w,drinks){
    const h=78
    molding(x-w/2,y-h,w,h,'#a36d40')
    rect('#213335',x-w/2+5,y-h+5,w-10,h-10)
    label(cream,drinks?'KÁVA':'MENU',x,y-60,14,w-14)
    const items=drinks?['ESPRESSO','MOKKA','VÍDEŇSKÁ']:['POLÉVKA','SVÍČKOVÁ','KOLÁČ']
    items.forEach((s,k)=>label(china,s,x,y-42+k*12,8,w-20))
    line(gilt,1,x-14,y-51,x+14,y-51)
  }

  // Shade and varnish. Keep the transom darker than the merchandise.
  fade(12,11,232,185,'#201b1b','#805134')
  for(let k=0;k<10;k++)fade(14+k*23,12,22,184,'#3719125c','#cd814439',true)
  shelf(184)
  if(id===0||id===2||id===9){
    poster(58,79,70,88,id===9?'':'PRAHA',true,id===9)
    poster(134,62,54,75,id===9?'':'TATRY',false,id===9)
    poster(202,84,65,84,id===9?'':'KARLOVY VARY',true,id===9)
    if(id===0){
      for(const [x,y,w] of [[62,151,102],[143,145,80]]){
        line(gilt,4,x+w*.4,y,x+w*.4,y-7,x+w*.6,y-7,x+w*.6,y)
        molding(x,y,w,181-y,'#98421e')
        for(const u of [.2,.8]){
          rect('#4a2a1d',x+w*u,y,6,181-y)
          rect(gilt,x+w*u-1,y+7,8,5)
        }
      }
    }else poster(128,133,58,47,'',false,true)
  }else if(id===1){
    for(const y of [113,181]){
      shelf(y)
      for(const x of [47,126,201]){
        shadow(x,y-1,30)
        const c=paper[(x+y)%5]
        polygon(c,x-21,y-3,x-22,y-30,x-7,y-30,x+12,y-16,x+29,y-11,x+30,y-5)
        line(ink,5,x-23,y-4,x-9,y-4,x-3,y-6,x+14,y-3,x+31,y-5)
        for(let k=0;k<3;k++)line(cream,2,x-8+k*4,y-23+k*3,x-2+k*4,y-25+k*3)
      }
    }
  }else if(id===3||id===13){
    for(const bottom of [96,139,182]){
      shelf(bottom)
      for(let x=16;x<234;){
        const w=4+random()*8,h=22+random()*12
        molding(x,bottom-h,w,h,paper[Math.floor(random()*7)],1)
        rect(cream,x+1,bottom-h+5,w-2,3)
        rect(gilt,x+1,bottom-6,w-2,1)
        x+=w+1
      }
    }
    const issues=id===13?['ZPRÁVY','SVĚT','PRAHA']:['KAMPA','PRAHA','VLTAVA']
    issues.forEach((title,j)=>poster(54+72*j,110+j*5,48,70-5*j,title,j!==2))
  }else if(id===4||id===19){
    menu(59,158,76,id===4)
    if(id===4){
      // Brass urn and porcelain.
      molding(161,108,49,67,'#93562d')
      for(const x of [168,184,202])rect(gilt,x,107,4,63)
      oval('#ce9b57',185,101,27,14)
      line(gilt,3,146,140,146,131,163,131)
      circle(cream,185,89,5)
      for(const x of [31,81,129,186])cup(x,179)
    }else{
      for(const [j,x] of [113,136,160,188,217].entries())bottle(x,181,j%2?59:73,j%2?'#42724b':'#8c361f')
      plate(68,179,27)
      oval('#ae5829',66,169,21,8)
      for(const x of [45,50,81,86])circle('#899944',x,169,4)
    }
  }else if(id===5){
    for(const [x,y,w] of [[32,90,72],[128,76,78],[50,149,85],[154,133,64]]){
      molding(x,y,w,46,'#75252d')
      for(let k=0;k<8;k++)molding(x+6+k%4*(w-10)/4,y+5+Math.floor(k/4)*18,(w-10)/4-3,16,k%3?'#603724':'#dca456',2)
      line(gilt,3,x+w*.68,y+1,x+w*.68,y+45)
      line(gilt,3,x,y+24,x+w,y+24)
    }
    cup(140,180)
  }else if(id===6||id===14){
    // Angle the wooden crates toward the pavement.
    for(const y of [127,181])for(const x of [16,92,168]){
      molding(x,y-37,72,36,'#593b25',4)
      for(let k=0;k<10;k++){
        const u=x+9+53*random(),v=y-12-random()*28
        if(id===6){
          oval('#743410',u,v,16,9,-.37)
          oval('#df9448',u,v-2,16,7,-.37)
          for(let j=-1;j<2;j++)line('#ffe9b1',2,u+j*6-3,v-3*j-8,u+j*6+2,v-3*j-3)
        }else{
          circle(fruit[Math.floor(x/76)+(y===181?1:0)],u,v,8)
          oval('#ffefb19c',u-2,v-4,3,2,-.5)
          line('#504022',2,u,v-7,u+3,v-11)
        }
      }
      molding(x,y-13,72,13,'#ae7139',2)
      rect(cream,x+22,y-15,28,12)
      label(ink,x===16?'2,50':x===92?'4,–':'3,20',x+36,y-8,10,26)
    }
  }else if(id===7){
    const tones=['#6f2523','#465e2c','#97621c']
    for(const y of [118,181]){
      shelf(y)
      for(let k=0;k<14;k++)bottle(24+k*16,y-2,31+random()*12,tones[Math.floor(random()*3)])
    }
    molding(147,123,78,54,'#a66a39')
    for(const x of [154,214])rect('#433430',x,123,6,54)
    label('#4b2718','VÍNO',187,151,16,48)
  }else if(id===8||id===15){
    timepiece(47,181,23)
    timepiece(188,181,27)
    if(id===8)timepiece(117,144,20)
    else{
      rect(gilt,119,103,6,75)
      oval(gilt,122,177,24,4)
      light(122,117,50)
      polygon('#df945b',93,118,105,80,139,80,151,118)
      line(cream,3,94,118,150,118)
    }
  }else if(id===10){
    for(let j=0;j<16;j++)fade(13+j*14.5,11,15,180,'#521821','#aa3d3d',true)
    for(const x of [44,212])for(let j=0;j<8;j++)circle('#ffe791',x,26+21*j,3.5)
  }else if(id===11){
    molding(14,107,139,75,'#261e1e')
    rect(gilt,19,117,130,2)
    for(let i=-1;i<=1;i++)circle(gilt,82+i*12,130,i===0?4:2)
    for(let k=0;k<21;k++){
      rect(china,20+k*6,142,5,24)
      if(k%7!==2&&k%7!==6)rect('#191618',23+k*6,142,4,16)
    }
    // A guitar angled against the piano.
    p.save()
    p.translate(193,143)
    p.rotate(.175)
    oval('#b96828',0,15,24,22)
    oval('#d28a3f',0,-7,19,20)
    circle(ink,0,-3,9)
    rect('#583425',-5,-78,10,65)
    molding(-7,-84,14,19,'#b87a43',2)
    rect(ink,-13,17,26,4)
    for(const x of [-3,0,3])line(cream,.8,x,18,x,-72)
    p.restore()
  }else if(id===12){
    for(const x of [61,155]){
      circle('#523329',x,126,43)
      circle('#b37542',x,126,38)
      circle('#764b2a',x,126,35)
      for(const y of [112,136])line('#462d1c',2,x-30,y,x+30,y)
      label(gilt,'PIVO',x,125,16,51)
      rect(gilt,x-3,139,6,16)
      circle(cream,x,141,4)
    }
    for(const x of [37,86,135,184]){
      oval(cream,x+15,164,10,11)
      oval('#67331d',x+15,164,6,7)
      rect(cream,x-13,146,26,34)
      fade(x-10,151,20,25,'#c66a16','#f5ba39')
      for(let k=-1;k<=1;k++)circle(china,x+k*8,146,6)
      rect('#fffc',x-7,152,3,22)
    }
  }else if(id===16){
    const tones=['#b6804a','#27665c','#924a1a']
    for(const y of [101,141,181]){
      shelf(y)
      for(let k=0;k<16;k++){
        const x=23+k*14
        if((k===4||k>=11)&&y!==141){
          molding(x-6,y-28,12,24,'#f2e8d5',1)
          rect('#539887',x-5,y-19,10,4)
        }else bottle(x,y-3,22+random()*9,tones[Math.floor(random()*3)])
      }
    }
  }else if(id===17){
    for(let j=0;j<5;j++){
      const x=35+j*46,y=110+random()*35
      for(let k=0;k<31;k++){
        const a=k*.83,u=x+27*Math.cos(a)*random(),v=y+Math.sin(a)*random()*31
        line('#456233',2,x,163,u,v)
        oval(['#689341','#335b2d','#253c21'][k%3],u,v,11,5,a)
        if(k%2===0){
          circle(['#d75e43','#e5ac39','#ee9f9b',china][j%4],u,v,6)
          circle(gilt,u,v,2)
        }
      }
      polygon('#ab5630',x-20,155,x+20,155,x+14,182,x-14,182)
      molding(x-22,153,44,8,'#dc8051',2)
    }
  }else if(id===18){
    for(const [j,x] of [51,127,205].entries()){
      const y=j===1?138:156
      plate(x,181,17)
      rect('#d1b781',x-3,y,6,178-y)
      plate(x,y,35)
      for(let k=0;k<4;k++){
        rect(k%2?'#f1d096':j===1?'#b03936':'#623525',x-27,y-11-k*8,54,8)
      }
      for(let k=-2;k<=2;k++){
        circle(china,x+k*11,y-38,6)
        circle('#c12a38',x+k*11,y-44,4)
      }
      p.beginPath()
      p.arc(x,y-31,32,Math.PI,tau)
      p.strokeStyle='#d8f3f7a1'
      p.lineWidth=2
      p.stroke()
      circle(china,x,y-66,4)
      rect('#f8faffc7',x-32,y-32,2,24)
      rect('#f8faff92',x+30,y-32,2,27)
    }
  }else if(id===20){
    for(const y of [126,181]){
      shelf(y)
      for(let j=0;j<7;j++){
        const x=31+j*32,h=random()*22+26,c=crystal[(j+y)%5]
        plate(x,y-3,10)
        rect('#e6cb96',x-2,y-19,4,12)
        polygon(c,x-13,y-h,x+13,y-h,x+7,y-20,x,y-13,x-7,y-20)
        oval(cream,x,y-h,13,2)
        line('#ffffff96',2,x-9,y-h+3,x-6,y-24)
        line('#fff7d557',3,x+6,y-h+2,x+3,y-20)
      }
    }
  }else if(id===21){
    line(gilt,4,12,61,242,61)
    for(let j=0;j<9;j++){
      const x=29+24*j,h=33+random()*39
      line(cream,2,x,60,x,85)
      oval(j%2?'#ab5939':'#903522',x,77+h/2,9,h/2,-.12)
      for(let l=0;l<3;l++)rect('#ffe0bc7a',x-7+2*l,83+h*l*.23,13,2)
      rect(cream,x-4,80+h*.53,10,10)
    }
    for(let i=0;i<8;i++)molding(16+28*i,151+random()*5,25,24,'#e2c9a4',2)
  }else if(id===22){
    for(const [j,x] of [52,128,204].entries()){
      oval('#ecc497',x,84,12,16)
      rect('#cb9a79',x-7,91,14,13)
      polygon(['#853d39','#3f5567','#b88f56'][j],x-10,99,x+10,99,x+23,109,x+30,179,x-30,179,x-23,109)
      polygon(china,x-10,99,x+10,99,x,134)
      polygon('#523633',x-10,101,x-15,115,x,135,x+15,115,x+10,101,x+19,114,x,146,x-19,114)
      for(const y of [145,157,169])circle(gilt,x,y,1.9)
    }
  }else if(id===23){
    rect(china,18,69,56,107)
    for(const [i,s] of ['E','T O','V L A','S K L O','B Z D T V'].entries())label(ink,s,46,86+i*19,21-i*3,45,'Arial')
    for(const y of [109,164]){
      line(gilt,6,144,y-3,184,y-3)
      for(const x of [124,200]){
        oval(y===109?gilt:'#171712',x,y,33,21)
        oval('#334248',x,y,29,17)
        line('#aac3c9',3,x-18,y+4,x-8,y-10)
      }
    }
  }
  for(const x of [64,193]){
    rect(ink,x-1,8,2,38)
    light(x,47,56)
    polygon('#5b3926',x-5,32,x+5,32,x+21,45,x-21,45)
    rect('#fff4bb',x-15,45,30,3)
  }
}
