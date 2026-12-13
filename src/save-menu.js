import { sessionOnly } from './storage.js'
import { downloadSave, readSaveFile, restoreSave } from './save-file.js'
import { milestones } from './checkpoints.js'
import { views } from './landmarks.js'
import { modes, formatTime } from './journey.js'
import { cue } from './audio.js'
import { createPortraits } from './portraits.js'
import './save-menu.css'

const $=selector=>document.querySelector(selector)
const format=t=>Number.isFinite(t)?formatTime(t):'—'
export function createSaveMenu({restore,continueAt,back,portraits}){
  const closePortraits=createPortraits(portraits)
  const file=$('#importInput'),status=$('#report'),confirm=$('#confirmRestore')
  let preview=null,request=0
  function reset(){
    closePortraits()
    request++
    confirm.hidden=true
    preview=null
    status.textContent=''
    file.value=''
  }
  function show({best,record,duelBest,count}){
    reset()
    const stories=milestones()
    $('#chapters').replaceChildren(...stories.map(item=>{
      const slot=document.createElement('button')
      const title=document.createElement('strong'),place=document.createElement('small')
      title.textContent=modes[item.mode].name
      place.textContent='Continue · '+item.label
      slot.append(title,place)
      slot.onclick=()=>continueAt(item)
      return slot
    }))
    $('#fileHint').textContent=sessionOnly()?'Storage is unavailable or full. Export a file before closing this page.':
      stories.length?'This browser saves each story separately. Export a file to bring your progress and photos with you.':
        'Reach a story stop to save a checkpoint. Export a file to keep your photos, settings and records.'
    const stats=[['Café run',format(best)],['Time trial',format(record?.time)],['River Duel',format(duelBest)],['City album',count+' / '+views.length]]
    $('#personalBests').replaceChildren(...stats.map(([name,time])=>{
      const el=document.createElement('div'),score=document.createElement('b')
      score.textContent=time
      el.append(name,score)
      return el
    }))
  }
  $('#export').onclick=()=>{
    cue('select')
    downloadSave()
    if(confirm.hidden)status.textContent='Save file prepared for download.'
  }
  $('#import').onclick=()=>{
    reset()
    cue('select')
    file.click()
  }
  file.onchange=async()=>{
    const src=file.files?.[0]
    if(!src)return
    const token=++request
    status.textContent='Checking save file…'
    try{
      const data=await readSaveFile(src)
      if(token!==request)return
      const photos=views.filter(v=>data['view.'+v.id]).length
      status.textContent='This file has '+photos+' of '+views.length+' photos. Restoring it replaces current checkpoints, photos, records and settings.'
      preview=data
      confirm.hidden=false
      $('#keepSave').focus()
    }catch(error){
      if(token===request)status.textContent=error.message
    }
  }
  $('#keepSave').onclick=()=>{reset();$('#import').focus()}
  $('#replaceSave').onclick=()=>{
    if(!preview)return
    const persistent=restoreSave(preview)
    reset()
    cue('select')
    restore(persistent)
  }
  $('#titleScreen').onclick=()=>{reset();back()}
  return {show,reset}
}
