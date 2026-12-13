import { createMotor } from './motor.js'
import { radioTracks } from './radio.js'
import { prepareSamples } from './sound/graph.js'
import { prepareScore } from './sound/theme.js'

export function prepareAudio() {
  prepareSamples()
  prepareScore()
}

let ctx, motor, options = {}
let stepDistance = 0, stepTime = 0, streetcar
let traffic = [], lastSolids
let theme = null, screeningPaused = false, inWorkshop = false

// Suspend the audio clock as a whole so the score, fan, slide changes and
// their envelopes stay aligned. A tab becoming visible does not cancel
// a pause the viewer requested. Queue resume even if suspension is pending.
function syncClock() {
  if (!ctx || ctx.state === 'closed') return
  const stop = document.hidden || screeningPaused
  const operation = stop ? ctx.suspend() : ctx.resume()
  operation.catch(() => {})
}

export function pauseScreening(paused) {
  if (screeningPaused === !!paused) return
  screeningPaused = !!paused
  syncClock()
}

export function setTheme(mode, seconds = 1.2) {
  theme = mode
  motor?.setTheme(mode, seconds)
  if (mode !== 'epilogue') pauseScreening(false)
}

export function setWorkshop(active) {
  inWorkshop = !!active
  motor?.setWorkshop(inWorkshop)
}

export function radioNow() {
  return motor?.radioNow() ?? null
}

export function radioSelection() {
  return motor?.radioSelection() ?? { ...radioTracks[0], elapsed: 0, fraction: 0 }
}

export function nextRadioTrack() {
  return motor?.nextRadioTrack() ?? null
}

// Audio is optional. No context or playback exists before user input.
export function unlockAudio() {
  const Audio = window.AudioContext || window.webkitAudioContext
  if (!Audio) return
  if (ctx) {
    if (!document.hidden && !screeningPaused && ctx.state !== 'running') syncClock()
    return
  }
  try {
    ctx = new Audio()
    motor = createMotor(ctx, ctx.destination)
    motor.setMix(options)
    if (theme) motor.setTheme(theme)
    if (inWorkshop) motor.setWorkshop(true)
    syncClock()
    document.addEventListener('visibilitychange', syncClock)
  } catch (error) {
    ctx?.close().catch(() => {})
    console.warn('Audio unavailable', error)
  }
}

export function mute(value, settings = {}) {
  options = { ...options, ...settings, sound: !value }
  motor?.setMix(options)
}

export function cue(event) {
  motor?.cue(event)
}

// Record actual displacement after collision resolution. Advancing the
// mix once below keeps boot strikes, traffic and camera on the same clock.
export function footsteps(dt, metres, position, tram) {
  stepDistance = metres
  stepTime = dt
  streetcar = tram
}

export function engine(car, player, time, paused, { weather, radio }, listener = {}) {
  if (!motor) return
  const { inside, heading = car.heading, tram = streetcar, solids, horn, rival, camera } = listener
  if (solids !== lastSolids) {
    traffic = solids?.filter(box => box.traffic) ?? []
    lastSolids = solids
  }
  const source = camera && car.active ? car : player
  motor.update({
    ...car, x: source.x, z: source.z, heading, time, dt: stepTime, metres: stepDistance,
    inside, tram, traffic, weather, radio, paused, horn, rival, camera
  })
  stepDistance = stepTime = 0
}
