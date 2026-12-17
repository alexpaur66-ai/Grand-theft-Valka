// Near wardrobe: one higher-detail clothing variation for crowd style 2
// (wavy hair, shirt and tie, tailored jacket, no bag). It refines the mesh
// that wardrobe.mjs already builds for that style. Every new piece is
// original Tailor geometry on the existing 20-joint rig; nothing is
// imported. Other styles pass through untouched.
//
//  * Natural shoulder: a smooth displacement field lowers and rounds the
//    padded shoulder line by up to 13 mm. It is applied to both detail
//    levels so the near/far switch does not pop.
//  * Collar: a jacket collar that rolls over the back and sides of the
//    shirt collar and meets the jacket's existing lapels, lifted off the
//    jacket's own front surface where it crosses it.
//  * Cuffs: a stitched sleeve hem, a buttoned shirt cuff showing about
//    8 mm, and four working-style sleeve buttons instead of two.
//  * Shoes: a derby with separate heel stack, welt, toe-cap seam, open
//    lacing facings and tongue replaces the plain shoe.
import { Color, Vector3 } from 'three'
import { Tailor, coat, leather, wool, grain } from '../../../../src/citizens/tailor.js'
import { bind } from '../../../../src/citizens/rig.js'

const { PI, sin, cos, abs, max, min, exp, sqrt } = Math
export const NEAR_STYLE = 2
const linen = 0xe7d9bb, sole = 0x251d1a, welt = 0x3a2a20
const FOOT = [11, 17], FOREARM = [7, 13], HANDS = new Set([8, 14, 18, 19, 21, 22])
const smooth = (a, b, x) => { const t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }
const bell = (d, s) => exp(-(d * d) / (s * s))

// Decoded skin of one encoded vertex (see wardrobe.mjs: integer UV parts
// carry the joints, the alpha byte the second weight).
export function skinOf(mesh, i) {
  const u = mesh.uvs[2 * i], v = mesh.uvs[2 * i + 1]
  return [Math.floor(u), Math.floor(v), mesh.colors[4 * i + 3] / 255]
}

// Natural shoulder displacement in bind space (metres, +Y up, +Z forward).
export function shoulder([x, y, z]) {
  const ax = abs(x), s = x < 0 ? -1 : 1
  const band = bell(y - .462, .042) * smooth(.105, .205, ax)
  const dy = -.013 * band
  const dx = -s * .005 * bell(y - .45, .05) * smooth(.16, .23, ax)
  return [x + dx, y + dy, z]
}

function deform(mesh) {
  const p = mesh.positions, n = mesh.normals, h = 1e-4
  const q = [0, 0, 0], col = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
  for (let i = 0; i < p.length; i += 3) {
    const a = [p[i], p[i + 1], p[i + 2]]
    if (a[1] < .33 || a[1] > .6 || abs(a[0]) < .09) continue
    const b = shoulder(a)
    // Normals transform with the inverse transpose of the field's Jacobian.
    for (let k = 0; k < 3; k++) {
      const e = a.slice(); e[k] += h
      const f = shoulder(e)
      for (let r = 0; r < 3; r++) col[k][r] = (f[r] - b[r]) / h
    }
    const J = [[col[0][0], col[1][0], col[2][0]], [col[0][1], col[1][1], col[2][1]], [col[0][2], col[1][2], col[2][2]]]
    const c = (r, s) => J[(r + 1) % 3][(s + 1) % 3] * J[(r + 2) % 3][(s + 2) % 3] - J[(r + 1) % 3][(s + 2) % 3] * J[(r + 2) % 3][(s + 1) % 3]
    // Cofactor matrix is proportional to the inverse transpose.
    for (let r = 0; r < 3; r++) q[r] = c(r, 0) * n[i] + c(r, 1) * n[i + 1] + c(r, 2) * n[i + 2]
    const l = Math.hypot(...q) || 1
    p[i] = b[0]; p[i + 1] = b[1]; p[i + 2] = b[2]
    n[i] = q[0] / l; n[i + 1] = q[1] / l; n[i + 2] = q[2] / l
  }
}

// Outermost front surface of the rigid torso (joint 0), sampled by
// rasterising its triangles onto the XY plane.
function frontSurface(mesh) {
  const cell = .004, x0 = -.24, y0 = .18, nx = 121, ny = 100
  const zmap = new Float32Array(nx * ny).fill(-1)
  const P = mesh.positions, I = mesh.indices
  for (let t = 0; t < I.length; t += 3) {
    const v = [I[t], I[t + 1], I[t + 2]]
    if (v.some(i => skinOf(mesh, i)[0] !== 0 || skinOf(mesh, i)[2] > 0 || P[3 * i + 2] < 0)) continue
    const [a, b, c] = v.map(i => [P[3 * i], P[3 * i + 1], P[3 * i + 2]])
    const minx = Math.floor((min(a[0], b[0], c[0]) - x0) / cell), maxx = Math.ceil((max(a[0], b[0], c[0]) - x0) / cell)
    const miny = Math.floor((min(a[1], b[1], c[1]) - y0) / cell), maxy = Math.ceil((max(a[1], b[1], c[1]) - y0) / cell)
    const d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if (abs(d) < 1e-12) continue
    for (let gy = max(0, miny); gy <= min(ny - 1, maxy); gy++) for (let gx = max(0, minx); gx <= min(nx - 1, maxx); gx++) {
      const x = x0 + gx * cell, y = y0 + gy * cell
      const l1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
      const l2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d, l3 = 1 - l1 - l2
      if (l1 < -1e-6 || l2 < -1e-6 || l3 < -1e-6) continue
      const z = l1 * a[2] + l2 * b[2] + l3 * c[2]
      if (z > zmap[gy * nx + gx]) zmap[gy * nx + gx] = z
    }
  }
  return (x, y) => {
    const fx = (x - x0) / cell, fy = (y - y0) / cell
    const ix = min(nx - 2, max(0, Math.floor(fx))), iy = min(ny - 2, max(0, Math.floor(fy)))
    let best = -1
    for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) best = max(best, zmap[(iy + dy) * nx + ix + dx])
    return best
  }
}

function collar(g, surf, fitted) {
  const A = .72, n = fitted ? 20 : 26
  const at = (u, t) => {
    const a = A + u * (2 * PI - 2 * A)
    const spread = fitted ? .130 : .150
    const w = spread + (.086 - spread) * t, d = .083 + (.088 - .083) * t, y = .490 + (.523 - .490) * t
    const zo = -.006 + .004 * t
    let x = w * sin(a), z = zo + d * cos(a)
    if (z > 0) z = max(z, surf(x, y) + .004)
    return [x, y + .004 * cos(a) * (1 - t), z, .93 + .07 * t]
  }
  g.panel(0, coat, n, fitted ? 3 : 4, (u, t) => at(u, t), { tile: wool })
  g.cord(0, coat, Array.from({ length: n + 1 }, (_, i) => at(i / n, 0).slice(0, 3)), .0021, 4, { gain: .8 })
  if (!fitted)
    g.cord(0, coat, Array.from({ length: n + 1 }, (_, i) => at(i / n, 1).slice(0, 3)), .0024, 4, { gain: .9 })
}

function cuffs(g) {
  // Forearm joints, elbow-local. The sleeve hem ends at -0.243.
  for (const [k, j] of FOREARM.entries()) {
    const s = 2 * k - 1
    g.loft(j, linen, [
      [-.2545, .0355, .0395, 0, .62], [-.2535, .0398, .0438, 0, .9],
      [-.2505, .0412, .0452, 0, 1.06], [-.2395, .0414, .0455, 0, 1.02], [-.2375, .0400, .0441, 0, .8]
    ], 16, { tile: wool, cap: false })
    g.oval(j, 0xf3eee2, s * .0405, -.247, .009, .0012, .0042, .0042, 7, 4)
    // Turned facing at the sleeve hem and its stitch line.
    g.loft(j, coat, [[-.2442, .0437, .0487, 0, .66], [-.2420, .0446, .0496, 0, .92], [-.2385, .0446, .0496, 0, 1]], 16, { tile: wool, cap: false, gain: .95 })
    g.cord(j, coat, Array.from({ length: 17 }, (_, i) => { const a = 2 * PI * i / 16; return [.0449 * sin(a), -.2325, .0499 * cos(a)] }), .0005, 3, { gain: .72 })
    for (const y of [-.229, -.17]) g.oval(j, leather, s * .047, y, -.007, .0037, .0069, .0069, 7, 5)
  }
}

function foldedTrim(g, surf) {
  // A linen square sits just above the existing chest welt, with two folds.
  const points = [[.064, .010], [.077, .021], [.093, .015], [.106, .021], [.115, .014]]
  g.panel(0, 0xeee3ca, points.length - 1, 1, (u, v, i) => {
    const [x, rise] = points[i], base = .345 + .055 * (x - .064)
    const y = base + v * rise
    return [x, y, surf(x, y) + .002 + .0015 * (i % 2), i % 2 ? 1 : .84]
  }, { tile: wool })
  for (const [k, j] of FOREARM.entries()) {
    const s = 2 * k - 1
    g.loft(j, linen, [
      [-.257, .031, .035, 0, .68], [-.2555, .038, .041, 0, .94],
      [-.253, .040, .044, 0, 1.04], [-.241, .040, .044, 0, .96]
    ], 14, { tile: wool, cap: false })
    g.oval(j, leather, s * .047, -.226, -.007, .0034, .0058, .0058, 6, 4)
  }
}

function derby(g, s, j, fitted) {
  const sides = fitted ? 18 : 24
  const weltSegments = fitted ? 20 : 32
  // Ankle-local. Ground at y = -0.086, toe toward +Z.
  const outline = (a, w, d, z) => {
    // Rounded, slightly asymmetric last with a narrow waist on the inside.
    const x = w * sin(a), zz = z + d * cos(a)
    const waist = .16 * bell(zz - .005, .035) * (s * sin(a) < 0 ? 1 : .45)
    return [x * (1 - waist), zz]
  }
  const ring = (y, w, d, z, c) => [y, w, d, z, c]
  // Sole and heel stack.
  g.panel(j, sole, sides, 3, (u, v, _, i) => {
    const [y, w, d, z, c] = [ring(-.086, .0455, .116, .050, .5), ring(-.0815, .0490, .1230, .052, .62), ring(-.0745, .0500, .1300, .052, .66), ring(-.0725, .0496, .1295, .052, .7)][i]
    const [x, zz] = outline(2 * PI * (u - .5), w, d, z)
    return [x, y, zz, c]
  }, { wrap: true, cap: true })
  g.loft(j, 0x3b2a22, [[-.086, .036, .026, -.040, .55], [-.0845, .0385, .0275, -.040, .7], [-.071, .0395, .029, -.041, .72]], fitted ? 10 : 14, { tile: grain })
  // Welt with a stitched top.
  const weltPath = Array.from({ length: weltSegments + 1 }, (_, i) => { const [x, z] = outline(2 * PI * (i / weltSegments - .5), .0502, .1318, .052); return [x, -.0716, z] })
  g.cord(j, welt, weltPath, .0022, fitted ? 3 : 4, { gain: 1.1 })
  // Upper: a shallow chisel toe that rises to the instep and the collar.
  const rows = [[-.0725, .0488, .1295, .052, .86], [-.0640, .0530, .1300, .053, 1], [-.0500, .0545, .1240, .050, 1],
    [-.0380, .0550, .1150, .046, .98], [-.0270, .0552, .1040, .040, .96], [-.0120, .0525, .0820, .022, .92],
    [.0050, .0515, .0720, .008, .9], [.0190, .0520, .0680, .001, .88], [.0450, .0505, .0600, -.003, .84], [.0530, .0490, .0570, -.004, .72]]
  g.panel(j, leather, sides, rows.length - 1, (u, v, _, i) => {
    const [y, w, d, z, c] = rows[i], a = 2 * PI * (u - .5)
    let [x, zz] = outline(a, w, d, z)
    let yy = y
    // Flatten the top of the toe into a gentle chisel.
    if (zz > .12 && y > -.06) yy -= .006 * smooth(.12, .18, zz)
    return [x, yy, zz, c]
  }, { wrap: true, tile: grain })
  // Toe-cap seam across the vamp.
  g.cord(j, leather, Array.from({ length: 13 }, (_, i) => {
    const a = -1.15 + i * 2.3 / 12, w = .0546, d = .118
    const [x, z] = outline(a, w, d, .050)
    return [x, -.046 + .012 * cos(a), z + .0015]
  }), .0011, 3, { gain: .72 })
  // Front of the upper at height y and offset x (ankle-local).
  const front = (x, y) => {
    let i = 1
    while (i < rows.length - 1 && rows[i][0] < y) i++
    const r0 = rows[i - 1], r1 = rows[i], t = min(1, max(0, (y - r0[0]) / (r1[0] - r0[0])))
    const w = r0[1] + (r1[1] - r0[1]) * t, d = r0[2] + (r1[2] - r0[2]) * t, z = r0[3] + (r1[3] - r0[3]) * t
    return z + d * sqrt(max(0, 1 - (x / w) ** 2))
  }
  // Derby facings (quarters stitched on top of the vamp), tongue and laces,
  // over the instep from y -0.024 to +0.006.
  const lo = -.024, hi = .006
  g.panel(j, leather, 2, 4, (u, v) => {
    const x = (u - .5) * .022, y = lo - .006 + (hi - lo + .016) * v
    return [x, y, front(x, y) + .0012, .78]
  }, { tile: grain })
  for (const side of [-1, 1]) {
    g.panel(j, leather, 3, 5, (u, v) => {
      const x = side * (.006 + .018 * u), y = lo + (hi - lo) * v + .002 * u
      return [x, y, front(x, y) + .0032 - .0016 * u, .94 - .1 * u]
    }, { tile: grain, flip: side > 0 })
    g.cord(j, leather, Array.from({ length: 6 }, (_, i) => { const y = lo + (hi - lo) * i / 5, x = side * .0245; return [x, y, front(x, y) + .0022] }), .0011, 3, { gain: .8 })
  }
  for (let i = 0; i < 4; i++) {
    const y = lo + .002 + (hi - lo - .004) * i / 3
    g.cord(j, 0x2a201b, [[-.016, y, front(-.016, y) + .0045], [0, y + .0012, front(0, y) + .0055], [.016, y, front(.016, y) + .0045]], .0015, 4)
    if (!fitted)
      for (const side of [-1, 1]) g.oval(j, 0x8c7a5c, side * .016, y, front(side * .016, y) + .0038, .0022, .0022, .0011, 6, 3)
  }
}

function encode(g, p, out) {
  const a = g.attributes, shade = new Color()
  const base = out.positions.length / 3
  for (let i = 0; i < a.position.count; i++) {
    const bone = a.cut.getX(i), other = a.cut.getY(i), weight = a.cut.getZ(i), dye = a.cut.getW(i)
    shade.fromBufferAttribute(a.color, i).multiply(p.colors[dye]).convertLinearToSRGB()
    out.positions.push(a.position.getX(i), a.position.getY(i), a.position.getZ(i))
    let nx = a.normal.getX(i), ny = a.normal.getY(i), nz = a.normal.getZ(i)
    if (nx * nx + ny * ny + nz * nz < 1e-8) [nx, ny, nz] = [0, 1, 0]
    out.normals.push(nx, ny, nz)
    out.uvs.push(a.uv.getX(i) + bone, a.uv.getY(i) + other)
    const b = v => Math.round(255 * max(0, min(1, v)))
    out.colors.push(b(shade.r), b(shade.g), b(shade.b), b(weight))
  }
  const P = out.positions, e = new Vector3(), f = new Vector3(), q = new Vector3()
  for (let i = 0; i < g.index.count; i += 3) {
    const t = [g.index.getX(i), g.index.getX(i + 1), g.index.getX(i + 2)].map(k => k + base)
    q.fromArray(P, 3 * t[0]); e.fromArray(P, 3 * t[1]).sub(q); f.fromArray(P, 3 * t[2]).sub(q)
    if (e.cross(f).lengthSq() > 1e-20) out.indices.push(...t)
  }
}

// A replacement shoe leaves the old shoe vertices unused. Keep the same
// vertex order so the source vertices and weights remain easy to compare.
function compact(mesh) {
  const used = new Uint8Array(mesh.positions.length / 3)
  for (const index of mesh.indices) used[index] = 1
  const remap = new Uint32Array(used.length)
  const positions = [], normals = [], uvs = [], colors = []
  for (let i = 0; i < used.length; i++) {
    if (!used[i]) continue
    remap[i] = positions.length / 3
    positions.push(...mesh.positions.slice(3 * i, 3 * i + 3))
    normals.push(...mesh.normals.slice(3 * i, 3 * i + 3))
    uvs.push(...mesh.uvs.slice(2 * i, 2 * i + 2))
    colors.push(...mesh.colors.slice(4 * i, 4 * i + 4))
  }
  const garmentStart = used.subarray(0, mesh.garmentStart).reduce((count, bit) => count + bit, 0)
  return { ...mesh, garmentStart, positions, normals, uvs, colors, indices: mesh.indices.map(i => remap[i]) }
}

// refine(mesh, style, level, p): p is the dressed outfit (profiles.dress).
export function refine(mesh, style, level, p, fitted = false) {
  if (style !== NEAR_STYLE || level < 2) return mesh
  const out = { ...mesh, positions: mesh.positions.slice(), normals: mesh.normals.slice(),
    colors: mesh.colors.slice(), uvs: mesh.uvs.slice(), indices: mesh.indices.slice() }
  deform(out)
  if (level !== 3) return out
  // Remove the plain shoes: every triangle carried only by a foot joint.
  const footOnly = i => { const [a, b, w] = skinOf(out, i); return FOOT.includes(a) && (w === 0 || FOOT.includes(b)) }
  const kept = []
  for (let t = 0; t < out.indices.length; t += 3) {
    const v = out.indices.slice(t, t + 3)
    if (!v.every(footOnly)) kept.push(...v)
  }
  out.indices = kept
  const surf = frontSurface(out), g = new Tailor()
  collar(g, surf, fitted)
  if (fitted) foldedTrim(g, surf)
  else cuffs(g)
  for (const [k, j] of FOOT.entries()) derby(g, 2 * k - 1, j, fitted)
  // Keep the first added vertex for the collar and cuff pose measurements.
  out.garmentStart = out.positions.length / 3
  encode(g.finish(), p, out)
  out.name = mesh.name + ' near wardrobe'
  return fitted ? compact(out) : out
}
export { HANDS }
