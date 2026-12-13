import { centerX, centerZ, parkHeight, lawn } from '../park-walk.js'
import { fade, gain, noise, sample, strike, tau, unit } from './graph.js'
const { abs, sin, exp, tanh, min, max } = Math

// The paths follow the same cross, circular forecourt and rounded promenade
// as the garden floor. The stage sounds hollow, the stone steps do not.
export function surface(point) {
  const y = parkHeight(point)
  if (y === null) return 'stone'
  if (y > lawn) return y > 1.53 ? 'wood' : 'stone'
  const x = abs(point.x - centerX), z = abs(point.z - centerZ)
  const arc = Math.hypot(max(0, x - 21), max(0, z - 36))
  if (min(x,z) < 2.3 || Math.hypot(x,z) < 14.4 || abs(arc - 12) < 1.76) return 'gravel'
  return 'grass'
}

function stepBuffer(ctx, material, seed) {
  const rnd = noise(seed)
  const soft = material === 'grass' || material === 'gravel'
  const boards = material === 'wood'
  let sand = 0, cloth = 0
  return sample(ctx, .32, t => {
    const toe = max(t - .082, 0)
    const heel = sin(tau * (boards ? 139 : 107) * t + 3 * (1 - exp(-80 * t)))
      * exp(-(boards ? 21 : 47) * t)
    const tap = sin(tau * (boards ? 316 : 217) * toe) * exp(-53 * toe)
    const splash = material === 'wet'
    if (rnd() > .958) sand = rnd()
    sand *= .83
    cloth = cloth * .7 + .30 * rnd()
    const scuff = exp(-23 * t) + .58 * toe * 121 * exp(-45 * toe)
    const brush = cloth * (soft ? 1.21 : .52)
    const grit = material === 'gravel' ? sand * 1.74 : splash ? sand * .83 + .22 * rnd() : 0
    return (soft ? .47 : 1) * (heel + .37 * tap)
      + (brush + grit) * scuff + .4 * rnd() * exp(-137 * t)
  }, 16000)
}

function bootSounds(deck, output) {
  const variants = new Map(), rnd = noise(1876)
  let distance = 1.24, side = 1
  return (state, t) => {
    const { metres, active, dt, weather } = state
    if (active) {
      distance = 1.24
      return
    }
    if (!metres || !dt) return
    const pace = unit(metres / dt / 6.6)
    // At full walking speed the camera completes a bob every 2π / 3.8 m.
    // A longer stride keeps a sprint from sounding like seven steps a second.
    const stride = min(tau / 3.8, .68 + 2.11 * pace)
    distance += min(metres, 1.67)
    if (distance < stride) return
    distance %= stride
    side *= -1
    let material = surface(state)
    if (weather && material === 'stone') material = 'wet'
    const id = material + side
    if (!variants.has(id)) variants.set(id, stepBuffer(deck.ctx, material, side > 0 ? 829 : 153))
    const pitch = .88 + (side * .035 + rnd() * .086) + .13 * pace
    deck.shot(variants.get(id), output, t, .158 + .139 * pace, pitch, .23 * side)
  }
}

// Old two-tone horn, a minor third apart. The voltage sags briefly on attack.
function horns(deck, output) {
  const { ctx } = deck
  let voice, held, last = -1
  const signal = t => {
    const phase = tau * t + .0007 * sin(tau * 7 * t)
    return .44 * tanh(1.7 * sin(377 * phase) + .22 * sin(754 * phase))
      + .42 * tanh(1.5 * sin(448 * phase) + .27 * sin(1344 * phase))
  }
  function tap(t) {
    if (t - last < .2) return
    voice ??= sample(ctx, .29, s =>
      signal(s + .0013 * exp(-s * 43)) * min(1, s * 128) * exp(-max(0,s - .206) * 55))
    deck.shot(voice, output, t, .176)
    last = t
  }
  function hold(down, t) {
    if (!down && !held) return
    if (!held) {
      held = gain(ctx, output)
      deck.loop(sample(ctx, 1, signal)).connect(held)
    }
    fade(held.gain, down ? .176 : 0, t, down ? .024 : .066)
  }
  return { tap, hold }
}

// Actions have short, distinct sounds. Use the same key as the first radio
// tune so a collected roll or a split cue fits through the music.
const aliases = {
  '440,660':'pickup', '659,880':'shutter', '587,784':'gate',
  '494,587':'pin', '392,494,587,784':'win', '294,220':'lost'
}
const motifs = {
  pickup:[440,659,880], gate:[587,784], pin:[494,587],
  win:[392,494,587,784,988,1175], lost:[294,220,196]
}

export function foley(deck, vehicle, world, ui) {
  const { ctx } = deck
  const step = bootSounds(deck, world)
  const horn = horns(deck, vehicle)
  const rnd = noise(535)
  const click = strike(ctx, .103, [[392,.5,.009],[1671,.32,.012],[2948,.26,.004]])
  const curtain = strike(ctx, .126, [[178,.4,.011],[347,.52,.014],[1295,.37,.017],[2190,.28,.009]])
  const door = strike(ctx, .39, [[71,.65,.065],[114,.58,.033],[219,.37,.043],[337,.21,.023]])
  const key = strike(ctx, 1.55, [[440,.73,.265],[881,.18,.12],[1324,.13,.09],[2335,.13,.035]])
  const shuffle = sample(ctx, .283, t => rnd() * sin(tau * 5.2 * t) * exp(-13 * t), 16000)
  let inCar, tuned
  const last = new Map()
  function update(state, t) {
    step(state, t)
    horn.hold(state.horn && state.active, t)
    if (inCar != null && inCar !== state.active) {
      const direction = inCar ? .47 : -.46
      deck.shot(click, vehicle, t, .111, .55, direction)
      deck.shot(shuffle, vehicle, t + .051, .067, .53, direction)
      deck.shot(door, vehicle, t + .23, .216, inCar ? 1.05 : .86, direction)
      deck.shot(curtain, vehicle, t + .248, .072, .81, direction)
    }
    if (tuned != null && tuned !== state.radio && state.active) {
      deck.shot(click, vehicle, t, .106, .79, .29)
      if (state.radio) deck.shot(shuffle, vehicle, t + .024, .061, .97, .29)
    }
    tuned = state.radio
    inCar = state.active
  }

  function cue(event, t) {
    const notes = Array.isArray(event) ? event : []
    const name = notes.length ? aliases[notes.join(',')] ?? 'notes' : event
    if (t - last.get(name) < .064) return
    last.set(name, t)
    if (name === 'horn') return horn.tap(t)
    if (name === 'shutter') {
      deck.shot(click, ui, t, .122, .87)
      deck.shot(curtain, ui, t + .022, .215, 1.17)
      deck.shot(curtain, ui, t + .081, .179, .81)
      // Ratchet of the film advance.
      for (let i = 0; i < 10; i++) {
        deck.shot(click, ui, t + .156 + i * .019, .042 - .002 * i, .6 + .028 * i, .26)
      }
      return
    }
    if (name === 'select' || name === 'pause' || name === 'resume') {
      deck.shot(click, ui, t, .084, name === 'pause' ? .64 : name === 'resume' ? .94 : 1.28)
      if (name !== 'select') deck.shot(curtain, ui, t + .042, .054, name === 'pause' ? .56 : .83)
      return
    }
    if (name === 'pickup') {
      deck.shot(shuffle, ui, t, .104, .83)
      deck.shot(click, ui, t + .037, .112, .72)
    }
    const phrase = motifs[name] ?? notes
    const gap = name === 'win' ? .112 : name === 'lost' ? .17 : .076
    const level = name === 'win' ? .194 : name === 'gate' ? .101 : .128
    phrase.forEach((f, i) => {
      deck.shot(key, ui, t + gap * i + .018, level, f / 440, i % 2 ? .18 : -.19)
      if (name === 'win' && i % 2 === 0) deck.shot(key, ui, t + gap * i, .087, f / 880, .17)
    })
  }
  return { update, cue }
}
