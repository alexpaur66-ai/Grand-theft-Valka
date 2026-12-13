import test from 'node:test'
import assert from 'node:assert/strict'
import { createMap } from '../src/map.js'
import { distance, headingVector, location, nearestRoad, nodes, pathLength, segments } from '../src/city.js'
import { startPose } from '../src/driving.js'
import { circuit, directions, Journey, stops } from '../src/journey.js'
import { silverRoute, views } from '../src/landmarks.js'
import { parkSides } from '../src/park-walk.js'
import { circuitLegs, mapPoint, mapView, radarSize, sheet } from '../src/navigation/projection.js'
import { destinations } from '../src/navigation/routes.js'

const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-8,`${a} ≠ ${b}`)
const state=(car,journey,player=car)=>({
  car,player,heading:car.heading,journey,nav:directions(journey,car,player),
  tram:{x:0,z:-1,hx:1.29,hz:7.23},solids:[{x:106,z:41,hx:1,hz:2,traffic:true}],
  album:{shots:{tower:'taken'}},settings:{paint:0}
})
const gt={...startPose,active:true,speed:14}

test('atlas clicks recover world positions on a resized, bordered canvas',()=>{
  const view=mapView(true,state(gt,new Journey()))
  const list=[...nodes,...views,...silverRoute,...circuit,...Object.values(stops),
    ...parkSides.map(side=>side.at(0))]
  for(const [left,top,width,height,border] of [[0,0,750,900,0],[467,34.5,502,602,1],[25,32,237.4,319,2]]){
    const canvas={clientLeft:border,clientTop:border,getBoundingClientRect:()=>({left,top,width,height})}
    for(const place of list){
      const {x,y}=view.project(place)
      assert.ok(x>0&&x<sheet.width&&y>0&&y<sheet.height)
      const clientX=left+border+x*(width-border*2)/sheet.width
      const clientY=top+border+y*(height-border*2)/sheet.height
      near(distance(place,mapPoint({clientX,clientY},canvas)),0)
    }
  }
})

test('the dashboard keeps forward up and its edge pointer clear of the north badge',()=>{
  const mid=radarSize/2
  for(const [active,speed,scale] of [[false,0,5.7],[true,0,2.45],[true,10,2.11],[true,-30,1.78]]){
    for(let i=0;i<32;i++){
      const heading=i*Math.PI/16
      const v=mapView(false,{car:{active,speed},player:gt,heading})
      near(v.scale,scale)
      const look=headingVector(heading)
      const ahead=v.pin({x:gt.x+4*look.x,z:gt.z+4*look.z})
      near(ahead.x,mid)
      near(ahead.y,mid-4*scale)
      assert.equal(ahead.edge,undefined)
      const n=v.project({x:gt.x,z:gt.z-173/scale})
      for(let j=0;j<90;j++){
        const dir=headingVector(j*Math.PI/45)
        const spot={x:gt.x+500*dir.x,z:gt.z+500*dir.z}
        const p=v.pin(spot),q=v.project(spot)
        near(Math.sin(p.edge-Math.atan2(q.x-mid,mid-q.y)),0)
        assert.ok(Math.hypot(p.x-mid,p.y-mid)<=149)
        assert.ok(Math.hypot(p.x-n.x,p.y-n.y)>51)
      }
    }
  }
})

test('all ten circuit seals are joined by road segments, including the corners and finish',()=>{
  assert.equal(circuitLegs.length,10)
  let length=0
  for(const [i,points] of circuitLegs.entries()){
    near(distance(points[0],circuit[i]),0)
    near(distance(points.at(-1),circuit[(i+1)%circuit.length]),0)
    for(let j=1;j<points.length;j++){
      const a=points[j-1],b=points[j]
      assert.ok(a.x===b.x||a.z===b.z)
      near(nearestRoad({x:(a.x+b.x)/2,z:(a.z+b.z)/2}).distance,0)
    }
    length+=pathLength(points)
  }
  near(length,1008)
})

// Keep the real plate renderer and overlays. Record only its drawing
// commands, so the unit suite does not require the browser or a font rasterizer.
function canvas(width,height){
  const labels=[],colors=[],translations=[],textPositions=new Map()
  const finite=(...args)=>{
    for(const n of args)if(typeof n==='number'&&!Number.isFinite(n))assert.fail('nonfinite map coordinate')
  }
  const surface={width,height,getContext:()=>c}
  const c={
    canvas:surface,labels,colors,translations,textPositions,
    save(){},restore(){},beginPath(){},closePath(){},stroke(){},setLineDash(){},
    translate(x,y){finite(x,y);translations.push([x,y])},
    setTransform:finite,scale:finite,rotate:finite,moveTo:finite,lineTo:finite,
    quadraticCurveTo:finite,bezierCurveTo:finite,roundRect:finite,arc:finite,
    fillRect:finite,strokeRect:finite,strokeText:finite,drawImage:finite,
    measureText(text){return {width:text.length*9}},
    fillText(text){labels.push(text);textPositions.set(text,translations.at(-1))},
    fill(){colors.push(this.fillStyle)},
    createLinearGradient(){return {addColorStop(){}}},
    createRadialGradient(){return {addColorStop(){}}},
    createPattern(){return '#eeddaa'},
    createImageData(w,h){return {data:new Uint8ClampedArray(w*h*4)}},
    putImageData(){}
  }
  return surface
}

test('all six modes share the street plates, with route, photo, transit and rival symbols',()=>{
  const sheets=[]
  const doc=globalThis.document
  globalThis.document={createElement(){
    const surface=canvas(0,0)
    sheets.push(surface.getContext())
    return surface
  }}
  try{
    const full=canvas(750,900),mini=canvas(400,400),street={textContent:''}
    const map=createMap(mini,full,street)
    const atlas=full.getContext(),dial=mini.getContext()
    function render(data){
      atlas.labels.length=atlas.colors.length=dial.colors.length=0
      map.draw('mini',data)
      map.draw('full',data)
      assert.equal(street.textContent,location(data.player))
      assert.ok(atlas.labels.includes('TRAM'))
    }
    render(state(gt,new Journey()))
    const count=sheets.length
    for(const s of segments)assert.ok(sheets.some(c=>c.labels.includes(s.name.toUpperCase())))
    for(const s of Object.values(stops))assert.ok(atlas.labels.includes(s.name))
    for(const [i,stage] of silverRoute.entries()){
      const game=new Journey('silver')
      game.index=i
      game.stage=stage.id
      const data=game.foot?state({x:211,z:145,active:false,heading:Math.PI},game,{x:198,z:146}):state(gt,game)
      render(data)
      assert.ok(atlas.labels.includes(stage.name))
    }
    const roaming=new Journey('free')
    roaming.setPin(views.find(v=>v.id==='pavilion'))
    render(state(gt,roaming))
    for(const v of views)assert.ok(atlas.labels.includes(v.name))
    assert.ok(atlas.labels.includes('North gate'))
    full.getBoundingClientRect=()=>({left:65.5,top:19,width:502,height:602})
    full.clientLeft=full.clientTop=1
    const click=([x,y])=>({clientX:66.5+x*500/750,clientY:20+y*600/900})
    for(const place of views){
      const e=click(atlas.textPositions.get(place.name))
      assert.equal(map.destination(e),place)
      assert.ok(!map.mapPoint(e).subject)
    }
    const gate=click(atlas.textPositions.get('North gate'))
    assert.equal(map.destination(gate),roaming.goal.view)
    const custom=click([360,93])
    assert.deepEqual(map.destination(custom),map.mapPoint(custom))
    const walk=state({...gt,active:false},new Journey('run'),{x:-7,z:9})
    render(walk)
    assert.ok(atlas.labels.includes('WALK')&&atlas.labels.includes('GT'))
    assert.deepEqual(map.destination(gate),map.mapPoint(gate))
    const trial=state(gt,new Journey('trial'))
    trial.ghost={x:0,z:13,heading:0}
    render(trial)
    assert.ok(atlas.labels.includes('GHOST'))
    for(let i=1;i<=10;i++)assert.ok(atlas.labels.includes(String(i)))
    for(const [i,gate] of circuit.entries()){
      trial.journey.index=i
      render(state({...gt,...gate},trial.journey))
      assert.ok(atlas.labels.includes(String(i+1)),'gate number under the car')
    }
    const duel=state(gt,new Journey('duel'))
    const rival={x:3.11,z:30.95,heading:0}
    duel.rivals=[rival]
    for(const [quality,width] of [['Low',256],['Medium',320],['High',400]]){
      duel.settings.quality=quality
      render(duel)
      assert.equal(mini.width,width)
      assert.equal(mini.height,width)
      assert.ok(atlas.labels.includes('RIVAL'))
      assert.equal(atlas.colors.filter(c=>c==='#38ded2').length,2)
      assert.ok(dial.colors.includes('#38ded2'))
    }
    rival.active=false
    render(duel)
    assert.ok(!atlas.labels.includes('RIVAL'))
    assert.equal(sheets.length,count)
  }finally{
    if(doc===undefined)delete globalThis.document
    else globalThis.document=doc
  }
})

test('a pin override moves or hides only the destination, preserving the planned route',()=>{
  const journey=new Journey('free')
  journey.setPin({x:28,z:-78})
  const data=state(gt,journey)
  const view=mapView(true,data)
  const planned=structuredClone(data.nav.points)
  const target={x:41,z:214}
  function pins(pinOverride){
    const c=canvas(750,900).getContext()
    destinations(c,view,{...data,pinOverride})
    return [data.nav.goal,target].map(point=>{
      const p=view.project(point)
      return c.translations.some(([x,y])=>x===p.x&&y===p.y)
    })
  }
  assert.deepEqual(pins(undefined),[true,false])
  assert.deepEqual(pins(target),[false,true])
  assert.deepEqual(pins(null),[false,false])
  assert.deepEqual(data.nav.points,planned)
})
