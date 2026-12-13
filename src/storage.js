import { liveries } from './liveries.js'
// Some browsers deny local storage on file URLs. A play session still works.
import { circuit } from './journey.js'
// Retain progress for the current page even if file:// storage is disabled
// or full. The save menu can always export that in-memory copy.
const transient=new Map()
let privateSession=false
export function sessionOnly(){return transient.size>0}
export function read(key,fallback){
  if(privateSession||transient.has(key))return transient.get(key)??fallback
  try{return JSON.parse(localStorage.getItem('gtv.'+key))??fallback}catch{return fallback}
}
export function save(key,value){
  if(privateSession){transient.set(key,value);return false}
  try{
    if(value===null)localStorage.removeItem('gtv.'+key)
    else localStorage.setItem('gtv.'+key,JSON.stringify(value))
    transient.delete(key)
    return true
  }catch{
    transient.set(key,value)
    return false
  }
}
export function lapRecord(record=read('circuit',null)){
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
export function preferences(s=read('settings',{})){
  return {
    ...volumeSettings(s),
    weather:[0,1,2].includes(s.weather)?s.weather:s.weather===undefined?1:0,
    motion:s.motion===undefined?!globalThis.matchMedia?.('(prefers-reduced-motion:reduce)').matches:s.motion===true,
    adaptive:s.adaptive===true,
    radio:s.radio===true,sound:s.sound!==false,assist:s.assist!==false,fx:s.fx!==false,
    paint:paints[s.paint]&&Number.isInteger(s.paint)?s.paint:0,
    quality:qualities.includes(s.quality)?s.quality:qualities[0]
  }
}

// Import only keys owned by this game. On a quota failure, put the original
// values back and use the imported data for this tab alone. File URLs with
// storage disabled support the same export/import round trip.
export function replaceProgress(keys,data){
  const old=new Map()
  const clean=()=>{for(const key of keys)localStorage.removeItem('gtv.'+key)}
  let removing=false
  try{
    for(const key of keys)old.set(key,localStorage.getItem('gtv.'+key))
    removing=true
    clean()
    for(const key of keys)if(data[key]!=null)localStorage.setItem('gtv.'+key,JSON.stringify(data[key]))
    privateSession=false
    transient.clear()
    return true
  }catch{
    if(removing){
      try{
        clean()
        for(const [key,item] of old)if(item!==null)localStorage.setItem('gtv.'+key,item)
      }catch{/* Storage permission changed. Keep the session playable. */}
    }
    privateSession=true
    transient.clear()
    for(const key of keys)if(data[key]!=null)transient.set(key,data[key])
    return false
  }
}
