import { createMotor } from './motor.js'
import { radioTracks } from './radio.js'
import { prepareSamples } from './sound/graph.js'
import { prepareScore, score } from './sound/theme.js'

export function prepareAudio() {
  prepareSamples()
  prepareScore()
}

let ctx, motor, options = {}
let stepDistance = 0, stepTime = 0, streetcar
let traffic = [], lastSolids
let theme = null, screeningPaused = false, inWorkshop = false
let playerTimer, displayInterrupted = false

// Decode while the player is walking to the projector. This has no voice,
// never creates an audio context, and shares the title and radio recording.
export function prepareScreening() {
  if (!ctx || ctx.state === 'closed' || options.sound === false ||
      options.musicVolume === 0 || options.masterVolume === 0) return
  return score(ctx).ready
}

// Suspend the audio clock as a whole so the score, fan, slide changes and
// their envelopes stay aligned. A tab becoming visible does not cancel
// a pause the viewer requested. Queue resume even if suspension is pending.
function syncClock() {
  if (!ctx || ctx.state === 'closed') return
  const stop = document.hidden || screeningPaused || displayInterrupted
  const operation = stop ? ctx.suspend() : ctx.resume()
  operation.catch(() => {})
}

export function pauseScreening(paused) {
  if (screeningPaused === !!paused) return
  screeningPaused = !!paused
  syncClock()
}

export function interruptAudio(stopped) {
  displayInterrupted = stopped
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

export function radioListening() {
  return motor?.radioListening() ?? null
}

export function setListening(on) {
  const active = motor?.setListening(on) ?? false
  // The game clock is stopped on this panel. Keep the bar scheduler
  // supplied between UI frames, even when the panel isn't animating.
  if (active && !playerTimer) {
    playerTimer = setInterval(() => {
      if (!radioListening()) setListening(false)
    }, 200)
  } else if (!active && playerTimer) {
    clearInterval(playerTimer)
    playerTimer = null
  }
  return active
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
    motor.setMix(options, ctx.currentTime, true)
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
  const { inside, heading = car.heading, tram = streetcar, solids, horn, rival, camera, raceDay } = listener
  if (solids !== lastSolids) {
    traffic = solids?.filter(box => box.traffic) ?? []
    lastSolids = solids
  }
  const source = camera && car.active ? car : player
  motor.update({
    ...car, x: source.x, z: source.z, heading, time, dt: stepTime, metres: stepDistance,
    inside, tram, traffic, weather, radio, paused, horn, rival, camera, raceDay
  })
  stepDistance = stepTime = 0
}
