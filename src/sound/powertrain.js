import { doppler, fade, filter, gain, glide, noise, pan, recording, sample, spatial, tau, unit } from './graph.js'

const { abs, sin, exp, max, min, round } = Math
const referenceRpm = 2100

// Two synchronized recordings of a four-cylinder, four-stroke cycle. Each
// cylinder has its own pressure and path length. Keeping an integer number
// of cycles in the loop preserves the firing order across the splice.
export function engineLoops(ctx) {
  const rate = 28000
  const interval = rate * 30 / referenceRpm
  const fires = 196
  const length = fires * interval
  const pipe = ctx.createBuffer(1, length, rate)
  const head = ctx.createBuffer(1, length, rate)
  const exhaust = pipe.getChannelData(0), intake = head.getChannelData(0)
  const random = noise(1974)
  const cylinders = [[1,.03],[.76,-.028],[1.08,.013],[.81,-.006]]
  const pressure = x => x > 0 ? exp(-5.4 * x) - exp(-48 * x) : 0
  // Follow the positive pulse with rarefaction at the collector, then
  // weaker reflections along the pipe. Valve closure excites the head.
  const bell = new Float32Array(2 * interval)
  const valve = new Float32Array(interval)
  const air = new Float32Array(interval)
  for (let j = 0; j < bell.length; j++) {
    const u = j / interval
    bell[j] = pressure(u) - .78 * pressure(u - .205)
      + .36 * pressure(u - .406) - .23 * pressure(u - .61)
    if (j < interval) {
      valve[j] = sin(4.82 * tau * u) * exp(-4.9 * u)
        + .61 * sin(7.7 * tau * u) * exp(-5.6 * u)
        + .32 * sin(13.45 * tau * u) * exp(-7.3 * u)
        + (.57 * sin(22.7*tau*u) + .33 * sin(34.56*tau*u)) * exp(-23*u)
      air[j] = exp(-3.1 * u) * min(1, u * 60)
    }
  }
  for (let n = 0; n < fires; n++) {
    const [force, travel] = cylinders[n % 4]
    const start = round((n + travel + .017 * random()) * interval) + length
    const level = force * (1 + .132 * random())
    const lash = 1 + .19 * random()
    let hiss = 0
    for (let j = 0; j < bell.length; j++) {
      const i = (start + j) % length
      exhaust[i] += level * bell[j]
      if (j < interval) {
        hiss = .66 * hiss + .34 * random()
        exhaust[i] += level * .21 * hiss * air[j]
        intake[(i + 83) % length] += lash * (.53 * valve[j] + .63 * hiss * air[j])
      }
    }
  }
  // Half-order vibration through the mounts is strongest under the
  // dashboard. The hiss and the varying exhaust impulses stay phase-locked.
  for (let i = 0; i < length; i++) {
    const p = i * tau / interval
    intake[i] += .092 * sin(.5 * p) + .051 * sin(1.5 * p + .29)
  }
  return { pipe, head }
}

function transients(ctx) {
  const random = noise(1405)
  // Clicking the lever into the next gate, followed by the clutch taking up.
  const shift = sample(ctx, .21, t => {
    const u = t - .049
    return (random() * .52 + .42 * sin(tau * 725 * t)) * exp(-148 * t)
      + (u <= 0 ? 0 : (sin(tau * 144 * u) + .32 * random()) * exp(-49 * u))
  })
  const pop = sample(ctx, .24, t => {
    const pulse = sin(tau * 89 * t + 5.2 * (1 - exp(-120 * t)))
    return pulse * exp(-23 * t) + .33 * random() * exp(-72 * t)
  })
  const bump = sample(ctx, .49, t => {
    const rattle = random() * (.18 + .11 * sin(tau * 33 * t)) * exp(-14 * t)
    const thud = sin(tau * 58 * t + 14 * (1 - exp(-38 * t))) * exp(-15 * t)
    return thud + .31 * sin(tau * 182 * t) * exp(-24 * t) + rattle
  })
  // The little starter labours against compression and disengages as
  // the engine catches. Only play it when getting in at a standstill.
  const starter = sample(ctx, .363, t => {
    const crank = tau * (7.4*t + 3.08*t*t)
    const teeth = 46.5*crank + 1.57*sin(crank)
    const turn = .68 + .28*sin(crank)
    const whirr = .34*sin(teeth) + .17*sin(2*teeth) + .24*random()
    return (whirr*turn + .37*sin(8*crank)) * min(1, t*48, (.363-t)*14)
  }, 16000)
  return { shift, pop, bump, starter }
}

const exhaustKit = recording(engineLoops)
const gearKit = recording(transients)

// The compact rally coupé shares the same basic four-stroke geometry.
// Bias its tone toward the cam and a louder, shorter pipe. These three
// sources exist only during the duel and reuse the GT's original buffers.
export function opponent(deck, output, start) {
  const { ctx } = deck
  const { pipe, head } = exhaustKit(ctx)
  const { pop } = gearKit(ctx)
  const speaker = pan(ctx, output)
  const distance = gain(ctx, speaker)
  const exhaust = deck.loop(pipe, .45, .648, start)
  const cam = deck.loop(head, .45, .648, start)
  const air = deck.loop(deck.white, .92, .247, start)
  const body = filter(ctx, null, 'lowpass', 2950, -2)
  body.connect(distance)
  const pipeLevel = gain(ctx, body)
  const heads = gain(ctx, body)
  const tires = gain(ctx, body)
  filter(ctx, filter(ctx, exhaust, 'highpass', 62, -1), 'peaking', 257, 1.16, 3.3).connect(pipeLevel)
  filter(ctx, cam, 'peaking', 547, 1.42, 3.4).connect(heads)
  const spray = filter(ctx, air, 'bandpass', 851, .94)
  spray.connect(tires)
  let lastDistance, gear, pulseAt = -1

  function update(state, t) {
    const { rival, dt, x, z, inside, weather } = state
    const { x: rx, z: rz, heading = 0, speed = 0, rpm = 950, slip = 0, shifting = 0 } = rival
    const point = spatial(state, rx, rz, 2.4)
    const closing = state.cameraCut ? 1 : doppler(lastDistance, point.distance, dt)
    lastDistance = point.distance
    const level = state.camera
      ? unit((124 - point.distance) / 54) / (1 + (point.distance / 14.3) ** 1.46)
      : unit((82 - point.distance) / 32) / (1 + (point.distance / 11.4) ** 1.54)
    const behind = ((rx - x) * sin(heading) - (rz - z) * Math.cos(heading)) / max(1, point.distance)
    const rev = unit((rpm - 950) / 5200)
    const rate = min(7100, max(670, rpm)) / referenceRpm * closing
    const clutch = 1 - .53 * unit(shifting / .081)
    const load = unit(rival.throttle ?? 0) * clutch
    glide(speaker.pan, point.bearing, t, state.cameraCut ? .012 : .034, .003)
    glide(distance.gain, (inside ? .68 : 1.14) * level, t, state.cameraCut ? .016 : .054, .001)
    glide(exhaust.playbackRate, rate, t, .023, .001)
    glide(cam.playbackRate, rate, t, .023, .001)
    const airLoss = state.camera ? .53 + .47*Math.sqrt(level) : 1
    glide(body.frequency, (1670 + 1810*load + 730*rev) * (inside ? .5 : airLoss), t, .049, 8)
    glide(pipeLevel.gain, (.077 + .123*load + .05*rev) * clutch * (1 + .21*behind), t, .032, .001)
    glide(heads.gain, (.059 + .126*load + .074*rev) * clutch * (1 - .16*behind), t, .036, .001)
    glide(spray.frequency, 456 + 429*rev + 571*slip, t, .071, 6)
    glide(tires.gain, unit(abs(speed) / 16) * ((weather ? .088 : .044) + .114*slip), t, .073, .001)
    if (rival.gear > gear && rev > .28 && level > .037 && t - pulseAt > .56) {
      deck.shot(pop, body, t + .046, .111, 1.18)
      pulseAt = t
    }
    gear = rival.gear
  }
  function stop(t) {
    fade(distance.gain, 0, t, .156)
    for (const voice of [exhaust, cam, air]) voice.stop(t + .159)
  }
  return { update, stop }
}

export function powertrain(deck, output) {
  const { ctx } = deck
  const { pipe, head } = exhaustKit(ctx)
  const { shift, pop, bump, starter } = gearKit(ctx)
  const random = noise(883)
  const motor = gain(ctx, output)
  const now = ctx.currentTime
  const crank = deck.loop(pipe, .42, 0, now), cam = deck.loop(head, .42, 0, now)
  const manifold = filter(ctx, crank, 'highpass', 34, -1.6)
  const silencer = filter(ctx, manifold, 'peaking', 113, 1.15, 2.9)
  const exhaust = filter(ctx, silencer, 'lowpass', 720, -2)
  const rumble = gain(ctx, motor)
  exhaust.connect(rumble)
  // Fixed-frequency resonances follow the steel body, not the crank.
  const block = filter(ctx, cam, 'peaking', 367, 1.8, 2.8)
  const valves = filter(ctx, block, 'lowpass', 1900, -2)
  const mechanical = gain(ctx, pan(ctx, motor, .14))
  valves.connect(mechanical)
  const breath = deck.band(motor, 615, .8, -.19, 1.07, .4)
  const shaft = deck.band(motor, 385, 15, .12, .91, 1.47)
  const gearWhine = ctx.createOscillator()
  const whine = gain(ctx, motor)
  gearWhine.frequency.value = 89
  gearWhine.connect(whine)
  deck.start(gearWhine, ctx.currentTime)

  let running = false, change = -1, start = -1, knock = -1, lift = -1
  let gear, previousImpact = 0, loaded = false
  return function drive(state, t) {
    const { throttle = 0, rpm = 900, speed = 0, time = t, impact = 0, inside, active } = state
    if (!active) {
      if (running) glide(motor.gain, 0, t, .068)
      running = loaded = false
      return
    }
    if (!running) {
      running = true
      const parked = abs(speed) < .35
      start = parked ? t : t - .315
      change = -1
      previousImpact = 0
      if (parked) {
        deck.shot(starter, motor, t + .015, .068, 1, .14)
        deck.shot(pop, motor, t + .243, .097, .83)
        deck.shot(shift, motor, t, .063, 1.24, -.25)
      }
    } else if (state.gear !== gear) {
      change = t
      deck.shot(shift, motor, t, inside ? .115 : .06, state.gear > gear ? 1.08 : .89, .26)
    }
    gear = state.gear
    if (impact > max(.08, previousImpact) && t - knock > .27) {
      knock = t
      deck.shot(bump, output, t, .32 * Math.sqrt(impact), 1 + random() * .09)
    }
    previousImpact = impact

    const rev = unit((rpm - 900) / 4900)
    const windup = unit((t - start) / .315)
    const clutch = unit(.37 + (t - change) * 3.8)
    const load = unit(throttle) * clutch
    const idle = (1 - unit(rev*4.2)) * (1 - load)
    const coast = unit(abs(speed) / 14) * (1 - load)
    const pulse = idle * (1 + .41*sin(time * 7.4) + .29*sin(time * 19.2))
    const flutter = .009 * sin(time * 17) + .013 * sin(time * 6.7) + .005 * sin(time * 31)
    const pitch = state.sourcePitch ?? 1
    const rate = pitch * max(540, min(7400, rpm)) / referenceRpm
      * (.65 + .35 * windup + flutter * (1 - .9 * rev))
    glide(crank.playbackRate, rate, t, .025)
    glide(cam.playbackRate, rate, t, .025)
    glide(motor.gain, inside ? .83 : 1, t, .036)
    glide(exhaust.frequency, (680 + 1130 * load + 560 * rev + 187*coast) * (inside ? .61 : 1), t, .045, 3)
    glide(rumble.gain, (.147 + .083 * rev + .132 * load + .031*pulse - .023*coast) * clutch, t, .035, .001)
    glide(valves.frequency, (1130 + 1810 * load + 1120 * rev + 671*idle) * (inside ? .7 : 1), t, .052, 6)
    glide(mechanical.gain, ((inside ? .12 : .067) + .085 * rev + .135 * load + .042*pulse) * clutch, t, .044, .001)
    glide(breath.hz, 365 + 670 * rev + 230 * load, t, .066, 3)
    glide(breath.level, .017 + .066 * rev + .117 * load, t, .045, .001)
    const mesh = abs(speed) * (gear < 0 ? 110 : 28)
    glide(gearWhine.frequency, (89 + mesh)*pitch, t, .041, 1)
    glide(whine.gain, unit(abs(speed) / 4) * (gear < 0 ? .022 : .0025), t, .052, .0001)
    glide(shaft.hz, 153 + mesh * 1.37, t, .06, 3)
    glide(shaft.level, unit(abs(speed) / 13) * (inside ? .108 : .043), t, .065, .001)

    // A lift from high load can leave a pair of quieter pressure pulses.
    if (throttle > .82 && rev > .42) loaded = true
    if (loaded && throttle < .21) {
      if (rev > .31 && t - lift > 1.15) {
        deck.shot(pop, motor, t + .026, .102, .97 + random() * .06, -.08)
        deck.shot(pop, motor, t + .144, .041, 1.19 + random() * .11, -.08)
        lift = t
      }
      loaded = false
    }
  }
}
