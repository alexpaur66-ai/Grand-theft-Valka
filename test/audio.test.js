import test from 'node:test'
import assert from 'node:assert/strict'
import { engineLoops } from '../src/sound/powertrain.js'
import { doppler, spatial } from '../src/sound/graph.js'
import { surface } from '../src/sound/foley.js'

// Buffer creation is the only browser operation required to measure the
// synthesized sources. The full graph test uses a real OfflineAudioContext.
const pcm = {
  createBuffer(channels, frames, rate) {
    const data = Array.from({ length: channels }, () => new Float32Array(frames))
    return { getChannelData: c => data[c], sampleRate: rate, duration: frames / rate }
  }
}

function amplitude(buffer, hz) {
  const data = buffer.getChannelData(0)
  const step = 2 * Math.PI * hz / buffer.sampleRate
  let real = 0, imaginary = 0
  for (let i = 0; i < data.length; i++) {
    real += data[i] * Math.cos(i * step)
    imaginary += data[i] * Math.sin(i * step)
  }
  return 2 * Math.hypot(real, imaginary) / data.length
}

test('the GT runs two combustion impulses per revolution with synchronized mechanical layers', () => {
  const { pipe, head } = engineLoops(pcm)
  assert.equal(pipe.duration, head.duration)
  const rotation = 2100 / 60
  const firing = rotation * 2
  assert.ok(Number.isInteger(pipe.duration * rotation / 2), 'Loop must contain full four-stroke cycles')
  assert.ok(amplitude(pipe, firing) > 10 * amplitude(pipe, firing - 8))
  assert.ok(amplitude(pipe, firing * 2) > .1)
  assert.ok(amplitude(head, rotation) > amplitude(pipe, rotation))
})

test('camera yaw moves passing sources between ears with a smooth centre', () => {
  const here = { x: 4.5, z: 0, heading: 0 }
  const left = spatial(here, 0, 0)
  assert.ok(left.bearing < -.7)
  const right = spatial({ ...here, heading: Math.PI }, 0, 0)
  assert.equal(left.bearing, -right.bearing)
  assert.equal(left.distance, right.distance)
  assert.equal(spatial(here, here.x, here.z).bearing, 0)
  assert.equal(spatial(here, here.x, -100).bearing, 0)
})

test('a rival pitches up on approach and down on departure, ignoring cuts and reset frames', () => {
  assert.ok(doppler(13, 12, .05) > 1.05)
  assert.ok(doppler(12, 13, .05) < .95)
  assert.equal(doppler(120, 12, .05), 1)
  assert.equal(doppler(12, 12, 0), 1)
  assert.equal(doppler(undefined, 4, .016), 1)
})

test('footstep materials follow the street, garden, paths, pavilion steps and stage', () => {
  assert.equal(surface({ x: 7, z: -35 }), 'stone')
  assert.equal(surface({ x: 140, z: 113 }), 'grass')
  assert.equal(surface({ x: 159, z: 95 }), 'gravel')
  assert.equal(surface({ x: 192, z: 130 }), 'gravel')
  assert.equal(surface({ x: 159, z: 138 }), 'stone')
  assert.equal(surface({ x: 159, z: 146 }), 'wood')
})
