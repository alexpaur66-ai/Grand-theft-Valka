import { filter, gain, glide, noise, recording, sample, tau, unit } from './graph.js'

const { abs, sin, exp, sqrt, max, round } = Math

// Thirty metres of irregular tram-street paving. The rear wheel meets
// the same joint 2.48 m later, with a different suspension response.
function joints(ctx) {
  const rate = 16000, v = 10
  const buffer = ctx.createBuffer(2, 3 * rate, rate)
  const random = noise(1127)
  const pulse = new Float32Array(400)
  for (let j = 0; j < pulse.length; j++) {
    const t = j / rate
    pulse[j] = (sin(tau * 152 * t) + .36 * sin(tau * 411 * t)) * exp(-196 * t)
  }
  for (let side = 0; side < 2; side++) {
    const track = buffer.getChannelData(side)
    for (let k = 0; k < 180; k++) {
      const start = round((k + random() * .38) * rate / 60) + track.length
      const level = .15 + (random() + 1) ** 2 * .21
      for (let j = 0; j < pulse.length; j++) {
        const index = start + j
        const hit = level * pulse[j] * (1 + random() * .37)
        track[index % track.length] += hit
        track[(index + round(rate * 2.48 / v)) % track.length] += hit * .74
      }
    }
  }
  return buffer
}

const paving = recording(joints)
const groove = recording(ctx => {
  const random = noise(1845)
  return sample(ctx, .15, t =>
    (sin(tau * 131 * t) + .24 * sin(tau * 545 * t) + .28 * random()) * exp(-45 * t))
})

export function rolling(deck, output) {
  const { ctx } = deck
  const body = gain(ctx, output)
  const wheels = deck.loop(paving(ctx))
  const rumble = filter(ctx, wheels, 'highpass', 38, -1.5)
  const seams = gain(ctx, body)
  filter(ctx, rumble, 'lowpass', 1250).connect(seams)
  const dry = [deck.band(body, 95, .89, -.73, .8), deck.band(body, 95, .9, .73, .72, 1.07)]
  const wet = [deck.band(body, 990, .84, -.83, .91, .2), deck.band(body, 990, .83, .83, 1.03, 1.04)]
  const wind = deck.band(body, 343, .72, 0, .85, 2.6)
  const skid = deck.band(body, 870, 5.2, 0, .96, .3)
  const rubber = deck.band(body, 1450, 25, 0, 1.04, .81)
  const crossing = groove(ctx)
  let running = false, previousX, lastRail = -1

  return function roll(state, t) {
    const { speed = 0, slip = 0, lateral = 0, brake, inside, cobbles, weather = 0,
      x = 0, z = 0, active, time = t } = state
    if (!active || abs(speed) < .045) {
      if (running) glide(body.gain, 0, t, .071)
      running = false
      previousX = x
      return
    }
    const speedRatio = unit(abs(speed) / 24)
    const volume = sqrt(speedRatio)
    const water = weather === 2 ? 1 : weather === 1 ? .57 : 0
    // The shallow runoff on the irregular street rises and recedes at
    // the same spots on each lap. Wind depends on speed and exposure.
    const patch = .91 + .23*sin(z*.56 + x*.14) + .18*sin(z*.27 + x*.51)
    const gust = .9 + .09*sin(time*1.63) + .17*sin(time*.78 + z*.06)
    const shoulder = Math.tanh(lateral * .075)
    glide(body.gain, inside ? .74 : 1, t, .056)
    glide(seams.gain, cobbles ? .124 * volume : 0, t, .079, .0005)
    if (cobbles) glide(wheels.playbackRate, max(.095, abs(speed) * .1) * (state.sourcePitch ?? 1), t, .05, .005)
    for (const i of [0, 1]) {
      const load = 1 + (i ? -1 : 1) * shoulder * .38
      glide(dry[i].hz, 91 + 89 * speedRatio, t, .098, 1)
      glide(dry[i].level, volume * load * (cobbles ? .236 : .184), t, .058, .001)
      glide(wet[i].hz, (850 + 460 * speedRatio) * (inside ? .62 : 1), t, .13, 5)
      glide(wet[i].level, volume * load * (.024 + water * patch * (.075 + .048 * slip)), t, .083, .0005)
    }
    glide(wind.level, speedRatio ** 1.7 * gust * (inside ? .093 : .165), t, .18, .001)
    glide(wind.pan, -.6 * shoulder, t, .092, .01)
    const strain = unit(slip + .02 * abs(lateral) + (brake ? .065 : 0))
    glide(skid.hz, 790 + 285 * strain + 51 * sin(time * 31), t, .019, 1)
    glide(skid.level, volume * strain * .34, t, .041, .001)
    glide(skid.pan, -shoulder * .64, t, .053, .012)
    glide(rubber.hz, 1240 - 409 * strain + 70 * sin(time * 48), t, .017, 1)
    glide(rubber.level, volume * strain ** 2 * (.64 - .17 * water), t, .035, .001)
    // Both track edges are flush, but crossing the grooves rattles a tyre.
    if (running && abs(previousX - x) < 6.3 && t - lastRail > .18) {
      for (const rail of [-.718, .718]) {
        if ((previousX - rail) * (x - rail) >= 0) continue
        deck.shot(crossing, body, t, .096 * volume, .84 + speedRatio * .28, Math.sign(rail) * .24)
        lastRail = t
        break
      }
    }
    previousX = x
    running = true
  }
}
