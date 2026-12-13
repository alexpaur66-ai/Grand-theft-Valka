import { Group } from 'three'
import { createRival } from './duel/race.js'
import { buildRadlice } from './duel/radlice.js'
import { createTyreEffects } from './tyres.js'

const channels=['x','z','heading','speed','acceleration','lateral','slip','steer','wheelTravel','phase']

// Timekeeping, map and audio observe the same stable rival object. Replays
// only feed a pose to draw(), so scrubbing never changes the race result.
export function createDuel(scene,solids=[]){
  const {rival,reset:restart,step:advance}=createRival(solids)
  const playback={active:true}
  let group,car,tracks,previous=null,near=true
  function hide(){
    if(group?.parent)group.removeFromParent()
    if(previous!==null)tracks.reset()
    previous=null
  }
  function reset(enabled){
    restart(enabled)
    near=true
    if(enabled)draw(0,0,'high',rival,true)
    else hide()
  }
  function step(dt,player,elapsed){
    advance(dt,player,elapsed)
    near=!player||(rival.x-player.x)**2+(rival.z-player.z)**2<58**2
  }
  function draw(time,night,quality,actor=rival,resetTrail=false){
    if(!scene||!actor?.active)return hide()
    if(!group){
      group=new Group()
      group.name='River Duel · Irena Černá'
      car=buildRadlice(solids)
      group.add(car.root)
      // Particles live in world space so the wake stays on the line driven.
      tracks=createTyreEffects(group)
    }
    if(!group.parent)scene.add(group)
    if(actor!==rival){
      for(const field of channels)playback[field]=actor[field]??0
      playback.brake=!!actor.brake
      actor=playback
    }
    car.draw(actor,time,night,quality)
    const dt=previous===null?0:time-previous
    const enabled=quality!=='low'&&actor.phase<.5&&(near||actor!==rival)
    if(resetTrail||dt<0||dt>.251||!enabled){
      if(previous!==null)tracks.reset()
    }else if(dt>0)tracks.frame(time,dt,actor,night>0)
    previous=enabled?time:null
  }
  return {rival,reset,step,draw}
}
