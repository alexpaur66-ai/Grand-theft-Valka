import { filter, gain, glide, noise, pan, recording, sample, spatial, strike, tau, unit } from './graph.js'

const { abs, sin, exp, max, min, floor } = Math

// Use the closing speed to pitch passing sources. A scene cut, respawn or
// loop back to the far portal must not produce a Doppler chirp.
function doppler(before, distance, dt) {
  const approach = (before - distance) / dt
  return abs(approach) < 38 ? 343 / (343 - approach) : 1
}

const traction = recording(ctx => sample(ctx, 1, t =>
  (.24 * sin(tau * 95 * t) + .43 * sin(tau * 190 * t) + .26 * sin(tau * 380 * t)
    + .16 * sin(tau * 760 * t)) * (.71 + .13 * sin(tau * 5 * t) + .16 * sin(tau * 21 * t))))

const fittings = recording(ctx => {
  const random = noise(337)
  const release = sample(ctx, .66, t =>
    random() * min(1, t * 38) * exp(-6 * t) * (.77 + .17 * sin(tau * 17 * t)))
  const rail = strike(ctx, .28, [[97,.58,.041],[165,.35,.052],[448,.38,.042],
    [1073,.22,.036],[2180,.09,.019]])
  const bell = strike(ctx, 1.69, [[806,.54,.35],[811,.21,.23],[1316,.29,.26],
    [1838,.19,.16],[2511,.21,.09],[2930,.126,.05],[3852,.081,.017]])
  let air = 0, metal = 0
  const cylinder = sample(ctx, 1.03, t => {
    const hiss = random()
    air += .62 * (hiss - air)
    metal += .14 * (air - metal)
    const vent = min(1, t*24) * (.9 * exp(-5*t) + .26 * sin(Math.PI * t)**2)
    const link = sin(tau*176*t + 1.7*sin(19*t)) * .068 * exp(-3*t)
    return (air - metal) * vent + link + .33 * metal * exp(-7*t)
  })
  const latch = strike(ctx, .23, [[126,.72,.041],[334,.39,.027],[687,.33,.022],
    [1074,.26,.016],[2670,.21,.011]])
  return { release, rail, bell, cylinder, latch }
})

function tramSound(deck, destination) {
  const { ctx } = deck
  const body = pan(ctx, destination)
  const nose = pan(ctx, destination)
  const rumble = deck.band(body, 155, .77, null, .74, .94)
  const flange = deck.band(body, 882, 11, null, 1.06, .69)
  const flywheel = deck.loop(traction(ctx))
  const controller = gain(ctx, body)
  flywheel.connect(controller)
  const { release, rail, bell, cylinder, latch } = fittings(ctx)
  let distance, near, oldZ, previousSpeed, oldDwell, lastChime = -10, lastStop = -5
  return (state, t) => {
    const { tram, z, dt } = state
    const speed = abs(tram?.speed ?? 0)
    if (!tram || abs(state.x - tram.x) > 85 || abs(z - tram.z) > 95) {
      if (distance != null) {
        for (const fader of [rumble.level, flange.level, controller.gain]) glide(fader, 0, t)
        distance = near = oldZ = previousSpeed = oldDwell = undefined
      }
      return
    }
    // The rolling sound comes from the nearest section of the 14 m car.
    // Its bell is mounted at the front and passes the player first.
    const length = tram.hz ?? 7.23
    const along = min(length, max(-length, z - tram.z))
    const car = spatial(state, tram.x, tram.z + along, 3.2)
    const head = spatial(state, tram.x, tram.z + length, 1.6)
    const level = unit((82 - car.distance) / 34) / (1 + (car.distance / 10) ** 1.6)
    const pitch = doppler(distance, car.distance, dt)
    const drive = unit(speed / 5.3)
    const braking = unit((previousSpeed - speed) / (dt || 1) * .5) || 0
    glide(body.pan, car.bearing, t, .042, .006)
    glide(nose.pan, head.bearing, t, .036, .005)
    glide(rumble.hz, (137 + 177 * drive) * pitch, t, .058, 2)
    glide(rumble.level, level * (.14 + .41 * drive), t, .07, .001)
    glide(flywheel.playbackRate, (.48 + drive * .94) * pitch, t, .064, .002)
    glide(controller.gain, (.013 + .087 * drive) * level, t, .075, .0005)
    glide(flange.hz, (900 + drive * 276) * pitch, t, .05, 2)
    glide(flange.level, (braking * .69 + .086) * drive * level, t, .052, .001)

    if (level > .04 && oldZ != null && abs(tram.z - oldZ) < 3) {
      // Separate front and rear bogies crossing the rail joints.
      for (const axle of [-4.6, 4.6]) {
        if (floor((oldZ + axle) / 13) === floor((tram.z + axle) / 13)) continue
        const volume = (.04 + .098 * drive) * level
        deck.shot(rail, body, t, volume, .9 * pitch)
        deck.shot(rail, body, t + min(.34, 1.2 / max(1, speed)), .68 * volume, 1.04 * pitch)
      }
      if (previousSpeed > .01 && speed <= .01 && t - lastStop > 3) {
        deck.shot(release, body, t + .064, .088 * level, .72)
        lastStop = t
      }
      // The three pairs of folding doors on line 22 use a shared air
      // line. Time the vent and latch to the visible strokes, including
      // after a pause, using the tram's remaining seconds at the stop.
      if (car.distance < 30 && oldDwell > tram.dwell && oldDwell - tram.dwell < .8) {
        const passed = seconds => oldDwell > seconds && tram.dwell <= seconds
        const open = passed(9.71), close = passed(1.96), lock = passed(1)
        if (open || close || lock) for (let i = 0; i < 3; i++) {
          const door = spatial(state, tram.x + 1.25, tram.z + (i - 1) * 5.4)
          const volume = (state.x < tram.x ? .46 : 1) * unit((30 - door.distance) / 17)
            / (1 + (door.distance / 6) ** 1.77)
          const at = t + .028 * i
          if (open || close) deck.shot(cylinder, destination, at, .103 * volume,
            (open ? .94 : 1.07) + i * .023, door.bearing)
          if (lock) deck.shot(latch, destination, at, .089 * volume, .95 + .05*i, door.bearing)
        }
      }
    }
    const gap = z - tram.z - length
    const nearTrack = abs(state.x - tram.x) < 4.35 && gap > 0 && gap < 13
    const departing = previousSpeed <= .01 && speed > .01
    if (head.distance < 54 && t - lastChime > 7 && (departing || (nearTrack && !near))) {
      const volume = .216 / (1 + (head.distance / 17) ** 1.55)
      deck.shot(bell, nose, t, volume, pitch)
      deck.shot(bell, nose, t + .273, .81 * volume, pitch * .996)
      lastChime = t
    }
    distance = car.distance
    oldZ = tram.z
    near = nearTrack
    previousSpeed = speed
    oldDwell = tram.dwell
  }
}

// Traffic alternates lanes in the simulation. The nearest car in each lane
// contributes a distinct note, tire wash and stereo trajectory.
function laneSound(deck, destination, lane, engine) {
  const { ctx } = deck
  const speaker = pan(ctx, destination)
  const air = deck.band(speaker, 790, .8, null, .96 - lane * .18, 2.08 + lane * .4)
  const crank = deck.loop(engine, 1, lane * .21)
  const body = gain(ctx, speaker)
  filter(ctx, crank, 'lowpass', 750).connect(body)
  let distance
  return (state, t) => {
    const { traffic = [], x, z, dt } = state
    let best = 60 * 60, nearest
    for (let i = lane; i < traffic.length; i += 2) {
      const c = traffic[i], d = (c.x - x) ** 2 + (c.z - z) ** 2
      if (d < best) {
        best = d
        nearest = c
      }
    }
    if (!nearest) {
      if (distance != null) {
        glide(body.gain, 0, t, .12)
        glide(air.level, 0, t, .1)
        distance = undefined
      }
      return
    }
    const car = spatial(state, nearest.x, nearest.z)
    const level = unit((60 - car.distance) / 22) / (1 + (car.distance / 7.5) ** 1.65)
    const speed = unit(abs(nearest.speed ?? 0) * .125)
    const pitch = doppler(distance, car.distance, dt)
    glide(speaker.pan, car.bearing, t, .048, .004)
    glide(body.gain, level * (.049 + .056 * speed), t, .045, .0005)
    glide(crank.playbackRate, (.62 + .76 * speed) * pitch * (1 - lane * .14), t, .078, .003)
    glide(air.hz, (516 + 735 * speed) * pitch, t, .088, 4)
    glide(air.level, level * speed * (state.weather ? .236 : .155), t, .053, .001)
    distance = car.distance
  }
}

const saloon = recording(ctx => sample(ctx, 1, t => {
  const x = t * tau
  return (.53 * sin(x * 66) + .26 * sin(x * 132) + .16 * sin(x * 198)
    + .092 * sin(x * 264) + .18 * sin(x * 99)) * (.86 + .09 * sin(x * 3) + .05 * sin(x * 17))
}, 16000))

export function transit(deck, output) {
  const tram = tramSound(deck, output)
  const engine = saloon(deck.ctx)
  const first = laneSound(deck, output, 0, engine)
  const second = laneSound(deck, output, 1, engine)
  return (state, t) => {
    tram(state, t)
    first(state, t)
    second(state, t)
  }
}
