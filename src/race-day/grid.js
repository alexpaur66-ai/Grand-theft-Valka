import * as T from 'three'
import { startPose } from '../driving.js'
import { Batch } from './staging.js'

const amber=0xbe934a, cord=0xa49377, wood=0xa57a4c, iron=0x323638
const width=5.35

// Cotton tied below the finials of the existing pavement bollards. All
// supports stay in the narrow strip between the granite lip and the walkers.
function fence(section,side,a,b,key) {
  const panel=section.at(side*width,(a+b)*.5,side*Math.PI/2)
  const half=(b-a)*.5
  const gap=.123
  panel.ribbon(key,gap-half,half-gap,.988,.058,.679,.055,.019)
  for(const s of [-1,1])for(const y of [.379,.919]){
    panel.rod([s*(half-gap-.026),y,.058],[s*half,y-.014,0],.015,cord,4)
  }
}

function standard(section,cloth,side,z,key) {
  const w=section.at(side*width,z,side*1.342)
  w.rod([0,3.246,0],[-side*1.058,3.246,0],.024,wood,6)
  w.rod([-side*.949,3.246,0],[-side,3.246,0],.039,amber,6)
  w.rod([0,3.104,0],[0,3.282,0],.067,amber,7)
  for(const x of [.165,.864]){
    w.rod([-side*x,3.247,0],[-side*x,3.15,0],.018,cord)
  }
  cloth.standard(key,w,side===1?-.945:.079,3.18,.866,1.407)
}

function timingPost(section,cloth,z,key) {
  for(const side of [-1,1]){
    // Walkers pass close to the café tables here. Offset the starting pole
    // on two iron straps so even an open umbrella clears the timber.
    const inset=side===1&&key==='start' ? .286 : 0
    const f=section.at(side*(width-inset),z,side*.124)
    f.rod([0,.35,-.088],[0,3.34,-.088],.036,wood,7)
    for(const y of [.44,.867,3.256]){
      f.rod([0,y-.028,-.077],[0,y+.028,-.077],.058,iron,7)
      if(inset&&y<1)f.rod([0,y,-.088],[inset,y,-.035],.027,iron)
    }
    if(side>0){
      f.rod([0,3.157,-.088],[-1.452,3.157,-.088],.031,wood)
      f.rod([0,2.535,-.088],[-.951,3.157,-.088],.022,wood)
      f.board(key,-.584,2.895,-.019,1.624,.546,.055)
    }else{
      cloth.flag(key==='finish'?'check':'czech',f.pt(.028,3.319,-.088),.099,1.086,.699,.072)
    }
  }
}

export function startingGrid(section,cloth) {
  // Two staggered slots sit beside the still-running tram. No gantry or
  // ribbon crosses the catenary or the sightline to the church.
  for(const side of [-1,1]){
    standard(section,cloth,side,41,side===1?'red':'navy')
    standard(section,cloth,side,24,side===1?'navy':'red')
  }
  fence(section,-1,36,41,'river')
  fence(section,-1,41,46,'club')
  fence(section,1,36,41,'club')
  fence(section,1,28,32,'river')
  fence(section,1,46,54,'race')
  timingPost(section,cloth,28,'start')
  timingPost(section,cloth,46,'finish')
}

// The lap logic tests the centre of the car against the last 8 m gate.
// On the running line the nose is already about two metres farther north.
export function gridPaint(group,{map,tiles}) {
  const chalk=new Batch(tiles)
  function strip(key,x0,x1,z,depth,u0=0,u1=1) {
    chalk.patch(1,1,(u,v)=>chalk.point(
      [x0+u*(x1-x0),.006,z+(.5-v)*depth],key,u0+u*(u1-u0),v))
  }
  for(const [x,z] of [[startPose.x,startPose.z],[3.11,startPose.z-8.05]]){
    strip('slot',x-1.226,x+1.226,z,4.91)
  }
  const z=startPose.z+Math.sqrt(8*8-startPose.x**2)-2.12
  const half=4.718
  // Leave both flange grooves and both steel running surfaces unpainted.
  for(const [a,b] of [[-half,-.834],[-.615,.615],[.834,half]]){
    strip('line',a,b,z,.966,.5+a/(2*half),.5+b/(2*half))
  }
  const paint=new T.MeshStandardMaterial({
    map,roughness:.88,transparent:true,opacity:.79,depthWrite:false,
    polygonOffset:true,polygonOffsetFactor:-.61,polygonOffsetUnits:-1
  })
  const mesh=chalk.mesh(group,paint,'startovní rošt',false)
  mesh.renderOrder=-1
  return paint
}
