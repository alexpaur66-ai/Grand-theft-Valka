import { centerX, centerZ, pavilionSteps } from '../park-walk.js'

export const floor=pavilionSteps.at(-1).top
export const cue=Object.freeze({x:centerX+3.2,z:centerZ})

// The eastern aisle leads all the way to the cue. A second aisle through
// the two rows of folding chairs connects the north and south staircases.
export const screen={
  x:centerX-3.63,y:floor+2.344,z:centerZ,width:4.77,height:2.68
}
export const projector={
  x:centerX+2.183,z:centerZ+.86,top:floor+1.398,width:.808,depth:.703
}
export const heading=Math.atan2(screen.x-projector.x,screen.z-projector.z)
export function onStand(u,y,v) {
  return [
    projector.x+u*Math.cos(heading)+v*Math.sin(heading),
    projector.top+y,
    projector.z-u*Math.sin(heading)+v*Math.cos(heading)
  ]
}
export const aperture=onStand(0,.202,.361)

// These are anonymous members of the street crowd. Leave the two rear
// aisle-end chairs free, without assigning likenesses to the player's family.
const rows=[[2,7,3,10],[null,1,6,null]]
export const chairs=rows.flatMap((styles,row)=>styles.map((style,column)=>{
  const x=centerX+(row===0?-.92:.964)
  const offset=[-2.018,-1.132,1.132,2.018][column]
  const z=centerZ+offset
  const heading=-Math.PI/2-.73*Math.atan2(offset,x-screen.x)
  return {x,z,heading,style,y:floor,seat:floor+.478,action:'sit',audience:true}
}))

export function screeningSolids() {
  const panel={x:screen.x-.057,z:screen.z,hx:.088,hz:screen.width/2+.116}
  return [
    panel,
    ...[-1,1].map(s=>({x:panel.x,z:screen.z+s*(screen.width/2-.082),hx:.371,hz:.114})),
    {x:projector.x,z:projector.z,hx:projector.width/2,hz:projector.depth/2},
    ...chairs.map(({x,z,heading,style})=>{
      const seated=style!==null, offset=seated?.101:0
      return {
        x:x+offset*Math.sin(heading),z:z+offset*Math.cos(heading),
        hx:seated?.473:.349,hz:seated?.401:.349
      }
    })
  ]
}
