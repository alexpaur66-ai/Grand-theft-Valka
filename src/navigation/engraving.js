import { parkSides, centerX, centerZ } from '../park-walk.js'
import { sheet } from './projection.js'
import { printStreets } from './streets.js'
import { box, disc, fill, ink, paper, polygon, red, rule, seed, stroke, surface, teal, text } from './ink.js'

const ivory='#ffefcb',copper='#3f887c',shade='#af7751',ochre='#e6ac58'

// Plate illustrations are drawn upright like the marginal vignettes in
// mid-century street guides. Their bases sit on the relevant city blocks.
function stone(c,x,y,w,h){
  box(c,x,y,w,h,ink)
  box(c,x+1.6,y+1.6,w-3.2,h-3.2,ivory)
  box(c,x+w*.68,y+1.6,w*.32-1.6,h-3.2,shade)
}
function finial(c,x,y,h){
  rule(c,x,y,x,y-h,1.58,ink)
  disc(c,x,y-h*.45,2.1,ochre)
  rule(c,x-2.37,y-h*.75,x+2.37,y-h*.75,1.25,ink)
}
function dome(c,x,y,r){
  c.beginPath()
  c.moveTo(x-r,y)
  c.bezierCurveTo(x-r,y-r*.88,x-r*.28,y-r*.84,x,y-r*1.23)
  c.bezierCurveTo(x+r*.31,y-r*.84,x+r,y-r*.88,x+r,y)
  c.closePath()
  fill(c,copper)
  stroke(c,1.55,ink)
  for(const d of [-1,1]){
    c.beginPath()
    c.moveTo(x+r*.49*d,y)
    c.quadraticCurveTo(x+r*.46*d,y-r*.77,x,y-r*1.16)
    stroke(c,1,d===1?teal:'#95c3a0')
  }
  rule(c,x-r-1,y,x+r+1,y,2,ink)
}
function church(c){
  stone(c,-34,-20,43,20)
  polygon(c,red,-37,-20,-28,-29,1,-29,12,-20)
  stroke(c,1.35,ink)
  for(let i=0;i<5;i++)box(c,-31+i*7,-16,3,7,ink)
  stone(c,-29,-31,30,10)
  for(let i=0;i<4;i++)box(c,-25+i*6,-29,2.4,6,teal)
  dome(c,-14,-32,17)
  stone(c,-17.5,-59,7,9)
  dome(c,-14,-59,4)
  finial(c,-14,-63,8)
  stone(c,3,-47,24,47)
  for(const y of [-16,-31,-45])rule(c,2,y,28,y,1.8,ink)
  dome(c,15,-47,13)
  stone(c,12,-68,6,10)
  dome(c,15,-68,4.7)
  finial(c,15,-73,10)
  for(const x of [6.8,12.8,18.8]){
    box(c,x,-41,3,8,teal)
    box(c,x,-12,3,8,ink)
  }
  disc(c,15,-23,6.6,teal)
  disc(c,15,-23,5.1,ivory)
  rule(c,15,-23,14,-26,1.5,ink)
  rule(c,15,-23,18,-22,1.4,ink)
  rule(c,-36,0,29,0,2,ink)
}
function arcade(c){
  stone(c,-40,-25,80,25)
  polygon(c,red,-43,-25,-33,-37,33,-37,43,-25)
  stroke(c,1.72,ink)
  for(let i=-4;i<=4;i++){
    const x=i*8.15
    box(c,x-2,-12,4,10,ink)
    disc(c,x,-11,2,ink)
    box(c,x-2,-21,4,5,teal)
  }
  stone(c,-11,-30,22,30)
  polygon(c,ivory,-15,-30,0,-42,15,-30)
  stroke(c,1.47,ink)
  disc(c,0,-34,2,red)
  box(c,-4,-12,8,12,teal)
  for(const x of [-7,7]){
    rule(c,x,-27,x,-3,1.61,shade)
    rule(c,x-1.3,-25,x+1.3,-25,1.24,ink)
  }
  for(const x of [-33,33]){
    stone(c,x-3.6,-40,7.2,8)
    dome(c,x,-40,5)
    finial(c,x,-45,6)
  }
  rule(c,-43,0,43,0,2.05,ink)
}
function hotel(c){
  stone(c,-37,-43,74,43)
  polygon(c,copper,-41,-42,-32,-53,30,-53,38,-42)
  stroke(c,1.66,ink)
  for(const x of [-25,-12,0,12,25]){
    stone(c,x-3.54,-49,7.08,7)
    polygon(c,red,x-4.5,-49,x,-53,x+4.5,-49)
    for(const y of [-37,-26,-15]){
      box(c,x-2.53,y,5.06,7,teal)
      rule(c,x-3.86,y+7,x+3.86,y+7,1.26,shade)
    }
  }
  for(const d of [-1,1]){
    rule(c,d*10,-11,d*10,-1,2.1,ink)
    rule(c,d*6,-11,d*6,-1,2.1,ink)
  }
  polygon(c,red,-16,-7,-13,-13,13,-13,16,-7)
  stroke(c,1.33,ink)
  box(c,-4,-7,8,7,ink)
  rule(c,-39,0,39,0,2.3,ink)
  stone(c,23,-59,13,39)
  box(c,25,-57,9,35,teal)
  for(const [i,ch] of [...'HOTEL'].entries())text(c,ch,29.4,-53.4+i*6.79,7.68,ivory)
}

function tramStop(c){
  // Line 22's regular halt is just north of the photo shop.
  c.save()
  c.translate(51,279)
  box(c,-19,-25,38,47,ink)
  box(c,-17,-23,34,43,paper)
  polygon(c,teal,-14,0,0,-13,14,0,0,13)
  box(c,-13,-19,26,37,red)
  box(c,-11,-16,22,14,ivory)
  text(c,'22',0,-9,16,ink)
  for(const d of [-1,1]){
    box(c,d*5.45-4.7,1,9.4,8.7,ink)
    disc(c,d*7.82,13.3,1.97,ivory)
  }
  rule(c,-11,23,-16,30,1.8,ink)
  rule(c,11,23,16,30,1.8,ink)
  c.restore()
}

function bridge(c){
  for(let i=0;i<3;i++){
    const x=-39+26*i
    c.beginPath()
    c.moveTo(x,-17)
    c.lineTo(x,0)
    c.lineTo(x+2,0)
    c.bezierCurveTo(x+3,-16,x+23,-16,x+24,0)
    c.lineTo(x+26,0)
    c.lineTo(x+26,-17)
    fill(c,ivory)
    stroke(c,1.81,ink)
  }
  rule(c,-39,-17,39,-17,2,ink)
  for(const x of [-38,-13,13,38]){
    stone(c,x-2,-21,4,5)
    rule(c,x,-21,x,-29,2.45,ink)
    disc(c,x,-29,1.9,ink)
  }
  for(const d of [-1,1])rule(c,d*7,4,d*34,4,1.2,ivory)
}
export function spires(c){
  // The opposite quay is beyond the printed sheet. A marginal vignette
  // points east from the actual riverside vantage point.
  c.save()
  c.translate(701,371)
  disc(c,0,-13,30.5,ivory)
  stroke(c,1.38,ink)
  disc(c,0,-13,27.75,'#bad0b8')
  stroke(c,.76,teal)
  box(c,-20,-7,40,9,ivory)
  polygon(c,red,-19,-7,0,-15,19,-7)
  for(const d of [-1,1]){
    const x=11*d
    stone(c,x-6,-19,12,22)
    for(let i=-1;i<=1;i++)box(c,x+i*3-1,-14,2,6,teal)
    polygon(c,ink,x-6,-16,x-2,-30,x,-39,x+2,-30,x+6,-16)
    polygon(c,copper,x-4,-17,x,-33,x,-17)
    for(const n of [-1,1]){
      const xx=x+n*5.2
      polygon(c,ink,xx-2,-15,xx,-27,xx+2,-15)
      disc(c,xx,-27,1.1,ochre)
    }
    disc(c,x,-38,1.42,ochre)
  }
  rule(c,-20,3,20,3,2,ink)
  box(c,-2.5,-4,5,7,teal)
  polygon(c,ink,25,-20,36,-13,25,-6)
  polygon(c,ivory,26,-16,31,-13,26,-10)
  text(c,'STARÉ MĚSTO',0,12,14,ink,{max:74,outline:paper,halo:3.58})
  c.restore()
}
function pavilion(c){
  for(let i=-2;i<=2;i++)rule(c,i*9,-19,i*9,-1,2.18,ink)
  for(let i=-6;i<=6;i++)rule(c,i*3,-8,i*3,-1,1.15,teal)
  rule(c,-19,-9,19,-9,2,ink)
  polygon(c,copper,-26,-19,0,-31,26,-19,21,-16,-21,-16)
  stroke(c,1.73,ink)
  for(const d of [-1,1])rule(c,d*11,-18,0,-30,1.3,'#9ccaae')
  finial(c,0,-31,9)
  stone(c,-23,-2,46,5.5)
  rule(c,-25,5,25,5,1.78,ink)
}

export function gateMark(c,x,y,s=1){
  c.save()
  c.translate(x,y)
  c.scale(s,s)
  for(const d of [-1,1]){
    box(c,10*d-3.4,-5,6.8,15.4,ivory)
    box(c,10*d-2.2,-4,4.4,13.4,ink)
    disc(c,10*d,-5.5,3.8,ivory)
    disc(c,10*d,-5.5,2.51,ink)
  }
  for(const [w,color] of [[5,ivory],[2.5,ink]]){
    c.beginPath()
    c.moveTo(-10,-2)
    c.quadraticCurveTo(0,-17,10,-2)
    stroke(c,w,color)
  }
  for(const x of [-5,5])rule(c,x,0,x,8,1.58,ink)
  c.restore()
}

function rose(c){
  c.save()
  c.translate(51,58)
  disc(c,0,0,22.5,paper)
  stroke(c,1.46,ink)
  for(let i=0;i<16;i++){
    c.rotate(Math.PI/8)
    rule(c,17.4,0,21,0,i%4===0?1.7:.81,ink)
  }
  for(let i=0;i<4;i++){
    const len=i===0?23:16
    polygon(c,i===0?red:ink,-4,0,0,-len,4,0)
    polygon(c,ivory,0,0,0,-len+5,2.4,0)
    c.rotate(Math.PI/2)
  }
  disc(c,0,0,3,ink)
  text(c,'N',0,-32,19,ink)
  c.restore()
}

function title(c){
  const {width:w}=sheet
  for(const [x,y,width,height,weight] of [[7,7,w-14,sheet.height-14,2],[11,11,w-22,sheet.height-22,.92]]){
    c.strokeStyle=ink
    c.lineWidth=weight
    c.strokeRect(x,y,width,height)
  }
  for(let i=0;i<13;i++){
    const x=75+i*50
    for(const [a,b] of [[7,11],[889,893]])rule(c,x,a,x,b,1.21,ink)
  }
  for(let i=0;i<17;i++){
    const y=50+50*i
    for(const [a,b] of [[7,11],[739,743]])rule(c,a,y,b,y,1.21,ink)
  }
  rose(c)
  tramStop(c)
  // Two-colour municipal cartouche and a small three-tower emblem.
  c.save()
  c.translate(w*.5,36)
  box(c,-130,-22,260,44,ink)
  box(c,-127,-19,254,38,paper)
  box(c,-125,-17,250,34,teal)
  box(c,52,-17,73,34,red)
  text(c,'P R A H A  1',-17,.6,23,ivory,{font:'Georgia,serif',max:120})
  text(c,'1974',89,-.7,24,ivory)
  for(const x of [-116,-106,-96]){
    const y=x===-106?-10:-7
    box(c,x,y,8,10-y,ivory)
    polygon(c,ivory,x-1,y,x+4,y-5,x+9,y)
    box(c,x+3,y+1,2,4,teal)
  }
  box(c,-105,3,6,7,teal)
  c.restore()
}

function geography(c,view){
  for(const [word,x,z,turn=0] of [
    ['MOSTECKÁ',35,-93.8],['NA KAMPĚ',56,64],['VÍTĚZNÁ',51,229.4],
    ['KARMELITSKÁ',-29,100,-1],['ÚJEZD',91,4,-1],['NÁBŘEŽÍ',197.45,25,-1]
  ]){
    const p=view.project({x,z})
    text(c,word,p.x,p.y,19,ink,{angle:turn*Math.PI/2,outline:paper,halo:5.25})
  }
  const river=view.project({x:241,z:78})
  text(c,'V L T A V A',river.x,river.y,19,ink,{font:'Georgia,serif',angle:Math.PI/2,outline:'#a1d0c0',halo:3.56})
  const park=view.project({x:centerX,z:centerZ+26.46})
  text(c,'K A M P A',park.x,park.y,20,'#21493c',{font:'Georgia,serif',outline:'#d5de9f',halo:5.35})
  for(const side of parkSides){
    const p=view.project(side.at(0,1.4))
    gateMark(c,p.x,p.y,.98)
  }
  function illustrate(x,z,scale,draw,heading){
    const p=view.project({x,z})
    c.save()
    c.translate(p.x,p.y)
    c.scale(scale,scale)
    draw(c)
    c.restore()
    if(heading)text(c,heading,p.x,p.y+12,17,ink,{outline:paper,halo:4.7})
  }
  illustrate(0,-86.5,.659,church)
  illustrate(237.5,-96.8,.773,bridge)
  illustrate(66,153,1.16,arcade,'POŠTA')
  illustrate(173.1,4,1.05,hotel,'HOTEL ORION')
  illustrate(centerX,centerZ+2.9,1.08,pavilion)
}

function paperGrain(c){
  const rand=seed(739)
  const tile=surface(148,151)
  const data=tile.createImageData(148,151)
  for(let i=0;i<data.data.length;i+=4){
    const n=rand()
    data.data[i]=n>.52?255:74
    data.data[i+1]=n>.52?246:49
    data.data[i+2]=n>.52?226:30
    data.data[i+3]=Math.floor(rand()*20)
  }
  tile.putImageData(data,0,0)
  c.fillStyle=c.createPattern(tile.canvas,'repeat')
  c.fillRect(0,0,sheet.width,sheet.height)
  for(const x of [248,502]){
    const g=c.createLinearGradient(x-12,0,x+6,0)
    g.addColorStop(0,'#61491c00')
    g.addColorStop(.64,'#452e1412')
    g.addColorStop(.71,'#fff8df55')
    g.addColorStop(1,'#fff8df00')
    box(c,x-12,0,18,900,g)
  }
}

export function cityPlate(view){
  const c=surface(sheet.width*2,sheet.height*2)
  c.scale(2,2)
  c.lineCap=c.lineJoin='round'
  c.save()
  view.world(c)
  printStreets(c)
  c.restore()
  box(c,10,856,730,34,paper)
  rule(c,10,856,740,856,1.66,ink)
  geography(c,view)
  title(c)
  paperGrain(c)
  return c.canvas
}
