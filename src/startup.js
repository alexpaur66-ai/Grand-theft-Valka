import { assembleWorld } from './world.js'
import { qualities, save } from './storage.js'

// Paint between the construction of distinct parts of the city. An ordinary
// task also runs when animation frames are suspended in a background tab.
export async function stage(label,progress){
  document.getElementById('chapterLoad').textContent=label
  document.getElementById('load').style.setProperty('--done',progress)
  await new Promise(done=>setTimeout(done,0))
}

export async function startup(canvas,settings){
  const splash=document.getElementById('load')
  function failure(){
    if(!splash.isConnected)return
    splash.classList.add('failed')
    document.getElementById('chapterLoad').textContent='Prague could not load'
    document.querySelector('#loadLine small').textContent=canvas.getContext('webgl2')?
      'Reload this page to try again.':'Use a desktop browser with WebGL 2 and hardware acceleration enabled.'
  }
  const errors=new AbortController()
  const quality=document.getElementById('loadQuality')
  const label=quality.querySelector('span')
  quality.hidden=false
  label.textContent=settings.quality
  quality.onclick=()=>{
    settings.quality=qualities[(qualities.indexOf(settings.quality)+1)%qualities.length]
    save('settings',settings)
    label.textContent=settings.quality
  }
  window.addEventListener('keydown',e=>{
    // While controls are being attached, the screen accepts a graphics
    // change only. Avoid starting an event behind the loading card.
    if(e.ctrlKey||e.altKey||e.metaKey||e.code==='Tab')return
    if(e.code==='KeyQ'&&!e.repeat)quality.click()
    e.stopImmediatePropagation()
  },{capture:true,signal:errors.signal})
  for(const type of ['error','unhandledrejection'])window.addEventListener(type,failure,{signal:errors.signal})
  try{
    // Before any heavy work, make the packaged illustration and the face
    // used for the stage captions available for the very first paint.
    await Promise.allSettled([
      ...Array.from(splash.querySelectorAll('img'),img=>img.decode()),
      document.fonts.load('600 20px "Barlow Condensed"')
    ])
    const assembly=assembleWorld(canvas)
    for(let step=assembly.next();;step=assembly.next()){
      if(step.done){
        await stage('People and portraits',.8)
        return {world:step.value,ready(){
          splash.remove()
          errors.abort()
        }}
      }
      await stage(...step.value)
    }
  }catch(error){
    failure()
    errors.abort()
    throw error
  }
}
