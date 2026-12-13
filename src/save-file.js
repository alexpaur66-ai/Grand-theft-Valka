import { preferences, lapRecord, read, replaceProgress } from './storage.js'
import { chapters, checkpoint } from './checkpoints.js'
import { views } from './landmarks.js'
import { isProgramme, isPhoto, assertPhoto } from './photos.js'

// Transfer is intentionally independent of a save's original file path.
// No device credentials, external paths, opaque HTML or executable data
// are needed. Only game-owned settings, results, poses and JPEGs cross over.
export const maxBytes=8*1024*1024
const kind='prague-drive'
const version=1
const record=v=>v&&typeof v==='object'&&!Array.isArray(v)
const flag=v=>typeof v==='boolean'?v:null
const result=(v,limit)=>Number.isFinite(v)&&v>0&&v<=limit?v:null
const schema=new Map([
  ['settings',v=>record(v)?preferences(v):null],
  ['fastest',v=>result(v,30)],
  ['exhibit',v=>[0,1,3].includes(v)?v:null],
  ['kampa',flag],['silver',flag],['duel',flag],
  ['duelBest',v=>result(v,86400)],
  ['circuit',v=>{
    if(!lapRecord(v)||!result(v.time,86400))return null
    if(v.splits.some((t,i)=>t<0||t>v.time||(i&&t<=v.splits[i-1]))||v.splits.at(-1)!==v.time)return null
    if(v.trace.some(([t,x,z,h],i)=>t<0||t>Math.round(v.time*100)||(i&&t<v.trace[i-1][0])||
      Math.abs(x)>2400||Math.abs(z)>2400||Math.abs(h)>6400))return null
    return {time:v.time,splits:v.splits,trace:v.trace}
  }],
  ['programme',v=>isProgramme(v)?v:null],
  ...chapters.map(mode=>['progress.'+mode,v=>checkpoint(mode,v)]),
  ...views.map(({id})=>['view.'+id,v=>isPhoto(v)?v:null])
])

export function exportSave(){
  const state={settings:preferences()}
  for(const [key,convert] of schema){
    const item=read(key,null)
    if(item==null)continue
    const value=convert(item)
    if(value!=null)state[key]=value
  }
  return JSON.stringify({kind,version,created:new Date().toISOString(),state})
}

export function importSave(text){
  if(typeof text!=='string'||text.length>maxBytes)throw new Error('The save file is too large.')
  let data
  try{data=JSON.parse(text)}catch{throw new Error('This file is not a readable save.')}
  if(data?.kind!==kind||data.version!==version||!record(data.state)||!record(data.state.settings))
    throw new Error('Choose a Prague Drive save from this version.')
  const state=Object.create(null)
  for(const [key,v] of Object.entries(data.state)){
    if(!schema.has(key)||v==null)throw new Error('This save uses an unknown format.')
    const value=schema.get(key)(v)
    if(value==null)throw new Error('The save contains an invalid record.')
    state[key]=value
  }
  const images=new Set([
    ...views.map(v=>state['view.'+v.id]).filter(Boolean),
    ...(state.programme??[]),...(state['progress.silver']?.slides??[])
  ])
  for(const image of images)assertPhoto(image)
  return {state,images:[...images]}
}

export async function readSaveFile(file){
  if(file.size>maxBytes)throw new Error('The save file is too large.')
  const {state,images}=importSave(await file.text())
  for(const source of images){
    const img=new Image()
    img.src=source
    try{await img.decode()}catch{throw new Error('A saved photo is damaged.')}
  }
  return state
}
export function restoreSave(data){
  return replaceProgress([...schema.keys()],data)
}
export function downloadSave(){
  const blob=new Blob([exportSave()],{type:'application/json'})
  const link=document.createElement('a')
  link.download='Prague-Drive-'+new Date().toISOString().slice(0,10)+'.json'
  link.href=URL.createObjectURL(blob)
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),5000)
}
