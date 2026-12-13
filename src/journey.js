import { StartingGrid, crossingTime } from './race-control.js'
import { distance, nearestRoad, nextTurn, planRoute, wrap } from './city.js'
import { walkingRoute, deliveryRoute } from './walk.js'
import { silverRoute } from './landmarks.js'
import { Mission, pickup, delivery } from './mission.js'

export const stops = {
  river: {x:212,z:-38, name:'Vltava quay', title:'Pick up the film at the quay', action:'Take film · via Kampa'},
  park: {x:159,z:214, name:'Kampa south gate', title:'Get the second roll at Kampa', action:'Collect the second roll'},
  studio: {x:0,z:16, name:'Fotografie', title:'Park beside Fotografie', action:'Park and get out'},
  pickup: {...pickup, name:'Fotografie', title:'Collect your prints', action:'Collect prints · 30 s run'},
  delivery: {...delivery, name:'Kavárna', title:'Meet Valka at the café', action:'Give Valka the prints'}
}
export const circuit = [
  [0,-41,'Tram stop'],[55,-78,'Mostecká'],[158,-78,'East arcade'],
  [212,-32,'Vltava quay'],[212,65,'Embankment'],[212,168,'Park wall'],
  [156,214,'Vítězná'],[46,214,'West arcade'],[0,159,'Karmelitská'],[0,39,'Finish']
].map(([x,z,name])=>({x,z,name}))
export const modes = {
  story: {name:'Last Exposure', label:'Story drive', brief:'Your wife left a roll of film at the quay. Pick it up in the GT, decide whether to collect a second roll at Kampa, then take the film to Fotografie. Valka is waiting for the prints at the café.'},
  silver: {name:'Silver on the Vltava', label:'Photo story', brief:'Your wife has set up a projector at the Kampa bandstand. Take two photographs for Valka along the Vltava, then bring the slides to the park. Your pictures become the show.'},
  trial: {name:'River Circuit', label:'Time trial', brief:'Pass ten gates in order on a one-kilometre circuit. The clock starts on your first move. Clear roads, a live tram, and your best run to chase. Recovering the car adds five seconds.'},
  duel: {name:'River Duel', label:'Head to head', brief:'Beat Irena Černá and her number 22 Radlice RS around the river. Hold W and launch on green. Use the same ten gates as the time trial. Recovering the GT holds you for five seconds.'},
  free: {name:'Free drive', label:'Explore', brief:'Take the GT anywhere in the district. Mark a destination on the map or step out to explore on foot. Choose a photo spot on the map and take a picture with H. Collect all five views to finish your album.'},
  run: {name:'Last Exposure', label:'On foot', brief:'The film is already at Fotografie. Collect the prints at the front door and reach Valka at the café in 30 seconds. Sprint with Shift and watch for the tram.'}
}

export const stopRange=10
export const stopped=car=>Math.abs(car.speed)<.74
export const medal=seconds=>seconds<=68?'Gold':seconds<=82?'Silver':seconds<=105?'Bronze':'Finished'
export const formatTime=t=>{
  const n=Math.max(0,Math.round(t*100))
  return Math.floor(n/6000)+':'+String(Math.floor(n/100)%60).padStart(2,'0')+'.'+String(n%100).padStart(2,'0')
}

// A journey never moves the car or the camera. All actions are spatially
// validated here, including the keyboard and touch alternatives.
export class Journey {
  constructor(mode='story'){
    this.mode=mode
    this.stage={story:'river',silver:'bridge',trial:'race',duel:'race',free:'roam',run:'pickup'}[mode]
    this.mission=new Mission()
    this.index=0
    this.elapsed=0
    this.penalty=0
    this.grid=this.duel?new StartingGrid():null
    this.started=false
    this.secondRoll=false
    this.slides=[]
    this.pin=null
    this.trace=[]
    this.splits=[]
  }
  get duel(){return this.mode==='duel'}
  get silver(){return this.mode==='silver'}
  get view(){return this.silver?this.goal?.view:this.pin?.view}
  get goal(){
    if(this.silver)return silverRoute[this.index]
    if(this.stage==='race')return circuit[this.index]
    if(this.stage==='roam')return this.pin
    return stops[this.stage]??null
  }
  get foot(){return this.stage==='audience'||this.stage==='pickup'||this.stage==='delivery'}
  get finished(){return ['won','lost','finish','screened'].includes(this.stage)}
  get race(){return this.stage==='race'}
  get counter(){
    if(this.silver)return Math.min(this.index+1,silverRoute.length)+' / '+silverRoute.length
    if(this.race)return this.index+1+' / '+circuit.length
    if(this.mode==='free')return ''
    const keys=this.mode==='run'?['pickup','delivery']:['river','park','studio','pickup','delivery']
    if(this.mode==='story'&&['studio','pickup','delivery'].includes(this.stage)&&!this.secondRoll)keys.splice(1,1)
    return keys.indexOf(this.stage)+1+' / '+keys.length
  }
  get title(){
    if(this.race)return 'Pass the gate at '+this.goal.name
    if(this.stage==='roam'){
      if(!this.pin)return 'Open the map for photo spots'
      return (this.pin.view?.approach?'Park at ':'Drive to ')+this.pin.name
    }
    return this.goal?.title
  }
  setPin(pos){
    if(this.stage!=='roam')return false
    if(!pos){this.pin=null;return true}
    const {x,z,road}=nearestRoad(pos.approach??pos)
    this.pin={x,z,name:pos.approach?.name||pos.name||road.name,view:pos.subject?pos:null}
    return true
  }
  ready(car){
    return !!this.goal&&car.active&&(this.silver||!!stops[this.stage])&&!this.foot&&distance(this.goal,car)<=stopRange&&stopped(car)
  }
  inRange(player){
    if(this.stage==='audience')return distance(this.goal,player)<2.45
    return this.foot&&this.mission.inRange(player)
  }
  advanceSlide(){
    this.index++
    this.stage=this.goal?.id??'screened'
  }
  reboard(){
    if(this.stage!=='audience')return
    this.index=silverRoute.findIndex(stop=>stop.id==='eastGate')
    this.stage=this.goal.id
  }
  mountSlide(car,id,image){
    if(!this.silver||!this.ready(car)||this.view?.id!==id||!id||!image)return false
    this.slides.push(image)
    this.advanceSlide()
    return true
  }
  collect(car,detour=true){
    if(!this.ready(car))return false
    if(this.silver){
      if(this.stage!=='eastGate')return false
      this.advanceSlide()
      return true
    }
    if(this.stage==='river')this.stage=detour?'park':'studio'
    else if(this.stage==='park'){this.secondRoll=true;this.stage='studio'}
    else if(this.stage==='studio')this.stage='pickup'
    return true
  }
  handoff(p){
    if(this.silver){
      if(this.stage!=='audience'||!this.inRange(p))return false
      this.advanceSlide()
      return true
    }
    if(!this.foot||!this.mission.interact(p))return false
    this.stage=this.mission.stage
    return true
  }
  retry(){
    if(this.stage!=='lost')return false
    this.mission=new Mission()
    this.stage='pickup'
    return true
  }
  recover(){
    if(!this.race||!this.started)return
    if(this.grid){
      if(this.grid.hold)return
      this.grid.freeze()
    }else this.elapsed+=5
    this.penalty+=5
  }
  tick(dt,player,moving=false,before=null){
    if(this.silver||this.finished)return
    if(this.foot){
      this.mission.tick(dt)
      this.stage=this.mission.stage
      return
    }
    if(this.stage==='roam'&&this.pin&&!this.pin.view&&distance(player,this.pin)<9){
      this.pin=null
      return 'pin'
    }
    if(!this.race)return
    if(this.grid?.countdown>0||(!this.started&&!moving&&!this.duel))return
    this.started=true
    this.elapsed+=dt
    // Store bounded decimetre samples. A record is local to this browser.
    if(!this.duel&&this.trace.length<3600&&(!this.trace.length||this.elapsed-this.trace.at(-1)[0]/100>=.095)){
      this.trace.push([Math.round(this.elapsed*100),Math.round(player.x*10),Math.round(player.z*10),Math.round((player.heading??0)*1000)])
    }
    const gap=distance(player,this.goal)
    if(gap<8){
      const split=this.duel?crossingTime(before,gap,this.elapsed-dt,dt):this.elapsed
      this.splits.push(split)
      if(++this.index===circuit.length){
        this.elapsed=split
        this.stage='finish'
      }
      return 'gate'
    }
  }
}

export function ghostAt(trace,t,index=0){
  if(!trace?.length||t*100>trace.at(-1)[0])return
  let i=Math.min(trace.length-1,Math.max(0,index))
  while(i>0&&trace[i][0]>t*100)i--
  while(i<trace.length-1&&trace[i+1][0]<=t*100)i++
  const a=trace[i],b=trace[i+1]||a
  // Hide a recovery teleport and any associated penalty interval.
  if(b[0]-a[0]>35)return
  const w=Math.max(0,(t*100-a[0])/(b[0]-a[0]||1))
  return {x:(a[1]+(b[1]-a[1])*w)/10,z:(a[2]+(b[2]-a[2])*w)/10,
    heading:a[3]/1000+wrap((b[3]-a[3])/1000)*w,index:i}
}

export function directions(journey,car,player){
  const driving=car.active
  const mustDrive=!journey.foot&&journey.mode!=='free'
  const parked=journey.mode==='free'&&!journey.pin&&distance(player,car)>8
  const returnToCar=!driving&&(mustDrive||parked)&&!journey.finished
  const footView=!driving&&journey.pin?.view
  const goal=returnToCar?{x:car.x,z:car.z,name:'Your GT'}:footView||journey.goal
  if(!goal)return {goal:null,turn:null,points:[],meters:0}
  const route=driving?planRoute(player,goal,car.heading,{avoidUTurns:journey.mode==='free'&&distance(player,goal)>24}):
    journey.stage==='delivery'?deliveryRoute(player,goal,car):walkingRoute(player,goal)
  return {...route,goal,returnToCar,turn:driving?nextTurn(route,car.heading):null}
}
