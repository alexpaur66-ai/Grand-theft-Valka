import { MathUtils } from 'three'
import { createCast } from '../citizens/cast.js'
import { dress } from '../citizens/profiles.js'
import { lookAt } from '../citizens/passing.js'
import { wrap } from '../city.js'

// Outside the running lanes, on the curb side of the walking routes. The
// photographer at the grid and the corner groups use the town's own rigs.
const roster=[
  // x, z, resting heading, outfit, raised arm (zero holds a camera), dyes
  [5.34,34.32,-1.22,0,0,{coat:0xbba370,scarf:0x743338,pants:0x303745}],
  [-5.34,30.82,1.28,3,1],
  [-5.32,33.56,1.487,2,-1],
  [5.338,45.064,-1.413,1,1,{coat:0x376362,scarf:0xedd098}],
  [8.47,-84.589,-.51,6,1],
  [9.84,-84.544,-.77,1,-1],
  [205.35,-22.71,1.958,3,1],
  [205.32,-21.422,2.044,0,-1],
  [193.88,207.47,.536,2,-1],
  [192.55,207.423,.645,7,1],
  [-6.48,133.177,1.29,10,1]
]

export function supporters(scene,group) {
  const people=roster.map(([x,z,angle,style,side,dyes],i)=>dress({
    x,z,angle,style,side,...dyes,group:2.63*i,size:.94+.063*(.5+.5*Math.sin(3.19*i)),
    action:side?'cheer':'photo',bag:'none',y:Math.abs(z)<65&&x<10?.15:.148
  },i))
  const render=createCast(group,people)
  const gt=scene.getObjectByName('Vltava GT · 1974')?.position
  const {clamp,smoothstep}=MathUtils
  return (time,camera,night,quality)=>{
    const car=gt??camera.position
    for(const p of people) {
      // Look down the course, then turn as the GT passes. Sampling the car
      // and clock directly keeps the gestures deterministic while scrubbing.
      const dx=car.x-p.x,dz=car.z-p.z
      const d=Math.hypot(dx,dz)
      const turn=wrap(Math.atan2(dx,dz)-p.angle)
      const watch=(1-smoothstep(d,11,32))*(1-smoothstep(Math.abs(turn),1.44,2.12))
      p.heading=p.angle+watch*clamp(turn,-.72,.72)*(p.side?.64:.92)
      p.night=night
      p.maxDetail=quality==='low'&&p.side?1:2
      p.raise=watch
      lookAt(p,car,.928,watch)
    }
    render(people,time,car,camera,quality)
  }
}
