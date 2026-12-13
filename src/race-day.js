import * as T from 'three'
import { printSheet } from './race-day/lettering.js'
import { Batch, Cloth } from './race-day/staging.js'
import { startingGrid, gridPaint } from './race-day/grid.js'
import { supporters } from './race-day/supporters.js'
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
  const startFlags=new Cloth(sheet.tiles)
  const riverFlags=new Cloth(sheet.tiles)
  const fixed=[]
  function sector(name,build,flags) {
    const batch=new Batch(sheet.tiles)
    build(batch,flags)
    const mesh=batch.mesh(group,boards,name)
    mesh.geometry.computeBoundingBox()
    fixed.push(mesh)
    return mesh
  }
  sector('Karmelitská',startingGrid,startFlags)
  sector('Malá Strana',oldTown)
  const banner=sector('Mostecká',overhead)
  sector('Nábřeží',riverEntry)
  sector('Vltava',quay,riverFlags)
  sector('Kampa',parkCorner)
  const line=sector('Vítězná',bunting)
  sector('Újezd',westCorner)
  sector('Cílová rovinka',homeStraight)
  const start=startFlags.waves(group,cotton,'start')
  const river=riverFlags.waves(group,cotton,'řeka')
  const crowd=supporters(scene,group)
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
    const range=quality==='low'?129:quality==='medium'?162:192
    for(const item of fixed){
      const bounds=item.geometry.boundingBox
      // The elevated replay camera looks down from above the ropes. A
      // cross-street cloth must never wipe the GT out of a crane shot.
      const above=(item===banner||item===line)&&camera.position.y>bounds.min.y-.35
      item.visible=!above&&bounds.distanceToPoint(camera.position)<range
    }
    start(time,quality,camera.position,range)
    river(time,quality,camera.position,range)
    crowd(time,camera,night,quality)
  }
}
