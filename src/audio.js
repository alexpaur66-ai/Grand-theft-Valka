import { createMotor } from './motor.js'
import { clamp, isCobbled } from './city.js'
let motor, muted=false
// Locally synthesized cues. No sound plays before a user gesture.
let ctx, output, buf, stride=0, bellDelay=0
export function unlockAudio(){
  if(!window.AudioContext||ctx)return
  ctx=new AudioContext()
  output=ctx.createGain()
  output.gain.value=muted?0:.45
  output.connect(ctx.destination)
  motor=createMotor(ctx,output)
  buf=ctx.createBuffer(1,ctx.sampleRate,ctx.sampleRate)
  const data=buf.getChannelData(0)
  for(let i=0;i<data.length;i++)data[i]=Math.random()*2-1
}
export function mute(value){
  muted=value
  if(ctx)output.gain.setTargetAtTime(value?0:.45,ctx.currentTime,.015)
}
function note(freq,delay,duration,gain,noise=false){
  if(!ctx)return
  const t=ctx.currentTime+delay
  const env=ctx.createGain()
  env.gain.setValueAtTime(0,t)
  env.gain.linearRampToValueAtTime(gain,t+.01)
  env.gain.exponentialRampToValueAtTime(.0001,t+duration)
  const source=noise?ctx.createBufferSource():ctx.createOscillator()
  if(noise){
    source.buffer=buf
    const filter=ctx.createBiquadFilter()
    filter.frequency.value=freq
    source.connect(filter).connect(env)
  }else{
    source.frequency.value=freq
    source.connect(env)
  }
  env.connect(output)
  source.start(t)
  source.stop(t+duration)
}
export function cue(notes){
  notes.forEach((f,i)=>note(f,i*.095,.7,.13))
}
export function footsteps(dt,metres,position,tram){
  stride+=metres
  if(stride>.86){
    stride=0
    note(450+Math.random()*150,0,.2,.65,true)
    note(2750,.035,.15,.095,true)
  }
  bellDelay-=dt
  const dz=position.z-tram.z-7
  if(bellDelay<0&&dz>0&&dz<13&&Math.abs(position.x)<4){
    bellDelay=8
    for(const start of [0,.28]){
      note(833,start,1.25,.12)
      note(1316,start,.84,.065)
    }
  }
}
export function engine(car,player,time,paused,{weather,radio}){
  if(!motor)return
  const {x,z}=player
  const river=clamp((x-177)/36,0,1)
  const park=clamp((Math.min(x-77,z-49,237-x,245-z))/32,0,1)
  motor.update({...car,x,z,time,river,park,weather,radio,cobbles:isCobbled(x,z),paused})
}
