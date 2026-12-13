import { MathUtils } from 'three'
import { buildWalkers, promenade } from './boulevard.js'
import { terraces } from './gardens.js'
import { createCast } from './citizens/cast.js'
import { dress } from './citizens/profiles.js'
import { prepareWardrobe } from './citizens/figure.js'
import { instantPhoto } from './citizens/print.js'
import { lookAt } from './citizens/passing.js'
import { counter, gallery, welcome } from './citizens/encounter-script.js'

const { PI, abs, sin, max }=Math
const { smoothstep }=MathUtils

// The street narrows at two parasols and two shop entrances. Reserve
// clearance for the clerk and the attendant's short trip to the gallery.
const east=terraces.map(z=>z<0?[welcome.z,max(z,gallery.z)]:[z,z])
function occupied(x,z) {
  if(x<0)return 1-smoothstep(abs(z-counter.z),1.29,3.951)
  let amount=0
  for(const [a,b] of east)amount=max(amount,1-smoothstep(max(0,a-z,z-b),1.31,3.98))
  return amount
}
function bounds(p) {
  return abs(p.x)>5.779&&abs(p.x)<7.106-.666*occupied(p.x,p.z)
}
function bend(p) {
  const factor=Math.sign(p.x)*(.281+.381*smoothstep(abs(p.x),6.124,7.049))
  const slope=(occupied(p.x,p.z+.01)-occupied(p.x,p.z-.01))/.02
  p.x-=factor*occupied(p.x,p.z)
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
 * 'cheer' (side = 1 or -1, optional maxDetail cap from 0 to 3),
 * 'print' (printUrl and printIndex optionally reuse the café negatives).
 *
 * const give = buildCitizen(scene,{ x:7, z:12, heading:-Math.PI/2, action:'print' })
 * give(time, player, camera, quality, { attention:1, extend:.8, hidePrint:false })
 *
 * All controls are sampled afresh per frame. Use 0..1 for gaze attention,
 * print extension, and camera raise. Pass hidden:true to omit this actor.
 * Use umbrella:true on a waiting, talking or sightseeing actor. The
 * encounter timeline can override x, z, heading, gaze target and gait.
 */
export function buildCitizen(scene,options={}) {
  const p=dress({x:0,z:0,style:2,action:'wait',...options})
  if(p.action==='print')p.handheld=instantPhoto(scene,options)
  const {x,z,heading}=p
  const handsFree=['wait','talk','view'].includes(p.action)&&p.bag!=='tote'
  const players=[p]
  const render=createCast(scene,players)
  return function update(time,player,camera,quality,pose={}) {
    p.hidden=pose.hidden
    p.x=pose.x??x
    p.z=pose.z??z
    p.heading=pose.heading??heading
    p.walk=pose.walk??0
    p.beat=pose.beat??0
    p.step=pose.step??0
    p.close=pose.close??0
    p.nod=pose.nod??0
    p.notice=pose.notice??0
    p.invitation=pose.invitation
    p.hold=pose.hold
    p.receive=pose.receive
    p.printCount=pose.printCount??options.printCount
    p.night=pose.night??options.night
    p.umbrella=handsFree&&(pose.umbrella??options.umbrella)
    p.extend=pose.extend??options.extend
    p.hidePrint=pose.hidePrint??options.hidePrint
    p.raise=pose.raise??options.raise
    lookAt(p,pose.lookAt??player,pose.lookAt?.y??camera?.position.y??1.74,pose.attention??options.attention)
    render(players,time,player,camera,quality)
  }
}
