import { distance } from '../city.js'
import { circuit, stops } from '../journey.js'
import { silverRoute, views } from '../landmarks.js'
import { circuitLegs } from './projection.js'
import { disc, fill, gold, ink, paper, polygon, red, rounded, rule, stroke, teal, text } from './ink.js'
import { marker } from './symbols.js'

// Locations are world metres. Caption anchors are in the margin or in
// courtyards, leaving the street, its traffic and the travel line free.
const story=[
  {place:stops.river,caption:'Vltava quay',icon:'film',x:526,y:190},
  {place:stops.park,caption:'Kampa south gate',icon:'film',x:505,y:752},
  {place:stops.pickup,caption:'Fotografie',icon:'camera',x:215,y:321},
  {place:stops.delivery,caption:'Kavárna',icon:'cup',x:215,y:195}
]
const photoAnchors={
  tower:[224,371],studio:[213,320],bridge:[516,181],spires:[524,382],
  pavilion:[505,545],eastGate:[666,696],audience:[505,581]
}
function photoStop(place){
  const [x,y]=photoAnchors[place.id]
  const icon=place.id==='eastGate'?'gate':place.id==='audience'?'show':'camera'
  return {x,y,place,icon,caption:place.name}
}
const collector=views.map(photoStop)
const slides=silverRoute.map(photoStop)
const northGate={x:503,y:435,icon:'gate',caption:'North gate',place:views.find(v=>v.id==='pavilion').approach}

function path(c,view,points){
  c.beginPath()
  for(let i=0;i<points.length;i++){
    const p=view.project(points[i])
    if(i===0)c.moveTo(p.x,p.y)
    else c.lineTo(p.x,p.y)
  }
}

function travel(c,view,points,onFoot){
  if(points.length<2)return
  const wide=view.full?1:1.18
  c.save()
  path(c,view,points)
  if(onFoot){
    c.setLineDash([.01,13*wide])
    stroke(c,10.8*wide,ink)
    stroke(c,6.3*wide,gold)
  }else{
    if(view.full)stroke(c,15.2,paper)
    stroke(c,12.4*wide,'#182927')
    stroke(c,7.8*wide,gold)
    // Keep chevrons away from corners, the player, and the destination.
    for(let i=1;i<points.length;i++){
      const a=view.project(points[i-1]),b=view.project(points[i])
      const length=Math.hypot(b.x-a.x,b.y-a.y)
      const n=Math.floor((length-38)/(view.full?98:138))
      for(let j=0;j<n;j++){
        const t=(j+.5)/n
        c.save()
        c.translate(a.x+t*(b.x-a.x),a.y+t*(b.y-a.y))
        c.rotate(Math.atan2(b.y-a.y,b.x-a.x))
        polygon(c,ink,5.7,0,-3,4,-.78,0,-3,-4)
        c.restore()
      }
    }
  }
  c.restore()
}

function bearing(c,view,place){
  const actual=place.view??place
  if(!actual.subject||!actual.radius)return
  const [x,,z]=actual.subject,p=view.project(place)
  const angle=Math.atan2(z-place.z,x-place.x)-view.bearing
  const r=actual.radius*view.scale
  c.save()
  c.translate(p.x,p.y)
  c.beginPath()
  c.arc(0,0,r,0,Math.PI*2)
  fill(c,view.full?'#e1a32224':'#f1cc5034')
  c.setLineDash([4.3,4.7])
  stroke(c,2,view.full?'#714622a1':'#fff3bba4')
  c.setLineDash([])
  c.rotate(angle)
  c.beginPath()
  c.moveTo(0,0)
  c.arc(0,0,Math.max(32,r),-.35,.35)
  c.closePath()
  fill(c,view.full?'#a433243e':'#ffce5464')
  c.restore()
}

export function routes(c,view,state){
  const {journey,nav,car}=state
  if(journey.race){
    c.save()
    for(const [i,points] of circuitLegs.entries()){
      path(c,view,points)
      const completed=i+1<journey.index
      stroke(c,view.full?8:7,view.full?paper:ink)
      stroke(c,view.full?5:3.75,completed?'#40917c':view.full?'#b74b33':'#fca376')
    }
    c.restore()
  }
  if(journey.view)bearing(c,view,journey.view)
  if(car.active&&journey.pin?.view?.approach){
    travel(c,view,[journey.pin.view.approach,journey.pin.view],true)
  }
  travel(c,view,nav.points,!car.active)
}

function caption(c,p,stop,current,done){
  const {x,y,caption}=stop
  const width=Math.min(184,Math.ceil(caption.length*9.4)+19)
  const h=27
  if(Math.abs(x-p.x)>width*.5+22){
    const dir=Math.sign(x-p.x)
    const edge=x-dir*(width*.5-1)
    rule(c,p.x+dir*11,p.y,edge,y,3.8,paper)
    rule(c,p.x+dir*11,p.y,edge,y,1.7,current?ink:done?teal:red)
  }
  rounded(c,x-width*.5,y-h*.5,width,h,3.5,current?ink:paper)
  stroke(c,1.96,current?gold:done?teal:red)
  text(c,caption,x,y-.45,21.5,current?gold:ink,{max:width-11})
}
function showPlace(c,view,stop,goal,done=false){
  const p=view.project(stop.place)
  const current=goal&&distance(goal,stop.place)<1
  if(view.full)caption(c,p,stop,current,done)
  else if(!current){
    const d=Math.hypot(p.x-200,p.y-200)
    if(d>148||d<44)return false
  }
  if(!current){
    if(view.full)marker(c,p,stop.icon,false,false,done)
    else{
      c.save()
      c.translate(p.x,p.y)
      c.scale(.81,.81)
      marker(c,{x:0,y:0},stop.icon,false,true,done)
      c.restore()
    }
  }
  return current
}

export function destinations(c,view,state){
  const {journey,nav,album,car,pinOverride}=state
  const goal=pinOverride===undefined?nav.goal:pinOverride
  let icon='target'
  if(journey.race){
    for(const [i,p] of circuit.entries()){
      const pos=view.project(p)
      if(goal&&distance(goal,p)<1)icon=i+1
      else if(view.full)marker(c,pos,i+1,false,false,i<journey.index)
    }
  }else{
    let places=story
    if(journey.mode==='free')places=collector
    else if(journey.silver)places=slides
    else if(journey.mode==='run')places=story.slice(2)
    for(const [i,stop] of places.entries()){
      const done=journey.mode==='free'?!!album?.shots?.[stop.place.id]:journey.silver&&i<journey.index
      // The parking marker is on the rails. Pickup moves to the actual door.
      const here=journey.stage==='studio'&&stop.place===stops.pickup?{...stop,place:stops.studio}:stop
      if(showPlace(c,view,here,goal,done))icon=stop.icon
    }
    if(car.active&&journey.pin?.view?.approach){
      if(showPlace(c,view,northGate,goal))icon='gate'
    }
  }
  if(!goal)return
  const p=view.pin(goal)
  if(distance(goal,state.player)*view.scale<(view.full?24:29)){
    const r=view.full?24:34
    c.beginPath()
    c.arc(p.x,p.y,r,0,2*Math.PI)
    stroke(c,8,ink)
    stroke(c,4.75,gold)
  }else marker(c,p,icon,true,!view.full)
}
