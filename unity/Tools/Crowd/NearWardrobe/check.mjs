// Measures the near wardrobe against the current style-2 meshes using the
// crowd rig (src/citizens/rig.js, which Stride.cs follows). Writes
// report.json and, with --dump DIR, posed meshes for preview.py.
import { writeFileSync, mkdirSync, statSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { Matrix4, Vector3 } from 'three'
import { createRig, bind } from '../../../../src/citizens/rig.js'
import { umbrella } from '../../../../src/citizens/figure.js'
import { dress } from '../../../../src/citizens/profiles.js'
import { writePack } from '../../shared/pack.mjs'
import { wardrobe } from './source.mjs'
import { refine, skinOf, NEAR_STYLE, HANDS } from './near.mjs'

const args = process.argv.slice(2)
const dump = args.includes('--dump') ? args[args.indexOf('--dump') + 1] : null
const w = await wardrobe()
const outfit = w.outfits[NEAR_STYLE], p0 = dress({ ...outfit, style: NEAR_STYLE })
const near = w.resident(outfit, NEAR_STYLE, 3), far = w.resident(outfit, NEAR_STYLE, 2)
const nearNew = refine(near, NEAR_STYLE, 3, p0), farNew = refine(far, NEAR_STYLE, 2, p0)
const fails = []
const expect = (ok, what) => { if (!ok) fails.push(what) }
const r3 = x => Math.round(x * 1000) / 1000, mm = x => Math.round(x * 10000) / 10

// --- Encoding and skin weights -------------------------------------------
function validate(m) {
  let bad = 0
  for (let i = 0; i < m.positions.length / 3; i++) {
    const [a, b, wt] = skinOf(m, i)
    if (!(a >= 0 && a < 20 && b >= 0 && b < 20 && wt >= 0 && wt <= 1)) bad++
  }
  return bad
}
expect(validate(nearNew) === 0 && validate(farNew) === 0, 'skin data')
// Other styles are returned untouched.
expect(refine(near, 3, 3, p0) === near, 'other styles untouched')

// Hands and fingers keep identical vertices and triangles.
function handKey(m) {
  const out = []
  for (let t = 0; t < m.indices.length; t += 3) {
    const v = m.indices.slice(t, t + 3)
    if (!v.every(i => HANDS.has(skinOf(m, i)[0]))) continue
    out.push(v.map(i => [0, 1, 2].map(k => m.positions[3 * i + k].toFixed(6)).join(',')).join(';'))
  }
  return out.sort().join('|')
}
const handsSame = handKey(near) === handKey(nearNew)
expect(handsSame, 'hands unchanged')

// --- Seam normals: coincident vertices with the same joints --------------
function seams(m, from = 0) {
  const map = new Map(); let worst = 0, pairs = 0
  for (let i = 0; i < m.positions.length / 3; i++) {
    const key = [0, 1, 2].map(k => Math.round(m.positions[3 * i + k] * 1e5)).join(',') + ':' + skinOf(m, i).join(',')
    if (!map.has(key)) { map.set(key, i); continue }
    const j = map.get(key)
    if (i < from && j < from) continue
    const d = m.normals[3 * i] * m.normals[3 * j] + m.normals[3 * i + 1] * m.normals[3 * j + 1] + m.normals[3 * i + 2] * m.normals[3 * j + 2]
    pairs++; worst = Math.max(worst, Math.acos(Math.max(-1, Math.min(1, d))) * 180 / Math.PI)
  }
  return { pairs, worstDeg: Math.round(worst * 10) / 10 }
}
const seamOld = seams(near), seamNew = seams(nearNew, near.positions.length / 3)

// --- Posing ---------------------------------------------------------------
const rig = createRig(), M = bind.map(() => new Matrix4())
function pose(p, t) {
  const J = rig.solve(p, t, true)
  for (let j = 0; j < 20; j++) M[j].copy(J[j]).multiply(new Matrix4().makeTranslation(-bind[j][0], -bind[j][1], -bind[j][2]))
  return M
}
const v = new Vector3(), u = new Vector3()
function skinned(m, sel) {
  const out = []
  for (let i = 0; i < m.positions.length / 3; i++) {
    const [a, b, wt] = skinOf(m, i)
    if (sel && !sel(i, a, b, wt)) continue
    v.fromArray(m.positions, 3 * i).applyMatrix4(M[a]).multiplyScalar(1 - wt)
    u.fromArray(m.positions, 3 * i).applyMatrix4(M[b]).multiplyScalar(wt)
    out.push(v.x + u.x, v.y + u.y, v.z + u.z)
  }
  return out
}
const FEET = new Set([11, 17])
const shoeSel = m => (i, a, b, wt) => FEET.has(a) && (wt === 0 || FEET.has(b))
const hemSel = (i, a, b, wt) => (a === 9 || a === 15) && near.positions[3 * i + 1] < -.84
function minDist(A, B) {
  // Smallest distance from any point of A to B (brute force on small sets).
  let best = Infinity
  for (let i = 0; i < A.length; i += 3) for (let j = 0; j < B.length; j += 3) {
    const d = (A[i] - B[j]) ** 2 + (A[i + 1] - B[j + 1]) ** 2 + (A[i + 2] - B[j + 2]) ** 2
    if (d < best) best = d
  }
  return Math.sqrt(best)
}
function hemGap(hem, shoe) {
  // Largest distance from a trouser hem vertex to the nearest shoe vertex:
  // how far the hem can float above the shoe through the cycle.
  let worst = 0
  for (let i = 0; i < hem.length; i += 3) {
    let best = Infinity
    for (let j = 0; j < shoe.length; j += 3) best = Math.min(best, (hem[i] - shoe[j]) ** 2 + (hem[i + 1] - shoe[j + 1]) ** 2 + (hem[i + 2] - shoe[j + 2]) ** 2)
    worst = Math.max(worst, Math.sqrt(best))
  }
  return worst
}
const minY = a => { let m = Infinity; for (let i = 1; i < a.length; i += 3) m = Math.min(m, a[i]); return m }

function cycle(label, make, steps) {
  const res = { label, frames: steps, soleOld: [Infinity, -Infinity], soleNew: [Infinity, -Infinity], soleDeltaMax: 0, hemGapOld: 0, hemGapNew: 0 }
  for (let k = 0; k < steps; k++) {
    const p = make(k / steps)
    pose(p, k * .05)
    const so = skinned(near, shoeSel(near)), sn = skinned(nearNew, shoeSel(nearNew)), hem = skinned(near, hemSel)
    const yo = minY(so) - p.y, yn = minY(sn) - p.y
    res.soleOld = [Math.min(res.soleOld[0], yo), Math.max(res.soleOld[1], yo)]
    res.soleNew = [Math.min(res.soleNew[0], yn), Math.max(res.soleNew[1], yn)]
    res.soleDeltaMax = Math.max(res.soleDeltaMax, Math.abs(yn - yo))
    res.hemGapOld = Math.max(res.hemGapOld, hemGap(hem, so))
    res.hemGapNew = Math.max(res.hemGapNew, hemGap(hem, sn))
  }
  for (const k of ['soleOld', 'soleNew']) res[k] = res[k].map(mm)
  for (const k of ['soleDeltaMax', 'hemGapOld', 'hemGapNew']) res[k] = mm(res[k])
  return res
}
const base = { ...p0, x: 0, y: 0, z: 0, heading: 0, size: 1 }
const walk = cycle('walk, 48 phases of one stride cycle', b => ({ ...base, path: true, beat: b }), 48)
const seat = cycle('seated (bench seat 0.45 m)', () => ({ ...base, action: 'sit', seat: .45 }), 8)
expect(walk.soleDeltaMax <= 6, 'walk sole height within 6 mm of the old shoe')

// --- Collar and lapels against the head; cuffs and umbrella ---------------
const start = near.positions.length / 3
const added = (i) => i >= start
const collarSel = (i, a) => added(i) && a === 0
const cuffSel = (i, a) => added(i) && (a === 7 || a === 13)
const headSel = (i, a, b, wt) => (a === 1 || a === 3) && wt === 0
let chinNew = Infinity
for (let k = 0; k < 24; k++) {
  pose({ ...base, path: true, beat: k / 24 }, k * .37)
  const head = skinned(nearNew, headSel)
  chinNew = Math.min(chinNew, minDist(skinned(nearNew, collarSel), head))
}
const brolly = umbrella(3), bp = brolly.attributes.position, bc = brolly.attributes.cut
const umb = { lanes: {} }
for (const lane of [0, -1]) {
  let cuff = Infinity, lapel = Infinity
  for (let k = 0; k < 12; k++) {
    pose({ ...base, path: true, beat: k / 12, umbrella: true, lane }, k * .41)
    const pts = []
    for (let i = 0; i < bp.count; i++) {
      v.set(bp.getX(i), bp.getY(i), bp.getZ(i))
      const j = bc.getX(i)
      if (v.y > .6 + bind[j][1]) continue // canopy is far above; test shaft and handle
      v.applyMatrix4(M[j]); pts.push(v.x, v.y, v.z)
    }
    cuff = Math.min(cuff, minDist(skinned(nearNew, cuffSel), pts))
    lapel = Math.min(lapel, minDist(skinned(nearNew, collarSel), pts))
  }
  umb.lanes[lane ? 'left hand' : 'right hand'] = { cuffToUmbrellaMm: mm(cuff), collarToUmbrellaMm: mm(lapel) }
}

// --- Far switch: silhouette at the shoulder ------------------------------
function shoulderLine(m) {
  let top = -Infinity, width = 0
  for (let i = 0; i < m.positions.length / 3; i++) {
    const x = m.positions[3 * i], y = m.positions[3 * i + 1]
    if (Math.abs(Math.abs(x) - .17) < .01 && y < .6) top = Math.max(top, y)
    if (y > .38 && y < .47) width = Math.max(width, Math.abs(x))
  }
  return { topAt17cm: r3(top), halfWidth: r3(width) }
}
const switchOld = { near: shoulderLine(near), far: shoulderLine(far) }
const switchNew = { near: shoulderLine(nearNew), far: shoulderLine(farNew) }

// --- Cost -------------------------------------------------------------------
const dir = join(tmpdir(), 'nearwardrobe-pack'); mkdirSync(dir, { recursive: true })
const size = m => { const f = join(dir, 'm.bytes'); writePack(f, [m]); return statSync(f).size }
const tris = m => m.indices.length / 3, verts = m => m.positions.length / 3
const report = {
  style: NEAR_STYLE, generator: 'unity/Tools/Crowd/NearWardrobe/near.mjs',
  triangles: { nearOld: tris(near), nearNew: tris(nearNew), farOld: tris(far), farNew: tris(farNew) },
  vertices: { nearOld: verts(near), nearNew: verts(nearNew) },
  packBytes: { nearOld: size(near), nearNew: size(nearNew), farOld: size(far), farNew: size(farNew) },
  gpuBytesNearNew: verts(nearNew) * (12 + 12 + 8 + 4) + tris(nearNew) * 12,
  handsUnchanged: handsSame,
  seamNormals: { existingMesh: seamOld, newPieces: seamNew },
  walk, seat,
  collarToHeadMm: mm(chinNew),
  umbrella: umb,
  farSwitch: { before: switchOld, after: switchNew },
  fails
}
writeFileSync(new URL('report.json', import.meta.url), JSON.stringify(report, null, 1) + '\n')
console.log(JSON.stringify(report, null, 1))
if (dump) {
  mkdirSync(dump, { recursive: true })
  pose({ ...base, path: true, beat: .18 }, 1.3)
  for (const [name, m] of [['old', near], ['new', nearNew]]) {
    writeFileSync(join(dump, name + '.json'), JSON.stringify({ positions: skinned(m).map(x => Math.round(x * 1e5) / 1e5), colors: m.colors, indices: m.indices }))
  }
}
process.exit(fails.length ? 1 : 0)
