import { fade, filter, gain, noise, pan, sample, strike, tau } from './graph.js'

let kit

// This room is optional. Make its two small recordings only if a player
// opens the workshop, and never run the sources outside that screen.
function roomSounds(ctx) {
  const rnd = noise(5042)
  const { sin, exp } = Math
  const fan = sample(ctx, 4, t => {
    const p = t * tau
    const light = sin(100*p) + .42*sin(200*p) + .164*sin(400*p)
    const motor = sin(63.75*p + .047*sin(1.25*p)) + .24*sin(127.5*p)
    return .197*light + (.213+.043*sin(.75*p))*motor
  }, 12000)
  const rate = 16000
  const room = ctx.createBuffer(1, rate*29, rate)
  const track = room.getChannelData(0)
  const spanner = strike(ctx, .63, [[413,.18,.043], [525,.26,.064], [1007,.18,.092],
    [1355,.27,.057], [1597,.24,.039], [2179,.34,.048], [3760,.16,.01]])
  const cabinet = strike(ctx, .44, [[84,.67,.068],[141,.31,.053],[236,.36,.043],[810,.19,.021]])
  const tool = sample(ctx, .42, t => {
    const air = .41*rnd() * exp(-8*t)
    const pulse = sin(tau*399*t + .91*sin(tau*36*t))*exp(-11*t)
    return air + .36*pulse
  }, rate)
  function hit(sound, t, level, pitch) {
    const samples = sound.getChannelData(0)
    const start = Math.round(t*rate)
    for (let i = 0; i*pitch < samples.length; i++) {
      track[start+i] += samples[Math.floor(i*pitch)] * level
    }
  }
  hit(spanner, 3.74, .53, .84)
  hit(tool, 3.74, .46, 1.24)
  hit(spanner, 3.86, .31, 1.065)
  hit(tool, 9.48, .62, .74)
  hit(tool, 10.061, .69, .87)
  hit(cabinet, 16.171, .63, .97)
  hit(spanner, 16.207, .44, .63)
  hit(cabinet, 16.382, .27, .74)
  hit(spanner, 24.521, .33, 1.19)
  return { fan, room }
}

export function workshop(ctx, output, white, t) {
  kit ??= roomSounds(ctx)
  const bus = gain(ctx, output)
  const sources = []
  function loop(buffer, speed = 1) {
    const voice = ctx.createBufferSource()
    sources.push(voice)
    voice.buffer = buffer
    voice.loop = true
    voice.playbackRate.value = speed
    voice.start(t)
    return voice
  }
  const lamps = gain(ctx, pan(ctx,bus,.194), .031)
  loop(kit.fan).connect(lamps)
  // Traffic through the high windows, and occasional sounds from
  // another bay, softened by the distance and the workshop walls.
  const lane = gain(ctx,pan(ctx,bus,-.58),.095)
  filter(ctx,loop(white,.614),'lowpass',364,-2).connect(lane)
  const tools = gain(ctx,pan(ctx,bus,.518),.079)
  filter(ctx,loop(kit.room),'lowpass',2510,-3).connect(tools)
  const echo = ctx.createDelay(.13)
  echo.delayTime.value = .071
  tools.connect(echo).connect(gain(ctx,pan(ctx,bus,-.41),.29))
  fade(bus.gain,1,t,.68)
  return at => {
    fade(bus.gain,0,at,.28)
    for (const voice of sources) voice.stop(at+.29)
  }
}
