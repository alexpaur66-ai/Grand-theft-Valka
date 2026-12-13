import { people, pictureSize, portraitKey, localThumb, readPicture, cropSquare } from './portrait-photos.js'
import './portraits.css'

const $=selector=>document.querySelector(selector)
const pictures=people.map(()=>null)
let revision=0

// The image is decorative. Always show the speaker's written name too.
export function speakerPortrait(el,name){
  if(el._speaker===name&&el._revision===revision)return
  el._speaker=name
  el._revision=revision
  const photo=pictures[people.indexOf(name)]
  if(photo)el.src=photo.src
  else el.removeAttribute('src')
  el.hidden=!photo
}

export function createPortraits(refresh){
  const editor=$('#family'),list=$('#familyList'),crop=$('#familyCrop')
  const file=$('#castFile'),report=$('#castReport'),canvas=$('#cropPreview')
  const ctx=canvas.getContext('2d'),zoom=$('#portraitZoom')
  let active=-1,pending=null,area=null,drag=null,sequence=0
  const changes=people.map(()=>0)

  function showImage(id,img){
    pictures[id]=img
    const {slot,remove}=slots[id]
    remove.hidden=!img
    slot.replaceChildren(img??document.createTextNode('+'))
    slot.setAttribute('aria-label',(img?'Change':'Choose')+' portrait · '+people[id])
    revision++
    refresh(pictures)
  }
  async function thumbnail(id,url,token){
    const image=new Image()
    image.alt=''
    image.src=url
    try{await image.decode()}catch{return false}
    if(image.naturalWidth!==pictureSize||image.naturalHeight!==pictureSize||changes[id]!==token)return false
    showImage(id,image)
    return true
  }
  function finishEdit(){
    sequence++
    pending?.close()
    drag=pending=area=null
    file.value=''
    crop.hidden=true
    list.hidden=false
  }
  function close(){
    finishEdit()
    report.textContent=''
    editor.hidden=true
    $('#progressPanel').hidden=false
  }
  const slots=people.map((name,i)=>{
    const row=document.createElement('div')
    const slot=document.createElement('button')
    const label=document.createElement('strong')
    const remove=document.createElement('button')
    slot.className='portrait'
    slot.textContent='+'
    slot.setAttribute('aria-label','Choose portrait · '+name)
    label.textContent=name
    remove.textContent='Remove'
    remove.setAttribute('aria-label','Remove portrait · '+name)
    remove.hidden=true
    row.append(slot,label,remove)
    slot.onclick=()=>{
      active=i
      report.textContent=''
      file.value=''
      file.click()
    }
    remove.onclick=()=>{
      changes[i]++
      let deleted=true
      try{localStorage.removeItem(portraitKey(i))}catch{deleted=false}
      showImage(i,null)
      slot.focus()
      report.textContent=deleted?'Portrait removed.':'Removed here. Browser storage is unavailable, so a saved copy might remain.'
    }
    $('#cast').append(row)
    return {slot,remove}
  })
  for(const i of people.keys()){
    let src
    try{src=localStorage.getItem(portraitKey(i))}catch{}
    if(localThumb(src))thumbnail(i,src,changes[i])
  }
  $('#editCast').onclick=()=>{
    $('#progressPanel').hidden=true
    editor.hidden=false
    $('#menu').scrollTop=0
    slots[0].slot.focus()
  }
  $('#castDone').onclick=()=>{close();$('#editCast').focus()}
  file.onchange=async()=>{
    if(!file.files?.[0]||active<0)return
    const token=++sequence
    let image
    try{image=await readPicture(file.files[0])}catch(error){
      if(token===sequence)report.textContent=error.message
      return
    }
    if(token!==sequence){image.close();return}
    file.value=''
    pending=image
    zoom.value='1'
    $('#familyCrop h3').textContent=people[active]
    crop.hidden=false
    list.hidden=true
    redraw()
    canvas.focus()
  }
  function redraw(x=.5,y=.5){
    if(!pending)return
    area=cropSquare(pending,x,y,Number(zoom.value))
    const {left,top,size}=area
    ctx.fillStyle='#f0dfb8'
    ctx.fillRect(0,0,pictureSize,pictureSize)
    ctx.imageSmoothingQuality='high'
    ctx.drawImage(pending,left,top,size,size,0,0,pictureSize,pictureSize)
  }
  function shift(x,y){
    if(pending)redraw(area.x-x*area.size/pending.width,area.y-y*area.size/pending.height)
  }
  canvas.onpointerdown=e=>{
    if(e.button!==0)return
    canvas.setPointerCapture(e.pointerId)
    drag=e
  }
  canvas.onpointermove=e=>{
    if(e.pointerId!==drag?.pointerId)return
    const w=canvas.clientWidth
    shift((e.clientX-drag.clientX)/w,(e.clientY-drag.clientY)/w)
    drag=e
  }
  canvas.onlostpointercapture=()=>{drag=null}
  canvas.onkeydown=e=>{
    const move={ArrowLeft:[-.03,0],ArrowRight:[.03,0],ArrowUp:[0,-.03],ArrowDown:[0,.03]}[e.key]
    if(move){e.preventDefault();e.stopPropagation();shift(...move)}
  }
  zoom.oninput=()=>{if(area)redraw(area.x,area.y)}
  $('#cropCancel').onclick=()=>{finishEdit();slots[active].slot.focus()}
  $('#cropApply').onclick=async()=>{
    if(!pending)return
    const index=active,url=canvas.toDataURL('image/jpeg',.9)
    if(!localThumb(url)){report.textContent='Picture too large. Try a simpler background.';return}
    const token=++changes[index]
    finishEdit()
    slots[index].slot.focus()
    if(!await thumbnail(index,url,token))return
    try{
      localStorage.setItem(portraitKey(index),url)
      report.textContent='Portrait saved in this browser.'
    }catch{
      report.textContent='Storage unavailable or full. This change will last until you close the page.'
    }
  }
  return close
}
