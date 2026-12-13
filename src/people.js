import { MathUtils } from 'three'
import { buildWalkers, promenade } from './boulevard.js'
import { terraces } from './gardens.js'
import { createCast } from './citizens/cast.js'
import { dress } from './citizens/profiles.js'
import { prepareWardrobe } from './citizens/figure.js'
import { instantPhoto } from './citizens/print.js'
import { lookAt } from './citizens/passing.js'

const { PI, abs, sin, max }=Math
const { smoothstep }=MathUtils

// The street narrows at the two parasols. Separate entering and returning
// paths still fit between the bentwood chairs and the cast iron bollards.
function occupied(z) {
  let amount=0
  for(const table of terraces)amount=max(amount,1-smoothstep(abs(z-table),1.31,3.98))
  return amount
}
function bounds(p) {
  return abs(p.x)>5.779&&abs(p.x)<7.106-(p.x>0?.666*occupied(p.z):0)
}
function bend(p) {
  if(p.x<0)return
  const factor=.281+.381*smoothstep(p.x,6.124,7.049)
  const slope=(occupied(p.z+.01)-occupied(p.z-.01))/.02
  p.x-=factor*occupied(p.z)
  p.heading-=Math.atan(factor*slope)
}

// Follow continuous hairpins at the ends of the street. Each flow has
// a common average speed, so slower walkers are never walked through.
export function streetCrowd() {
  const people=[]
  for(const side of [-1,1]) {
    const path=promenade(6.103*side,-62.91*side,side>0?0:PI,125.82,.474)
    for(let i=0;i<8;i++) {
      const n=i*2+(side>0?1:0)
      people.push({
        path,route:bend,bounds,start:path.length*(i+.33+.207*sin(n*1.73))/8,
        speed:side>0?1.289:1.215,group:n*2.39,phase:(n*.397+.1)%1,
        style:[7,0,6,9,10,3,2,1,5,8,4,11,1,2,0,7][n],
        stride:1.331+(n%4)*.03,size:.945+(n*7%5)*.029,
        bag:n%5===1?'satchel':n%4===2?'pack':n===7?'tote':'none'
      })
    }
  }
  // Seats and cup positions match gardens.js. The two sides of each table
  // have opposite listening and speaking phases but independent gaze.
  for(const [i,z] of terraces.entries())for(const side of [-1,1]) {
    people.push({
      x:7.16,z:z+.623*side,action:'sit',seat:.629,heading:side===1?PI:0,
      group:i*2.47+.608,side,style:i?(side>0?4:3):(side>0?1:2)
    })
  }
  return people
}
export function buildPeople(scene) {
  prepareWardrobe()
  return buildWalkers(scene,streetCrowd(),.15)
}

/**
 * Place a scripted adult by their soles, in metres (y=.148 pavement).
 * Heading rotates from +Z toward +X in radians. Styles 0 to 11. Actions
 * 'wait', 'view', 'talk', 'sit' (seat = world y), 'guidebook', 'photo',
 * 'print' (printUrl and printIndex optionally reuse the café negatives).
 *
 * const give = buildCitizen(scene,{ x:7, z:12, heading:-Math.PI/2, action:'print' })
 * give(time, player, camera, quality, { attention:1, extend:.8, hidePrint:false })
 *
 * All controls are sampled afresh per frame. Use 0..1 for gaze attention,
 * print extension, and camera raise. Pass hidden:true to omit this actor.
 * Use umbrella:true on a waiting, talking or sightseeing actor.
 */
export function buildCitizen(scene,options={}) {
  const p=dress({x:0,z:0,style:2,action:'wait',...options})
  if(p.action==='print')p.handheld=instantPhoto(scene,options)
  const handsFree=['wait','talk','view'].includes(p.action)&&p.bag!=='tote'
  const players=[p]
  const render=createCast(scene,players)
  return function update(time,player,camera,quality,pose={}) {
    p.hidden=pose.hidden
    p.night=pose.night??options.night
    p.umbrella=handsFree&&(pose.umbrella??options.umbrella)
    p.extend=pose.extend??options.extend
    p.hidePrint=pose.hidePrint??options.hidePrint
    p.raise=pose.raise??options.raise
    lookAt(p,player,camera?.position.y??1.74,pose.attention??options.attention)
    render(players,time,player,camera,quality)
  }
}
