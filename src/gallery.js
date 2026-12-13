import { download, views } from './album.js'
import { cue } from './audio.js'
import { expose, postcard } from './prints-layout.js'
import './gallery.css'

export function createGallery(visit){
  const $=selector=>document.querySelector(selector)
  const sheet=$('#gallery')
  const card=$('#postcard')
  const save=$('#postcardSave')
  const message=$('#postcardStatus')
  let prints=[],current=0,revision=0
  const frames=views.map((view,i)=>{
    const button=document.createElement('button')
    button.type='button'
    button.textContent='0'+(i+1)
    button.setAttribute('aria-label',view.name)
    button.onclick=()=>turn(i)
    $('#proofs').append(button)
    return button
  })
  async function turn(i,silent=false){
    const job=++revision
    current=i
    if(!silent)cue('select')
    const view=views[i]
    for(const [j,button] of frames.entries())button.setAttribute('aria-pressed',String(i===j))
    $('#postcardName').textContent=view.name
    message.hidden=false
    card.hidden=true
    save.disabled=true
    message.textContent='Preparing your print…'
    try{
      const img=await expose(prints[i])
      if(job!==revision)return
      postcard(card,img,i)
      card.setAttribute('aria-label',view.name+' · Your postcard')
      message.hidden=true
      card.hidden=false
      save.disabled=false
    }catch{
      if(job===revision)message.textContent='Could not open this picture. Take it again in Free drive.'
    }
  }
  function move(step){
    for(let n=1;n<views.length;n++){
      const i=(current+n*step+views.length)%views.length
      if(prints[i])return turn(i)
    }
  }
  function show(album,free){
    prints=views.map(({id})=>album.shots[id]||null)
    $('#postcardVisit').hidden=!free
    $('#postcardGuide').hidden=album.count<2
    $('#postcardCount').textContent='City album   /   '+album.count+' of '+views.length+' views'
    for(const [i,button] of frames.entries()){
      button.disabled=!prints[i]
      if(!prints[i]){
        button.textContent='0'+(i+1)
        button.title=views[i].name+' · Photograph this view in Free drive'
        continue
      }
      const img=new Image()
      img.alt=''
      img.src=prints[i]
      button.replaceChildren(img)
      button.title=views[i].name
    }
    turn(prints[current]?current:prints.findIndex(Boolean),true)
  }
  $('#postcardVisit').onclick=visit
  save.onclick=()=>{
    cue('shutter')
    download(card,'Valka-Praha-0'+(current+1)+'-'+views[current].id)
  }
  window.addEventListener('keydown',e=>{
    if(sheet.hidden||e.ctrlKey||e.altKey||e.metaKey||e.repeat)return
    if(['ArrowLeft','ArrowRight'].includes(e.code)){
      e.preventDefault()
      move(e.code==='ArrowLeft'?-1:1)
    }
  })
  return {show}
}
