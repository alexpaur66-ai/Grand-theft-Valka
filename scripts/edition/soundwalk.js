// Nine listening positions for the stills player. These are small staged
// performances through the same sources, reflections and panning as the game.
// The radio is off throughout. No change to the production game is needed.
import { createMotor } from '../../src/motor.js'
import { voices } from '../../src/sound/audience.js'
import { project } from '../../src/sound/projector.js'
import { prepareAudio } from '../../src/audio.js'
import { Vehicle } from '../../src/driving.js'

const HZ = 30, SECOND = 48000, dt = 1/HZ
const cross = -Math.PI/2
const passing = (t, at, x, z, speed) => ({x, z:z+(t-at)*speed, speed:Math.abs(speed)})
const step = (car, gas, stop=false) => {
  car.update(dt, {gas, stop})
  if(car.impact>0)throw Error('Unintended impact during the take')
  return car
}

function scene(which, mix, ctx) {
  const car = new Vehicle({x:3.2, z:25, heading:0})
  switch(which) {
    case 1: // Listen from the kerb as the GT pulls away on wet cobbles.
      return (t) => ({
        ...step(car, t>5.1 && t<10.2, t>10.55&&car.speed>.55),
        weather:1, camera:{x:6.9,y:1.42,z:27,heading:cross}
      })
    case 2: // Face the sunlit river and walk a few steps along the bank.
      return (t,i) => ({
        active:false, x:221, z:-25+Math.min(3,Math.max(0,t-4.8))*1.14,
        heading:1.95, metres:t>4.8&&t<7.8?1.14*dt:0, cue:i===9*HZ?'shutter':null
      })
    case 3: // Street-side rain is intentionally much brighter than the cockpit.
      return t => ({
        active:false, x:5.82,z:32,heading:cross,weather:2,
        traffic:[passing(t,4.6,3.22,32,-9.5),passing(t,11,-3.2,32,8.1)]
      })
    case 4: // A folding door, latch, double bell and pull-away of tram 22.
      return t => {
        const go = Math.max(0,t-5.55), top=5
        const travel = go<top ? .79*go*go : .79*top*top+1.58*top*(go-top)
        return {active:false,x:4.18,z:1.8,heading:cross,weather:1,
          tram:{x:0,z:-3+travel,speed:1.58*Math.min(top,go),dwell:Math.max(0,5.55-t)}}
      }
    case 5: // Footsteps up to the green door, the film envelope, then the street again.
      return (t,i) => {
        const handoff = t>5&&t<8.7
        const dz=Math.max(0,5-t)+Math.max(0,t-8.7)
        return {active:false,x:-6.42,z:-9+dz*1.48,metres:handoff?0:1.48*dt,
          heading:Math.PI*Math.min(1,Math.max(0,(t-6)/2)),cue:i===189?'pickup':null,
          traffic:[passing(t,10.7,-3.2,-10,6.7)]}
      }
    case 6:
      mix.setWorkshop(true,0)
      return ()=>({active:false})
    case 7: // Follow the two engines from the start-line photographer's spot.
      return t => ({
        active:true,x:3.17,z:35-(t-6.45)*19.2,gear:3,speed:19.2,
        wheelTravel:t*19.2,throttle:.89,rpm:3400+95*t,heading:0,
        weather:1,raceDay:true,camera:{x:6.1,y:1.24,z:34,heading:cross},
        rival:{active:true,x:-3.05,z:35-(t-7.29)*20.3,speed:20.3,rpm:4520+85*t,throttle:1}
      })
    case 8:
      car.reset({x:214.8,z:-51,heading:Math.PI})
      return t=>({
        ...step(car,t>2.45&&t<8.55,t>9.12&&car.speed>.55),
        weather:2, inside:true
      })
    case 9: {
      const channel=ctx.createGain()
      channel.gain.value=.46
      channel.connect(ctx.destination)
      project(ctx,channel,1.4)
      return t=>({x:159,z:139.6,active:false,metres:0,heading:-.51+.05*Math.sin(.4*t)})
    }
    default: throw RangeError('Unknown scene')
  }
}

export async function record(which) {
  prepareAudio()
  const seconds=which===9?18:14
  const ctx=new OfflineAudioContext(2,seconds*SECOND,SECOND)
  await voices.get(ctx).ready
  const mix=createMotor(ctx,ctx.destination)
  const read=scene(which,mix,ctx)
  for(let i=0;i<seconds*HZ;i++){
    const t=i/HZ, s=read(t,i)
    mix.update({time:t,dt,weather:0,radio:false,...s},t)
    if(s.cue)mix.cue(s.cue,t)
  }
  const tape=await ctx.startRendering()
  const left=tape.getChannelData(0),right=tape.getChannelData(1)
  const samples=new Float32Array(tape.length*2)
  for(let i=0;i<tape.length;i++){
    samples[i*2]=left[i]
    samples[i*2+1]=right[i]
  }
  mix.stop()
  return new Uint8Array(samples.buffer)
}
