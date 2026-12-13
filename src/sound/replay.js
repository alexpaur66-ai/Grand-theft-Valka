import { doppler, fade, filter, gain, glide, pan, spatial, unit } from './graph.js'

// Powertrain and tires keep their position on the road. Only the
// listener moves to the crane or the roadside microphone in a replay.
// An ordinary drive stays on the original, unfiltered stereo path.
export function replayMix(ctx, output) {
  const direct = gain(ctx, output, 1)
  const feed = gain(ctx, direct, 1)
  let level, speaker, external, distanceFilter, previous

  function listen(car, t) {
    const camera = car.camera
    if (!camera || !Number.isFinite(camera.x) || !Number.isFinite(camera.z)) {
      if (previous) {
        fade(external.gain, 0, t, .064)
        fade(direct.gain, 1, t, .064)
        previous = null
      }
      return car
    }
    if (!speaker) {
      speaker = pan(ctx, output)
      external = gain(ctx, speaker)
      level = gain(ctx, external)
      distanceFilter = filter(ctx, feed, 'lowpass', 12000, -2)
      distanceFilter.connect(level)
    }
    if (!previous) {
      fade(direct.gain, 0, t, .029)
      fade(external.gain, 1, t, .029)
    }
    const { x, z, y = .75, heading = car.heading ?? 0 } = camera
    const altitude = Math.abs(y - .75)
    const cameraCut = !previous || car.dt > .32 ||
      Math.hypot(x-previous.x, z-previous.z, y-previous.y) > Math.max(3.5, 56*car.dt) ||
      Math.cos(heading-previous.heading) < -.14
    const listener = { ...car, x, z, heading, altitude, cameraCut, inside: false }
    const { distance, bearing } = spatial(listener, car.x, car.z, 2.71)
    const amount = unit((124 - distance) / 54) / (1 + (distance / 15.7) ** 1.46)
    const pitch = cameraCut ? 1 : doppler(previous.distance, distance, car.dt)
    glide(speaker.pan, bearing, t, cameraCut ? .012 : .03, .002)
    glide(level.gain, amount, t, cameraCut ? .016 : .039, .0008)
    glide(distanceFilter.frequency, 1300 + 10700 * Math.sqrt(amount), t, .047, 24)
    previous = { x, y, z, heading, distance }
    listener.sourcePitch = pitch
    return listener
  }
  return { feed, listen }
}
