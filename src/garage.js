import * as T from 'three'
import { buildCoupe } from './coupe.js'
import { paints } from './storage.js'

// Temporary neutral inspection bay pending the workshop art pass.
function buildWorkshop(scene){
  scene.background=new T.Color(0x2a373f)
  const main=new T.DirectionalLight(0xffedc4,4.1)
  main.position.set(-5.3,7,-4.4)
  main.castShadow=true
  main.shadow.mapSize.set(1024,1024)
  main.shadow.bias=-.0002
  main.shadow.normalBias=.018
  scene.userData.workshopSun=main
  const rim=new T.DirectionalLight(0xbcd8ff,3.8)
  rim.position.set(1,2,-6)
  const floor=new T.Mesh(new T.PlaneGeometry(45,45),new T.MeshStandardMaterial({color:0x5d6164}))
  floor.rotation.x=-Math.PI/2
  floor.receiveShadow=true
  scene.add(main,main.target,new T.HemisphereLight(0xfaf0dc,0xc8e1fe,1.4),rim,floor)
}

function openRoom(){
  const scene=new T.Scene()
  scene.userData.interior=true
  const coupe=buildCoupe(scene)
  const camera=new T.PerspectiveCamera(42,1,.054,128)
  const prepare=buildWorkshop(scene)
  coupe.setWeather(0)
  coupe.update(0,{x:0,z:0,heading:0,active:false,steer:.13},0)
  return {scene,camera,coupe,prepare}
}

// An independent car and camera keep the actual journey frozen, including
// the driver's last steering angle, trip position and the player's foot pose.
export function createGarage(world,settings){
  const area=document.querySelector('#turntable')
  const clamp=T.MathUtils.clamp
  let room,yaw,level,zoom,motion,pointer,active,dirty,viewport,coat
  function home(){
    yaw=-.95
    level=1.38
    zoom=1
    motion=0
    dirty=true
  }
  function resize(){
    viewport=area.getBoundingClientRect()
    dirty=true
  }
  function open(){
    active=true
    area.hidden=false
    home()
    resize()
    if(!room)room=openRoom()
    room.coupe.setQuality(settings.quality.toLowerCase())
    apply(settings.paint)
  }
  function close(){
    active=false
    pointer=null
    area.hidden=true
  }
  function turn(delta){
    yaw+=delta
    motion=0
    dirty=true
  }
  function apply(index){
    if(coat===index||!room)return
    room.coupe.setColor(...paints[index].slice(1))
    coat=index
    dirty=true
  }
  area.addEventListener('pointerdown',e=>{
    if(!active||e.button!==0||e.target.closest?.('button'))return
    area.setPointerCapture(e.pointerId)
    pointer={id:e.pointerId,x:e.clientX,y:e.clientY,last:e.timeStamp}
    motion=0
  })
  area.addEventListener('pointermove',e=>{
    if(pointer?.id!==e.pointerId)return
    const dx=e.clientX-pointer.x,dy=e.clientY-pointer.y
    const delta=dx*5.5/Math.max(284,viewport.width)
    yaw-=delta
    level=clamp(level+dy*.01,.56,3.45)
    motion=clamp(-delta*1000/Math.max(12,e.timeStamp-pointer.last),-2.5,2.5)
    pointer.x=e.clientX
    pointer.y=e.clientY
    pointer.last=e.timeStamp
    dirty=true
  })
  const release=e=>{
    if(pointer?.id===e.pointerId){
      if(e.timeStamp-pointer.last>120||e.type==='pointercancel')motion=0
      pointer=null
    }
  }
  for(const key of ['pointerup','pointercancel','lostpointercapture'])area.addEventListener(key,release)
  area.addEventListener('wheel',e=>{
    e.preventDefault()
    zoom=clamp(zoom*Math.exp(e.deltaY*.0012),.49,1.18)
    dirty=true
  },{passive:false})
  document.querySelector('#garageLeft').onclick=()=>turn(-Math.PI/4)
  document.querySelector('#garageRight').onclick=()=>turn(Math.PI/4)
  document.querySelector('#garageHome').onclick=home
  function frame(dt,time){
    if(!active||!viewport.width||!viewport.height)return
    if(!pointer&&Math.abs(motion)>.012){
      yaw+=motion*dt
      motion*=Math.exp(-5.7*dt)
      dirty=true
    }
    if(!dirty)return
    dirty=false
    const {scene,camera,prepare,coupe}=room
    const {left,top,width,height}=viewport
    const cx=left+width/2,cy=top+height*.465
    const distance=6.75
    const fit=Math.max(3.55*innerHeight/height,6.17*innerHeight/width)
    camera.fov=360/Math.PI*Math.atan(fit*zoom/(2*distance))
    camera.setViewOffset(innerWidth,innerHeight,innerWidth/2-cx,innerHeight/2-cy,innerWidth,innerHeight)
    camera.position.set(distance*Math.sin(yaw),level,distance*Math.cos(yaw))
    camera.lookAt(0,.71,0)
    camera.updateMatrixWorld()
    prepare?.(world.renderer,camera,settings.quality.toLowerCase(),time,coupe)
    world.interior(scene,camera,time)
  }
  return {open,close,resize,frame,apply,get active(){return active}}
}
