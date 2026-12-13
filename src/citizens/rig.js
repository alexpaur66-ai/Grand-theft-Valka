import { Euler, MathUtils, Matrix4, Quaternion, Vector3 } from 'three'
import { createHandling } from './handling.js'

const { PI, sin, cos, abs, min, max, sqrt, acos, atan2, hypot } = Math
const { smoothstep, clamp } = MathUtils
const tau = PI * 2

// Bind pose, in metres relative to the hips, with +Z facing forward.
// Left and right each use a chain of six joints. Eye and jaw motion use
// the same bind point as the skull, and every grip has its own prop joint.
export const body=0, head=1, lids=2, jaw=3, pelvis=4, prop=5
export const limbs = [6,12]
export const bind = [
  [0,0,0],[0,.66,.028],[0,.66,.028],[0,.66,.028],[0,0,0],[0,0,0]
]
const shoulder=.19, upper=.3, forearm=.254
const hip=.083, leg=.432, sole=.086, toe=.166, heel=-.066
for (const s of [-1,1]) {
  bind.push([s*shoulder,.444,0],[s*shoulder,.444-upper,0],[s*shoulder,.444-upper-forearm,0],
    [s*hip,0,0],[s*hip,-leg,0],[s*hip,-2*leg,0])
}

export const fingers=[bind.length,bind.length+1]
for(const i of limbs)bind.push([bind[i+2][0],bind[i+2][1]-.086,0])
// The two scripted performances can lift the cheeks and the lip corners
// independently of the jaw, and release each thumb from the edge of a print.
export const expression=bind.length, thumbs=[expression+1,expression+2]
bind.push(bind[head])
for(const i of limbs)bind.push([bind[i+2][0],bind[i+2][1]-.039,.021])

// A glance is short and led by the eyes. The head follows slightly
// later. Both remain continuous as a player comes to a stop or pauses.
function glanceAtCard(t) {
  const beat=t%6.87
  return smoothstep(beat,2.631,2.922)*(1-smoothstep(beat,3.31,3.699))
}
function eyelids(t) {
  const pulse=t<.059?smoothstep(t,0,.059):1-smoothstep(t,.083,.198)
  return pulse
}

// Flat stance is followed by toe-off, with the shoe pivoting about its
// front edge. The heel leads at touchdown. Both pivots compensate for the
// horizontal and vertical travel of the ankle so stance does not slide.
export function footfall(p, phase, side, foot) {
  const u = (phase + (side < 0 ? .5 : 0)) % 1
  const flight = max(0, (u - .57) / .43)
  const roll = .515 * sin(clamp((u-.405)*8.8,0,PI))
    - .169 * (1-smoothstep(min(u,1-u),0,.085))
  const pivot = roll>0 ? toe : heel
  const lift = sin(PI*flight)
  foot.pitch=roll
  foot.y=sole*cos(roll)+pivot*sin(roll)+.086*lift
  foot.z=p.stride*(.285-u+flight*flight*(3-2*flight))+pivot*(1-cos(roll))+sole*sin(roll)
  foot.hipZ = .037 * cos(tau*u)
  return foot
}

// All matrices are reused for the next person immediately after uploading
// this pose. Distant figures can skip finger poses, gaze and facial motion.
export function createRig() {
  const root=new Matrix4()
  const joints=bind.map(()=>new Matrix4())
  const feet=[{},{}]
  const angles=new Euler(), scale=new Vector3()
  function pose(dst,parent,x,y,z,pitch=0,yaw=0,roll=0) {
    dst.makeRotationFromEuler(angles.set(pitch,yaw,roll,'YXZ')).setPosition(x,y,z)
    if(parent)dst.premultiply(parent)
  }
  const a=new Vector3(), b=new Vector3(), c=new Vector3(), axis=new Vector3(), down=new Vector3(0,-1,0)
  const q=new Quaternion()
  function pointJoint(dst, start, end) {
    axis.subVectors(end,start).normalize()
    dst.makeRotationFromQuaternion(q.setFromUnitVectors(down,axis)).setPosition(start)
    dst.premultiply(joints[body])
  }
  // Solve the elbow from the shoulder and wrist. Bias it down and out
  // so both hands can hold a camera or a folded walker's guide together.
  function grip(i,s,x,y,z,pitch,roll,yaw=0,spread=.41,orientation) {
    a.set(s*shoulder,.444,0)
    c.set(x,y,z)
    axis.subVectors(c,a)
    const length=clamp(axis.length(),.052,upper+forearm-.001)
    axis.normalize()
    c.copy(a).addScaledVector(axis,length)
    const projection=(upper*upper-forearm*forearm+length*length)/(2*length)
    const elbowHeight=sqrt(max(0,upper*upper-projection*projection))
    b.set(s*spread,-.82,-.35)
    b.addScaledVector(axis,-b.dot(axis)).normalize().multiplyScalar(elbowHeight)
    b.addScaledVector(axis,projection).add(a)
    pointJoint(joints[i],a,b)
    pointJoint(joints[i+1],b,c)
    if(orientation)joints[i+2].makeRotationFromQuaternion(orientation).setPosition(c).premultiply(joints[body])
    else pose(joints[i+2],joints[body],c.x,c.y,c.z,pitch,yaw,roll)
  }
  let handle
  function solve(p,time,detail=true) {
    const {size=1,build=1,phase=0,beat=0,heading=0,side=1,group=0}=p
    const walk=p.path?1:clamp(p.walk??0,0,1)
    const seated=p.action==='sit'
    const watching=seated&&p.audience
    const talking=(seated&&!watching)||p.action==='talk'
    const cheering=p.action==='cheer'
    const camera=p.action==='photo', reading=p.action==='guidebook', printing=p.action==='print'
    const umbrella=p.umbrella?(p.lane===-1?1:talking?-side:-1):0
    const tick=time+phase*17, beatAngle=beat*tau
    const swing=walk*cos(beatAngle-.14)+(1-walk)*.034*sin(tick)
    const breath=.003*sin(1.81*tick)
    const lean=walk*.019*sin(beatAngle)+(1-walk)*.016*sin(.68*tick)
      +(cheering?.013*sin(2.49*tick):0)
    const turn=talking ? sin(time*1.41+group)*side : cheering?.532*sin(2.921*tick):0
    const gesture=smoothstep(turn,-.25,.78)*(.76+.24*cos(time*6+phase))
    const looking=clamp(p.raise??smoothstep(sin(tick*.626),-.31,.14),0,1)
    const extend=printing?clamp(p.extend??0,0,1):0
    const hold=printing&&p.hidePrint?clamp(p.hold??1,0,1):1
    const advance=printing?clamp(p.step??0,0,1):0
    const featured=printing&&p.uniform
    const notice=p.notice??0
    const check=featured?glanceAtCard(tick)*(1-notice):0
    const warm=featured?clamp(.18+.174*(p.attention??0)+.317*extend+
      .371*notice+.091*sin(tick*2.16)-.196*check,0,1):0
    pose(root,null,p.x,p.y,p.z,0,heading)
    root.scale(scale.set(size*build,size,size))
    let height=seated ? (p.seat-p.y)/size+.092 :
      walk*(.912-.023*cos(2*beatAngle-.28))+(1-walk)*(.93+breath)
    for(let k=0;k<2;k++) {
      const s=k*2-1, foot=feet[k]
      if(walk>0)footfall(p,beat,s,foot)
      if(walk<1) {
        const height=sole+(s===-1?.026*sin(advance*PI):0)
        const stance=seated?.421+.057*s:(.069-.103*advance)*s
        foot.hipZ=walk?foot.hipZ*walk:0
        foot.y=walk?foot.y*walk+(1-walk)*height:height
        foot.z=walk?foot.z*walk+(1-walk)*stance:stance
        foot.pitch=walk?foot.pitch*walk:0
      }
      // A tiny adjustment to the hips near full extension prevents the
      // lower leg from separating from a planted ankle on a long stride.
      height=min(height,foot.y+sqrt(max(0,(2*leg-.001)**2-(foot.z-foot.hipZ)**2)))
    }
    const spine=joints[body]
    pose(joints[pelvis],root,lean*.41,height,0,0,-.091*swing)
    pose(spine,root,lean,height+breath,0,watching?-.032:seated?.137:.055+.066*extend,.115*swing+.07*turn+.121*extend,-lean*1.57)
    let glance=p.lane ? -.653*p.lane*smoothstep(sin(.751*time+group),-.42,.56) :
      .184*sin(.662*tick)+.057*sin(1.93*tick)
    let tilt=.031*sin(tick*2.7)-.061
    if(watching) {
      glance=.049*sin(.82*tick)+.031*sin(1.43*tick)
      tilt=-.256+.026*sin(.94*tick)
    } else if(talking) {
      glance=-.117*side+.097*sin(.851*tick)
      tilt+=.077*sin(4*tick)*(1-gesture)
    } else if(cheering) {
      glance=.388*sin(.824*tick)+.109*sin(1.96*tick)
      tilt=.141+.042*sin(2.94*tick)
    } else if(reading) {
      glance=.052*sin(2*tick)
      tilt=.159+.35*looking
    } else if(camera) {
      glance=.047*(1-looking)
      tilt=.286-.334*looking
    } else if(p.action==='view') {
      tilt-=.114*looking
      glance=.45*sin(.529*tick)
    } else if(printing) {
      tilt+=.249-.327*extend
      glance-=.285-.155*extend
    }
    if(p.attention>0) {
      const weight=clamp(p.attention,0,1)
      glance+=weight*(clamp(p.lookYaw??0,-1.06,1.06)-glance-.121*extend)
      tilt+=weight*(clamp(p.lookPitch??0,-.412,.582)-tilt-.055-.066*extend)
    }
    let headRoll=-.025*sin(1.84*tick)
    if(featured) {
      tilt+=.117*check-.078*notice+.018*sin(1.127*tick)
      glance+=.037*sin(.958*tick)-.106*check
      headRoll+=.052*extend+.021*sin(1.435*tick)-.052*notice
    }
    pose(joints[head],spine,0,featured?.65:.66,.028,tilt+(p.nod??0),glance-.105*swing,headRoll)
    if(detail) {
      const period=3.12+phase*2.9
      const t=(tick%period)/.165
      let blink=t<1 ? sin(t*PI)**2 : 0
      if(featured) {
        const pulse=tick%8.939
        blink=max(eyelids(pulse-.323),eyelids(pulse-4.184),.918*eyelids(pulse-7.447))
        const attention=p.attention??0
        const tracking=glanceAtCard(tick+.123)*(1-notice)
        const eyeYaw=attention*((p.lookYaw??0)-glance-.121*extend)
        const eyePitch=attention*(tilt+(p.nod??0)+.055+.066*extend-(p.lookPitch??0))
        p.gazeX=clamp(.414*eyeYaw-.048*tracking+.012*sin(6.247*tick)+.009*cos(2.781*tick),-.086,.086)
        p.gazeY=clamp(1.09*eyePitch-.174*tracking+.023*sin(3.19*tick),-.233,.201)
        pose(joints[expression],joints[head],0,.00572*warm,-.00049*warm,0,0,.011*warm)
        joints[expression].scale(scale.set(1+.092*warm,1,1))
      }
      pose(joints[lids],joints[head],0,featured?-.00927*blink-.000472*warm:-blink*.0072,0)
      const speech=talking?gesture*(.041+.029*sin(20*tick)):.001
      pose(joints[jaw],joints[head],0,speech*.037,0,speech)
    }
    // At arm's length the worker brings the photograph up to eye level
    // and draws the elbow back, keeping the image in view by the door.
    const close=p.close??0
    const propY=printing?.263+.167*extend+.249*close:camera?.314+.325*looking:.305-.053*looking
    const propZ=printing?.305+(.309-.302*close)*extend:camera?.386-.183*looking:.343
    const propX=-.092+.055*extend-.164*close
    const paperPitch=-.705+.227*extend-.543*(p.receive??0)+.084*close
    const paperYaw=-.215-.255*extend
    let arms
    if(featured) {
      handle??=createHandling()
      arms=handle(p,tick,extend,hold,walk,spine,joints[prop])
    } else if(printing)pose(joints[prop],spine,propX,propY,propZ,paperPitch,paperYaw)
    if(camera||reading)pose(joints[prop],spine,0,propY,propZ,camera?.064*(1-looking):-.67)
    const caneX=.127*umbrella, caneY=.237+.008*sin(beatAngle), caneZ=.239
    if(umbrella) {
      // Keep the ferrule above the head. Pairs hold it further out,
      // sheltering a companion and leaving one free hand to gesture.
      const tilt=p.lane===-1?-.144:.066
      pose(joints[prop],spine,caneX,caneY,caneZ,-.13+.012*sin(tick),
        .06*sin(tick*.72),lean*1.57+umbrella*tilt)
    }
    for(let k=0;k<2;k++) {
      const i=limbs[k], s=2*k-1, foot=feet[k]
      const dy=height-foot.y, dz=foot.z-foot.hipZ
      const angle=-atan2(dz,dy)
      const bend=acos(min(1,hypot(dy,dz)/(2*leg)))
      const x=hip*s
      pose(joints[i+3],root,x,height,foot.hipZ,angle-bend)
      pose(joints[i+4],joints[i+3],0,-leg,0,2*bend)
      pose(joints[i+5],root,x,foot.y,foot.z,foot.pitch,(seated?.155:.073)*s)

      if(umbrella===s)grip(i,s,caneX+s*.017,caneY-.008,caneZ-.073,-1.682,0)
      else if(camera)grip(i,s,s*.1,propY-.088,propZ-.021,-2.74,-s*.105)
      else if(reading)grip(i,s,s*.132,propY-.089,propZ+.029,-2.482,-s*.167)
      else if(arms) {
        const {position,rotation,spread,curl,thumb,pressure,spreadThumb}=arms[k]
        grip(i,s,position.x,position.y,position.z,0,0,0,spread,rotation)
        if(detail) {
          pose(joints[fingers[k]],joints[i+2],0,-.086,0,0,0,-s*curl)
          pose(joints[thumbs[k]],joints[i+2],-s*pressure,-.039,.021,-thumb,0,s*spreadThumb)
        }
      } else if(printing&&s===-1) {
        // The palm lies behind the print. The thumb curls around the
        // lower-left margin, with the fingertips supporting the back.
        const dz=-.039*sin(paperPitch)-.028*cos(paperPitch)
        const x=propX-.149*cos(paperYaw)+dz*sin(paperYaw)
        const y=propY-.039*cos(paperPitch)+.028*sin(paperPitch)
        const z=propZ+dz*cos(paperYaw)+.149*sin(paperYaw)
        grip(i,s,x*hold-.243*(1-hold),y*hold-.092*(1-hold),
          z*hold+.047*(1-hold),(PI/2+paperPitch)*hold,PI/2*hold,paperYaw*hold,.41-.289*close)
      } else if(printing) {
        // At rest a second hand steadies the extra negatives. The wrist
        // opens out of the way as the right hand offers them to the player.
        const support=p.hidePrint?0:(1-smoothstep(extend,.014,.305))*(1-(p.receive??0))
        const corner=p.printCount===3?.192:.148
        const rise=-.03*sin(paperPitch)-.023*cos(paperPitch)
        const x=propX+corner*cos(paperYaw)+rise*sin(paperYaw)
        const y=propY-.03*cos(paperPitch)+.023*sin(paperPitch)
        const z=propZ+rise*cos(paperYaw)-corner*sin(paperYaw)
        const loose=1-support
        grip(i,s,x*support+.242*loose,y*support-.089*loose,
          z*support+(.038+.076*walk)*loose,(PI/2+paperPitch)*support,
          -PI/2*support,paperYaw*support)
      } else if(cheering) {
        // A racing fan lifts one arm and waves from the elbow. The
        // opposite hand stays low and balances the turn of the torso.
        if(s===side) {
          const wave=sin(tick*4.83)
          const raised=.809+.061*sin(tick*2.637)
          grip(i,s,s*(.318+.104*wave),raised,.191+.033*cos(tick*2.91),
            -2.96+s*.323*wave,.148*wave,s*1.492,.83)
        } else grip(i,s,s*.176,.204+.034*sin(tick*2.13),.241,-1.81,s*.17,-s*.571)
      } else if(watching) {
        grip(i,s,s*.115,.142+.019*s,.258+.018*sin(.652*tick),-1.189,s*.109,-s*.434)
      } else if(seated) {
        const rise=s===side?.12*gesture:0
        grip(i,s,s*.141,.242+rise,.291-rise*.37,-1.46-3.1*rise,s*.166)
      } else {
        const emphasis=talking&&s===side
        const carrying=p.bag==='tote'&&s===-1
        const pitch=emphasis?-.19-.21*gesture:carrying?.08*s*swing:.316*s*swing+.093
        const elbow=emphasis?-.88-.812*gesture-pitch:carrying?-.093:-.238-.088*s*swing
        pose(joints[i],spine,s*shoulder,.444,0,pitch,emphasis?s*.209*gesture:0,s*(carrying?.222:.118))
        pose(joints[i+1],joints[i],0,-upper,0,elbow,0,-s*.13)
        pose(joints[i+2],joints[i+1],0,-forearm,0,emphasis?-.19:0,s*.105,0)
        if(carrying)pose(joints[prop],joints[i+2],-.006,-.086,.008,-.092-.05*s*swing,0,.006)
      }
      if(detail&&!arms) {
        const curl=umbrella===s?.988:camera?.705:reading?.377:
          p.bag==='tote'&&s===-1?.89:printing&&s===-1?(p.hidePrint?.196+.049*sin(1.37*tick):.035):.114+.068*sin(tick+s)
        pose(joints[fingers[k]],joints[i+2],0,-.086,0,0,0,-s*curl)
      }
    }
    return joints
  }
  return {solve,root,feet,joints}
}
