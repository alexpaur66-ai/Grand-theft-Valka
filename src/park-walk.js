// Shared by the park renderer and the pedestrian controller. All dimensions
// are in metres, with Y measuring height above the road surface.
const { PI, cos, sin, abs, max, ceil } = Math
export const centerX = 159, centerZ = 146, lawn = .16
const halfWidth = 43.5, halfDepth = 58.5
export const gateHalf = 3.45

// Along runs along the fence, inward points into the garden. Each leaf swings
// in from a stone pier and leaves the middle of the gravel path unobstructed.
export const parkSides = Array.from({length:4}, (_,i)=>{
  const yaw = PI - i*PI/2
  const dx = Math.round(sin(yaw)), dz = Math.round(cos(yaw))
  const half = (i%2 ? halfDepth : halfWidth) - .35
  const depth = (i%2 ? halfWidth : halfDepth) - .35
  function at(along, inward=0) {
    return {
      x:centerX + dx*(depth-inward) - dz*along,
      z:centerZ + dz*(depth-inward) + dx*along
    }
  }
  const leaves = [-1,1].map(side=>{
    const swing = 69*PI/180, width = 2.98
    const hinge = at(side*width)
    const tip = at(side*width*(1-cos(swing)), width*sin(swing))
    return {side, hinge, tip, width, yaw:yaw+side*swing}
  })
  return {yaw, half, at, leaves}
})

export const parkTrees = []
export const parkLamps = []
export const parkBenches = []
let seed = 7833
const rand = () => (seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
for(const s of [-1,1]) {
  for(const z of [94,105,117,127,137,156,166,178,188,198])
    parkTrees.push({x:centerX+(37+rand()*3)*s,z:z+rand()*3-1.5})
  for(const x of [133,144,177,188])
    parkTrees.push({x:x+rand()*2-1,z:centerZ+(52+rand()*2)*s})
  for(const z of [112,134,158,180]) {
    parkLamps.push({x:centerX+35.5*s,z})
    parkBenches.push({x:centerX+35.5*s,z:z+3,yaw:-s*PI/2})
  }
  for(const x of [140,178]) {
    parkLamps.push({x,z:centerZ+s*50.5})
    parkBenches.push({x:x+3,z:centerZ+s*50.5,yaw:s>0?PI:0})
  }
  for(const q of [-1,1]) {
    for(const [u,v] of [[11,19],[15,26],[22,21],[25,32],[9,39]])
      parkTrees.push({x:centerX+u*s+rand()*2-1,z:centerZ+v*q+rand()*3-1.5})
    parkLamps.push({x:centerX+12*s,z:centerZ+12*q})
    parkLamps.push({x:centerX+3.1*s,z:centerZ+36*q})
  }
}

// The steps are concentric dodecagons. Share the radius and top of each
// tread with the renderer so elevation follows all four entrances.
const face = cos(PI/12)
const stageRadius = 6.49
export const pavilionSteps = Array.from({length:8},(_,i)=>({
  radius:stageRadius+(7-i)*.309,
  top:lawn+(1.54-lawn)*(i+1)/8
}))
export const pavilionPosts = Array.from({length:12},(_,i)=>{
  const angle=PI/12+i*PI/6
  return {
    angle,
    x:centerX+6.28*sin(angle),
    z:centerZ+6.28*cos(angle),
    opening:i%3===2
  }
})

export function parkHeight({x,z}) {
  const u=abs(x-centerX), v=abs(z-centerZ)
  if(u>halfWidth || v>halfDepth) return null
  if(max(u,v)>pavilionSteps[0].radius) return lawn
  // Project onto all twelve face normals, folded to the first quadrant.
  const extent=max(u,v,u*cos(PI/6)+.5*v,v*cos(PI/6)+.5*u)
  for(let i=pavilionSteps.length-1;i>=0;i--) {
    const {radius,top}=pavilionSteps[i]
    if(extent<=radius*face) return top
  }
  return lawn
}

export function parkBarriers() {
  const solids=[]
  function post({x,z},radius) {
    solids.push({x,z,hx:radius,hz:radius})
  }
  // The controller resolves a circular footprint against axis-aligned boxes.
  // Keep the boxes narrow around diagonal rails to leave the stairs clear.
  function rail(a,b,radius) {
    const dx=b.x-a.x, dz=b.z-a.z
    const count=dx && dz ? ceil(max(abs(dx),abs(dz))/.34) : 1
    for(let i=0;i<count;i++) {
      solids.push({
        x:a.x+dx*(i+.5)/count,z:a.z+dz*(i+.5)/count,
        hx:radius+abs(dx)/(2*count),hz:radius+abs(dz)/(2*count)
      })
    }
  }
  for(const {half,at,leaves} of parkSides) {
    for(const {side,hinge,tip} of leaves) {
      const pier=at(side*gateHalf)
      rail(pier,at(side*half),.28)
      post(pier,.48)
      rail(hinge,tip,.066)
    }
  }
  for(const tree of parkTrees)post(tree,.43)
  for(const lamp of parkLamps)post(lamp,.19)
  for(const {x,z,yaw} of parkBenches) {
    const vertical=abs(sin(yaw))>.5
    solids.push({x,z,hx:vertical ? .34 : 1,hz:vertical ? 1 : .34})
  }
  for(const [i,p] of pavilionPosts.entries()) {
    post(p,.204)
    if(!p.opening)rail(p,pavilionPosts[(i+1)%pavilionPosts.length],.077)
  }
  return solids
}
