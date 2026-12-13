import { MathUtils, Vector3 } from 'three'
import { clamp, walls, wrap } from './city.js'
const { cos, sin, abs, PI }=Math
const {damp}=MathUtils
const bounds=walls.concat([
  {x:-14,z:68,hx:4.85,hz:220},
  {x:106,z:-95,hx:140,hz:7.8},
  {x:106,z:231,hx:140,hz:7.8}
])

// Sweep the chase boom from its focus to the desired camera. Shorten it
// before it can enter a building or pass through a moving tram.
export function boomLimit(car,dx,dz,extra=[]){
  let limit=1
  for(const list of [bounds,extra]){
    for(const box of list){
      const x=car.x-box.x, z=car.z-box.z
      const w=box.hx+.28, h=box.hz+.28
      if(abs(x)>abs(dx)+w || abs(z)>abs(dz)+h)continue
      const tx=dx||1e-8, tz=dz||1e-8
      const x1=(-w-x)/tx,x2=(w-x)/tx,z1=(-h-z)/tz,z2=(h-z)/tz
      const enter=Math.max(0,Math.min(x1,x2),Math.min(z1,z2))
      const exit=Math.min(Math.max(x1,x2),Math.max(z1,z2))
      if(enter<limit && enter<exit)limit=enter
    }
  }
  return limit
}

export function createChase(camera,tram){
  const focus=new Vector3()
  let follow=0,mode=0,side=0,pitch=0,hold=0,extension=1
  let zoom=1, initial=true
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
    follow+=wrap(car.heading-follow)*(1-Math.exp(-dt*8.6))
    const h=car.heading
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
      const look=follow+side+(command.rear?PI:0)
      const elev=(mode===1?.36:.248)+pitch
      const length=((mode===1?8.5:6.82)+Math.min(.95,speed*.046))*zoom
      const dx=-sin(look)*length*cos(elev), dz=cos(look)*length*cos(elev)
      const avail=boomLimit(car,dx,dz,[tram])
      extension=Math.min(avail,damp(extension,avail,4.8,dt))
      const gap=(1-extension)
      const y=1.04+sin(elev)*length+gap*1.35
      camera.position.set(car.x+dx*extension,y,car.z+dz*extension)
      const ahead=(mode===1?4.7:3.85)*(1-.62*gap)
      const turnOffset=command.rear?0:car.yawRate*.16
      focus.set(car.x+sin(look+turnOffset)*ahead,.92+1.1*gap,car.z-cos(look+turnOffset)*ahead)
    }
    camera.lookAt(focus)
    const fov=mode===3&&!command.rear?70+Math.max(0,1.4-camera.aspect)*19:
      (mode===2?72:mode===1?59:55)+Math.min(8,speed*.44)+Math.max(0,1.55-camera.aspect)*21
    const next=initial?fov:damp(camera.fov,fov,6,dt)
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
