import { Group } from 'three'
import { buildWalkers } from './boulevard.js'
import { screeningLens } from './screening/camera.js'
import { buildFixtures } from './screening/fixtures.js'
import { buildBeam } from './screening/light.js'
import { chairs, cue, floor, screeningSolids } from './screening/layout.js'
import { mountScreen } from './screening/slides.js'

function setUp(group) {
  const projection=mountScreen(group)
  const fixtures=buildFixtures(group,projection)
  const beam=buildBeam(group,projection)
  const guests=chairs.filter(p=>p.style!==null).map(p=>({...p,projection:projection.bounce}))
  const audience=buildWalkers(group,guests,floor)
  return {
    update(state) {
      const travel=projection.update(state)
      fixtures(state,travel)
      beam(state)
      const {time,camera,quality,night}=state
      audience(time,camera?.position??cue,camera,quality,night)
    },
    clear:projection.clear
  }
}

// No meshes are allocated until the first visit. The caller adds the returned
// footprints to walking collision only during this chapter. The game clock
// owns the slide order and the edit, including when paused or scrubbed.
export function buildScreening(scene) {
  const group=new Group()
  group.name='Silver on the Vltava · Kampa screening'
  group.visible=false
  scene.add(group)
  let equipment=null,active=false
  function update({time=0,night=0,phase='off',shots,elapsed=0,index=0,quality='high',camera}={}) {
    if(phase==='off') {
      group.visible=false
      if(active)equipment?.clear()
      active=false
      return
    }
    active=true
    const eye=camera?.position
    group.visible=!eye||(eye.x-cue.x)**2+(eye.z-cue.z)**2<125*125
    if(!group.visible)return
    equipment??=setUp(group)
    equipment.update({time,night,phase,shots,elapsed,index,quality,camera})
  }
  return {update,cue,lens:screeningLens,solids:screeningSolids()}
}
