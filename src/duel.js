import { createRival } from './duel/race.js'
import { buildRadlice } from './duel/radlice.js'

// The timekeeper, map and audio all observe this one stable rival object.
// Model construction is deferred until the first visit to River Duel.
export function createDuel(scene,solids=[]){
  const {rival,reset:restart,step}=createRival(solids)
  let car
  function reset(enabled){
    restart(enabled)
    if(!enabled){
      car?.root.removeFromParent()
      return
    }
    if(scene){
      car??=buildRadlice(solids)
      scene.add(car.root)
      car.draw(rival,0,0,'high')
    }
  }
  function draw(time,night,quality){
    if(rival.active)car?.draw(rival,time,night,quality)
  }
  return {rival,reset,step,draw}
}
