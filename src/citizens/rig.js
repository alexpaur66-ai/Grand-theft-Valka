import { Euler, MathUtils, Matrix4, Quaternion, Vector3 } from 'three'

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
  function grip(i,s,x,y,z,pitch,roll,yaw=0) {
    a.set(s*shoulder,.444,0)
    c.set(x,y,z)
    axis.subVectors(c,a)
    const length=clamp(axis.length(),.052,upper+forearm-.001)
    axis.normalize()
    c.copy(a).addScaledVector(axis,length)
    const projection=(upper*upper-forearm*forearm+length*length)/(2*length)
    const elbowHeight=sqrt(max(0,upper*upper-projection*projection))
    b.set(s*.41,-.82,-.35)
    b.addScaledVector(axis,-b.dot(axis)).normalize().multiplyScalar(elbowHeight)
    b.addScaledVector(axis,projection).add(a)
    pointJoint(joints[i],a,b)
    pointJoint(joints[i+1],b,c)
    pose(joints[i+2],joints[body],c.x,c.y,c.z,pitch,yaw,roll)
  }
  function solve(p,time,detail=true) {
    const {size=1,build=1,phase=0,beat=0,heading=0,side=1,group=0}=p
    const walking=!!p.path
    const seated=p.action==='sit'
    const talking=seated||p.action==='talk'
    const camera=p.action==='photo', reading=p.action==='guidebook', printing=p.action==='print'
    const umbrella=p.umbrella?(p.lane===-1?1:talking?-side:-1):0
    const tick=time+phase*17, beatAngle=beat*tau
    const swing=walking?cos(beatAngle-.14):.034*sin(tick)
    const breath=.003*sin(1.81*tick)
    const lean=walking?.019*sin(beatAngle):.016*sin(.68*tick)
    const turn=talking ? sin(time*1.41+group)*side : 0
    const gesture=smoothstep(turn,-.25,.78)*(.76+.24*cos(time*6+phase))
    const looking=clamp(p.raise??smoothstep(sin(tick*.626),-.31,.14),0,1)
    const extend=printing?clamp(p.extend??0,0,1):0
    pose(root,null,p.x,p.y,p.z,0,heading)
    root.scale(scale.set(size*build,size,size))
    let height=seated ? (p.seat-p.y)/size+.092 :
      walking ? .912-.023*cos(2*beatAngle-.28) : .93+breath
    for(let k=0;k<2;k++) {
      const s=k*2-1, foot=feet[k]
      if(walking)footfall(p,beat,s,foot)
      else {
        foot.hipZ=0
        foot.y=sole
        foot.z=seated?.421+.057*s:.069*s
        foot.pitch=0
      }
      // A tiny adjustment to the hips near full extension prevents the
      // lower leg from separating from a planted ankle on a long stride.
      height=min(height,foot.y+sqrt(max(0,(2*leg-.001)**2-(foot.z-foot.hipZ)**2)))
    }
    const spine=joints[body]
    pose(joints[pelvis],root,lean*.41,height,0,0,-.091*swing)
    pose(spine,root,lean,height+breath,0,seated?.137:.055+.066*extend,.115*swing+.07*turn+.121*extend,-lean*1.57)
    let glance=p.lane ? -.653*p.lane*smoothstep(sin(.751*time+group),-.42,.56) :
      .184*sin(.662*tick)+.057*sin(1.93*tick)
    let tilt=.031*sin(tick*2.7)-.061
    if(talking) {
      glance=-.117*side+.097*sin(.851*tick)
      tilt+=.077*sin(4*tick)*(1-gesture)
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
    pose(joints[head],spine,0,.66,.028,tilt,glance-.105*swing,-.025*sin(1.84*tick))
    if(detail) {
      const period=3.12+phase*2.9
      const t=(tick%period)/.165
      const blink=t<1 ? sin(t*PI)**2 : 0
      pose(joints[lids],joints[head],0,-blink*.0072,0)
      const speech=talking?gesture*(.041+.029*sin(20*tick)):.001
      pose(joints[jaw],joints[head],0,speech*.037,0,speech)
    }
    const propY=printing?.263+.167*extend:camera?.314+.325*looking:.305-.053*looking
    const propZ=printing?.305+.309*extend:camera?.386-.183*looking:.343
    const propX=-.092+.055*extend
    const paperPitch=-.705+.227*extend
    const paperYaw=-.215-.255*extend
    if(printing)pose(joints[prop],spine,propX,propY,propZ,paperPitch,paperYaw)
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
      else if(printing&&s===-1) {
        // The palm lies behind the print. The thumb curls around the
        // lower-left margin, with the fingertips supporting the back.
        const dz=-.039*sin(paperPitch)-.028*cos(paperPitch)
        grip(i,s,propX-.149*cos(paperYaw)+dz*sin(paperYaw),
          propY-.039*cos(paperPitch)+.028*sin(paperPitch),
          propZ+dz*cos(paperYaw)+.149*sin(paperYaw),PI/2+paperPitch,PI/2,paperYaw)
      }
      else if(seated) {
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
      if(detail) {
        const curl=umbrella===s?.988:camera?.705:reading?.377:
          p.bag==='tote'&&s===-1?.89:printing&&s===-1?.035:.114+.068*sin(tick+s)
        pose(joints[fingers[k]],joints[i+2],0,-.086,0,0,0,-s*curl)
      }
    }
    return joints
  }
  return {solve,root,feet,joints}
}
