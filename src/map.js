import { location } from './city.js'
import { cityPlate, gateMark } from './navigation/engraving.js'
import { disc, fill, gold, ink, paper, polygon, rule, surface, text } from './navigation/ink.js'
import { mapPoint, mapView, radarSize, sheet } from './navigation/projection.js'
import { destinations, routes } from './navigation/routes.js'
import { radarPlate } from './navigation/streets.js'
import { key, orientation, traffic } from './navigation/symbols.js'

function compassGlass(){
  const c=surface(radarSize,radarSize)
  const shade=c.createRadialGradient(200,200,132,200,200,201)
  shade.addColorStop(0,'#07181b00')
  shade.addColorStop(1,'#06171bd7')
  disc(c,200,200,200,shade)
  c.translate(200,200)
  for(let i=0;i<72;i++){
    c.rotate(Math.PI/36)
    const major=i%18===17
    rule(c,major?181:191,0,198,0,major?3.5:1.39,major?paper:'#f3eed78c')
  }
  return c.canvas
}
function compass(c,glass,bearing){
  c.save()
  c.translate(200,200)
  c.rotate(-bearing)
  c.drawImage(glass,-200,-200)
  c.translate(0,-173)
  disc(c,0,0,18,ink)
  polygon(c,gold,0,-23,-7,-15,7,-15)
  c.rotate(bearing)
  text(c,'N',0,-1,26,'#fff')
  c.restore()
}

export function createMap(mini,full,streetName){
  const dashboard=mini.getContext('2d')
  const board=full.getContext('2d')
  const imprint=radarPlate(),glass=compassGlass()
  let plate

  // Optional state.rivals contains cars with x, z, heading and color.
  // state.pinOverride moves only the highlighted pin or hides it with null.
  function draw(viewName,state){
    const atlas=viewName==='full'
    const c=atlas?board:dashboard
    const view=mapView(atlas,state)
    const width=atlas?sheet.width:radarSize,height=atlas?sheet.height:radarSize
    c.setTransform(c.canvas.width/width,0,0,c.canvas.height/height,0,0)
    c.save()
    c.lineJoin=c.lineCap='round'
    if(atlas){
      if(!plate)plate=cityPlate(view)
      c.drawImage(plate,0,0,width,height)
    }else{
      c.save()
      view.world(c)
      imprint(c)
      c.restore()
    }
    routes(c,view,state)
    traffic(c,view,state)
    destinations(c,view,state)
    orientation(c,view,state)
    if(atlas){
      key(c,state,state.journey.race||state.rivals?.length)
      gateMark(c,441,872,.83)
      text(c,'GATE',478,872,17,ink)
    }else{
      compass(c,glass,view.bearing)
      const name=location(state.player)
      if(streetName.textContent!==name)streetName.textContent=name
    }
    c.restore()
  }
  return {draw,mapPoint:event=>mapPoint(event,full)}
}
