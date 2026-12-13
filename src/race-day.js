import * as T from 'three'
import { printSheet } from './race-day/lettering.js'
import { Batch, Cloth } from './race-day/staging.js'
import { startingGrid, gridPaint } from './race-day/grid.js'
import { oldTown, overhead, riverEntry, quay, parkCorner,
  bunting, westCorner, homeStraight } from './race-day/course.js'

// Temporary race-day dressing only. The road, actors, gates and recorded
// driving line are owned by the same simulation as the unadorned city.
export function buildRaceDay(scene) {
  const group=new T.Group()
  group.name='Vltavský okruh'
  group.visible=false
  scene.add(group)
  const sheet=printSheet()
  const boards=new T.MeshStandardMaterial({
    map:sheet.map,vertexColors:true,roughness:.84,shadowSide:T.DoubleSide
  })
  const cotton=boards.clone()
  cotton.side=T.DoubleSide
  const cloth=new Cloth(sheet.tiles)
  function sector(name,build) {
    const batch=new Batch(sheet.tiles)
    build(batch,cloth)
    return batch.mesh(group,boards,name)
  }
  sector('Karmelitská',startingGrid)
  sector('Malá Strana',oldTown)
  sector('Mostecká',overhead)
  sector('Nábřeží',riverEntry)
  sector('Vltava',quay)
  sector('Kampa',parkCorner)
  sector('Vítězná',bunting)
  sector('Újezd',westCorner)
  sector('Cílová rovinka',homeStraight)
  const wave=cloth.waves(group,cotton)
  const paint=gridPaint(group,sheet)
  let twilight=-1
  return function raceDay(enabled,time,night,camera,quality) {
    group.visible=enabled
    if(!enabled)return
    if(night!==twilight){
      twilight=night
      boards.color.setScalar(1+.82*night)
      cotton.color.copy(boards.color)
      paint.opacity=night?.629:.813
      paint.roughness=night?.439:.867
    }
    wave(time,quality)
  }
}
