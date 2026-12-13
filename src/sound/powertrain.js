import { filter, gain, glide, noise, pan, recording, sample, tau, unit } from './graph.js'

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
  return { shift, pop, bump }
}

const exhaustKit = recording(engineLoops)
const gearKit = recording(transients)

export function powertrain(deck, output) {
  const { ctx } = deck
  const { pipe, head } = exhaustKit(ctx)
  const { shift, pop, bump } = gearKit(ctx)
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
      start = t
      change = -1
      previousImpact = 0
      deck.shot(pop, motor, t + .052, .093, .73)
      deck.shot(shift, motor, t, .035, 1.24, -.25)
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
    const flutter = .009 * sin(time * 17) + .013 * sin(time * 6.7) + .005 * sin(time * 31)
    const rate = max(540, min(7400, rpm)) / referenceRpm
      * (.65 + .35 * windup + flutter * (1 - .9 * rev))
    glide(crank.playbackRate, rate, t, .025)
    glide(cam.playbackRate, rate, t, .025)
    glide(motor.gain, inside ? .83 : 1, t, .036)
    glide(exhaust.frequency, (680 + 1130 * load + 560 * rev) * (inside ? .61 : 1), t, .045, 3)
    glide(rumble.gain, (.147 + .083 * rev + .132 * load) * clutch, t, .035, .001)
    glide(valves.frequency, (1130 + 1810 * load + 1120 * rev) * (inside ? .7 : 1), t, .052, 6)
    glide(mechanical.gain, ((inside ? .12 : .067) + .085 * rev + .135 * load) * clutch, t, .044, .001)
    glide(breath.hz, 365 + 670 * rev + 230 * load, t, .066, 3)
    glide(breath.level, .017 + .066 * rev + .117 * load, t, .045, .001)
    const mesh = abs(speed) * (gear < 0 ? 110 : 28)
    glide(gearWhine.frequency, 89 + mesh, t, .041, 1)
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
