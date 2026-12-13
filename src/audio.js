import { createMotor } from './motor.js'
import { prepareSamples } from './sound/graph.js'
import { prepareScore } from './sound/theme.js'

export function prepareAudio() {
  prepareSamples()
  prepareScore()
}

let ctx, motor, options = {}
let stepDistance = 0, stepTime = 0, streetcar
let traffic = [], lastSolids
let theme = null

export function setTheme(mode, seconds = 1.2) {
  theme = mode
  motor?.setTheme(mode, seconds)
}

export function radioNow() {
  return motor?.radioNow() ?? null
}

// Audio is optional. No context or playback exists before user input.
export function unlockAudio() {
  const Audio = window.AudioContext || window.webkitAudioContext
  if (!Audio) return
  if (ctx) {
    if (ctx.state === 'suspended' || ctx.state === 'interrupted') ctx.resume().catch(() => {})
    return
  }
  try {
    ctx = new Audio()
    motor = createMotor(ctx, ctx.destination)
    motor.setMix(options)
    if (theme) motor.setTheme(theme)
    ctx.resume().catch(() => {})
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) ctx.suspend().catch(() => {})
      else ctx.resume().catch(() => {})
    })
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
  const { inside, heading = car.heading, tram = streetcar, solids, horn } = listener
  if (solids !== lastSolids) {
    traffic = solids?.filter(box => box.traffic) ?? []
    lastSolids = solids
  }
  motor.update({
    ...car, x: player.x, z: player.z, heading, time, dt: stepTime, metres: stepDistance,
    inside, tram, traffic, weather, radio, paused, horn
  })
  stepDistance = stepTime = 0
}
