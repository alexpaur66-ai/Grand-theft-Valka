// Plan coordinates are metres. North is -Z. All travel, routing and maps
// use the same nine junctions. The tram street is a metre narrower.
export const avenues = [0, 106, 212]
export const streets = [-78, 78, 214]
export const nodes = streets.flatMap((z,j)=>avenues.map((x,i)=>({x,z,id:j*3+i})))
export const distance = (a,b)=>Math.hypot(a.x-b.x,a.z-b.z)
export const clamp = (x,lo,hi)=>Math.max(lo,Math.min(x,hi))
export const wrap = a=>Math.atan2(Math.sin(a),Math.cos(a))
export const headingTo = (from,to)=>Math.atan2(to.x-from.x,from.z-to.z)
export const headingVector = a=>({x:Math.sin(a),z:-Math.cos(a)})
export const box = (x0,z0,x1,z1)=>({x:(x0+x1)/2,z:(z0+z1)/2,hx:(x1-x0)/2,hz:(z1-z0)/2})
export const blocks = []
export const segments = []
for(let j=0;j<3;j++){
  for(let i=0;i<3;i++){
    const a=nodes[j*3+i]
    const connect=(b,v,name)=>segments.push({a,b,v,name,length:distance(a,b)})
    if(j<2)connect(nodes[a.id+3],true,['Karmelitská','Újezd','Nábřeží'][i])
    if(i<2)connect(nodes[a.id+1],false,['Mostecká','Na Kampě','Vítězná'][j])
    if(i<2&&j<2)blocks.push({x0:a.x,x1:avenues[i+1],z0:a.z,z1:streets[j+1],park:i===1&&j===1})
  }
}
export const walkLimits={minX:-9.1,maxX:220.12,minZ:-87.1,maxZ:223.1}
const outerRoad = [
  box(-30,-130,-6,254),box(218,-130,252,254),
  box(-6,-130,218,-84),box(-6,220,218,254)
]
export const roadLimits=[
  ...outerRoad, ...blocks.map(b=>box(b.x0+6,b.z0+6,b.x1-6,b.z1-6)),
  box(-6,-65,-5,65),box(5,-65,6,65)
]
export const walls=[
  ...blocks.filter(b=>!b.park).map(b=>box(b.x0+9.5,b.z0+9.5,b.x1-9.5,b.z1-9.5)),
  box(8.15,-65,21.5,65),box(-21.5,-65,-8.15,65)
]
export function isCobbled(x,z){return Math.abs(x)<=5 && Math.abs(z)<65}
export function inBox(p,b,extra=0){return Math.abs(p.x-b.x)<b.hx+extra && Math.abs(p.z-b.z)<b.hz+extra}
export const onPavement=p=>roadLimits.some(b=>inBox(p,b))

// The projection is also used to put a stranded vehicle back on its lane.
export function project(p,s){
  return {x:clamp(p.x,s.a.x,s.b.x),z:clamp(p.z,s.a.z,s.b.z)}
}
export function nearestRoad(p){
  let best
  for(const s of segments){
    const q=project(p,s), d=distance(p,q)
    if(!best||d<best.distance)best={...q,distance:d,road:s}
  }
  return best
}
export function location(p){
  if(p.x>194)return 'Nábřeží'
  if(p.z>84&&p.z<208&&p.x>97)return 'Sady Na Kampě'
  if(p.z>-65&&p.z<65&&p.x<12)return 'Malá Strana'
  return nearestRoad(p).road.name
}

const neighbors=nodes.map(n=>segments.filter(s=>s.a===n||s.b===n).map(s=>s.a===n?s.b:s.a))
// Pre-compute short paths between the junctions; retain alternatives so
// the arrival heading does not cause a spontaneous U-turn at a crossing.
const paths=nodes.map(start=>nodes.map(end=>{
  const result=[]
  const visit=(n,list)=>{
    if(n===end){result.push(list);return}
    for(const next of neighbors[n.id]){
      if(distance(next,end)<distance(n,end))visit(next,[...list,next])
    }
  }
  visit(start,[start])
  return result
}))
function simplify(list){
  const out=[]
  for(const p of list){
    const last=out.at(-1), before=out.at(-2)
    if(last && distance(last,p)<.01)continue
    if(before){
      const cross=(last.x-before.x)*(p.z-last.z)-(last.z-before.z)*(p.x-last.x)
      const dot=(last.x-before.x)*(p.x-last.x)+(last.z-before.z)*(p.z-last.z)
      if(Math.abs(cross)<.01 && dot>0)out.pop()
    }
    out.push(p)
  }
  return out
}

export function pathLength(points){
  let length=0
  for(let i=1;i<points.length;i++)length+=distance(points[i-1],points[i])
  return length
}
export function planRoute(start,goal,heading,{avoidUTurns=false}={}){
  const source=nearestRoad(start), dest=nearestRoad(goal)
  let best,score=Infinity
  function evaluate(list){
    const path=simplify(list)
    const meters=pathLength(path)
    let cost=meters
    for(let i=1;i<path.length;i++){
      const delta=headingTo(path[i-1],path[i])
      const previous=i===1?heading:headingTo(path[i-2],path[i-1])
      if(previous==null) continue
      const turn=Math.abs(wrap(delta-previous))
      // For a chosen sightseeing route prefer a forward loop around one
      // block over turning the car around on narrow tram tracks.
      if(turn>2.5)cost+=avoidUTurns?325:i===1?62:140
      else if(turn>.6)cost+=5
    }
    if(cost<score){score=cost;best={points:path,meters}}
  }
  // Near a junction both streets are valid entrances. Prefer the one
  // already being traversed rather than switching at the middle of a turn.
  for(const street of segments){
    const q=project(start,street)
    // A neighbouring collinear segment starts several metres ahead until
    // we cross its end. Snapping to that endpoint would skip approach distance.
    if(street!==source.road&&(street.v?q.z!==start.z:q.x!==start.x))continue
    const aligned=heading!=null&&Math.abs(street.v?Math.cos(heading):Math.sin(heading))>.82
    if(distance(start,q)>Math.max(source.distance+1.6,aligned?6:0))continue
    const to={x:dest.x,z:dest.z}
    if(street===dest.road)evaluate([q,to])
    for(const a of [street.a,street.b]){
      for(const b of [dest.road.a,dest.road.b]){
        for(const middle of paths[a.id][b.id])evaluate([q,...middle,to])
      }
    }
  }
  return best
}

// Return the first bend with a forward approach. Include an explicit U-turn
// if the current heading faces away from the destination.
export function nextTurn(route,heading){
  const pts=route.points
  if(pts.length<2)return {type:'arrive',distance:0}
  const angle=headingTo(pts[0],pts[1])
  if(Math.abs(wrap(angle-heading))>2.38 && distance(pts[0],pts[1])>5)
    return {type:'return',distance:0}
  if(pts.length===2)return {type:'arrive',distance:route.meters}
  const change=wrap(headingTo(pts[1],pts[2])-angle)
  return {type:Math.abs(change)>2.7?'return':change>0?'right':'left',distance:distance(pts[0],pts[1])}
}
