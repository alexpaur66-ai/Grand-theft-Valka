import { centerX, centerZ, parkHeight, lawn } from '../park-walk.js'
import { fade, gain, noise, recording, sample, strike, tau, unit } from './graph.js'
import { shutter, slide } from './projector.js'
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
  const reach = .093 + .019*rnd()
  const spring = (boards ? 89 : 112) * (1 + .051*rnd())
  let sand = 0, cloth = 0, grit = 0
  return sample(ctx, .369, t => {
    // Load the heel, roll along the shoe, then press off the toe. The
    // hollow boards ring at two lower frequencies than the hard paving.
    const toe = max(t - reach, 0)
    const sole = tau*spring*t
    const heel = (.73*sin(sole) + .31*sin(1.71*sole) + .18*sin(3.13*sole))
      * exp(-(boards ? 31 : 48) * t)
    const tap = (sin(tau * (boards ? 149 : 191) * toe) + .42*sin(tau * 426 * toe)) * exp(-61 * toe)
    const splash = material === 'wet'
    if (rnd() > .942) sand = rnd()
    sand *= .794
    grit += .48*(sand-grit)
    const hiss = rnd()
    cloth += .358*(hiss-cloth)
    const push = min(toe * 126, 1) * exp(-23 * toe)
    const scuff = exp(-27*t) + .64*push
    const drag = .48*cloth + .12*hiss
    const ground = material === 'gravel' ? (.92*sand+.35*grit+.4*drag) :
      splash ? .54*sand + .31*drag : material === 'grass' ? .92*drag : .42*drag
    const release = soft ? .34*drag*min(toe*28,1)*exp(-9*toe) : .084*hiss*push
    return (soft ? .53 : .92) * (heel + .27 * tap) + ground*scuff + release
      + (soft ? .19 : .32) * hiss * exp(-105*t)
  }, 16000)
}

function bootSounds(deck, output) {
  const variants = new Map(), rnd = noise(1876)
  let distance = 1.24, side = 1, step = 0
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
    const variant = step++ % 4
    const id = material + variant
    if (!variants.has(id)) variants.set(id, stepBuffer(deck.ctx, material, 829 + variant * 1511))
    const pitch = .88 + (side * .035 + rnd() * .086) + .13 * pace
    deck.shot(variants.get(id), output, t, .141 + .123 * pace, pitch, .193 * side)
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

const paper = recording(ctx => {
  const rnd = noise(1120)
  let fold = 0, brush = 0
  return sample(ctx, .451, t => {
    const hiss = rnd()
    brush += .36 * (hiss - brush)
    if (rnd() > .958) fold = rnd()
    fold *= .84
    const friction = .65*exp(-abs(t-.044)*31) + .84*exp(-abs(t-.148)*19)
      + .42*exp(-abs(t-.243)*43)
    return (.27 * (hiss-brush) + .61*brush + .36*fold) * friction
  }, 16000)
})

const startLamp = recording(ctx => {
  const tone = open => sample(ctx, open ? .334 : .146, t => {
    const p = tau * (open ? 880 : 440) * t
    const body = .69*sin(p) + .16*sin(2*p) + .119*sin(3*p)
    const release = max(0, t - (open ? .21 : .088))
    return body * min(1, t*214) * exp(-49*release)
  }, 16000)
  return { red: tone(false), green: tone(true) }
})

// The same little group of mallets answers the score. The four win
// notes are the major-key version of the opening motif in the epilogue.
const aliases = {
  '440,660':'pickup', '659,880':'shutter', '587,784':'gate',
  '494,587':'pin', '392,494,587,784':'win', '294,220':'lost'
}
const motifs = {
  pickup:[440,587,698.46], film:[440,587,698.46], gate:[587,784], pin:[494,587],
  win:[440,739.99,659.26,587.33], lost:[294,220,196]
}

const switches = recording(ctx => {
  const click = strike(ctx, .103, [[392,.5,.009],[1671,.32,.012],[2948,.26,.004]])
  const curtain = strike(ctx, .126, [[178,.4,.011],[347,.52,.014],[1295,.37,.017],[2190,.28,.009]])
  const door = strike(ctx, .39, [[71,.65,.065],[114,.58,.033],[219,.37,.043],[337,.21,.023]])
  const key = strike(ctx, 1.77, [[440,.57,.316],[441.8,.14,.27],[881,.091,.11],
    [1763,.29,.071],[3919,.118,.016]])
  const friction = noise(535)
  const shuffle = sample(ctx, .283, t => friction() * sin(tau * 5.2 * t) * exp(-13 * t), 16000)
  return { click, curtain, door, key, shuffle }
})

export function foley(deck, vehicle, world, ui) {
  const { ctx } = deck
  const step = bootSounds(deck, world)
  const horn = horns(deck, vehicle)
  const rnd = noise(535)
  const { click, curtain, door, key, shuffle } = switches(ctx)
  let inCar, tuned
  const last = new Map()
  function update(state, t) {
    step(state, t)
    horn.hold(state.horn && state.active, t)
    if (inCar != null && inCar !== state.active) {
      const direction = inCar ? .47 : -.46
      deck.shot(click, vehicle, t, .111, .55, direction)
      deck.shot(shuffle, vehicle, t + .051, .067, .53, direction)
      const slam = t + (inCar ? .266 : .212) + .024*rnd()
      deck.shot(door, vehicle, slam, .215, (inCar ? 1.05 : .86) + .027*rnd(), direction)
      deck.shot(curtain, vehicle, slam+.018, .075, .81, direction)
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
    if (name === 'red' || name === 'green') {
      deck.shot(click, ui, t, .068, name === 'green' ? 1.16 : .89)
      deck.shot(startLamp(ctx)[name], ui, t + .012, name === 'green' ? .171 : .139)
      return
    }
    if (name === 'race-win') {
      for (const [time, hz] of [[0,587], [.116,698], [.231,784], [.427,587], [.569,784]]) {
        deck.shot(key, ui, t + time, .148, hz / 440, time > .3 ? .22 : -.21)
        if (time === .569) deck.shot(key, ui, t + time, .119, hz / 880, -.13)
      }
      return
    }
    if (name === 'shutter' || name === 'slide') {
      const film = name === 'shutter'
      deck.shot(film ? shutter(ctx) : slide(ctx), ui, t, film ? .224 : .145, 1 + .018*rnd(), .11)
      return
    }
    if (name === 'select' || name === 'pause' || name === 'resume') {
      deck.shot(click, ui, t, .084, name === 'pause' ? .64 : name === 'resume' ? .94 : 1.28)
      if (name !== 'select') deck.shot(curtain, ui, t + .042, .054, name === 'pause' ? .56 : .83)
      return
    }
    if (name === 'pickup') {
      deck.shot(paper(ctx), ui, t, .137, .93 + .04*rnd(), -.22)
      deck.shot(curtain, ui, t + .146, .047, .73)
    } else if (name === 'film') {
      // Spring catch, film canister and the drop flap falling back.
      deck.shot(click, ui, t, .084, .73, -.31)
      deck.shot(curtain, ui, t+.051, .098, 1.28, -.23)
      deck.shot(curtain, ui, t+.097, .063, 1.41, -.17)
      deck.shot(door, ui, t+.19, .053, 1.81, -.12)
    }
    const phrase = motifs[name] ?? notes
    const gap = name === 'lost' ? .17 : .089
    const delay = name === 'pickup' || name === 'film' ? .127 : .018
    const level = name === 'win' ? .164 : name === 'gate' ? .087 : .116
    phrase.forEach((f, i) => {
      const at = t + delay + (name === 'win' ? [0,.151,.407,.551][i] : gap*i)
      deck.shot(key, ui, at, level, f / 440, i % 2 ? .163 : -.189)
      if (name === 'win' && (i === 0 || i === 3)) deck.shot(key, ui, at, .091, f / 880, .17)
    })
  }
  return { update, cue }
}
