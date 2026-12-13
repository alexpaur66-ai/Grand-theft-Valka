import { isCobbled } from './city.js'
import { createRadio } from './radio.js'
import { createDeck, fade, filter, gain, glide, streetEcho, unit } from './sound/graph.js'
import { opponent, powertrain } from './sound/powertrain.js'
import { rolling } from './sound/rolling.js'
import { transit } from './sound/transit.js'
import { ambience } from './sound/ambience.js'
import { foley } from './sound/foley.js'
import { createTheme } from './sound/theme.js'
import { workshop } from './sound/workshop.js'
import { replayMix } from './sound/replay.js'

// Keep the normal range linear. Only simultaneous transients above −5 dB
// use the rounded shoulder, leaving headroom for phone and video codecs.
function safety(ctx, output) {
  const shaper = ctx.createWaveShaper()
  const curve = new Float32Array(4097)
  for (let i = 0; i < curve.length; i++) {
    const x = i / 2048 - 1
    curve[i] = Math.abs(x) < .56 ? x : Math.sign(x) * (.56 + .31 * Math.tanh((Math.abs(x) - .56) / .31))
  }
  shaper.curve = curve
  shaper.connect(output)
  return shaper
}

function loudness(value) {
  return Number.isFinite(value) ? unit(value) ** 1.5 : 1
}

// Vehicle and environment go through the local street acoustics. Radio
// stays direct. Only explicit UI sounds reach the player over a paused game.
// For a film render, pass increasing OfflineAudioContext times into update
// and cue. All continuous tones, weather and spatial cues use the same graph.
export function createMotor(ctx, output) {
  const deck = createDeck(ctx)
  const limiter = safety(ctx, output)
  const master = gain(ctx, limiter, 1)
  const music = gain(ctx, master, 1)
  const rooms = gain(ctx, master, 1)
  const theme = createTheme(ctx, music, rooms)
  const play = gain(ctx, master)
  const vehicle = gain(ctx, play, 1), city = gain(ctx, play, 1), stereo = gain(ctx, play, 1)
  const stone = streetEcho(ctx, play)
  vehicle.connect(stone.send)
  city.connect(stone.send)
  const power = gain(ctx, vehicle, 1), world = gain(ctx, city, 1)
  const glass = filter(ctx, null, 'lowpass', 11500, -2)
  glass.connect(world)
  const dash = gain(ctx, stereo, 3.04)
  const replay = replayMix(ctx, power)
  const combustion = powertrain(deck, replay.feed)
  const tires = rolling(deck, replay.feed)
  const surroundings = ambience(deck, glass)
  const traffic = transit(deck, glass)
  const effects = foley(deck, replay.feed, world, master)
  let radio, rival, closeWorkshop, stopped = false, previousTime, silent = true

  function setMix(settings, t = ctx.currentTime, initial = t === 0) {
    if (stopped) return
    const { sound, masterVolume, engineVolume, musicVolume, ambientVolume } = settings
    // Apply saved settings before even the first key-click. Subsequent
    // changes still ease smoothly to avoid clicks in an active sound.
    function set(node, value) {
      if (initial) node.gain.setValueAtTime(value, t)
      else fade(node.gain, value, t)
    }
    set(master, sound === false ? 0 : loudness(masterVolume))
    set(vehicle, loudness(engineVolume))
    set(city, loudness(ambientVolume))
    set(stereo, loudness(musicVolume))
    set(music, loudness(musicVolume))
    set(rooms, loudness(ambientVolume))
  }

  function setTheme(mode, seconds = 1.2, t = ctx.currentTime) {
    if (stopped) return
    theme.set(mode, seconds, t)
    if (mode && !silent) {
      silent = true
      fade(play.gain, 0, t, .19)
      radio?.update(false, t)
    }
  }

  function setWorkshop(active, t = ctx.currentTime) {
    if (stopped || !!active === !!closeWorkshop) return
    if (active) {
      closeWorkshop = workshop(ctx, rooms, deck.white, t)
      silent = true
      fade(play.gain, 0, t, .17)
      radio?.update(false, t)
    } else {
      closeWorkshop(t)
      closeWorkshop = null
    }
  }

  function update(input, t = ctx.currentTime) {
    if (stopped || theme.active() || closeWorkshop) return
    const { active, paused, time = t } = input
    if (!!paused !== silent) {
      silent = !!paused
      fade(play.gain, silent ? 0 : 1, t, silent ? .006 : .079)
    }
    const tuned = !!(input.radio && active && !silent)
    if (tuned && !radio) radio = createRadio(ctx, dash)
    radio?.update(tuned, t)
    const dt = input.dt || t - (previousTime ?? t)
    previousTime = t
    if (silent) return

    const state = { ...input, x: input.x ?? 0, z: input.z ?? 0, time, dt }
    const listener = replay.listen(state, t)
    const { x, z, inside } = listener
    const river = listener.river = input.river ?? unit((x - 177) / 36)
    const park = listener.park = input.park ?? unit(Math.min(x - 91, z - 63, 227 - x, 229 - z) / 34)
    state.cobbles = input.cobbles ?? isCobbled(state.x, state.z)
    state.sourcePitch = listener.sourcePitch ?? 1
    state.inside = inside
    const openness = Math.max(park, river)
    const street = unit((16 - Math.abs(x)) / 9) * unit((76 - Math.abs(z)) / 14)
    const echo = (.215 + .141 * street) * (1 - .86 * openness)

    glide(stone.level, echo * (inside ? .49 : 1), t, .19, .002)
    glide(glass.frequency, inside ? 1540 : 11500, t, .043)
    const elevation = listener.altitude ? 1 / (1 + listener.altitude/59) : 1
    glide(world.gain, (tuned ? .79 : 1) * (inside ? .69 : elevation), t, .13, .0005)
    glide(power.gain, tuned ? .82 : 1, t, .09)
    glide(dash.gain, inside ? 3.36 : 3.04, t, .095)
    combustion(state, t)
    if (state.rival?.active) {
      rival ??= opponent(deck, power, t)
      rival.update(listener, t)
    } else if (rival) {
      rival.stop(t)
      rival = null
    }
    tires(state, t)
    surroundings(listener, t, state)
    traffic(listener, t)
    effects.update(state, t)
  }

  function cue(event, t = ctx.currentTime) {
    if (!stopped) effects.cue(event, t)
  }

  function nextRadioTrack(t = ctx.currentTime) {
    if (stopped) return null
    radio ??= createRadio(ctx, dash)
    return radio.next(t)
  }

  function stop() {
    if (stopped) return
    stopped = true
    closeWorkshop?.(ctx.currentTime)
    theme.set(null, .012, ctx.currentTime)
    radio?.stop()
    deck.stop()
    limiter.disconnect()
  }
  return { update, cue, setMix, setTheme, setWorkshop, stop, nextRadioTrack,
    radioNow: () => radio?.now() ?? null, radioSelection: () => radio?.selection() }
}
