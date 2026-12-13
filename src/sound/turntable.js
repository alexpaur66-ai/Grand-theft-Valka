import { gain, pan, streetEcho, unit } from './graph.js'

// The first two records are performed live by the sequencer. Give those
// players a little room and spread them across the stage. The two studio
// masters already contain stereo placement and reverb, so go straight in.
export function turntable(ctx, output) {
  const master = gain(ctx, output)
  const group = gain(ctx, master, .4)
  const room = streetEcho(ctx, master)
  room.level.value = .21
  group.connect(room.send)
  const voices = {
    center: group, piano: pan(ctx, group, -.47), lead: pan(ctx, group, .41), drums: pan(ctx, group, -.22)
  }
  const records = gain(ctx, master, .84)

  // Read actual channel energy before the UI sounds join the mix. Account
  // for both volume sliders and smooth the needles on the audio clock,
  // independent of the screen refresh rate. No audio runs on the UI thread.
  const splitter = ctx.createChannelSplitter(2)
  master.connect(splitter)
  const samples = new Float32Array(1024)
  const channels = [0,1].map(i => {
    const analyser = ctx.createAnalyser()
    analyser.fftSize = samples.length
    splitter.connect(analyser, i)
    return analyser
  })
  let left = 0, right = 0, last = 0
  function read(channel, value, dt, volume) {
    if (!volume) return 0
    if (!dt) return value
    channel.getFloatTimeDomainData(samples)
    let power = 0
    for (let i = 0; i < samples.length; i++) power += samples[i] * samples[i]
    const rms = volume * Math.sqrt(power / samples.length)
    const target = unit((20 * Math.log10(rms + 1e-8) + 42) / 32)
    return target + (value - target) * Math.exp(-dt / (target > value ? .038 : .14))
  }
  function reset(t) {
    last = t
    left = right = 0
  }
  function meters({ id, elapsed, duration }, t, volume) {
    const dt = Math.max(0, t - last)
    last = t
    left = read(channels[0], left, dt, volume)
    right = read(channels[1], right, dt, volume)
    return { id, elapsed, duration, left, right }
  }
  return { master, voices, records, level: 1, reset, meters }
}
