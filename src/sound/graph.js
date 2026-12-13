// Small Web Audio primitives used by the live mix and the offline film mix.
// Times are in seconds on the audio clock. No callbacks run on a timer.
export const tau = 2 * Math.PI
export const unit = x => Math.min(1, Math.max(0, x))
export const noise = seed => () => {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
  return seed / 2147483648 - 1
}

// Fixed-rate recordings can be shared by all sources and contexts, even
// when the output device runs at a different sample rate. Bake these at
// load time if AudioBuffer is constructible, or lazily on the first input.
const samples = []
export function recording(factory) {
  let buffer
  const load = ctx => buffer ??= factory(ctx)
  samples.push(load)
  return load
}

export function prepareSamples() {
  if (typeof AudioBuffer !== 'function') return
  const offline = {
    createBuffer: (numberOfChannels, length, sampleRate) =>
      new AudioBuffer({ numberOfChannels, length, sampleRate })
  }
  for (const load of samples) {
    try { load(offline) }
    catch { return } // Older engines only allow creation via BaseAudioContext.
  }
}

// Camera right points along (+cos h, +sin h) in the X/Z street plan.
// Spread keeps sound from jumping ears directly above a source.
export function spatial(listener, x, z, spread = 2) {
  const heading = listener.heading ?? 0
  const dx = x - listener.x, dz = z - listener.z
  const distance = listener.altitude ? Math.hypot(dx,dz,listener.altitude) : Math.hypot(dx,dz)
  const side = dx * Math.cos(heading) + dz * Math.sin(heading)
  return { distance, bearing: .95 * side / Math.hypot(distance, spread) }
}

// Do not pitch a passing source as if it crossed the whole district in
// one frame when the camera cuts, a route restarts or a tram wraps.
export function doppler(before, distance, dt) {
  const approach = (before - distance) / dt
  return Math.abs(approach) < 38 ? 343 / (343 - approach) : 1
}

export function gain(ctx, destination, amount = 0) {
  const node = ctx.createGain()
  node.gain.value = amount
  if (destination) node.connect(destination)
  return node
}

export function filter(ctx, source, type, hz, q = 0, boost = 0) {
  const node = ctx.createBiquadFilter()
  node.type = type
  node.frequency.value = hz
  node.Q.value = q
  node.gain.value = boost
  if (source) source.connect(node)
  return node
}

export function pan(ctx, destination, bearing = 0) {
  const node = ctx.createStereoPanner()
  node.pan.value = bearing
  node.connect(destination)
  return node
}

// Keep stationary cars and distant, inaudible scenery from adding thousands
// of identical events to AudioParams during a long play session.
const targets = new WeakMap()
export function glide(param, value, t, seconds = .055, threshold = 0) {
  const prior = targets.get(param)
  if (prior === value || (value && Math.abs(value - prior) < threshold)) return
  targets.set(param, value)
  param.setTargetAtTime(value, t, seconds)
}

// Smooth the edge, then reach exactly zero even when the game clock freezes.
export function fade(param, value, t, seconds = .025) {
  if (targets.get(param) === value) return
  targets.set(param, value)
  if (param.cancelAndHoldAtTime) param.cancelAndHoldAtTime(t)
  else param.cancelScheduledValues(t)
  param.setTargetAtTime(value, t, seconds / 6)
  param.setValueAtTime(value, t + seconds)
}

// A sample is synthesized once and can be retriggered at different pitches.
// Limiting the sample rate also keeps long noise loops compact.
export function sample(ctx, seconds, wave, hz = 24000) {
  const buffer = ctx.createBuffer(1, Math.round(hz * seconds), hz)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < data.length; i++) {
    const edge = Math.min(1, i / 9, (data.length - i - 1) / 80)
    data[i] = wave(i / hz, i) * edge
  }
  return buffer
}

// Model an object struck once. Each mode is [Hz, strength, decay in s].
// The recurrence generates a damped sinusoid without a per-sample trig call.
export function strike(ctx, seconds, modes) {
  const rate = 16000
  const buffer = ctx.createBuffer(1, Math.round(rate * seconds), rate)
  const data = buffer.getChannelData(0)
  for (const [frequency, amplitude, decay] of modes) {
    const theta = tau * frequency / rate
    const r = Math.exp(-1 / (rate * decay))
    const a = 2 * r * Math.cos(theta), b = r * r
    const n = Math.min(data.length, Math.ceil(rate * decay * 10))
    let prev = 0, y = amplitude * Math.sin(theta)
    for (let i = 1; i < n; i++) {
      data[i] += y
      const next = a * y - b * prev
      prev = y
      y = next
    }
  }
  for (let i = 1; i < Math.min(780, data.length); i++) data[data.length - i] *= i / 780
  return buffer
}

const hiss = recording(ctx => sample(ctx, 3.75, noise(312), 24000))

// A single owner for permanent voices and one-shots. The same buffer can
// feed several filters, e.g. exhaust, induction and bodywork.
export function createDeck(ctx) {
  const playing = new Set()
  function start(voice, t, offset = 0) {
    playing.add(voice)
    voice.onended = () => {
      playing.delete(voice)
      voice.disconnect()
    }
    if (offset) voice.start(t, offset)
    else voice.start(t)
    return voice
  }
  function loop(buffer, rate = 1, offset = 0, t = ctx.currentTime) {
    const voice = ctx.createBufferSource()
    voice.buffer = buffer
    voice.loop = true
    voice.playbackRate.value = rate
    return start(voice, t, offset)
  }
  function shot(buffer, output, t, level, rate = 1, bearing = 0) {
    const voice = ctx.createBufferSource()
    voice.buffer = buffer
    voice.playbackRate.value = rate
    const bus = gain(ctx, bearing ? pan(ctx, output, bearing) : output, level)
    voice.connect(bus)
    return start(voice, t)
  }
  const white = hiss(ctx)
  function band(output, hz, q, bearing, rate, offset = 0) {
    const tone = filter(ctx, loop(white, rate, offset), 'bandpass', hz, q)
    const speaker = bearing === null ? output : pan(ctx, output, bearing)
    const fader = gain(ctx, speaker)
    tone.connect(fader)
    return { level: fader.gain, hz: tone.frequency, pan: speaker.pan }
  }
  function stop() {
    for (const voice of playing) {
      voice.stop()
      voice.disconnect()
    }
    playing.clear()
  }
  return { ctx, start, loop, shot, band, white, stop }
}

// Early reflections from two different distances, then a short diffuse
// tail. The response has no direct signal. Its send changes with the street.
function reflections(ctx, rate) {
  const pattern = ctx.createBuffer(2, Math.ceil(rate * .26), rate)
  const random = noise(1729)
  const tail = Math.floor(rate * .036), decay = Math.exp(-19 / rate)
  for (const side of [0, 1]) {
    const data = pattern.getChannelData(side)
    for (const [ms, value] of [[22,.62], [44,-.37], [55,.27], [78,.2], [105,-.14]]) {
      const offset = (3 + 2 * random()) * (side ? 1 : -1)
      data[Math.round(rate * (ms + offset) * .001)] = value
    }
    let level = .02 * Math.sqrt(48000 / rate) * Math.exp(-19 * (tail / rate - .036))
    for (let i = tail; i < data.length; i++) {
      data[i] += random() * level
      level *= decay
    }
  }
  return pattern
}

// Unlike the vehicle recordings, a convolution response must have the
// device's exact sample rate. Prepare the two common ones before input.
const cd = recording(ctx => reflections(ctx, 44100))
const film = recording(ctx => reflections(ctx, 48000))

export function streetEcho(ctx, output) {
  const rate = ctx.sampleRate
  const pattern = rate === 44100 ? cd(ctx) : rate === 48000 ? film(ctx) : reflections(ctx, rate)
  const wet = gain(ctx, output)
  const convolver = ctx.createConvolver()
  convolver.normalize = false
  convolver.buffer = pattern
  convolver.connect(wet)
  const send = filter(ctx, null, 'highpass', 135)
  filter(ctx, send, 'lowpass', 3950).connect(convolver)
  return { send, level: wet.gain }
}
