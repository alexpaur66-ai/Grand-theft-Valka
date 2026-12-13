import { Journey, stops } from './journey.js'
import { silverRoute } from './landmarks.js'
import { isPhoto } from './photos.js'
import { read, save } from './storage.js'

export const chapters=['story','silver']
const plates={story:['park','studio','pickup'],silver:['spires','eastGate','audience']}
const spot={
  park:'Vltava quay',studio:'Return to Fotografie',pickup:'The café run',
  spires:'Stone bridge',eastGate:'Twin spires',audience:'Kampa east gate'
}

export function checkpoint(mode,value){
  if(!chapters.includes(mode)||!value||value.mode!==mode)return null
  const {stage,secondRoll,slides,at}=value
  if(!plates[mode].includes(stage)||!Number.isSafeInteger(at)||at<0)return null
  if(typeof secondRoll!=='boolean'||(secondRoll&&(mode!=='story'||stage==='park')))return null
  const count=mode==='silver'?(stage==='spires'?1:2):0
  if(!Array.isArray(slides)||slides.length!==count||!slides.every(isPhoto))return null
  return {mode,stage,secondRoll,slides:slides.slice(),at}
}

export function milestones(){
  const result=[]
  for(const name of chapters){
    const slot=checkpoint(name,read('progress.'+name,null))
    if(slot)result.push({...slot,label:spot[slot.stage]})
  }
  return result.sort((a,b)=>b.at-a.at)
}

export function remember(journey){
  const {mode,stage,secondRoll,slides}=journey
  if(!chapters.includes(mode))return true
  const key='progress.'+mode
  if(stage==='won'||stage==='screened')return save(key,null)
  // The timed foot section always restarts at the door, with its whole
  // thirty seconds. Menus, free drive and races never erase a story save.
  const next=checkpoint(mode,{mode,stage,secondRoll,slides,at:Date.now()})
  return next?save(key,next):true
}

// Positions live here rather than in exported files. Every return starts on
// a safe piece of road, facing the next turn, with the engine at rest.
export function restoreCheckpoint(slot){
  const data=checkpoint(slot?.mode,slot)
  if(!data)return null
  const {stage,mode,slides,secondRoll}=data
  const journey=new Journey(mode)
  Object.assign(journey,{stage,secondRoll,slides})
  if(journey.silver)journey.index=silverRoute.findIndex(stop=>stop.id===stage)
  let car={x:208.85,z:stops.river.z,heading:Math.PI}
  let foot=null
  if(stage==='studio'&&secondRoll)car={x:159,z:210.85,heading:-Math.PI/2}
  if(stage==='pickup'){
    car={x:3.15,z:16,heading:0}
    foot={x:-7.42,z:16,heading:0}
  }
  if(stage==='eastGate')car.z=39
  if(stage==='audience'){
    car.z=146
    foot={x:206.8,z:146,heading:-Math.PI/2}
  }
  return {journey,car,foot}
}
