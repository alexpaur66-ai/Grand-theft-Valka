import { paints } from '../storage.js'
import { box, disc, fill, gold, ink, paper, polygon, red, rounded, rule, stroke, teal, text } from './ink.js'

// Vector glyphs stay crisp on the dashboard and on the full printed page.
export function glyph(c,kind,x,y,r,color){
  c.save()
  c.translate(x,y)
  c.scale(r/10,r/10)
  c.lineCap=c.lineJoin='round'
  c.strokeStyle=c.fillStyle=color
  if(kind==='camera'){
    rounded(c,-10,-6,20,13.4,2,color)
    box(c,-5,-9,10,5,color)
    c.beginPath()
    c.arc(0,.72,4.54,0,Math.PI*2)
    stroke(c,1.96,c.backgroundInk||ink)
    box(c,6,-4,2,1.75,c.backgroundInk||ink)
  }else if(kind==='cup'){
    c.beginPath()
    c.arc(5,0,3.8,0,Math.PI*2)
    stroke(c,2,color)
    c.beginPath()
    c.moveTo(-8,-3)
    c.lineTo(5.5,-3)
    c.quadraticCurveTo(6,5,-1,5)
    c.quadraticCurveTo(-8,5,-8,-3)
    fill(c,color)
    rule(c,-9,7,8,7,1.8,color)
    for(const xx of [-4,1])rule(c,xx,-6,xx+1,-9,1.64,color)
  }else if(kind==='film'){
    rounded(c,-9,-8,18,16,2,color)
    const cut=c.backgroundInk||ink
    box(c,-5,-4,10,8,cut)
    for(const yy of [-6.5,4.5])for(let xx=-7;xx<7;xx+=4)box(c,xx,yy,2,2,cut)
  }else if(kind==='check'){
    c.beginPath()
    c.moveTo(-7,.46)
    c.lineTo(-2,6)
    c.lineTo(8,-6)
    stroke(c,3.85,color)
  }else if(kind==='show'){
    rounded(c,-9,-8,18,13,1.6,color)
    polygon(c,c.backgroundInk||ink,-3,-5,4,-1.5,-3,2)
    rule(c,-5,8,5,8,1.91,color)
  }else if(kind==='gate'){
    rule(c,-7,7,-7,-2,2.4,color)
    rule(c,7,7,7,-2,2.4,color)
    c.beginPath()
    c.moveTo(-7,-3)
    c.quadraticCurveTo(0,-12,7,-3)
    stroke(c,2.4,color)
  }else if(kind==='diamond'){
    polygon(c,color,0,-8,8,0,0,8,-8,0)
  }
  c.restore()
}

export function marker(c,p,kind,active=false,dark=false,done=false){
  const inner=active?gold:done?teal:dark?'#183338':red
  const foreground=active?ink:done?'#d8ffdf':paper
  const r=dark?17.2:14.5
  c.save()
  c.translate(p.x,p.y)
  if(active){
    c.save()
    c.rotate(Math.PI/4)
    rounded(c,-r*.956,-r*.956,1.912*r,1.912*r,3.65,ink)
    if(!dark)stroke(c,2,paper)
    rounded(c,-r*.748,-r*.748,1.496*r,1.496*r,1.81,inner)
    c.restore()
  }else{
    disc(c,0,0,r,inner)
    stroke(c,dark?2.45:2.24,done?'#8ec9aa':paper)
  }
  if(kind==='target'){
    disc(c,0,0,5.25,ink)
    disc(c,0,0,2.12,gold)
  }else if(typeof kind==='number'){
    text(c,String(kind),0,-.8,19.5,foreground)
  }else{
    c.backgroundInk=inner
    glyph(c,done&&!active?'check':kind,0,0,dark?10:9.55,foreground)
    delete c.backgroundInk
  }
  c.restore()
}

function carSymbol(c,p,angle,scale,color,active){
  c.save()
  c.translate(p.x,p.y)
  c.rotate(angle)
  c.scale(scale,scale)
  // Outer light keyline, dark rubber, painted body and backlit glass.
  rounded(c,-10.65,-17.35,21.3,34.7,5.55,ink)
  stroke(c,2.35,'#fff6d8')
  rounded(c,-8.46,-15.52,16.92,31.04,3.19,color)
  polygon(c,'#183441',-6.3,-9.6,6.3,-9.6,5,-3.22,-5,-3.22)
  polygon(c,'#152c36',-4.9,5.13,4.9,5.13,6.25,9.78,-6.25,9.78)
  for(const d of [-1,1]){
    rule(c,6.91*d,-5.45,6.91*d,5.45,1.32,'#112533')
    box(c,4.88*d-1.6,-14,3.2,1.45,'#fff7dd')
    box(c,5.68*d-1.8,12.61,3.6,1.81,'#9e3026')
  }
  if(active){
    polygon(c,'#fffdf3',0,-27,12,-11.7,0,-15.8,-12,-11.7)
    stroke(c,2.38,ink)
  }
  c.restore()
}
function arrow(c,p,angle,r,paint,edge,outer){
  c.save()
  c.translate(p.x,p.y)
  c.rotate(angle)
  c.scale(r/16,r/16)
  polygon(c,paint,0,-18,13.79,13.9,0,8.29,-13.79,13.9)
  if(outer)stroke(c,6,outer)
  stroke(c,3.1,edge)
  c.restore()
}

function tramBody(c,x,y,angle,length,width){
  c.save()
  c.translate(x,y)
  c.rotate(angle)
  c.scale(width/12,length/42)
  rounded(c,-6,-21,12,42,4,ink)
  stroke(c,1.7,'#fff5d9')
  rounded(c,-4.7,-19.5,9.4,39,2.6,'#dd4938')
  for(const k of [-1,1])box(c,-3,k*15-1.5,6,3,'#fff2bf')
  polygon(c,'#ffe7c0',0,-7,3.5,0,0,7,-3.5,0)
  polygon(c,red,0,-3.5,1.82,0,0,3.5,-1.82,0)
  c.restore()
}

function inView(p,r){
  return (p.x-200)**2+(p.y-200)**2<r*r
}

export function traffic(c,view,{solids=[],tram}){
  const {full,project,bearing,scale}=view
  for(const b of solids){
    if(!b.traffic||b.x>220||b.x<-12)continue
    const p=project(b)
    if(!full&&!inView(p,210))continue
    const across=b.hx>b.hz
    const length=Math.max(9,Math.max(b.hx,b.hz)*scale*2)
    const width=length*.532
    c.save()
    c.translate(p.x,p.y)
    c.rotate((across?Math.PI/2:0)-bearing)
    rounded(c,-width/2,-length/2,width,length,1.87,full?'#576864':'#e6e5d9')
    stroke(c,1.35,full?paper:ink)
    c.restore()
  }
  if(tram&&tram.z>-96&&tram.z<224){
    const p=project(tram)
    if(full||inView(p,245)){
      tramBody(c,p.x,p.y,-bearing,Math.max(33,tram.hz*2*scale),full?10.6:Math.max(13,tram.hx*2.35*scale))
    }
  }
}

export function orientation(c,view,state){
  const {full,project,bearing}=view
  const {player,car,heading,settings,ghost,rivals=[]}=state
  const color=paints[settings?.paint??0]?.[1]??'#ff870e'
  if(!car.active){
    const p=project(car)
    if(full||inView(p,206))carSymbol(c,p,car.heading-bearing,full?.84:1.04,color,false)
  }
  if(ghost){
    const p=project(ghost)
    c.save()
    c.globalAlpha=.72
    arrow(c,p,ghost.heading-bearing,full?12:18,'#cde8ed',ink,'#fff9e7')
    c.restore()
  }
  for(const rival of rivals){
    if(rival.active===false)continue
    const p=project(rival)
    if(!full&&!inView(p,210))continue
    const dye=rival.color??'#d83e3d'
    arrow(c,p,(rival.heading??0)-bearing,full?13:18,dye,ink,paper)
  }
  const p=project(player)
  if(car.active)carSymbol(c,p,heading-bearing,full?.95:1.46,color,true)
  else arrow(c,p,heading-bearing,full?16:23,'#fffef1',ink,paper)
}

export function key(c,{car},hasRivals){
  carSymbol(c,{x:39,y:873},Math.PI/2,.61,'#ff870e',car.active)
  text(c,car.active?'YOU':'GT',74,872,17,ink)
  rule(c,118,872,157,872,8,ink)
  rule(c,118,872,157,872,4.75,gold)
  text(c,'ROUTE',187,872,17,ink)
  tramBody(c,249,872,Math.PI/2,31,9)
  text(c,'TRAM',291,872,17,ink)
  if(hasRivals)arrow(c,{x:343,y:872},Math.PI/2,10,red,ink,paper)
  else{
    c.save()
    c.translate(342,872)
    c.scale(.703,.703)
    marker(c,{x:0,y:0},'camera')
    c.restore()
  }
  text(c,hasRivals?'RIVAL':'PHOTO',384,872,17,ink)
  rule(c,531,872,653.5,872,5,ink)
  rule(c,561.6,872,592.2,872,3,paper)
  rule(c,622.9,872,653.5,872,3,paper)
  for(const x of [531,653.5])rule(c,x,866,x,879,2.2,ink)
  text(c,'50 m',685,872,18,ink)
}
