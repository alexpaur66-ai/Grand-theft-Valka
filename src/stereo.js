import { mixChannels } from './storage.js'

// The programme card follows the synthesizer's playhead, even on a slow GPU.
// Briefly show a new title rather than obscuring the road for an entire song.
export function createStereo(settings,apply){
  const panel=document.querySelector('#mixer')
  const sliders=[]
  for(const [key,name] of mixChannels){
    const row=document.createElement('label')
    row.htmlFor=key
    const caption=document.createElement('span')
    caption.textContent=name
    const slider=document.createElement('input')
    slider.type='range'
    slider.id=key
    slider.min='0'
    slider.max='100'
    slider.step='1'
    slider.value=String(Math.round(settings[key]*100))
    const label=document.createElement('output')
    label.htmlFor=key
    const setLabel=()=>{
      label.textContent=slider.value+'%'
      slider.setAttribute('aria-valuetext',label.textContent)
      slider.style.setProperty('--level',label.textContent)
    }
    sliders.push(()=>{slider.value=String(Math.round(settings[key]*100));setLabel()})
    setLabel()
    slider.addEventListener('input',()=>{
      settings[key]=Number(slider.value)/100
      setLabel()
      apply()
    })
    row.append(caption,slider,label)
    panel.append(row)
  }
  const card=document.querySelector('#programme')
  const title=card.querySelector('strong')
  const bar=card.querySelector('i')
  let track=null,until=0
  function update(now,time){
    if(!now||!settings.sound||!settings.musicVolume||!settings.masterVolume){
      track=null
      card.hidden=true
      return
    }
    if(track!==now.id){
      title.textContent=now.title
      track=now.id
      until=time+5
    }
    card.hidden=time>=until
    if(!card.hidden)bar.style.transform='scaleX('+now.fraction+')'
  }
  return {update,refresh(){sliders.forEach(set=>set());track=null;card.hidden=true}}
}
