import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import test from 'node:test'
import {BEVEL, FRONT, HINGE, MAX_OPEN, REAR, SEAM, area, components, divide, edgeY, intrusion,
  regions, swing} from './doors.mjs'

const here = new URL('.', import.meta.url)
const flat = text => text.replace(/\s+/g, '')
const source = flat(readFileSync(new URL('../../../src/coupe.js', here), 'utf8'))
const copy = readFileSync(new URL('doors.mjs', here), 'utf8')
const {lower, window: glass} = regions()
const zones = [...lower, glass]
const vertex = p => ({p, n: [1, 0, 0], uv: [p[2], p[1]], c: [255, 135, 14, 255]})
const inside = (p, s, zone) => zone.every(({a, b}) => a[0] * s * p[0] + a[1] * p[1] + a[2] * p[2] + b <= 1e-9)

test('door outline uses the coachwork profiles from src/coupe.js', () => {
  for (const name of ['belt', 'haunch', 'waist', 'ledge', 'edgeY', 'roofWidth', 'roofHeight']) {
    const line = copy.match(new RegExp(`const ${name} = (.*)`))
    assert.ok(line, name)
    assert.ok(source.includes(`const${name}=${flat(line[1])}`), `${name} differs from src/coupe.js`)
  }
  assert.ok(source.includes(`constseam=${flat(JSON.stringify(SEAM)).replace(/0\./g, '.')}`), 'Shut line moved')
  assert.ok(source.includes('constfront=t=>lower(t)+.064') && source.includes('constpillar=t=>lerp(.565,.292,t)'))
})

test('the window cut stays on the drawn frame', () => {
  assert.ok(regions().windowDeviation < .002)
  assert.equal(HINGE.z, -.881)
})

test('cuts keep every triangle and its winding', () => {
  let seed = 7
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  for (let k = 0; k < 400; k++) {
    const s = k % 2 ? 1 : -1
    const c = [s * (.8 + .05 * random()), .2 + .9 * random(), -1 + 1.8 * random()]
    const poly = [0, 1, 2].map(() => vertex(c.map((v, i) => v + (i ? .12 : .01) * (random() - .5))))
    const {door, body} = divide(poly, s, zones)
    const total = [...door, ...body].reduce((sum, piece) => sum + area(piece), 0)
    assert.ok(Math.abs(total - area(poly)) < 1e-12, 'area')
    for (const piece of door) {
      const mid = [0, 1, 2].map(i => piece.reduce((t, v) => t + v.p[i], 0) / piece.length)
      assert.ok(zones.some(zone => inside(mid, s, zone)), 'door piece outside the door')
    }
    for (const piece of body) {
      const mid = [0, 1, 2].map(i => piece.reduce((t, v) => t + v.p[i], 0) / piece.length)
      if (door.length) assert.ok(!zones.some(zone => inside(mid, s, zone)), 'body piece inside the door')
    }
  }
})

test('whole triangles stay whole', () => {
  const mid = [vertex([.83, .5, -.2]), vertex([.83, .52, -.1]), vertex([.83, .55, -.2])]
  assert.deepEqual(divide(mid, 1, zones), {door: [mid], body: []})
  const sill = [vertex([.8, .18, -.6]), vertex([.8, .19, .6]), vertex([.8, .2, -.6])]
  assert.deepEqual(divide(sill, 1, zones), {door: [], body: [sill]})
  // Crossing the rear shut line: cut once, with colours interpolated.
  const across = [vertex([.83, .5, .5]), vertex([.83, .5, .64]), vertex([.83, .56, .5])]
  const {door, body} = divide(across, 1, zones)
  assert.ok(door.length === 1 && body.length >= 1)
  assert.ok(door[0].every(v => v.p[2] <= REAR + 1e-9 && v.c[1] === 135))
})

test('primitives inside a door move as one piece', () => {
  // Door card face at 0.704 m and the tub at 0.6905 m (src/coupe.js interior).
  const card = [[.704, .4, 0], [.752, .4, 0], [.704, .7, .2], [.752, .7, .2]]
  const tub = [[-.6905, .35, 0], [.6905, .35, 0], [.6905, .69, .2]]
  const shell = [[.8, .4, 0], [.82, .5, 0], [.81, .4, .1], [0, 1.2, 0]]
  const points = [...card, ...tub, ...shell]
  const sides = components(points, [[0, 1, 2], [1, 3, 2], [4, 5, 6], [7, 8, 9], [9, 8, 10]])
  assert.deepEqual(sides, [1, 1, 0, 1, 0])
  // Unindexed rounded trim joins through coincident corners.
  const loose = [[.7, .4, 0], [.75, .4, 0], [.7, .5, 0], [.7, .5, 0], [.75, .4, 0], [.59, .5, 0]]
  assert.deepEqual(components(loose, [[0, 1, 2], [3, 4, 5]]), [0, 0])
})

test('doors hinge at the A-pillar and swing their trailing edge outward', () => {
  const tail = [.8, .5, REAR]
  assert.ok(swing(tail, 1, 0).every((v, i) => Math.abs(v - tail[i]) < 1e-12))
  assert.deepEqual(swing([HINGE.x, .6, HINGE.z], 1, 40).map(v => +v.toFixed(12)), [HINGE.x, .6, HINGE.z])
  for (let a = 5; a <= MAX_OPEN; a += 5) {
    const [x, , z] = swing(tail, 1, a), [lx, , lz] = swing([-tail[0], tail[1], tail[2]], -1, a)
    assert.ok(x > tail[0] && Math.abs(lx + x) < 1e-12 && Math.abs(lz - z) < 1e-12)
  }
})

test('the bevelled inner door clears the quarter panel', () => {
  const y = .5, depth = HINGE.x - .704
  const worst = z => Math.max(...Array.from({length: MAX_OPEN}, (_, a) => intrusion(swing([.704, y, z], 1, a + 1), 1)))
  // A card cut square at the shut line would pass through the quarter skin.
  assert.ok(worst(REAR) > .01)
  assert.ok(worst(REAR - BEVEL * depth) <= 0)
  assert.equal(intrusion([.75, y, 0], 1), -Infinity)
  assert.ok(intrusion([.75, edgeY(FRONT - .1) - .05, FRONT - .1], 1) > 0)
})
