import { liveries } from './liveries.js'
// Some browsers deny local storage on file URLs. A play session still works.
import { circuit } from './journey.js'
export function read(key,fallback){
  try{return JSON.parse(localStorage.getItem('gtv.'+key))??fallback}catch{return fallback}
}
export function save(key,value){
  try{localStorage.setItem('gtv.'+key,JSON.stringify(value));return true}catch{return false}
}
export function lapRecord(){
  const record=read('circuit',null)
  if(!record||!Number.isFinite(record.time)||record.time<=0||
    record.splits?.length!==circuit.length||!Array.isArray(record.splits)||!record.splits.every(Number.isFinite)||
    !Array.isArray(record.trace)||record.trace.length>3600||
    !record.trace.every(row=>Array.isArray(row)&&row.length===4&&row.every(Number.isFinite)))return null
  return record
}
export const paints=[
  ['Saffron','#ff870e'],['Bohemian red','#b11f22'],['Ivory','#f2e6c8'],
  ['Lagoon','#227c83'],['Midnight','#24334a'],['Graphite','#353635'],
  ...Object.entries(liveries).map(([key,l])=>[l.name,l.color,key])
]
export const skies=['Sunset','After rain','Night rain']
export const qualities=['High','Medium','Low']
export const mixChannels=[
  ['masterVolume','Master'],['engineVolume','Engine & tires'],
  ['ambientVolume','City & weather'],['musicVolume','Music']
]
export function volumeSettings(source){
  return Object.fromEntries(mixChannels.map(([key])=>{
    const level=source?.[key]
    return [key,Number.isFinite(level)?Math.max(0,Math.min(1,level)):1]
  }))
}
export function preferences(){
  const s=read('settings',{})
  return {
    ...volumeSettings(s),
    weather:[0,1,2].includes(s.weather)?s.weather:s.weather===undefined?1:0,
    radio:s.radio===true,sound:s.sound!==false,assist:s.assist!==false,fx:s.fx!==false,
    paint:paints[s.paint]&&Number.isInteger(s.paint)?s.paint:0,
    quality:qualities.includes(s.quality)?s.quality:qualities[0]
  }
}
