import { distance } from './city.js'
import { relativeCar } from './duel/line.js'

// Both cars start on the same green. A recovery in a duel holds the GT in
// place for five real race seconds. It never advances the rival's physics
// through five missing seconds or guesses a finish time for the other car.
export class StartingGrid {
  constructor(){
    this.countdown=3
    this.hold=0
  }
  get lights(){return this.countdown>0 ? 4-Math.ceil(this.countdown) : 0}
  freeze(){if(this.countdown===0&&!this.hold)this.hold=5}
  advance(dt){
    const waiting=Math.min(dt,this.countdown)
    this.countdown-=waiting
    if(this.countdown<1e-8)this.countdown=0
    const race=dt-waiting
    const locked=Math.min(this.hold,race)
    this.hold-=locked
    if(this.hold<1e-8)this.hold=0
    return {race,drive:race-locked}
  }
}

export function crossingTime(before,after,start,dt){
  if(!(before>8&&after<8))return start+dt
  return start+dt*(before-8)/(before-after)
}

// Race control times both transponders to 1/100 s. A dead heat is possible.
export function classify(player,rival){
  if(rival.finishTime==null)return 'win'
  const difference=Math.round(player.elapsed*100)-Math.round(rival.finishTime*100)
  return difference<0?'win':difference>0?'loss':'tie'
}

export function standing(journey,player,rival){
  const n=journey.index
  const k=rival.index
  if(n!==k)return {ahead:n>k,lead:null}
  const gap=relativeCar(player,rival.progress)?.gap
  if(Number.isFinite(gap))return {ahead:gap>0,lead:gap}
  const goal=journey.goal
  return {ahead:goal&&distance(player,goal)<distance(rival,goal),lead:null}
}

export function splitGap(journey,rival){
  const i=Math.min(journey.index,rival.index)-1
  if(i<0)return null
  return (Math.round(journey.splits[i]*100)-Math.round(rival.splits[i]*100))/100
}
