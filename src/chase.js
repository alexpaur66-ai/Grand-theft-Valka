import { MathUtils, Vector3 } from 'three'
import { clamp, walls, wrap } from './city.js'
const { cos, sin, abs, PI }=Math
const { damp, smoothstep }=MathUtils
const bounds=walls.concat([
  {x:-14,z:68,hx:4.85,hz:220},
  {x:106,z:-95,hx:140,hz:7.8},
  {x:106,z:231,hx:140,hz:7.8}
])

// A side-on view crossing the end of a wall or tram can go from clear to
// completely obstructed in a single frame. Ease in along that edge while
// retaining the exact intersection below as a hard limit.
function edgeLimit(t,offset,along,half,lead){
  if(t<=0||t>=1)return 1
  const gap=abs(offset+along*t)-half
  return t+(1-t)*smoothstep(gap,0,lead)
}
export function boomLimit(car,dx,dz,extra=[],anticipate=false){
  let limit=1
  // About a third of a second of movement. The tram also travels along
  // Z while the GT is stationary, so reserve extra approach room there.
  const leadX=anticipate ? .15+abs(sin(car.heading)*car.speed)*.37 : 0
  const leadZ=anticipate ? .15+abs(cos(car.heading)*car.speed)*.37 : 0
  for(const list of [bounds,extra]){
    const approachZ=leadZ+(anticipate&&list===extra?3:0)
    // Keep the geometric query used by replay lenses independent of the
    // chase view's allowance for porticoes, flags and the south tram arch.
    const margin=anticipate&&list===bounds?2.7:.28
    for(const box of list){
      const x=car.x-box.x, z=car.z-box.z
      const w=box.hx+margin, h=box.hz+margin
      if(abs(x)>abs(dx)+w+leadX||abs(z)>abs(dz)+h+approachZ)continue
      const tx=dx||1e-8, tz=dz||1e-8
      const x1=(-w-x)/tx,x2=(w-x)/tx,z1=(-h-z)/tz,z2=(h-z)/tz
      const enter=Math.max(0,Math.min(x1,x2),Math.min(z1,z2))
      const exit=Math.min(Math.max(x1,x2),Math.max(z1,z2))
      if(enter<limit && enter<exit)limit=enter
      if(anticipate){
        limit=Math.min(limit,edgeLimit(x1,z,dz,h,approachZ),edgeLimit(x2,z,dz,h,approachZ),
          edgeLimit(z1,x,dx,w,leadX),edgeLimit(z2,x,dx,w,leadX))
      }
    }
  }
  return limit
}

export function createChase(camera,tram){
  const focus=new Vector3()
  const moving=tram?[tram]:[]
  let follow=0,mode=0,side=0,pitch=0,hold=0,extension=1
  let zoom=1,initial=true,lastLook=0,lastRear=false
  function reset(angle=0){
    follow=angle
    hold=side=pitch=0
    initial=true
    zoom=extension=1
  }
  function orbit(dx,dy){
    if(mode>=2)return
    side=wrap(side+dx)
    pitch=clamp(pitch+dy,-.17,.77)
    hold=1.6
  }
  function setView(index){
    mode=index
    reset(follow)
  }
  function frame(dt,car,command,photo=false){
    if(initial)follow=car.heading
    if(command.looking)hold=1.6
    if(!photo)hold-=dt
    if(hold<=0 && !photo){
      side=damp(side,0,4.7,dt)
      pitch=damp(pitch,0,5,dt)
    }
    const speed=abs(car.speed)
    if(!photo)follow+=wrap(car.heading-follow)*(1-Math.exp(-dt*8.6))
    const h=car.heading
    let close=0
    if(mode===3&&!command.rear){
      // Left-side seating position. The dashboard shares the camera's
      // physical frame, while the car's pitch moves the horizon slightly.
      camera.position.set(car.x-.34*cos(h)+.05*sin(h),1.105,car.z-.34*sin(h)-.05*cos(h))
      const dip=1-clamp(car.acceleration*.036,-.32,.27)
      focus.set(camera.position.x+sin(h)*20,camera.position.y-dip,camera.position.z-cos(h)*20)
    }else if(mode===2&&!command.rear){
      // Low bonnet camera, just above the windscreen's lower edge.
      camera.position.set(car.x+sin(h)*1.32,1.14,car.z-cos(h)*1.32)
      focus.set(car.x+sin(h)*20,.3,car.z-cos(h)*20)
    }else{
      const rear=!!command.rear
      const target=follow+side+(rear?PI:0)
      const elev=(mode===1?.36:.248)+pitch
      const length=((mode===1?8.5:6.82)+Math.min(.95,speed*.046))*zoom
      const arm=length*cos(elev)
      const direct=initial||photo||mode>=2||lastRear!==rear
      let delta=direct?0:clamp(wrap(target-lastLook),-7.2*dt,7.2*dt)
      let look=direct?target:lastLook+delta
      let avail=boomLimit(car,-sin(look)*arm,cos(look)*arm,moving,true)
      // When rotating nearly parallel to the tram, a few degrees can
      // cost several metres of clearance. Take a smaller safe turn.
      for(let i=0;i<5&&abs(delta)>.001&&arm*(extension-avail)>dt*24;i++){
        delta*=.5
        const angle=lastLook+delta
        const limit=boomLimit(car,-sin(angle)*arm,cos(angle)*arm,moving,true)
        if(limit<=avail)continue
        avail=limit
        look=angle
      }
      lastLook=look
      lastRear=rear
      // Photo mode only renders on input. Resolve the final framing in
      // that frame so the saved picture matches the player's composition.
      extension=photo?avail:Math.min(avail,damp(extension,avail,4.8,dt))
      const gap=1-extension,reach=arm*extension
      // As the boom retracts, look back at the coupe and lift above its
      // roof. Preserve the normal forward view on an unobstructed street.
      close=(1-smoothstep(reach,3.8,6.68))*smoothstep(gap,0,.16)
      const height=sin(elev)*length
      const y=1.04+height+gap*1.35+Math.max(0,3-height)*close
      camera.position.set(car.x-sin(look)*reach,y,car.z+cos(look)*reach)
      const ahead=(mode===1?4.7:3.85)*(1-.62*gap)*(1-.94*close)*(1-.86*smoothstep(pitch,0,.64))
      // Look into the bend in pursuit, but keep a side portrait centred.
      const turnOffset=rear?0:car.yawRate*.16*Math.max(0,cos(side))
      const focusY=.92+1.1*gap*(1-close)-.22*close
      focus.set(car.x+sin(look+turnOffset)*ahead,focusY,car.z-cos(look+turnOffset)*ahead)
    }
    camera.lookAt(focus)
    const fov=mode===3&&!command.rear?70+Math.max(0,1.4-camera.aspect)*19:
      (mode===2?72:mode===1?59:55)+Math.min(8,speed*.44)+Math.max(0,1.55-camera.aspect)*21+close*8
    const next=initial||photo?fov:damp(camera.fov,fov,6,dt)
    if(Math.abs(camera.fov-next)>.001){
      camera.fov=next
      camera.updateProjectionMatrix()
    }
    initial=false
  }
  return {
    reset,frame,orbit,setView,get mode(){return mode},
    zoom(value){zoom=clamp(zoom*Math.exp(value*.001),.64,1.77)}
  }
}
