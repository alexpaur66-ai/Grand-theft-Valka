import { formatTime } from './journey.js'
import { standing, splitGap } from './race-control.js'
import './race-display.css'

export function createRaceDisplay(){
  const $=selector=>document.querySelector(selector)
  const podium=$('#podium'),players=$('#players'),label=$('#liveGap')
  const board=$('#lights'),lamps=[...board.querySelectorAll('i')],caption=board.querySelector('b')
  let previous=''
  return ({journey,car,rivals})=>{
    const grid=journey.grid
    const active=!!grid&&journey.race
    document.body.classList.toggle('duelling',active)
    podium.hidden=!active
    board.hidden=!active||(!grid.hold&&journey.elapsed>1.18)
    if(!active)return
    if(!board.hidden){
      const {lights,hold}=grid
      const go=!lights&&!hold
      const text=go?'Go':hold?'Recovery · '+hold.toFixed(1)+' s':matchMedia('(pointer:coarse)').matches?'Hold gas':'Hold W to launch'
      board.classList.toggle('go',go)
      board.classList.toggle('hold',!!hold)
      lamps.forEach((lamp,i)=>lamp.classList.toggle('lit',go||i<lights))
      if(caption.textContent!==text)caption.textContent=text
    }
    const rival=rivals[0]
    const {ahead,lead}=standing(journey,car,rival)
    players.classList.toggle('winning',!!ahead)
    const gap=splitGap(journey,rival)
    const headline=rival.finishTime!=null?'RS '+formatTime(rival.finishTime):
      grid.countdown?'Radlice RS':Math.abs(lead??Infinity)<2.5?'Side by side':
      lead!=null?Math.abs(Math.round(lead))+' m '+(ahead?'ahead':'behind'):
      gap!=null?(gap>0?'+':'')+gap.toFixed(2)+' s':
      Math.abs(journey.index-rival.index)+' gate '+(ahead?'ahead':'behind')
    if(headline!==previous){
      label.textContent=headline
      previous=headline
    }
  }
}
