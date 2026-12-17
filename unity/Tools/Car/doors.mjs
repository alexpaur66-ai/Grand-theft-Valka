// Split the two GT doors out of the baked coachwork.
// Positions are Three.js metres from src/coupe.js: +X passenger side, +Y up,
// -Z forward. Triangles that cross a shut line are cut along it, so the closed
// silhouette and paint stay the same as the doors pivot on the A-pillars.
const {abs, cos, exp, hypot, max, min, sin, PI} = Math
const lerp = (a, b, t) => a + (b - a) * t
const clamp = (v, a, b) => min(b, max(a, v))

// Profiles copied verbatim from src/coupe.js (bodywork and greenhouse).
// doors.test.mjs checks them against the coachwork the bake reads.
const AXLE = 1.24
export const belt = z => .794 + .032 * z - .043 * (z / 2.06) ** 4 + .022 * exp(-((z - 1.42) ** 2) / .26)
const haunch = z => exp(-((abs(z) - 1.24) ** 2) / .185)
export const waist = z => .857 + .040 * haunch(z) - .093 * (z / 2.065) ** 10
export const ledge = z => waist(z) - .097 - .017 * haunch(z)
export const edgeY = z => belt(z) - .116 + .066 * exp(-((z + AXLE) ** 2) / .13)
export const lowerX = (z, y) => {
  const t = clamp((edgeY(z) - y) / (edgeY(z) - .165), 0, 1)
  return waist(z) - .021 * t - .092 * t ** 4 - .017 * sin(PI * t) ** 2
}
const roofWidth = z => .618 + .014 * cos(4 * (z - .11))
const roofHeight = z => 1.249 + .035 * cos(4.4 * (z - .11))
const windshieldZ = (end, t, q = 1) => end < 0
  ? lerp(-1.02 + .075 * q * q, -.352 + .027 * q * q, t)
  : lerp(1.54 - .068 * q * q, .627 - .034 * q * q, t)
const lower = t => windshieldZ(-1, t)
const upper = t => windshieldZ(1, t)
// Side glass, A-pillar line, divider between door glass and quarter glass.
export function sidePane(z, t) {
  const ratio = (z - lower(t)) / (upper(t) - lower(t))
  const a = lerp(lower(0), upper(0), ratio), b = lerp(lower(1), upper(1), ratio)
  const x = lerp(ledge(a), roofWidth(b), t) + .017 * sin(t * PI) * sin(ratio * PI)
  return [x, lerp(belt(a), roofHeight(b), t), z]
}
export const front = t => lower(t) + .064
export const pillar = t => lerp(.565, .292, t)
// Lower door shut line, as [z, depth below edgeY] (src/coupe.js "seam").
export const SEAM = [[-.789, 0], [-.779, .082], [-.765, .19], [-.751, .28],
  [-.723, .35], [-.668, .381], [-.372, .37], [.102, .378], [.405, .385], [.511, .349],
  [.549, .256], [.56, .14], [.566, .063], [.566, 0]]

export const FRONT = SEAM[0][0], REAR = SEAM.at(-1)[0]
// Vertical hinge axis at the foot of the A-pillar, level with the shoulder.
export const HINGE = {x: .87, z: front(0)}
// The inner door skin tapers forward towards the rear shut line, so the
// card and pull never sweep behind the quarter panel as the door opens.
export const BEVEL = .09
// The divider between the lower door and its window runs just above the
// belt moulding, leaving the fender's moulding stub on the body.
export const LIFT = .017
// Only parts lying wholly outboard of this offset can belong to a door. It
// keeps the tub, dashboard and seats on the body.
export const OUTBOARD = .6
// Large shells such as the enamel join both sides of the car. Their
// triangles belong to a door when they lie at least this far outboard.
export const SKIN = .74
export const MAX_OPEN = 60

const divider = (() => {
  const z0 = HINGE.z, z1 = REAR
  const y0 = belt(z0) + LIFT, y1 = belt(z1) + LIFT
  const m = (y1 - y0) / (z1 - z0)
  return {m, y: z => y0 + (z - z0) * m, below: {a: [0, 1, -m], b: -y0 + m * z0}}
})()
export const dividerY = divider.y

// Andrew's monotone chain on [z, y] points.
function hull(points) {
  const p = [...points].sort((a, b) => a[0] - b[0] || a[1] - b[1])
  const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
  const chain = list => {
    const out = []
    for (const q of list) {
      while (out.length > 1 && cross(out.at(-2), out.at(-1), q) <= 1e-12) out.pop()
      out.push(q)
    }
    out.pop()
    return out
  }
  const ring = [...chain(p), ...chain(p.reverse())]
  // Drop nearly collinear corners: fewer planes, fewer needless cuts.
  for (;;) {
    let best = -1, gap = .0004
    ring.forEach((q, i) => {
      const a = ring.at(i - 1), b = ring[(i + 1) % ring.length]
      const d = abs(cross(a, b, q)) / hypot(b[0] - a[0], b[1] - a[1])
      if (d < gap) best = i, gap = d
    })
    if (best < 0 || ring.length < 4) return ring
    ring.splice(best, 1)
  }
}

// Half-spaces f(p) = a·[s·x, y, z] + b <= 0 on the convex hull of [z, y].
function planes(outline) {
  const ring = hull(outline)
  const cz = ring.reduce((s, q) => s + q[0], 0) / ring.length
  const cy = ring.reduce((s, q) => s + q[1], 0) / ring.length
  const out = []
  for (let i = 0; i < ring.length; i++) {
    const [z1, y1] = ring[i], [z2, y2] = ring[(i + 1) % ring.length]
    // Normal (ny, nz) perpendicular to the edge, pointing away from the centroid.
    let ny = z2 - z1, nz = -(y2 - y1)
    const len = hypot(ny, nz)
    ny /= len, nz /= len
    if (ny * (cy - y1) + nz * (cz - z1) > 0) ny = -ny, nz = -nz
    out.push({a: [0, ny, nz], b: -(ny * y1 + nz * z1)})
  }
  return {ring, planes: out}
}

const span = (n, f) => Array.from({length: n + 1}, (_, i) => f(i / n))

export function regions() {
  // The lower door is a few convex pieces whose bottoms follow the drawn
  // shut line exactly. A new piece starts wherever that line turns concave.
  const seam = SEAM.map(([z, d]) => [z, edgeY(z) - d]).filter((q, i, all) => !i || q[0] > all[i - 1][0])
  const slope = i => (seam[i + 1][1] - seam[i][1]) / (seam[i + 1][0] - seam[i][0])
  const bevel = {a: [-BEVEL, 0, 1], b: -REAR + BEVEL * HINGE.x}
  const lower = []
  for (let i = 0; i + 1 < seam.length;) {
    let j = i + 1
    while (j + 1 < seam.length && slope(j) >= slope(j - 1) - 1e-9) j++
    const zone = [{a: [0, 0, -1], b: seam[i][0]}, {a: [0, 0, 1], b: -seam[j][0]}, divider.below, bevel]
    for (let k = i; k < j; k++) {
      const m = slope(k), [z1, y1] = seam[k]
      zone.push({a: [0, -1, m], b: y1 - m * z1})
    }
    lower.push(zone)
    i = j
  }
  const side = (z, t) => [z, sidePane(z, t)[1]]
  const top = sidePane(front(1), 1)[2]
  const edges = [...span(24, t => side(front(t), t)), ...span(24, u => side(lerp(top, pillar(1), u), 1)),
    ...span(24, t => side(pillar(t), t))]
  const window = planes(edges).planes
  window.push({a: [0, -divider.below.a[1], -divider.below.a[2]], b: -divider.below.b})
  // Largest gap between the drawn window outline and its convex hull.
  let deviation = 0
  for (const [z, y] of edges) {
    let inside = Infinity
    for (const {a, b} of window) inside = min(inside, -(a[1] * y + a[2] * z + b))
    if (y > divider.y(z)) deviation = max(deviation, abs(inside))
  }
  return {lower, window, windowDeviation: deviation}
}

// --- Clipping ---------------------------------------------------------------
// A vertex is {p, n, uv, c}: Three.js position, normal, optional uv and colour.
function mix(a, b, t) {
  const n = a.n.map((v, i) => lerp(v, b.n[i], t))
  const l = hypot(...n) || 1
  return {p: a.p.map((v, i) => lerp(v, b.p[i], t)), n: n.map(v => v / l),
    uv: a.uv.map((v, i) => lerp(v, b.uv[i], t)), c: a.c.map((v, i) => lerp(v, b.c[i], t))}
}

const value = ({a, b}, s, p) => a[0] * s * p[0] + a[1] * p[1] + a[2] * p[2] + b

// Sutherland-Hodgman, returning the parts inside and outside one plane.
function cut(poly, plane, s) {
  const inside = [], outside = []
  for (let i = 0; i < poly.length; i++) {
    const A = poly[i], B = poly[(i + 1) % poly.length]
    const fa = value(plane, s, A.p), fb = value(plane, s, B.p)
    if (fa <= 0) inside.push(A)
    if (fa >= 0) outside.push(A)
    if ((fa < 0 && fb > 0) || (fa > 0 && fb < 0)) {
      const X = mix(A, B, fa / (fa - fb))
      inside.push(X)
      outside.push(X)
    }
  }
  return [inside, outside]
}

export function area(poly) {
  let total = 0
  for (let i = 1; i + 1 < poly.length; i++) {
    const [a, b, c] = [poly[0].p, poly[i].p, poly[i + 1].p]
    const u = b.map((v, k) => v - a[k]), w = c.map((v, k) => v - a[k])
    total += hypot(u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]) / 2
  }
  return total
}

// Divide one polygon into the pieces inside each convex region and the rest.
export function divide(poly, s, zones) {
  const door = [], body = []
  const whole = cuts(poly, s, zones)
  // Cut only along the outline, never along the seams between zones.
  if (!whole.body.length) return {door: [poly], body}
  if (!whole.door.length) return {door, body: [poly]}
  return whole
}

function cuts(poly, s, zones) {
  const door = [], body = []
  let rest = [poly]
  for (const zone of zones) {
    const next = []
    for (const piece of rest) {
      // Leave a polygon whole unless part of it really lies in this zone.
      let inside = piece
      const outsides = []
      for (const plane of zone) {
        const [keep, drop] = cut(inside, plane, s)
        // Slivers of no area arise where a corner lies on a plane.
        if (drop.length > 2 && area(drop) > 1e-14) outsides.push(drop)
        inside = keep
        if (inside.length < 3) break
      }
      if (inside.length > 2 && area(inside) > 1e-12) door.push(inside), next.push(...outsides)
      else next.push(piece)
    }
    rest = next
  }
  body.push(...rest)
  return {door, body}
}

// Group triangles into connected primitives. Rounded trim in the source is
// unindexed, so coincident positions join as well as shared indices.
export function components(points, triangles) {
  const parent = points.map((_, i) => i)
  const find = i => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i }
  const join = (a, b) => { a = find(a), b = find(b); if (a !== b) parent[b] = a }
  const seen = new Map()
  points.forEach((p, i) => {
    const key = p.map(v => Math.round(v * 1e5)).join('/')
    if (seen.has(key)) join(seen.get(key), i)
    else seen.set(key, i)
  })
  for (const [a, b, c] of triangles) join(a, b), join(a, c)
  const bounds = new Map()
  points.forEach((p, i) => {
    const root = find(i)
    if (!bounds.has(root)) bounds.set(root, {low: [...p], high: [...p]})
    const {low, high} = bounds.get(root)
    for (let axis = 0; axis < 3; axis++) {
      low[axis] = min(low[axis], p[axis])
      high[axis] = max(high[axis], p[axis])
    }
  })
  return triangles.map(([a]) => bounds.get(find(a)))
}

export function triangleSide(poly, {low, high}) {
  // An outboard primitive can move whole. For a shell that spans the car,
  // consider individual triangles on its outer skin.
  if (low[0] > OUTBOARD) return 1
  if (high[0] < -OUTBOARD) return -1
  const x = (poly[0].p[0] + poly[1].p[0] + poly[2].p[0]) / 3
  return abs(x) > SKIN ? Math.sign(x) : 0
}

// --- Swing ----------------------------------------------------------------
// Open angle in degrees, rear edge outward. Three.js coordinates in and out.
export function swing(p, s, degrees) {
  const a = degrees * PI / 180
  const dx = s * p[0] - HINGE.x, dz = p[2] - HINGE.z
  return [s * (HINGE.x + dx * cos(a) + dz * sin(a)), p[1], HINGE.z + dz * cos(a) - dx * sin(a)]
}

// How far a point lies inboard of the fixed outer skin, outside the door
// opening. Positive means it has passed through the body.
export function intrusion(p, s) {
  const x = s * p[0], [, y, z] = p
  if (y < .2 || abs(z) > 2) return -Infinity
  if (y <= belt(z)) {
    if (z >= FRONT && z <= REAR) return -Infinity
    if (y < edgeY(z)) return lowerX(z, y) - x
    const a = Math.asin(clamp((y - edgeY(z)) / (belt(z) - edgeY(z)), 0, 1))
    return lerp(ledge(z), waist(z), cos(a)) - x
  }
  // Find the glass height parameter t at this z by bisection.
  let lo = 0, hi = 1
  if (y > sidePane(z, 1)[1]) return -Infinity
  for (let k = 0; k < 40; k++) {
    const t = (lo + hi) / 2
    if (sidePane(z, t)[1] < y) lo = t
    else hi = t
  }
  const t = (lo + hi) / 2
  if (z < lower(t) || z > upper(t)) return -Infinity
  if (z >= front(t) && z <= pillar(t)) return -Infinity
  return sidePane(z, t)[0] - x
}
