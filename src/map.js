import {Vector3,MathUtils} from 'three'
const {clamp}=MathUtils
const marker=document.querySelector('#marker')
const distance=document.querySelector('#distance')
const ctx=document.querySelector('#map').getContext('2d')
const goal=new Vector3()
const gold='#ffd044'
function path(points,fill,stroke,width=2){
  ctx.beginPath()
  for(const [x,y] of points)ctx.lineTo(x,y)
  ctx.closePath()
  ctx.fillStyle=fill
  ctx.fill()
  ctx.strokeStyle=stroke
  ctx.lineWidth=width
  ctx.stroke()
}
function rect(x,y,w,h,fill){
  ctx.fillStyle=fill
  ctx.fillRect(x,y,w,h)
}

export function navigation(camera,mission,tram){
  const pos=camera.position, target=mission.target, yaw=camera.rotation.y
  const metres=mission.distance(pos)
  marker.hidden=mission.inRange(pos)||mission.finished
  if(!marker.hidden){
    goal.set(target.x,1.95,target.z).project(camera)
    const right=Math.cos(yaw)*(target.x-pos.x)-Math.sin(yaw)*(target.z-pos.z)
    const behind=goal.z>1
    marker.style.left=clamp(behind?(right>0?innerWidth:0):(goal.x+1)*innerWidth/2,36,innerWidth-36)+'px'
    marker.style.top=clamp(behind?innerHeight/2:(1-goal.y)*innerHeight/2,innerHeight*.28,innerHeight*.72)+'px'
    distance.textContent=Math.ceil(metres)+' m'
  }
  ctx.setTransform(1,0,0,1,180,180)
  rect(-180,-180,360,360,'#323739')
  ctx.save()
  ctx.rotate(yaw)
  const scale=5.1
  ctx.scale(scale,scale)
  ctx.translate(-pos.x,-pos.z)
  rect(-8.5,-65,17,130,'#a5a295')
  rect(-5,-65,10,130,'#666966')
  for(const sign of [-1,1]){
    rect(sign*.72,-65,.25,130,'#363e42')
    for(let i=0;i<11;i++){
      const z=12*i-65
      rect(sign*9,z,sign*(12+i%3),11.35,i%2?'#555b5a':'#464d4f')
      rect(sign*24,z+2,sign*11,9,'#474e50')
      rect(sign*36,z+2,sign*4,11,'#626766')
    }
  }
  rect(-1.6,tram.z-7.3,3.2,14.6,'#262b2b')
  rect(-1.24,tram.z-7,2.48,14,'#dc6856')
  const ratio=Math.min(1,30/metres)
  ctx.translate(pos.x+(target.x-pos.x)*ratio,pos.z+(target.z-pos.z)*ratio)
  ctx.rotate(-yaw)
  path([[0,-3.6],[3.6,0],[0,3.6],[-3.6,0]],gold,'#191a1c',.7)
  ctx.restore()
  path([[0,-24],[17,17],[0,11],[-17,17]],'white','#192226',4)
  ctx.fillStyle='#fff'
  ctx.font='bold 24px sans-serif'
  ctx.textAlign='center'
  ctx.fillText('N',151*Math.sin(yaw),-151*Math.cos(yaw)+9)
}
