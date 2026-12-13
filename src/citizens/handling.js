import { Euler, MathUtils, Matrix4, Quaternion, Vector3 } from 'three'
import { stockDepth } from './print.js'

const { PI, sin, cos }=Math
const { smoothstep, lerp }=MathUtils

// Both wrists derive from the same sheet. The thumb pads remain at the
// two lower corners even as the clerk turns the negatives towards us.
// On receipt the palm rotates up and under the print before regripping.
export function createHandling() {
  const paper=new Matrix4(), angles=new Euler(), wrist=new Vector3()
  const right=new Quaternion(), across=new Quaternion(), slope=new Quaternion()
  const spin=new Vector3(0,0,1), normal=new Vector3(1,0,0)
  const tip=new Quaternion().setFromAxisAngle(normal,PI/2)
  const arms=[-1,1].map(side=>({
    side,rotation:new Quaternion(),position:new Vector3(),
    palm:new Quaternion().setFromAxisAngle(spin,-side*PI/2)
  }))
  return function offer(p,tick,extend,hold,walk,spine,prop) {
    const close=p.close??0,receive=p.receive??0
    const extra=p.printCount===3?1:0
    const look=p.notice??0
    const breath=sin(tick*1.824)
    const lift=sin(tick*.957+.323)*.0063+.0042*breath+.012*look
    // When the viewer steps almost into the doorway, fold the elbow in
    // as well as drawing the wrist back. Keep the sleeve off the wall.
    const room=close*(.46+.54*extend)
    const x=-.032-.029*extend-(.164+.067*extra)*room+.0094*sin(tick*1.233)
    const y=.304+.169*extend+.182*close+lift
    const z=.285+.249*extend-.183*close+.0067*cos(tick*.831)
    const pitch=lerp(-.717+.31*extend+.093*close,-1.32,receive)+.024*sin(tick*2.02)
    const yaw=lerp(-.174-.215*extend,-.143,receive)+.044*sin(tick*1.343)
    const roll=lerp(-.064+.115*extend+.108*extra*room,.064,receive)+.025*sin(tick*1.776)
    const px=lerp(x,-.055-.058*close,receive)
    const py=lerp(y,.329+.103*extend+.069*close+lift,receive)
    const pz=lerp(z,.354+.174*extend-.099*close,receive)
    right.setFromEuler(angles.set(pitch,yaw,roll,'YXZ'))
    paper.makeRotationFromQuaternion(right).setPosition(px,py,pz)
    prop.multiplyMatrices(spine,paper)

    const releaseAt=Math.max(p.invitation??extend,receive)
    const support=p.hidePrint?0:1-smoothstep(releaseAt,.152,.811)
    for(const arm of arms) {
      const {side:s,rotation,position,palm}=arm
      const main=s<0,grip=main?hold:support
      const open=main?receive:0
      const angle=lerp(.877,-1.082,open)
      const detach=main?0:smoothstep(releaseAt,.009,.147)
      const edge=main?.056+.008*open+.017*smoothstep(open,.497,.842):.056+.028*extra+.041*detach
      const contactY=-.071+.071*open-.027*detach
      const contactX=s*edge
      const acrossPalm=.094*cos(angle)+.027*sin(angle)
      const alongPalm=.094*sin(angle)-.027*cos(angle)
      // Keep the palm tangent to the stock, including at the far edge
      // of the three-shot fan. The index pad sits behind every sheet.
      const u=contactX+.046,v=contactY+.057
      const sheet=stockDepth(contactX,contactY,main?0:2*extra)
      const stack=main?.0029*extra+.0043*open:0
      slope.setFromEuler(angles.set(-.268*v,.62*u,0,'YXZ'))
      wrist.set(s*acrossPalm,-alongPalm,-.02244-stack).applyQuaternion(slope)
      wrist.x+=contactX
      wrist.y+=contactY
      wrist.z+=sheet
      wrist.applyMatrix4(paper)
      // Pull away in a shallow arc and settle a relaxed hand beside the
      // coat. The second hand lets go first when offering the picture.
      const release=sin(grip*PI)
      const rest=p.uniform==='cafe'&&!main?.49+.25*look:0
      position.set(s*(.231+.011*sin(.841*tick+s)-.042*rest),
        -.068+.009*breath+.131*rest,
        .069+.031*sin(.852*tick+s)+.081*walk+.121*rest)
      position.lerp(wrist,grip)
      position.x+=s*.092*release
      position.y-=.062*release
      position.z+=.018*release
      across.setFromAxisAngle(spin,-s*angle).premultiply(slope).premultiply(right).multiply(tip).multiply(palm)
      rotation.setFromEuler(angles.set(-.127-.357*rest,.298*s,-.063*s,'YXZ'))
      rotation.slerp(across,grip)
      arm.spread=.323-.181*close*grip
      const beckon=p.hidePrint?.127+.079*sin(3.618*tick):0
      arm.curl=lerp(.421+.072*sin(tick*1.72+s),(.032+beckon)*open,grip)
      arm.thumb=.378*(1-grip)+.672*open*grip
      arm.spreadThumb=.199*arm.thumb+.409*smoothstep(open,.647,.953)*grip
      const liftThumb=.0092*Math.min(1,5.75*open)*(1-open)**2
      arm.pressure=(.00139+stack+.0048*open+.00041*extra+liftThumb)*grip
    }
    return arms
  }
}
