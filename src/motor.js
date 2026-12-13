import { createRadio } from './radio.js'

// A four-stroke inline four fires twice per revolution. Render several seconds
// of individual exhaust pulses once, then let Web Audio track the crank speed.
// Unlike a single repeated cycle, each cylinder can hesitate and vary in load.
function exhaustBuffer(ctx) {
  const hz = 24000
  const interval = hz / 60 // 1,800 rpm at normal playback speed
  const buffer = ctx.createBuffer(1, hz * 3, hz)
  const data = buffer.getChannelData(0)
  const cylinders = [1, .77, .98, .86]
  const pulse = t => Math.exp(-t * 10) - Math.exp(-t * 75)
  // Reuse the pressure wave and vary the load, turbulence and timing.
  const pressure = new Float32Array(interval), hiss = new Float32Array(interval)
  for (let j = 0; j < interval; j++) {
    const t = j / interval
    pressure[j] = pulse(t) - (t > .19 ? pulse(t - .19) * .63 : 0)
    hiss[j] = .18 * Math.exp(-t * 4)
  }
  for (let i = 0; i < data.length / interval; i++) {
    const start = Math.round(interval * (i + .045 * Math.random()))
    const load = cylinders[i % 4] * (.83 + Math.random() * .28)
    for (let j = 0; j < interval; j++) {
      data[(start + j) % data.length] += load * (pressure[j] + (Math.random() - .5) * hiss[j])
    }
  }
  return buffer
}

// Six joints per metre on the tram street. Uneven seams make the wheels
// patter at walking speed, blending into a chassis rumble at cruising speed.
function cobbleBuffer(ctx) {
  const hz = 24000
  const interval = hz / 60 // Recorded at a virtual 10 m/s
  const buffer = ctx.createBuffer(1, hz * 2, hz)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < data.length / interval; i++) {
    const start = Math.round(interval * (i + .23 * Math.random()))
    const force = .3 + Math.random() * .68
    for (let j = 0; j < interval; j++) {
      const t = j / interval
      const thud = Math.sin(t * 15) + Math.random() - .5
      data[(start + j) % data.length] += force * thud * Math.exp(-t * 6)
    }
  }
  return buffer
}

// Individual splashes stand out above the diffuse rain. The resonances are
// shorter and brighter outdoors than they sound through the roof of the car.
function dropBuffer(ctx) {
  const hz = 16000
  const buffer = ctx.createBuffer(1, hz * 7, hz)
  const data = buffer.getChannelData(0)
  const envelope = new Float32Array(Math.round(hz * .027))
  for (let j = 0; j < envelope.length; j++) {
    envelope[j] = Math.min(1, j / 6) * Math.exp(-j * 186 / hz)
  }
  for (let i = 0; i < 390; i++) {
    const start = Math.floor(Math.random() * data.length)
    const level = .07 + .8 * Math.random() ** 3
    const pitch = (700 + Math.random() * 2600) * 2 * Math.PI
    for (let j = 0; j < envelope.length; j++) {
      const t = j / hz
      const tick = .59 * Math.sin(pitch * t * (1 + 8 * t)) + Math.random() - .5
      data[(start + j) % data.length] += level * tick * envelope[j]
    }
  }
  return buffer
}

// All channels share a downstream master with the other game sounds.
// No per-frame sample processing or external sound assets.
export function createMotor(ctx, output) {
  const sources = new Set()
  const bus = ctx.createGain()
  bus.gain.value = 0
  bus.connect(output)
  const noise = ctx.createBuffer(1, 96000, 24000)
  const white = noise.getChannelData(0)
  for (let i = 0; i < white.length; i++) white[i] = Math.random() * 2 - 1

  function play(source, start, duration) {
    sources.add(source)
    source.onended = () => sources.delete(source)
    source.start(start)
    if (duration) source.stop(start + duration)
    return source
  }
  function loop(buffer, rate = 1) {
    const source = ctx.createBufferSource()
    source.buffer = buffer
    source.loop = true
    source.playbackRate.value = rate
    return play(source, ctx.currentTime)
  }
  function filter(source, type, hz, q) {
    const node = ctx.createBiquadFilter()
    node.type = type
    node.frequency.value = hz
    node.Q.value = q
    return source.connect(node)
  }
  function channel(source, pan = 0) {
    const gain = ctx.createGain()
    gain.gain.value = 0
    source.connect(gain)
    if (pan) {
      const stereo = ctx.createStereoPanner()
      stereo.pan.value = pan
      gain.connect(stereo).connect(bus)
    } else gain.connect(bus)
    return gain.gain
  }
  function bed(hz, q, pan, rate) {
    const band = filter(loop(noise, rate), 'bandpass', hz, q)
    return { level: channel(band, pan), frequency: band.frequency }
  }

  const crank = loop(exhaustBuffer(ctx), .5)
  const manifold = filter(crank, 'highpass', 28, -2)
  const exhaust = filter(manifold, 'lowpass', 380, -2)
  const motor = channel(exhaust)
  // A single, quiet early reflection from the stone facades.
  const reflection = ctx.createDelay(.05)
  reflection.delayTime.value = .027
  const echo = channel(exhaust.connect(reflection), -.6)
  const intake = bed(410, .75, .13, 1.15)
  const road = bed(105, .68, -.1, .87)
  const seams = loop(cobbleBuffer(ctx))
  const stones = channel(filter(seams, 'bandpass', 250, .55), .22)
  const tires = bed(920, 3.8, .03, 1.01)
  const city = bed(185, .54, -.38, 1.04)
  const water = bed(630, .62, .48, .79)
  const leaves = bed(2140, .51, -.51, .93)
  let radio, rain
  function makeRain() {
    const drops = loop(dropBuffer(ctx))
    return {
      drops,
      patter: channel(drops, -.42),
      wash: bed(2640, .64, .48, 1.24),
      spray: bed(1340, .58, -.13, .72),
    }
  }

  // Short damped sounds for suspension travel, gear selection and distant birds.
  function sweep(t, hz, endHz, seconds, gain, pan = 0) {
    const source = ctx.createOscillator()
    source.frequency.setValueAtTime(hz, t)
    source.frequency.exponentialRampToValueAtTime(endHz, t + seconds)
    const env = channel(source, pan)
    env.setValueAtTime(0, t)
    env.linearRampToValueAtTime(gain, t + .008)
    env.exponentialRampToValueAtTime(.00001, t + seconds)
    play(source, t, seconds)
  }

  let stopped = false, silent = true, driving = false, gear = 0
  let change = -1, start = -1, bump = -1, previousImpact = 0, bird = 3
  // Pass increasing audio times to schedule a complete OfflineAudioContext
  // render in advance. In the game the live audio clock supplies them.
  function update(state, t = ctx.currentTime) {
    if (stopped) return
    const { active, paused, throttle = 0, rpm = 900, brake, lateral = 0, slip = 0,
      cobbles, river = 0, park = 0, x = 0, z = 0, impact = 0, time = t, weather = 0 } = state

    // Reach exactly zero even when the game stops updating while paused.
    if (!!paused !== silent) {
      silent = !!paused
      bus.gain.cancelScheduledValues(t)
      bus.gain.setTargetAtTime(silent ? 0 : 1, t, silent ? .001 : .018)
      if (silent) bus.gain.setValueAtTime(0, t + .006)
    }
    const tuned = !!(state.radio && active && !silent)
    if (tuned && !radio) radio = createRadio(ctx, bus)
    radio?.update(tuned, t)
    if (silent) return
    const set = (param, value, tau = .055) => param.setTargetAtTime(value, t, tau)
    const speed = active ? Math.min(1, Math.abs(state.speed || 0) / 24) : 0

    if (active && !driving) {
      start = t
      change = -1
      sweep(t, 118, 48, .22, .066)
    } else if (active && state.gear !== gear) {
      change = t
      sweep(t, 155, 73, .13, .046)
    }
    if (active && impact > .07 && impact > previousImpact && t - bump > .23) {
      bump = t
      sweep(t, 102, 41, .32, .16 * Math.sqrt(impact))
      sweep(t, 245, 93, .12, .054 * impact)
    }
    previousImpact = impact

    if (active) {
      const winding = Math.min(1, (t - start) / .32)
      const rev = Math.max(0, Math.min(1, (rpm - 900) / 6000))
      const flutter = Math.sin(time * 17) * .009 + Math.sin(time * 7) * .017
      const clutch = Math.min(1, .45 + (t - change) * 3.7)
      const load = throttle * clutch
      const volume = (.19 + .083 * rev + .17 * load) * clutch
      set(crank.playbackRate, rpm / 1800 * (.64 + .36 * winding + flutter * (1 - .8 * rev)), .032)
      set(exhaust.frequency, 330 + rev * 520 + load * 480)
      set(motor, volume, .036)
      set(echo, volume * .14 * (1 - Math.max(park, river) * .8))
      set(intake.frequency, 290 + rev * 530)
      set(intake.level, .011 + .084 * load + .025 * rev)

      const roll = Math.sqrt(speed)
      set(road.frequency, 64 + speed * 102)
      set(road.level, roll * (cobbles ? .24 : .145), .09)
      set(seams.playbackRate, Math.max(.12, speed * 2.4), .04)
      set(stones, cobbles ? .17 * roll : 0, .08)
      const scrub = Math.min(1, slip + .017 * Math.abs(lateral) + (brake ? .11 : 0))
      set(tires.frequency, 775 + 225 * scrub + 30 * Math.sin(time * 33), .02)
      set(tires.level, roll * scrub * .25, .03)
    } else if (driving) {
      for (const level of [motor, echo, intake.level, road.level, stones, tires.level]) set(level, 0)
    }
    gear = state.gear
    driving = active

    const gust = .84 + .16 * Math.sin(time * 1.3 + .02 * x)
    const wave = .72 + .18 * Math.sin(time * 2.1 + .04 * z) + .1 * Math.sin(time * 5.3)
    set(city.level, (.076 - .034 * park - .021 * river) * gust, .28)
    set(water.level, .008 + .074 * river * wave + speed * .053, .17)
    set(water.frequency, 390 + wave * 355, .19)
    set(leaves.level, (.004 + .026 * park) * gust, .25)
    if (weather && !rain) rain = makeRain()
    if (rain) {
      // Damp roads keep a fine tire spray after the downpour has passed.
      const night = weather === 2
      const wet = night ? 1 : weather === 1 ? .57 : 0
      set(rain.drops.playbackRate, (active ? .53 : .96) * (night ? 1 : .55), .22)
      set(rain.patter, night ? .135 : .034 * wet, .31)
      set(rain.wash.frequency, active ? 1480 : 2800, .19)
      set(rain.wash.level, night ? .062 * gust : 0, .26)
      set(rain.spray.level, wet * Math.sqrt(speed) * (.09 + .041 * slip), .1)
    }
    if (park > .4 && weather !== 2 && t >= bird) {
      bird = t + 8 + Math.random() * 10
      const pitch = 2230 + Math.random() * 520
      sweep(t, pitch, pitch * 1.55, .19, .013 * park, -.54)
      sweep(t + .18, pitch * 1.27, pitch * .96, .16, .009 * park, -.54)
    }
  }

  function stop() {
    if (stopped) return
    stopped = true
    radio?.stop()
    for (const source of sources) source.stop()
    sources.clear()
    bus.disconnect()
  }
  return { update, stop }
}
