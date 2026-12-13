// Scale drawing of a 305 mm pressing. The arm pivots above the platter,
// tracking the spiral from the outer lead-in to the run-out by the label.
export const spindle={x:370,y:372}
export const pivot={x:835,y:194}
export const rotationPeriod=1.8 // 33⅓ revolutions per minute
const reach=512
const dx=spindle.x-pivot.x,dy=spindle.y-pivot.y
const distance=Math.hypot(dx,dy)
const bearing=Math.atan2(dy,dx)
export const atRest=19.7

export function stylusAngle(progress){
  const r=276-158*Math.max(0,Math.min(1,progress))
  const spread=Math.acos((reach*reach+distance*distance-r*r)/(2*reach*distance))
  return (bearing-spread)*180/Math.PI-90
}

export function dialAngle(value){
  // The meter signal is already logarithmic, from −42 to −10 dBFS.
  return -35+70*Math.min(1,Math.max(0,value))
}

export function minutes(seconds){
  return Math.floor(seconds/60)+':'+String(Math.floor(seconds)%60).padStart(2,'0')
}
