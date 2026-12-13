import { gain, glide, noise, pan, recording, sample, spatial, strike, tau, unit } from './graph.js'
import { audience } from './audience.js'
const { sin, exp, min, abs } = Math

// Hundreds of short, rising resonances per channel. Larger drops land less
// often and resonate lower. Varying the rate gives the cabin roof a dull tap.
function droplets(ctx) {
  const hz = 16000, rnd = noise(858)
  const buffer = ctx.createBuffer(2, hz * 7, hz)
  const env = new Float32Array(400)
  for (let j = 0; j < env.length; j++) env[j] = min(1, j / 5) * exp(-j / 81)
  for (let c = 0; c < 2; c++) {
    const data = buffer.getChannelData(c)
    for (let i = 0; i < 375; i++) {
      const start = Math.floor((rnd() + 1) * data.length * .5)
      const size = ((rnd() + 1) * .5) ** 3
      const omega = (2230 + 1000 * rnd() - 760 * size) * tau / hz
      for (let j = 0; j < env.length; j++) {
        const tick = .72 * sin(omega * j * (1 + .00059 * j)) + .29 * rnd()
        data[(start + j) % data.length] += (.13 + .67 * size) * tick * env[j]
      }
    }
  }
  return buffer
}

const showers = recording(droplets)

function rainSound(deck, output) {
  const { ctx } = deck
  const drops = deck.loop(showers(ctx))
  const patter = gain(ctx, output)
  drops.connect(patter)
  const left = deck.band(output, 2380, .66, -.86, 1.21, .5)
  const right = deck.band(output, 2710, .64, .86, 1.17, 1.54)
  const wipe = deck.band(output, 610, 1.12, 0, .84, 1.31)
  const rubber = strike(ctx, .091, [[175,.62,.016],[477,.34,.009],[903,.13,.017]])
  let lastBlade
  return (state, t, gust) => {
    const { inside, time, weather } = state
    const wet = weather === 2 ? 1 : weather === 1 ? .14 : 0
    glide(drops.playbackRate, inside ? .52 : 1, t, .19)
    glide(patter.gain, (inside ? .124 : .093) * wet, t, .23)
    glide(left.level, wet * gust * .068, t, .29, .0003)
    glide(right.level, wet * (1.76 - gust) * .067, t, .24, .0003)
    // The cockpit blades take 1.5625 seconds for a complete out-and-back
    // stroke and rest at the bottom of the glass for the rest of the cycle.
    const phase = inside && weather === 2 ? unit((time % 2.25) * .64) : 0
    const movement = abs(sin(phase * tau))
    glide(wipe.hz, 390 + movement * 495, t, .056, 13)
    glide(wipe.level, movement * .18, t, .045, .002)
    glide(wipe.pan, -.34 * Math.cos(phase * tau), t, .076, .016)
    if (phase && ((phase >= .5 && lastBlade < .5) || (phase >= 1 && lastBlade < 1))) {
      deck.shot(rubber, output, t, .063, 1.23 - phase * .49, phase === 1 ? -.34 : .34)
    }
    lastBlade = phase || undefined
  }
}

function birdsong(ctx, river) {
  const rnd = noise(2627)
  const notes = river ? [[0,.61,760,173],[.69,.32,665,118]] :
    [[0,.25,2105,120],[.29,.19,1730,850],[.56,.082,2550,-520],[.69,.17,1960,730]]
  let n = 0, p = 0
  return sample(ctx, 1.04, t => {
    const [start, length, pitch, bend] = notes[n]
    const x = (t - start) / length
    if (x >= 1 && n + 1 < notes.length) n++
    if (x < 0 || x >= 1) return 0
    const hz = pitch + x * bend + sin(Math.PI * x) * (river ? 302 : 524) + sin(53 * t) * 47
    p += hz * tau / 16000
    const voice = river ? .52 * sin(p) + .32 * sin(2 * p) + .10 * sin(3 * p) + .045 * rnd() : .75 * sin(p)
    return voice * sin(x * Math.PI) ** 2 * (1 + .2 * sin(83 * t))
  }, 16000)
}

const riverCall = recording(ctx => birdsong(ctx, true))
const gardenCall = recording(ctx => birdsong(ctx, false))

// Small pockets of air rising against the edge of the stone quay. The
// larger bubbles ring lower and last a little longer. Group them into
// uneven splashes rather than making the whole river sound like spray.
const wavelets = recording(ctx => {
  const rate = 12000, rnd = noise(6153)
  const buffer = ctx.createBuffer(1, rate*7, rate)
  const data = buffer.getChannelData(0)
  for (let wave = 0; wave < 14; wave++) {
    const crest = wave * .5 + .21 * rnd()
    const strength = .71 + .28 * rnd()
    for (let i = 0; i < 17; i++) {
      const start = data.length + Math.round((crest + rnd() * (.068 + i*.018)) * rate)
      const size = .5 + .5 * rnd()
      const omega = (1390 - 1070 * size) * tau / rate
      const level = strength * (.26 + .31*size)
      const decay = 76 + 111*size
      for (let j = 0; j < 5*decay; j++) {
        const air = .52 * sin(omega*j*(1 + .0007*j)) + .57*rnd()
        data[(start+j) % data.length] += air * level * min(1,j/11) * exp(-j/decay)
      }
    }
  }
  return buffer
})

const launch = recording(ctx => sample(ctx, 2, t => {
  const p = tau*t
  const screw = .77 + .13*sin(9*p) + .074*sin(2.5*p)
  return screw * (.39*sin(46*p) + .51*sin(92*p) + .17*sin(138*p) + .11*sin(184*p))
}, 12000))

function riverside(deck, output) {
  const { ctx } = deck
  const canal = deck.band(output, 470, .84, .52, .69, .02)
  const bank = pan(ctx, output), vessel = pan(ctx, output)
  const wash = gain(ctx, bank), diesel = gain(ctx, vessel)
  const bubbles = deck.loop(wavelets(ctx)), boat = deck.loop(launch(ctx))
  bubbles.connect(wash)
  boat.connect(diesel)
  let audible = false
  return (state, t) => {
    const { river, time, z } = state
    if (!river && !audible) return
    audible = river > 0
    const wave = .72 + .26 * sin(1.81 * time + .064 * z) + .13 * sin(4.6 * time)
    const water = spatial(state, 235, z, 17)
    // Same moving launch as river.js. Its wake reaches the near bank
    // several seconds after the wheelhouse passes the listener.
    const stern = (time * 3.13 + 241) % 524 - 197
    const ferry = spatial(state, 248.9 + 1.31 * sin(time*.08), stern, 26)
    const passing = river * unit((108 - ferry.distance) / 74) ** 2
    const wake = unit(1 - abs(stern - 23 - z) / 32)
    glide(vessel.pan, ferry.bearing, t, .19, .009)
    glide(diesel.gain, .062 * passing, t, .44, .0003)
    glide(bank.pan, water.bearing * .51, t, .19, .01)
    glide(wash.gain, river * (.092 + .074*wave + .088*wake), t, .21, .002)
    glide(canal.pan, water.bearing * .71, t, .16, .01)
    glide(canal.level, river * (.047 + .048*wave + .027*wake), t, .23, .0006)
    glide(canal.hz, 391 + wave * 285, t, .16, 5)
  }
}

const tableware = recording(ctx => ({
  cup: strike(ctx, .34, [[1537,.57,.047],[2630,.33,.036],[4220,.23,.025]]),
  spoon: strike(ctx, .26, [[1204,.19,.038],[2584,.47,.032],[3362,.35,.038],[4761,.14,.016]]),
  saucer: strike(ctx, .23, [[247,.51,.017],[1095,.42,.039],[2187,.34,.027],[4124,.17,.021]])
}))

const bells = recording(ctx => strike(ctx, 3.8, [
  [122.7,.26,1.1],[247,.44,.8],[248.1,.19,.95],[293,.25,.68],
  [371,.14,.53],[496,.17,.48],[645,.106,.29],[867,.07,.19]
]))

export function ambience(deck, output) {
  const { ctx } = deck
  const rnd = noise(114)
  const city = [deck.band(output, 152, .85, -.75, .79, .61), deck.band(output, 174, .85, .75, .89, 2.3)]
  const wind = [deck.band(output, 1670, .72, -.79, .98, 1.08), deck.band(output, 1960, .64, .79, .92, .58)]
  const people = audience(deck, output)
  const tower = bells(ctx)
  let rain, riverbank, nextBird = 0, nextDish = 1.4, chimeAt = 9.6

  return function street(state, t, car = state) {
    const { weather, time, x, z, park, river } = state
    const night = weather === 2
    const gust = .88 + .21 * sin(.91 * time + .017 * x) + .089 * sin(2.07 * time)
    const breeze = .89 + .24 * sin(time * 1.47 + .034 * z) + .15 * sin(.27 * time)
    const distant = (.165 - .064 * park - .054 * river) * (night ? .7 : 1)
    glide(city[0].level, distant * (.71 + .33 * gust), t, .36, .0005)
    glide(city[1].level, distant * (.71 + .33 * breeze), t, .31, .0005)
    const leaves = .016 + .041 * park + .012 * river
    glide(wind[0].level, leaves * gust, t, .27, .0004)
    glide(wind[1].level, leaves * breeze, t, .28, .0004)
    if (weather && !rain) rain = rainSound(deck, output)
    rain?.(state, t, gust)

    if (river && !riverbank) riverbank = riverside(deck, output)
    riverbank?.(state, t)
    if (!night && (park > .29 || river > .39) && t >= nextBird) {
      nextBird = t + 9.2 + rnd() * 4.7
      if (river > park) {
        const water = spatial(state, 235, z, 17)
        deck.shot(riverCall(ctx), output, t, .036 * river, 1 + .19 * rnd(), water.bearing)
      } else {
        deck.shot(gardenCall(ctx), output, t, .029 * park, 1 + .17 * rnd(), .72 * rnd())
      }
    }
    const cafe = spatial(state, 7.16, z < 0 ? -31 : 27, 4)
    people(state, car, cafe, t)
    const table = unit(1 - cafe.distance / 19)
    if (table > .52 && t >= nextDish && (!car.active || abs(car.speed) < 7)) {
      const { cup, spoon, saucer } = tableware(ctx)
      const setting = rnd() > 0
      const pitch = .95 + .127 * rnd()
      const volume = table * (night ? .71 : 1)
      deck.shot(setting ? saucer : spoon, output, t, .061 * volume, pitch, cafe.bearing)
      deck.shot(cup, output, t + (setting ? .029 : .171), .047 * volume, pitch * .93, cafe.bearing)
      if (!setting) deck.shot(spoon, output, t + .315, .037 * volume, pitch * 1.05, cafe.bearing)
      nextDish = t + 8.4 + rnd() * 3.5
    }
    if (t >= chimeAt) {
      const bell = spatial(state, -1, -112, 25)
      const amount = .067 / (1 + (bell.distance / 83) ** 2)
      deck.shot(tower, output, t, amount, 1, bell.bearing)
      deck.shot(tower, output, t + 2.4, amount * .83, .998, bell.bearing)
      chimeAt = t + 104
    }
  }
}
