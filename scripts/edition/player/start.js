// Everything in this player is a relative file. No requests to a service,
// local storage, background music or side effects before the first gesture.
const $=id=>document.getElementById(id)
const music=$('music'),movie=$('film').querySelector('video')
const tracks=$('tracks'),camera=$('camera'),film=$('film')
const clock=seconds=>Math.floor(seconds/60)+':'+String(Math.floor(seconds%60)).padStart(2,'0')
let song=0,photo=0,resumeSong=false,request=0
const trouble=message=>{
  $('problem').textContent=message
  $('problem').hidden=!message
}
const icon=(button,id,label)=>{
  $(button).querySelector('use').setAttribute('href','#'+id)
  $(button).setAttribute('aria-label',label)
  $(button).title=label
}
async function play(){
  const id=++request
  try{
    trouble('')
    await music.play()
  }catch(error){
    if(id===request&&error.name!=='AbortError')
      trouble('Open the MP3 in the Music folder. Make sure you extracted the whole ZIP.')
  }
}
function playback(){
  if(music.paused)icon('spin','play','Play track')
  else icon('spin','pause','Pause track')
}
function timing(){
  const seconds=music.currentTime||0
  const end=Number.isFinite(music.duration)&&music.duration>0?music.duration:records[song].duration
  $('elapsed').textContent=clock(seconds)
  $('length').textContent=clock(Math.round(end))
  $('seek').max=end
  $('seek').value=seconds
  $('seek').setAttribute('aria-valuetext',clock(seconds)+' of '+clock(Math.round(end)))
  $('wave').style.setProperty('--played',Math.max(0,Math.min(100,seconds/end*100))+'%')
}
function track(index,start=true){
  request++
  song=(records.length+index)%records.length
  const record=records[song]
  $('song').textContent=record.title
  $('now').setAttribute('aria-label',record.title+' · Choose a track')
  for(const [i,button] of Array.from($('songs').children).entries()){
    button.setAttribute('aria-current',String(i===song))
  }
  $('backWave').setAttribute('d',record.wave)
  $('frontWave').setAttribute('d',record.wave)
  $('mp3').href=record.source
  music.src=record.source
  music.load()
  timing()
  if(start)play()
}
for(const [index,record] of records.entries()){
  const option=document.createElement('button')
  option.className='track'
  option.innerHTML='<span class="index">0'+(index+1)+'</span><b></b><time>'+clock(Math.round(record.duration))+'</time>'
  option.querySelector('b').textContent=record.title
  option.onclick=()=>{
    track(index)
    tracks.close()
  }
  $('songs').append(option)
}
music.addEventListener('ended',()=>track(song+1))
music.addEventListener('timeupdate',timing)
music.addEventListener('loadedmetadata',timing)
music.addEventListener('play',playback)
music.addEventListener('pause',playback)
$('now').onclick=$('choose').onclick=()=>{
  tracks.showModal()
  $('songs').children[song].focus({preventScroll:true})
}
$('spin').onclick=()=>music.paused?play():music.pause()
$('nextTrack').onclick=()=>track(song+1)
$('previous').onclick=()=>track(song-1)
$('seek').oninput=event=>{
  music.currentTime=+event.target.value
  timing()
}
function gain(){
  const off=music.muted||!music.volume
  const level=off?0:music.volume*100
  $('volume').value=level
  $('volume').style.setProperty('--loud',level+'%')
  icon('mute',off?'silent':'sound',off?'Unmute':'Mute')
}
$('volume').oninput=e=>{
  music.volume=+e.target.value/100
  music.muted=false
  gain()
}
$('mute').onclick=()=>{
  if(!music.volume){
    music.volume=.75
    music.muted=false
  }else music.muted=!music.muted
  gain()
}
function guide(){
  if($('lesson').hidden)return
  const frame=movie.currentTime*24
  let i=0
  while(i+1<cues.length&&cues[i+1][0]<=frame)i++
  if($('lesson').dataset.step===String(i))return
  $('lesson').dataset.step=String(i)
  $('lesson').querySelector('kbd').textContent=cues[i][1]
  $('lesson').querySelector('span').textContent=cues[i][2]
}
for(const event of ['timeupdate','loadedmetadata','seeked'])movie.addEventListener(event,guide)
// Keep captions in the document. This avoids a cross-origin text-track
// request when Start.html is opened directly from the extracted folder.
let english=$('english')
const captionURLs={}
for(const name in captions){
  captionURLs[name]=URL.createObjectURL(new Blob([captions[name]],{type:'text/vtt'}))
}
english.src=captionURLs['Prague-Drive.mp4']
function watch(drive){
  const source=drive?'First-drive.mp4':'Prague-Drive.mp4'
  $('movieInfo').textContent=drive?'Gameplay · Radio off':'In-engine film · Stereo'
  $('lesson').hidden=!drive||!cues.length
  $('movieInfo').hidden=!$('lesson').hidden
  $('movieFile').href=source
  $('trip').setAttribute('aria-pressed',String(drive))
  $('mainFilm').setAttribute('aria-pressed',String(!drive))
  if(movie.getAttribute('src')!==source){
    movie.pause()
    const mode=english.track.mode
    // Disable and detach the old track before changing the video. Reusing
    // its URL alone can leave the previous cue painted over the new film.
    english.track.mode='disabled'
    english.remove()
    english=english.cloneNode()
    movie.poster=gallery[drive?3:2].source
    movie.src=source
    english.src=captionURLs[source]
    movie.append(english)
    english.track.mode=mode
  }
  guide()
  movie.play().catch(()=>{
    if(movie.error&&film.open&&movie.getAttribute('src')===source){
      film.close()
      trouble('Open '+source+' with your video player. Make sure you extracted the whole ZIP.')
    }
  })
}
$('mainFilm').onclick=()=>watch(false)
$('trip').onclick=()=>watch(true)
$('watch').onclick=()=>{
  resumeSong=!music.paused
  request++
  music.pause()
  movie.volume=music.volume
  movie.muted=music.muted
  film.showModal()
  watch(false)
}
film.addEventListener('close',()=>{
  movie.pause()
  music.volume=movie.volume
  music.muted=movie.muted
  gain()
  if(resumeSong)play()
  resumeSong=false
})
const scene=$('scene'),tour=$('tour')
let touring=false,restoreRecord=false,take=0
tour.hidden=!gallery.every(record=>record.audio)
function tourButton(){
  const label=touring?'Stop tour':music.muted||music.volume===0?'Unmute for tour':'Play sound tour'
  tour.querySelector('span').textContent=label
  tour.setAttribute('aria-pressed',String(touring))
  icon('tour',touring?'pause':'sound',label)
}
function endTour(){
  if(!touring)return
  touring=false
  take++
  scene.pause()
  $('tourTime').style.transform='scaleX(0)'
  tourButton()
  if(restoreRecord)play()
  restoreRecord=false
}
async function hear(){
  const id=++take
  scene.pause()
  $('tourTime').style.transition='none'
  $('tourTime').style.transform='scaleX(0)'
  scene.src=gallery[photo].audio
  try{
    await scene.play()
  }catch(error){
    if(id!==take||error.name==='AbortError')return
    endTour()
    camera.close()
    trouble('Extract the Scenes folder beside Start.html to hear the photographs.')
  }
}
tour.onclick=()=>{
  if(touring)return endTour()
  trouble('')
  restoreRecord=!music.paused
  request++
  music.pause()
  scene.volume=music.volume||.5
  touring=true
  tourButton()
  hear()
}
scene.addEventListener('timeupdate',()=>{
  if(!touring||!scene.duration||scene.currentTime<=0)return
  $('tourTime').style.transition=''
  $('tourTime').style.transform='scaleX('+Math.min(1,scene.currentTime/scene.duration)+')'
})
scene.addEventListener('ended',()=>{
  if(!touring||!scene.ended)return
  if(photo+1<gallery.length)still(photo+1)
  else endTour()
})
camera.addEventListener('close',endTour)
function still(index){
  photo=(gallery.length+index)%gallery.length
  const current=gallery[photo]
  $('frameTitle').textContent=current.title
  $('number').textContent=String(photo+1).padStart(2,'0')+' / '+String(gallery.length).padStart(2,'0')
  $('still').alt=current.alt
  $('still').src=current.source
  $('full').href=current.source
  if(touring)hear()
}
$('browse').onclick=()=>{
  still(photo)
  tourButton()
  camera.showModal()
}
$('nextFrame').onclick=()=>still(photo+1)
$('prevFrame').onclick=()=>still(photo-1)
camera.addEventListener('keydown',event=>{
  if(event.key==='ArrowRight'||event.key==='ArrowLeft'){
    event.preventDefault()
    still(photo+(event.key==='ArrowRight'?1:-1))
  }
})
let downX
$('still').addEventListener('touchstart',e=>{downX=e.touches[0].clientX},{passive:true})
$('still').addEventListener('touchend',e=>{
  const dx=e.changedTouches[0].clientX-downX
  if(Math.abs(dx)>52)still(photo+(dx<0?1:-1))
},{passive:true})
for(const dialog of document.querySelectorAll('dialog')){
  dialog.querySelector('.close').onclick=()=>dialog.close()
  dialog.onclick=e=>{
    if(e.target!==dialog)return
    const r=dialog.getBoundingClientRect()
    if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close()
  }
}
window.addEventListener('pagehide',()=>{
  resumeSong=false
  restoreRecord=false
  endTour()
  music.pause()
  movie.pause()
})
music.volume=.75
gain()
track(0,false)
