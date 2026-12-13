import { radioTracks } from './radio.js'
import { cue, setListening, radioListening, unlockAudio, radioSelection } from './audio.js'
import { createRecordPlayer } from './stereo/console.js'
import { minutes } from './stereo/mechanics.js'
import { createGarage } from './garage.js'
import { liveries } from './liveries.js'
import './pause.css'

const descriptions={
  High:'Contact shadows, reflected streets and live cockpit mirrors.',
  Medium:'Lower resolution and simpler reflections for a smoother drive.',
  Low:'A lighter view for slower devices. No live reflections or lens effects.'
}
const $=selector=>document.querySelector(selector)

export function createPause(world,settings,unlocked,draw){
  const garage=createGarage(world,settings)
  const tabs=Array.from(document.querySelectorAll('#pauseTabs button'))
  const details=[]
  let listening=false,active=false,record,second
  const player=createRecordPlayer({
    toggle:()=>$('#audition').click(),
    next:()=>$('#nextTrack').click()
  })
  for(const [key,edition] of Object.entries(liveries)){
    const row=document.createElement('div')
    const name=document.createElement('strong')
    const status=document.createElement('small')
    const goal=document.createElement('p')
    name.append(edition.name,status)
    goal.textContent=edition.goal
    row.append(name,goal)
    $('#finishes').append(row)
    details.push({row,status,key})
  }
  function tune(position){
    const song=radioSelection()??radioTracks[0]
    const n=radioTracks.findIndex(track=>song.id===track.id)
    const before=record
    record=song.id
    second=Math.floor(position?.elapsed??song.elapsed??0)
    const prefix=listening?'0'+(n+1)+'   '+minutes(second):'Track 0'+(n+1)
    $('#selection small').textContent=prefix+'   /   '+minutes(Math.round(song.duration))
    if(before!==record)$('#selection strong').textContent=song.title
    $('#tuner').style.setProperty('--label',['#ec8728','#75cec8','#d2dbed','#fa4c35'][n]||'#fff')
    player.change(n,song)
  }
  function canListen(){
    const disabled=!listening&&(!settings.sound||!settings.musicVolume||!settings.masterVolume)
    $('#audition').disabled=disabled
    $('#audition span').textContent=listening?'Stop listening':disabled?'Sound or music is muted':'Listen to the record'
    player.listen(listening,disabled)
  }
  function update(){
    tune()
    for(const {row,status,key} of details){
      row.classList.toggle('won',unlocked[key])
      status.textContent=unlocked[key]?'Unlocked':'Locked'
    }
    $('#qualityHint').textContent=descriptions[settings.quality]
    $('#assistHint').textContent=settings.assist?
      'Tap A or D at the yellow cue. Hold the accelerator through the turn.':
      'Steer through the bends yourself. Ease off the gas before each corner.'
    canListen()
    if(garage.active)garage.apply(settings.paint)
  }
  function audition(on){
    if(on)unlockAudio()
    if(on!==listening)listening=setListening(on)
    $('#audition').setAttribute('aria-pressed',String(listening))
    $('#audition path').setAttribute('d',listening?'M5 5H19V19H5Z':'M7 4v16l13-8Z')
    canListen()
    tune()
    if(on&&!listening)$('#audition span').textContent='Playback unavailable'
  }
  function frame(){
    if(!listening)return
    const state=radioListening()
    if(!state)return audition(false)
    if(state.id!==record||Math.floor(state.elapsed)!==second)tune(state)
    player.update(state)
  }
  $('#audition').onclick=()=>audition(!listening)
  window.addEventListener('keydown',e=>{
    if(!active||$('#soundPanel').hidden||e.altKey||e.ctrlKey||e.metaKey||e.repeat)return
    if(e.code==='KeyN')$('#nextTrack').click()
    if(e.code==='KeyV')$('#audition').click()
  })
  function change(panel){
    if(panel!=='soundPanel')audition(false)
    player.show(panel==='soundPanel')
    if(panel==='soundPanel'){tune();canListen()}
    for(const tab of tabs){
      const on=tab.dataset.panel===panel
      tab.setAttribute('aria-selected',on?'true':'false')
      tab.tabIndex=on?0:-1
      document.getElementById(tab.dataset.panel).hidden=!on
    }
    const showCar=panel==='garagePanel'
    $('#modal').classList.toggle('showroom',showCar)
    $('#menu').scrollTop=0
    if(showCar)garage.open()
    else if(garage.active){
      garage.close()
      draw(0)
    }
  }
  for(const [i,tab] of tabs.entries()){
    const id=tab.dataset.panel
    tab.setAttribute('aria-controls',id)
    document.getElementById(id).setAttribute('aria-labelledby',tab.id)
    tab.onclick=()=>{
      cue('select')
      change(id)
    }
    tab.onkeydown=e=>{
      if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return
      e.preventDefault()
      const index=e.key==='Home'?0:e.key==='End'?tabs.length-1:
        (i+tabs.length+(e.key==='ArrowRight'?1:-1))%tabs.length
      tabs[index].focus()
      tabs[index].click()
    }
  }
  function open(heading){
    active=true
    $('#modal').classList.add('paused')
    $('#pauseHeading').textContent=heading
    change('drivePanel')
    update()
  }
  function close(){
    if(!active)return
    active=false
    $('#modal').classList.remove('paused','showroom')
    if(listening)audition(false)
    player.show(false)
    if(garage.active){
      garage.close()
      draw(0)
    }
  }
  return {open,close,update,frame,garage}
}
