import { parkSides } from './park-walk.js'
import { location } from './city.js'
import { cityPlate, gateMark, spires } from './navigation/engraving.js'
import { box, disc, gold, ink, paper, polygon, rule, surface, text } from './navigation/ink.js'
import { destination, mapPoint, mapView, radarSize, sheet } from './navigation/projection.js'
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
  const dashboard=mini.getContext('2d',{alpha:false})
  const board=full.getContext('2d',{alpha:false})
  const adaptive=mini.width===radarSize&&mini.height===radarSize
  const imprint=radarPlate(),glass=compassGlass()
  const targets=[]
  let plate

  // Optional state.rivals contains cars with x, z, heading and a CSS color.
  // state.pinOverride moves only the highlighted pin or hides it with null.
  function draw(viewName,state){
    const atlas=viewName==='full'
    const c=atlas?board:dashboard
    const view=mapView(atlas,state)
    const width=atlas?sheet.width:radarSize,height=atlas?sheet.height:radarSize
    // The displayed dial is 86–218 CSS pixels. Lower graphics presets
    // reduce the backing buffer while retaining exactly the same geometry.
    if(!atlas&&adaptive){
      const quality=state.settings?.quality
      const size=quality==='Low'?256:quality==='Medium'?320:radarSize
      if(mini.width!==size)mini.width=mini.height=size
    }
    c.setTransform(c.canvas.width/width,0,0,c.canvas.height/height,0,0)
    c.save()
    c.lineJoin=c.lineCap='round'
    if(atlas){
      targets.length=0
      if(!plate)plate=cityPlate(view)
      c.drawImage(plate,0,0,width,height)
    }else{
      box(c,0,0,width,height,ink)
      c.save()
      view.world(c)
      imprint(c)
      c.restore()
      for(const side of parkSides){
        const p=view.project(side.at(0,1.2))
        const range=Math.hypot(p.x-200,p.y-200)
        if(range>50&&range<157)gateMark(c,p.x,p.y,1.04)
      }
    }
    routes(c,view,state)
    if(atlas)spires(c)
    traffic(c,view,state)
    destinations(c,view,state,atlas&&state.journey.mode==='free'?targets:undefined)
    orientation(c,view,state)
    if(atlas){
      key(c,state)
      gateMark(c,441,872,.83)
      text(c,'PARK',478,872,17,ink)
    }else{
      compass(c,glass,view.bearing)
      const name=location(state.player)
      if(streetName.textContent!==name)streetName.textContent=name
    }
    c.restore()
  }
  return {draw,mapPoint:event=>mapPoint(event,full),destination:event=>destination(event,full,targets)}
}
