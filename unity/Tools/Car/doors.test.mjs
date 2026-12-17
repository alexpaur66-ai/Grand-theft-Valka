import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import test from 'node:test'
import {gunzipSync} from 'node:zlib'
import {Ray, Vector3} from 'three'
import {BEVEL, FRONT, HINGE, MAX_OPEN, REAR, SEAM, area, components, divide, edgeY, intrusion,
  regions, swing, triangleSide} from './doors.mjs'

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

test('joined source primitives assign triangles to the outboard side', () => {
  // Door card face at 0.704 m and floor at 0.6905 m (src/coupe.js interior).
  const card = [[.704, .4, 0], [.752, .4, 0], [.704, .7, .2], [.752, .7, .2]]
  const tub = [[-.6905, .35, 0], [.6905, .35, 0], [.6905, .69, .2]]
  const shell = [[.8, .4, 0], [.82, .5, 0], [.81, .4, .1], [0, 1.2, 0]]
  const sides = (points, faces) => components(points, faces).map(
    (bounds, i) => triangleSide(faces[i].map(index => vertex(points[index])), bounds))
  assert.deepEqual(sides([...card, ...tub, ...shell],
    [[0, 1, 2], [1, 3, 2], [4, 5, 6], [7, 8, 9], [9, 8, 10]]), [1, 1, 0, 1, 0])
  // Unindexed rounded trim joins through coincident corners.
  const loose = [[.7, .4, 0], [.75, .4, 0], [.7, .5, 0], [.7, .5, 0], [.75, .4, 0], [.59, .5, 0]]
  assert.deepEqual(sides(loose, [[0, 1, 2], [3, 4, 5]]), [0, 0])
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

function bakedDoorTrim() {
  const pack = gunzipSync(readFileSync(new URL(
    '../../Assets/PragueDrive/Resources/Car/Vltava.bytes', here)))
  assert.equal(pack.toString('ascii', 0, 4), 'PD01')
  let offset = 8 + pack.readUInt32LE(4)
  const {batches} = JSON.parse(pack.toString('utf8', 8, offset))
  const meshes = {}
  for (const {part, name, nv, ni, hasUV, hasColor} of batches) {
    const vertexOffset = offset
    const indexOffset = offset + nv * (24 + 8 * hasUV + 4 * hasColor)
    offset = indexOffset + ni * 4
    if (!['body', 'doorL', 'doorR'].includes(part) || !['chrome', 'trim'].includes(name)) continue
    const points = Array.from({length: nv}, (_, i) => new Vector3(
      pack.readFloatLE(vertexOffset + i * 12), pack.readFloatLE(vertexOffset + i * 12 + 4),
      pack.readFloatLE(vertexOffset + i * 12 + 8)))
    const triangles = Array.from({length: ni / 3}, (_, i) => [0, 1, 2].map(
      corner => points[pack.readUInt32LE(indexOffset + i * 12 + corner * 4)]))
    meshes[`${part}/${name}`] = {points, triangles}
  }
  assert.equal(offset, pack.length)
  return meshes
}

test('the baked car carries both complete mirrors on the doors', () => {
  const mesh = bakedDoorTrim()
  for (const [part, side] of [['doorL', -1], ['doorR', 1]]) {
    const mirrorHead = ({x, y, z}) => side * x > .92 && y > .84 && y < .97 && z > .55 && z < .75
    for (const material of ['chrome', 'trim']) {
      assert.equal(mesh[`body/${material}`].points.some(mirrorHead), false, part + ' fixed mirror piece')
      const pivot = new Vector3(side * HINGE.x, 0, -HINGE.z)
      assert.ok(mesh[`${part}/${material}`].points.some(
        p => mirrorHead(p.clone().add(pivot))), part + ' missing mirror piece')
    }
  }
})

test('the baked doorways open onto footwells, seat cushions and sills', () => {
  const {triangles} = bakedDoorTrim()['body/trim']
  function nearest(origin, direction) {
    const ray = new Ray(new Vector3(...origin), new Vector3(...direction))
    const hit = new Vector3()
    let distance = Infinity
    for (const [a, b, c] of triangles) {
      if (ray.intersectTriangle(a, b, c, false, hit)) distance = Math.min(distance, hit.distanceTo(ray.origin))
    }
    return distance
  }
  for (const side of [-1, 1]) {
    assert.ok(nearest([side * .74, .53, .35], [-side, 0, 0]) > .12, 'side blocks footwell')
    const cushion = nearest([side * .74, .55, -.10], [-side, 0, 0])
    assert.ok(cushion > .11 && cushion < .20, 'seat cushion missing')
    const sill = nearest([side * .75, .45, .10], [0, -1, 0])
    assert.ok(sill > .10 && sill < .18, 'footwell does not meet the sill')
  }
})
