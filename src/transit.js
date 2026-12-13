import * as THREE from 'three'
import { parkedCar as makeCar } from './traffic-models.js'
import { contactTexture } from './vehicle-geometry.js'
import { line22 } from './tram.js'

export { makeCar, contactTexture }

export function buildTransit(scene,solids) {
  const shadowMat = new THREE.MeshBasicMaterial({map:contactTexture('tram'),transparent:true,depthWrite:false})
  function register(group,x,z,hx,hz){
    if(group===tram){
      const shadow=new THREE.Mesh(new THREE.PlaneGeometry(2.62*hx,2.217*hz),shadowMat)
      shadow.rotation.x=-Math.PI*.5
      shadow.position.y=.019
      group.add(shadow)
    }
    group.position.set(x,0,z)
    scene.add(group)
    const solid={x,z,hx,hz}
    solids.push(solid)
    return solid
  }
  const {tram,animate}=line22()
  for(const [x,z,c,estate,id] of [
    [-4,50,0x283849,true,'6AA 3781'],
    [-4,1,0x74828a,false,'4AZ 1215'],
    [-4,-17,0x601e25,false,'8AK 3675'],
    [-4,-30,0x343a3b,true,'2AF 8763'],
    [-4,-52,0xcac1ab,true,'1AN 4184']
  ]) {
    const car = makeCar(c,estate,id)
    if(x>0) car.rotation.y=Math.PI
    register(car,x,z,1.01,2.22)
  }
  const body = register(tram,0,-1,1.29,7.23)
  body.speed=0
  body.dwell=10
  let speed = 0, lastTime
  return (time,player,car,recorded=null) => {
    // A broadcast changes the visible saloon only. The live timetable and
    // collision footprint remain frozen while a player scrubs the footage.
    if(recorded){
      tram.position.z=recorded.z
      animate(time,recorded.dwell)
      return
    }
    tram.position.z=body.z
    const dt = THREE.MathUtils.clamp(time-(lastTime??time),0,.25)
    lastTime = time
    if(body.dwell>0) {
      body.dwell=Math.max(0,body.dwell-dt)
      animate(time,body.dwell)
      return
    }
    // Approach the stop and any pedestrian crossing with a bounded braking distance.
    const stop = body.z < -1 ? -1-body.z : Infinity
    // Measure from the leading edge. Someone walking beside the front
    // doors is already behind the nose and shouldn't hold the tram there.
    const front = body.z + body.hz
    let clearance=Infinity
    for(const entity of [player,car]){
      if(!entity || Math.abs(entity.x-body.x)>=body.hx+(entity.hx??.29)+.24)continue
      const gap=entity.z-(entity.hz??0)-front
      if(gap>=-.001)clearance=Math.min(clearance,Math.max(0,gap-.97))
    }
    const gap = Math.min(stop,clearance)
    speed=Math.min(5.3,speed+1.55*dt,Math.sqrt(4*gap))
    body.z+=Math.min(gap,speed*dt)
    if(stop<Infinity && body.z>=-1) {
      body.z=-1
      body.dwell=10
      speed=0
    } else if (body.z>232) {
      body.z=-103
    }
    body.speed=speed
    tram.position.z=body.z
    animate(time,body.dwell)
  }
}
