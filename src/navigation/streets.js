import { blocks, segments } from '../city.js'
import { centerX, centerZ, parkSides, parkTrees, gateHalf, pavilionSteps } from '../park-walk.js'
import { box, disc, fill, polygon, rule, seed, stroke, surface } from './ink.js'

// Same surveyed streets on both plates. The dashboard loses the finest
// engraving and uses cool dark inks to keep the route readable at speed.
const day={
  ground:'#ecd7b2',hatch:'#a57a4d3e',court:'#eacba0',garden:'#abc887',
  wall:'#915c43',roof:['#c77953','#d58d62','#c8764d','#d3966f','#c06e52'],
  light:'#ffd6a68c',shade:'#80452b68',ridge:'#83412e80',copper:'#528d7e',
  road:'#fff5da',edge:'#745238',path:'#dcc69f',mark:'#bcac8a',rail:'#85594b',
  river:'#79b9bf',ripple:'#418793',foam:'#aed6ca',stone:'#eee1bf',
  canopy:['#6d9d5a','#87a859','#8cb56f'],leaf:'#457848',trail:'#f8e9be',
  fence:'#477045',gate:'#244e45',bed:'#b6663f',bank:'#467473'
}
const night={
  ground:'#17272b',hatch:'#48606349',court:'#203238',garden:'#2a5346',
  wall:'#14252c',roof:['#32454c','#2b3f45','#374d54','#34484e','#32464d'],
  light:'#cfdbce0d',shade:'#12242f3d',ridge:'#1a333d',copper:'#365f60',
  road:'#768488',edge:'#10232a',path:'#a3a99b',mark:'#aab1a6',rail:'#475257',
  river:'#1b5266',ripple:'#44849a',foam:'#2f738a',stone:'#496064',
  canopy:['#32624b','#365e4b','#345947'],leaf:'#1a4633',trail:'#9ca37b',
  fence:'#172f29',gate:'#e2deb3',bed:'#6f754a',bank:'#193645'
}
const tau=Math.PI*2
const bank=220.4
const bounds={x:-128,z:-204,w:472,h:548}

function water(c,p,rand){
  const light=p===day
  box(c,bank,-204,140,548,p.river)
  for(let i=0;i<5;i++){
    box(c,bank+i*1.07,-204,i===0 ? .73 : .28,548,i===0?p.bank:p.ripple)
  }
  for(let i=0;i<300;i++){
    const x=bank+rand()*105+5,z=rand()*520-200
    const width=2+7*rand()
    c.beginPath()
    c.moveTo(x,z)
    c.bezierCurveTo(x+.65,z+width/3,x-.67,z+width*.67,x,z+width)
    stroke(c,.23+rand()*.24,i%4?p.foam:p.ripple)
  }
  // Stone bridge to the north, lamplit bridge to the south.
  for(const z of [-112,255]){
    box(c,bank,z-5,115,10,p.bank)
    box(c,bank,z-4.33,115,8.66,p.stone)
    for(let i=0;i<5;i++){
      const x=bank+8+i*19.4
      for(const d of [-1,1]){
        polygon(c,p.bank,x-1.6,z+d*4.68,x,z+d*7.19,x+1.6,z+d*4.68)
        disc(c,x,z+d*4.55,.86,p.stone)
      }
    }
    for(const d of [-1,1])rule(c,bank,z+d*3.4,329,z+d*3.4,.29,p.edge)
  }
  // A small launch on the water gives the embankment a sense of scale.
  if(light)for(const [x,z,r] of [[244,121,-.18],[229,-8,.14],[254,183,.13]]){
    c.save()
    c.translate(x,z)
    c.rotate(r)
    for(const d of [-1,1]){
      rule(c,1.3*d,-4,4.4*d,9,.5,p.foam)
      rule(c,1.4*d,2,6*d,16,.22,p.ripple)
    }
    polygon(c,p.bank,-1.7,-3,0,-6,1.7,-3,1.27,5,-1.27,5)
    box(c,-1.21,-3,2.4,7,p.stone)
    box(c,-1.1,-.8,2.2,2.89,p.roof[0])
    c.restore()
  }
}

function tree(c,x,y,r,p,rand){
  const hue=p.canopy[Math.floor(rand()*3)]
  disc(c,x+.33*r,y+.36*r,.91*r,p.leaf)
  disc(c,x,y,r,hue)
  if(p===day){
    for(let i=0;i<6;i++)disc(c,x+.73*r*Math.sin(i),y+.69*r*Math.cos(i),.38*r,hue)
    c.beginPath()
    c.arc(x,y,r*.79,3.32,4.47)
    stroke(c,.29,'#c7d083')
  }
}

function park(c,p,rand){
  c.save()
  c.translate(centerX,centerZ)
  box(c,-43.5,-58.5,87,117,p.garden)
  // The four paths end at the same gates used by the walking controller.
  for(const d of [-1,1]){
    for(const sign of [-1,1]){
      const x=d<0?-32:3,z=sign<0?-48:3
      box(c,x,z,29,45,p.canopy[2])
      for(let j=0;j<12;j++){
        const angle=.33+j*.08
        disc(c,17.65*d*Math.sin(angle),17.65*sign*Math.cos(angle),.78,j%3?p.bed:p.trail)
      }
    }
  }
  c.beginPath()
  c.roundRect(-33,-48,66,96,12)
  stroke(c,3.62,p.trail)
  rule(c,0,-58.5,0,58.5,4.68,p.trail)
  rule(c,-43.5,0,43.5,0,4.68,p.trail)
  disc(c,0,0,16.75,p.trail)
  for(const [i,t] of pavilionSteps.entries()){
    if(i!==0&&i!==4&&i!==7)continue
    c.beginPath()
    for(let j=0;j<12;j++){
      const a=tau*(j+.5)/12
      c.lineTo(t.radius*Math.sin(a),t.radius*Math.cos(a))
    }
    c.closePath()
    fill(c,i===7?p.copper:p.stone)
    stroke(c,.43,p.gate)
  }
  for(let i=0;i<12;i++){
    const a=tau*(i+.5)/12
    rule(c,0,0,6.35*Math.sin(a),6.35*Math.cos(a),.28,p.gate)
  }
  c.restore()
  for(const t of parkTrees)tree(c,t.x,t.z,2.37+rand()*1.27,p,rand)
  for(const side of parkSides)for(const d of [-1,1]){
    const a=side.at(d*gateHalf),b=side.at(d*side.half)
    rule(c,a.x,a.z,b.x,b.z,.88,p.fence)
    const inner=side.at(d*gateHalf,2.39)
    rule(c,a.x,a.z,inner.x,inner.z,1.01,p.gate)
    box(c,a.x-1.03,a.z-1.03,2.06,2.06,p.gate)
    box(c,a.x-.42,a.z-.42,.84,.84,p.stone)
  }
}

// Draw small, irregular parcels with hipped roofs, dormers and chimneys.
// A repeated run of these becomes the wall of one perimeter block.
function parcels(c,p,rand){
  function house(x,y,w,d,vertical,copper=false){
    c.save()
    c.translate(x+(vertical?d:0),y)
    if(vertical)c.rotate(Math.PI/2)
    const hue=copper?p.copper:p.roof[Math.floor(rand()*p.roof.length)]
    box(c,0,0,w,d,p.wall)
    box(c,.25,.25,w-.5,d-.5,hue)
    const a=Math.min(d*.43,w*.29),b=w-a
    polygon(c,p.light,.35,.3,w-.35,.3,b,d/2,a,d/2)
    polygon(c,p.shade,w-.33,.35,w-.33,d-.35,b,d/2)
    if(p===day){
      rule(c,a,d/2,b,d/2,.27,p.ridge)
      for(let j=0;j<Math.floor(w/4.55);j++){
        const xx=(j+.5)*w/Math.floor(w/4.55)
        box(c,xx-.64,d*.75,1.28,1.02,p.ridge)
      }
      if(w>7){
        box(c,a-.5,d*.31,1.29,1.56,p.wall)
        box(c,a-.43,d*.29,1.02,.985,p.stone)
      }
    }
    c.restore()
  }
  function row(x,z,length,depth,vertical=false){
    let u=0
    while(u<length-.01){
      const size=10.72+6.6*rand()
      const width=length-u<size+7?length-u:size
      house(x+(vertical?0:u),z+(vertical?u:0),width,depth,vertical,rand()<.131)
      u+=width
    }
  }
  function court(x,z,w,h,style){
    const left=8+rand()*4,right=7+rand()*4
    row(x,z,w,6.1+rand()*1.8)
    if(style!==2)house(x,z+7,h-7,left,true)
    if(style!==1)house(x+w-right,z+7,h-7,right,true)
    const a=style===2?2:left+2.35,b=style===1?2:right+1.83
    const width=w-a-b,depth=h-11.31
    if(style===3){
      // A formal garden at the hotel and the post office.
      const mid=x+a+width/2,cz=z+9+depth/2
      box(c,x+a,z+9,width,depth,p.garden)
      for(const d of [-1,1])rule(c,x+a,cz+d*depth*.5,x+w-b,cz-d*depth*.5,1.3,p.court)
      disc(c,mid,cz,4.6,p.court)
      disc(c,mid,cz,3.2,p.copper)
    }else{
      box(c,x+a,z+9,width,depth,p.garden)
      if(style!==0){
        const annexX=style===2?x+a+width-9:x+a
        house(annexX,z+9,9,Math.min(11,depth),false,true)
      }
    }
    const trees=Math.max(2,Math.floor(width*depth/122))
    for(let i=0;i<trees;i++){
      const tx=rand()*(width-5),tz=rand()*(depth-5)
      if(style===1&&tx<9&&tz<10||style===2&&tx>width-11&&tz<10)continue
      if(style===3&&Math.abs(tx+2.5-width/2)<6&&Math.abs(tz+2.5-depth/2)<6)continue
      tree(c,x+a+2.5+tx,z+11.5+tz,1.91+rand()*1.12,p,rand)
    }
  }
  function courtyard(b){
    const x=b.x0+9.5,z=b.z0+9.5,w=b.x1-b.x0-19,h=b.z1-b.z0-19
    const d=11.2
    box(c,x,z,w,h,p.wall)
    box(c,x+d,z+d,w-d*2,h-d*2,p.court)
    const parcels=b.x0>0?[[.272,2],[.439,3],[.289,0]]:
      b.z0>0?[[.315,0],[.418,1],[.267,2]]:[[.377,1],[.292,0],[.331,2]]
    let y=z+d+2
    for(const [fraction,style] of parcels){
      const size=(h-2*d-4)*fraction
      court(x+d+2.45,y,w-2*d-4.9,size-1.3,style)
      y+=size
    }
    row(x,z,w,d)
    row(x,z+h-d,w,d)
    row(x,z+d,h-2*d,d,true)
    row(x+w-d,z+d,h-2*d,d,true)
  }

  // Recede the roofs beyond the playable perimeter into the paper or
  // dashboard ground. There are no driveable streets through this hatch.
  c.save()
  c.globalAlpha=p===day ? .258 : .64
  for(let i=0;i<8;i++){
    const d=10.4
    row(-32.8-i*13.8,-95,340,d,true)
    row(-32,237.7+i*14.1,251,d)
    row(-32,-112.2-i*13.8,251,d)
  }
  c.restore()
  for(const b of blocks)if(!b.park)courtyard(b)
  // The tram street narrows. Keep its two original projections and actual
  // shop party walls so the pickup is on the west and the café on the east.
  for(const [x,edges] of [
    [-20.4,[-65,-52,-39,-26,-15,-3,10,22,36,49,65]],
    [8.4,[-65,-54,-42,-30,-16,-4,11,24,37,52,65]]
  ]){
    for(let i=1;i<edges.length;i++)house(x,edges[i-1],edges[i]-edges[i-1],12,true)
  }
  row(-33.85,-87.5,12,22.5)
  row(-21.92,65,161,12.42,true)
  row(-20,-99.5,14,12)
  row(6,-99.5,213,12)
  row(-20,223.5,239,12)
  // Civic buildings facing their streets.
  for(const [x,z,w,d,v] of [
    [87.9,-99.5,36.2,12,false], [190.5,-16.9,33.8,12,true],
    [84.5,135.75,28.5,12,true], [87.74,223.5,36.52,12,false]
  ])house(x,z,w,d,v,true)
  // Towers and cupolas match the architect's eight corner parcels.
  for(const [x,z,r,slate] of [
    [92.51,64.51,4.33],[116.54,-67.46,2.81],[198.51,-64.51,4.5,true],[198.51,64.51,4.16],
    [13.49,91.49,4.5,true],[95.46,88.54,2.81],[10.54,203.46,2.81],[92.51,200.51,4.33]
  ]){
    disc(c,x,z,r,slate?'#44505b':p.copper)
    stroke(c,.51,p.gate)
    for(let j=0;j<8;j++){
      const a=j*tau/8,b=a+tau/8
      polygon(c,j<3?p.shade:j===5||j===6?p.light:p.ridge,
        x,z,x+Math.sin(a)*r,z+Math.cos(a)*r,x+Math.sin(b)*r,z+Math.cos(b)*r)
    }
    disc(c,x,z,r*.27,p.gate)
    disc(c,x-.16,z-.35,r*.133,p.stone)
  }
}

function lanes(c,p){
  c.lineCap=c.lineJoin='round'
  for(const [width,fill] of [[19.65,p.edge],[18.75,p.path],[12.72,p.edge],[11.74,p.road]]){
    for(const s of segments)rule(c,s.a.x,s.a.z,s.b.x,s.b.z,width,fill)
  }
  // Karmelitská narrows to ten metres between the granite kerbs.
  box(c,-8.4,-65,16.8,130,p.path)
  box(c,-5.27,-65,10.54,130,p.edge)
  box(c,-5,-65,10,130,p.road)
  for(const d of [-1,1]){
    rule(c,6.31*d,-65,6.31*d,65,.27,p.mark)
    rule(c,7.29*d,-65,7.29*d,65,.2,p.mark)
  }
  // Traffic markings at each approach, before adding the double tram rails.
  for(const {a,b} of segments){
    for(const [start,end] of [[a,b],[b,a]]){
      const dx=Math.sign(end.x-start.x),dz=Math.sign(end.z-start.z)
      const x=start.x+dx*8.7,z=start.z+dz*8.7
      for(let i=0;i<12;i++){
        const j=(i-5.5)*.91
        if(start.x===0&&dz!==0&&Math.abs(j)<.8)continue
        const u=x+dz*j,v=z+dx*j
        rule(c,u-dx*1.17,v-dz*1.17,u+dx*1.17,v+dz*1.17,.476,p.mark)
      }
    }
  }
  for(const x of [-.718,.718])rule(c,x,-92,x,222,.395,p.rail)
  for(let z=-91;z<222;z+=2.66)rule(c,-1.04,z,1.04,z,.269,p.rail)
  for(const z of [-92,222]){
    box(c,-2.36,z-1.07,4.72,2.14,p.rail)
    for(const x of [-2.4,2.4])box(c,x-.52,z-1.35,1.04,2.7,p.edge)
  }
}

export function printStreets(c,dark=false){
  const p=dark?night:day
  const rand=seed(197405)
  const {x,z,w,h}=bounds
  box(c,x,z,w,h,p.ground)
  for(let j=z-52;j<z+h;j+=3.8)rule(c,-122,j,-7,j+115,.31,p.hatch)
  water(c,p,rand)
  lanes(c,p)
  parcels(c,p,rand)
  park(c,p,rand)
}

export function radarPlate(){
  const {x,z,w,h}=bounds
  const c=surface(w*3,h*3)
  c.scale(3,3)
  c.translate(-x,-z)
  printStreets(c,true)
  return function imprint(ctx){ctx.drawImage(c.canvas,x,z,w,h)}
}
