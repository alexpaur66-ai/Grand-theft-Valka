import { distantCar } from '../vehicle-geometry.js'

export function buildRadlice(){
  const shell=distantCar(0x1085a8,'hatch')
  const root=shell.mesh
  root.name='Radlice RS · 1976'
  function draw(rival,time,night){
    root.position.set(rival.x,0,rival.z)
    root.rotation.y=Math.PI-rival.heading
    shell.lights(true,rival.brake,night>0)
  }
  return {root,draw}
}
