// Merchant displays on Karmelitská. Distances are in metres, with positive
// Z looking out onto the street. Shelf stock has physical depth. The last
// row of shelves is painted onto the wall behind it.
const ochre='#d7a552'
const ivory='#f1d9a1'
const umber='#45261d'
const cherry='#813e2e'
const inks=['#6f3022','#c89753','#6f6034','#324849','#9d512d','#3d312a','#783931']
const books=[
  ['PRAHA','#26545a','#ead396'],['VLTAVA','#b75334','#efd999'],
  ['POEZIE','#5e2d38','#eac3b0'],['MORAVA','#304160','#dfc777'],
  ['KRAJINA','#696c3f','#f6d2a3'],['MĚSTO','#dda24f','#342c1f']
]
const rolls=[
  ['KINOFILM','21 DIN','#d78b2c','#291c18'],['REVERZ','18 DIN','#e7c288','#903222'],
  ['NEGATIV','24 DIN','#a73327','#ffeeaf'],['KINOFILM','17 DIN','#19726f','#faebbc']
]
function sequence(seed){
  return ()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
}

function painter(p){
  function rect(color,x,y,w,h){
    p.fillStyle=color
    p.fillRect(x,y,w,h)
  }
  function text(color,s,x,y,n,w,font='bold'){
    p.fillStyle=color
    p.font=font+' '+n+'px Georgia, serif'
    p.textAlign='center'
    p.textBaseline='middle'
    p.fillText(s,x,y,w)
  }
  function disk(color,x,y,rx,ry=rx){
    p.beginPath()
    p.ellipse(x,y,rx,ry,0,0,Math.PI*2)
    p.fillStyle=color
    p.fill()
  }
  function fade(a,b,x,y,w,h,across=false){
    const g=p.createLinearGradient(x,y,x+(across?w:0),y+(across?0:h))
    g.addColorStop(0,a)
    g.addColorStop(1,b)
    rect(g,x,y,w,h)
  }
  return {rect,text,disk,fade}
}

function stockWall(p,shop,random){
  const {rect,text,disk,fade}=painter(p)
  const books=shop==='KNIHY'||shop==='ANTIKVARIÁT'
  const pharmacy=shop==='LÉKÁRNA'
  const wine=shop==='VINÁRNA'
  const hotel=shop==='HOTEL'
  const bread=shop==='PEKAŘSTVÍ'
  fade('#2b201a','#aa6841',0,0,400,276)
  for(let i=0;i<20;i++)fade('#f6bd7928','#35180f54',20*i,0,19,276,true)
  for(const x of [65,200,335]){
    const g=p.createRadialGradient(x,97,5,x,97,116)
    g.addColorStop(0,'#ffecb3')
    g.addColorStop(.33,'#fdb259c9')
    g.addColorStop(1,'#d9761000')
    rect(g,x-116,-19,232,232)
  }
  if(hotel){
    for(let i=0;i<11;i++)for(let j=0;j<5;j++){
      const left=21+i*33,top=90+j*34
      rect('#45241b',left,top,29,30)
      rect('#955a3b',left+2,top+2,25,26)
      text(ivory,String(101+100*j+i),left+14,top+7,7,23)
      if(random()<.63){
        disk('#492314',left+15,top+13,2.4)
        rect(ochre,left+14,top+14,2,9)
        rect(ochre,left+14,top+21,5,2)
      }
    }
  }else{
    for(const y of [125,168,211,254]){
      let px=4
      while(px<393){
        const sw=books?5+9*random():bread?39:wine?16:21
        const hue=inks[Math.floor(random()*inks.length)]
        const h=21+14*random()
        if(books){
          rect(hue,px,y-h,sw-1,h)
          rect('#ffe5a355',px+1,y-h,2,h)
          rect(ochre,px+1,y-h+5,sw-3,1)
          rect(ivory,px+1,y-h+11,sw-3,3)
          rect('#33121466',px+1,y-6,sw-3,1)
        }else if(pharmacy||wine){
          const glass=wine?(random()<.63?'#303519':'#412018'):(random()>.37?'#b8a780':'#854a2d')
          const bw=pharmacy?16:12
          rect(glass,px,y-h*.78,bw,h*.78)
          disk(glass,px+bw/2,y-h*.78,bw/2,4)
          rect(glass,px+bw*.36,y-h,bw*.28,h*.4)
          rect(wine?ochre:'#522f24',px+1,y-h,bw-2,3)
          rect(ivory,px+1,y-h*.53,bw-2,h*.33)
          rect(umber,px+3,y-h*.37,bw-6,1)
          rect('#ffefbb44',px+1,y-h*.73,2,h*.67)
        }else if(bread){
          disk('#703714',px+18,y-5,17,5)
          disk('#e4a654',px+18,y-13,17,9)
          for(let k=0;k<4;k++)disk('#f9daa1',px+8+7*k,y-16,1.3,4)
        }else{
          rect(hue,px,y-12,sw-3,12)
          rect('#f3d9ac',px,y-9,sw-3,3)
          rect('#eebc8d',px,y-16,sw-3,5)
          disk('#97221b',px+6,y-18,3)
        }
        px+=sw
      }
      rect('#482417',0,y,400,6)
      rect('#e4ac62',0,y,400,1.5)
      fade('#1e0a03b3','#26140600',0,y+6,400,30)
    }
  }
  for(const x of [2,127,263,391]){
    rect('#4e2b1d',x,45,9,231)
    rect('#b17a4f',x,45,2,231)
  }
  fade('#1f1512bb','#1c0c0800',0,0,58,276,true)
  fade('#1c0c0800','#1f1512bb',342,0,58,276,true)
  fade('#211009e0','#1c0c0800',0,0,400,72)
  fade('#1c0c0800','#1b0b06bd',0,224,400,52)
}

export function createMerchants(canvas){
  const labels=new Map()
  function card(key,w,h,paint){
    if(!labels.has(key)){
      const ctx=canvas(w,h)
      paint(painter(ctx))
      labels.set(key,ctx)
    }
    return labels.get(key)
  }
  function cover(i){
    const [name,paper,ink]=books[i]
    return card('cover'+i,106,154,({rect,text,disk,fade})=>{
      rect(paper,0,0,106,154)
      rect(ink,7,8,92,138)
      rect(paper,9,10,88,134)
      text(ink,name,53,28,21,76)
      disk(ink,53,84,34)
      rect(paper,14,92,79,31)
      for(let j=0;j<7;j++){
        const x=22+8*j
        const h=(j*31+i*81)%23
        rect(paper,x,77+h,9,31-h)
        if((i+j)%3===0){
          rect(paper,x+2,61+h,5,38-h)
          rect(paper,x+4,55+h,1,16-h)
        }
        rect(ink,x+1,99,3,6)
        rect(ink,x+4,113,5,3)
      }
      text(ink,'✦',53,128,14,36)
      fade('#160e0892','#19080500',0,0,9,154,true)
    })
  }
  function carton(i){
    const [title,iso,paper,ink]=rolls[i]
    return card('roll'+i,148,104,({rect,text,disk,fade})=>{
      rect(paper,0,0,148,104)
      rect(ink,0,4,148,7)
      rect(ink,104,9,44,95)
      text(ink,title,52,34,19,88)
      text(ink,iso,52,62,18,80)
      text(ink,'P R A H A',52,88,13,80)
      disk(paper,126,37,18)
      text(ink,'36',126,37,19,32)
      rect(paper,107,59,38,2)
      text(paper,'135',126,78,16,36)
      fade('#0000','#2713074a',0,65,148,39)
    })
  }
  function price(crowns){
    return card('price'+crowns,112,64,({rect,text})=>{
      rect(umber,0,0,112,64)
      rect('#efd6a1',3,3,106,58)
      rect('#aa7d45',6,6,100,52)
      rect('#f2dcab',8,8,96,48)
      text('#412823',String(crowns)+',–',56,24,29,84,'italic bold')
      text('#6b4522','Kčs',56,46,16,46)
    })
  }
  function plaque(s,size=31){
    return card('plaque'+s,272,95,({rect,text})=>{
      rect(ochre,0,0,272,95)
      rect('#1b2c2b',3,3,266,89)
      rect('#cca965',8,8,256,79)
      rect('#1b2c2b',10,10,252,75)
      text(ivory,s,136,51,size,216)
    })
  }
  function windowBay(shop,dir,xc,w,solid,panel){
    const {box,strip,vessel,light}=solid
    const random=sequence(Math.round(xc*6543)+shop.charCodeAt(0)*620)
    const rear=canvas(400,276)
    stockWall(rear,shop,random)
    const brown='#503225'
    const brass='#c99556'
    const bay=w/3
    for(const s of [-1,1]){
      box('#39291c',xc+s*w/2,2.025,-.43,.052,2.49,.905)
      box('#492f21',xc,2.025+s*1.24,-.43,w,.047,.905)
      box(brass,xc+s*(w/2-.078),2.02,.083,.012,2.34,.019)
    }
    light(.81)
    box(brown,xc,.916,-.39,w,.26,.759)
    box('#8a4826',xc,1.043,-.402,w,.061,.752)
    for(const y of [.824,1.054])box(brass,xc,y,-.021,w,.012,.014)
    for(let j=0;j<3;j++){
      const x=xc+(j-1)*bay
      const value=j+(dir===1?3:0)
      light(.84)
      box('#2f1e15',x,2.909,-.51,.017,.687,.015)
      vessel(brass,x,2.5,-.51,[[-.024,.193],[0,.192,'#dac891'],[.086,.091],[.177,.042]],9)
      light(3.42)
      vessel('#ffedb9',x,2.417,-.51,[[0,.047],[.028,.084],[.072,.081]],9)
      light(.94)
      if(shop==='KNIHY'||shop==='ANTIKVARIÁT'){
        const first=shop==='KNIHY'?value:(value+3)%6
        const second=(first+2)%6
        let px=x-bay*.43
        while(px<x+bay*.403){
          const sw=.041+.046*random(),h=.218+.106*random()
          const cx=px+sw/2
          box(inks[Math.floor(inks.length*random())],cx,1.079+h/2,-.548,sw-.004,h,.247)
          box(ochre,cx,1.079+h-.036,-.423,sw-.01,.007,0)
          box(ivory,cx,1.079+h-.091,-.422,sw-.015,.028,0)
          px+=sw
        }
        box('#976445',x,1.465,-.507,bay-.074,.056,.409)
        box(brass,x,1.462,-.299,bay-.074,.016,.018)
        for(let i=0;i<5;i++){
          const h=1.5+i*.055,cx=x+.265+Math.sin(j*46+i*43)*.044
          box(inks[(i+j)%inks.length],cx,h,-.51,.331,.056,.257)
          box('#ebd4a0',cx,h,-.379,.31,.033,0)
        }
        for(const [which,column,y,z,k] of [[first,x-.136,1.493,-.41,.379],[second,x+.147,1.074,-.173,.316]]){
          const width=k*.696
          box('#4f3924',column,y+k*.5,z,width,k,.068)
          box('#f6e1b5',column,y+k-.006,z,width-.011,.013,.046)
          panel(cover(which),column,y+k*.5,z+.035,width,k,0,1.1)
          panel(price(17+value*9),column-width*.74,y+.053,z+.081,.135,.077,0,1.15)
        }
      }else if(shop==='VINÁRNA'||shop==='LÉKÁRNA'){
        const wine=shop==='VINÁRNA'
        for(let i=0;i<5;i++){
          const cx=x+(i-2)*bay*.148
          const hue=wine?['#26362a','#5a2618','#42422c'][(i+j)%3]:i%2?'#965222':'#e0c59f'
          const y=1.078+(i%2)*.07,z=i%2?-.542:-.235
          if(i%2)box('#94522f',cx,1.107,z,.189,.072,.228)
          if(wine){
            vessel(hue,cx,y,z,[[0,.057],[.035,.069],[.082,.069],[.196,.069,'#e1ba7d'],
              [.265,.069],[.3,.026],[.364,.026],[.398,.028,i%2?brass:cherry],[.4,0]])
            box(cherry,cx,y+.155,z+.071,.059,.011,0)
            box('#ffe6bc',cx-.033,y+.206,z+.063,.005,.089,0)
          }else{
            vessel(hue,cx,y,z,[[0,.064],[.019,.075],[.185,.075],[.211,.054],
              [.226,.079,brown],[.258,.079,brass],[.265,0,brass]])
            box('#f1d4a7',cx,y+.105,z+.074,.098,.064,.007)
            box(cherry,cx,y+.115,z+.079,.063,.01,0)
            box(umber,cx,y+.091,z+.079,.047,.006,0)
          }
        }
        if(j===1){
          const sign=wine?(dir<0?'BÍLÉ VÍNO':'ČERVENÉ VÍNO'):'LÉKÁRNA'
          panel(plaque(sign),x,1.844,-.128,.736,.257,0,1.22)
          box(umber,x,1.844,-.159,.771,.29,.06)
          for(const s of [-1,1])box(brass,x+s*.231,2.609,-.158,.006,1.32,.006)
        }else if(!wine){
          light(1.48)
          box('#e2e8c9',x,1.932,-.33,.504,.183,.034)
          box('#e2e8c9',x,1.932,-.33,.183,.504,.034)
          box('#28704d',x,1.932,-.31,.445,.13,.021)
          box('#28704d',x,1.932,-.31,.13,.445,.021)
          light(.94)
        }
      }else if(shop==='PEKAŘSTVÍ'){
        for(let i=0;i<3;i++){
          const cx=x+(i-1)*bay*.282,y=1.151+(i%2)*.091
          const support=y-1.08
          box('#83522c',cx,1.073+support*.5,-.36,.281,support,.292)
          vessel('#a55b2a',cx,y,-.36,[[-.01,.108],[.058,.173],[.132,.165,'#e49447'],[.184,.114,'#ecad5d'],[.19,0,'#ecc181']],7,.79)
          for(let k=-1;k<=1;k++){
            const px=cx+k*.059
            strip('#f8df99',px-.015,y+.106,px+.011,y+.164,-.23-Math.abs(k)*.013,.018)
          }
        }
        for(let k=0;k<5;k++)box(k%2?'#a46736':'#c89045',x,1.095+k*.023,-.134,bay-.106,.022,.035)
        for(let k=-4;k<=4;k++)box('#a06433',x+k*.119,1.136,-.116,.025,.121,.016)
        panel(price(3+value),x,1.14,-.098,.131,.077,0,.98)
      }else if(shop==='CUKRÁRNA'){
        for(let i=-1;i<=1;i++){
          const cx=x+i*bay*.29,h=i===0 ? .31 : .061
          vessel('#e4d18c',cx,1.074,-.323,[[0,.126],[.021,.028],[h,.028],[h+.032,.163],[h+.057,.168,'#f7e9bc'],[h+.058,0]])
          const y=1.135+h
          vessel((value+i)%2?'#643022':'#bd7742',cx,y,-.323,[[0,.127],[.056,.127],
            [.082,.127,'#f8deb4'],[.138,.127],[.162,.131,'#e8c699'],[.162,0,'#edd0ab']])
          for(const dx of [-.055,.055])vessel('#98282c',cx+dx,y+.162,-.274,[[0,.028],[.044,.023],[.055,0]],5)
        }
        box(brass,x,1.084,-.127,.137,.026,.076)
        panel(price(4+value),x,1.126,-.09,.13,.075,0,1)
      }else{
        // Luggage with leather binding and a brass desk bell at the hotel.
        const h=j===1 ? .438 : .314
        box(j%2?'#76442d':'#603329',x,1.081+h*.5,-.39,.746,h,.408)
        box(ochre,x,1.081+h*.7,-.181,.748,.008,.01)
        for(const d of [-1,1]){
          box('#9e6938',x+d*.223,1.081+h*.5,-.177,.036,h,.026)
          box(brass,x+d*.223,1.081+h*.77,-.155,.054,.074,.022)
          box(brass,x+d*.107,1.096+h,-.4,.02,.071,.036)
        }
        box(umber,x,1.134+h,-.4,.24,.046,.054)
        if(j===1){
          panel(plaque('VOLNÉ POKOJE',28),x,1.94,-.142,.763,.266,0,1.23)
          for(const dx of [-.21,.21])box(brass,x+dx,2.643,-.168,.009,1.28,.009)
        }else{
          vessel('#d1a153',x,1.087+h,-.283,[[0,.09],[.038,.089],[.086,.052],[.097,.013],[.126,0]])
        }
      }
    }
    light(0)
    return rear
  }
  function film(xc,w,dir,solid,panel){
    const {box,vessel,light}=solid
    light(.94)
    for(let j=0;j<3;j++){
      const x=xc+(j-1)*w/3
      const i=j+(dir>0?3:0)
      // Labels on the forward lip remain readable through the real glazing.
      panel(price([680,490,810,760,940,530][i]),x-.35,.963,-.109,.123,.068,0,1)
      const sx=x-.39
      for(let k=0;k<(j===1?1:2);k++){
        const px=sx+k*.019,y=.99+k*.126,z=-.38-k*.033
        const id=(i+k)%rolls.length
        box(rolls[id][2],px,y,z,.176,.126,.112)
        panel(carton(id),px,y,z+.057,.175,.125,0,1.2)
      }
      if(j===1){
        vessel('#373336',x+.31,.926,-.2,[[0,.049],[.016,.053,'#afa484'],
          [.134,.052],[.144,.054,'#ead2a3'],[.151,.027],[.171,.026],[.172,0]],8)
        box(ochre,x+.31,1.007,-.146,.074,.069,0)
        box(cherry,x+.31,1.017,-.144,.065,.019,0)
      }
    }
    light(0)
  }
  return {windowBay,film}
}
