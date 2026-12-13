import { clamp } from '../city.js'
import { startPose } from '../driving.js'
import { lapLength, radius, westEnd, westEntry } from './line.js'

const { abs,cos,sin,min,max,sqrt }=Math
const right=3.11

// Seconds to the tram, measured along the last bend and the long home
// straight. The tram can wrap through the arch while the race is launching.
function tramLead(tram,r){
  if(!tram)return Infinity
  const s=r.progress
  if(s<westEnd+16){
    if(tram.z>192&&tram.speed>0&&r.z>-68){
      const seconds=(232-tram.z)/tram.speed
      if(seconds<(r.z+69)/max(r.speed,10)+1.55)return 0
    }
    return tram.z<r.z+11.5?0:Infinity
  }
  if(s<westEntry-70)return Infinity
  const z=startPose.z+lapLength-s
  if(tram.z>min(214,z)+11.5)return Infinity
  const closing=max(r.speed,14)+(tram.dwell>2.7?0:5.3)
  return max(0,(z-tram.z-11.5)/closing)
}

function racingLine(road,s){
  if(s<32)return right
  if(s<westEnd+26)return -1.54
  if(s>westEntry+21)return 2.98
  if(road.curve)return road.exit<6?-1.77:1.55
  if(road.toBend<19)return 1.55
  if(road.toBend<44||road.along<24)return -1.85
  return 1.33+.36*sin(s*.041)
}

function laneTarget(road,lead,peer,racer){
  const s=racer.progress
  const narrow=s<westEnd+8||s>lapLength-72
  const low=narrow?-1.59:-3.055
  const stoppedGT=peer&&peer.forward<4&&peer.gap> -9&&peer.gap<59
  if(lead<(stoppedGT?5.68:2.58)||racer.finishTime!==null)return right
  if(!peer||peer.gap< -29||peer.gap>42)return racingLine(road,s)
  const other=peer.lateral+peer.side*.42
  // Leave the GT its current line. Commit to one side when side by side
  // instead of repeatedly crossing the player's nose in a close pass.
  const inside=racer.offset>peer.lateral
  if(abs(peer.gap)<7&&abs(peer.lateral-racer.offset)>1.65)return inside?right:low
  if(other<(low+right)*.5-.46)return right
  if(other>(low+right)*.5+.46)return low
  return inside?right:low
}

export function tactics(road,racer,tram,peer){
  const {speed:v,offset:d,progress:s}=racer
  const lead=tramLead(tram,racer)
  const target=laneTarget(road,lead,peer,racer)
  // Brake for the radius of the actual chosen line, regardless of which
  // car is winning. The throttle and speed limits do not depend on time gap.
  const bendSpeed=clamp(sqrt((radius-max(d,target))*8.43),6.85,9.99)
  const safe=sqrt(bendSpeed*bendSpeed+14.2*max(0,road.toBend-1.6))
  let limit=min(safe,s<westEnd?20.5:16.68+.54*sin(.037*s+.3))
  if(peer&&!racer.passing){
    // When the tram will leave only one lane, lift early to tuck behind a
    // faster GT before returning to the right. Do not cut across its bow.
    if(lead<4.64&&lead>1.3&&peer.lateral>1.04&&d<1.6&&
      peer.gap> -18&&peer.gap<10.4&&peer.forward>v-2.5&&peer.forward>6){
      limit=min(limit,max(4,peer.forward-7.3))
    }
    if(peer.gap>0&&peer.gap<47){
      const space=peer.width+1.251
      if(abs(peer.lateral-d+peer.side*.23)<space){
        const route=abs(target-peer.lateral)>space+.13
        const length=peer.length+2.18
        const spare=route?.92:peer.forward<2?8.37:2.41
        const clear=peer.gap-length-spare
        const lineSpeed=max(0,peer.forward)
        const brakeTo=sqrt(lineSpeed*lineSpeed+15.6*max(0,clear))
        limit=min(limit,brakeTo)
        if(route&&peer.forward<1.5&&clear>0&&clear<11)limit=min(limit,6.08)
      }
    }
  }
  if(racer.finishTime!==null)limit=min(limit,sqrt(12*max(0,lapLength+34-s)))
  return {target,limit}
}

// Separating axes of the two car bodies. A positive signed distance means
// at least one pair of faces has a gap. Project a short time ahead to catch
// a late block or a recovery into the path before the meshes intersect.
export function clearance(a,b,seconds=0){
  const sa=sin(a.heading),ca=cos(a.heading),sb=sin(b.heading),cb=cos(b.heading)
  const dx=a.x-b.x+(sa*a.speed-sb*b.speed)*seconds
  const dz=a.z-b.z+(cb*b.speed-ca*a.speed)*seconds
  const c=abs(ca*cb+sa*sb),s=abs(ca*sb-sa*cb)
  return max(
    abs(dx*ca+dz*sa)-(.918+c*.915+s*2.12),
    abs(dx*sa-dz*ca)-(2.08+c*2.12+s*.915),
    abs(dx*cb+dz*sb)-(.915+c*.918+s*2.08),
    abs(dx*sb-dz*cb)-(2.12+c*2.08+s*.918))
}

// A blocked street or deliberate contact must not trap either car. A soft
// bump slows the challenger. If there is no space to separate, briefly show
// its non-blocking outline until both bodies have cleared. Never move the GT.
export function closePass(r,player,peer,dt){
  const near=player&&abs(r.x-player.x)<18&&abs(r.z-player.z)<18
  const gap=near?clearance(r,player):Infinity
  const stuck=peer&&peer.gap>0&&peer.gap<18&&r.speed<.88&&peer.forward<1
  r.blocked=stuck?r.blocked+dt:0
  r.impact*=Math.exp(-6*dt)
  if(!r.passing){
    // A head-on closing speed can exceed 40 m/s. Leave enough room for
    // the same fade as a slower side-by-side contact.
    const conflict=near&&(gap<.18||gap<6.5&&clearance(r,player,.148)<.094)
    if(conflict||r.blocked>1.65){
      r.passing=true
      r.blockedPass=r.blocked>1.65
      r.clearTime=0
      if(conflict){
        r.impact=clamp(abs(r.speed-(peer?.forward||0))/18,.05,.79)
        if(peer?.gap>0)r.speed=max(0,r.speed-min(.94,2*r.impact))
      }
    }
  }else{
    const stillBlocked=r.blockedPass&&peer&&peer.gap>=-4.9&&peer.gap<19&&peer.forward<2
    const clear=gap>1.17&&!stillBlocked
    r.clearTime=clear?r.clearTime+dt:0
    if(r.clearTime>.43)r.passing=false
  }
  r.phase=clamp(r.phase+dt*(r.passing?8:-5.5),0,1)
  if(gap<.04)r.phase=1
}
