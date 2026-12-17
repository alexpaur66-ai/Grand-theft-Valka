import {BoxGeometry, BufferGeometry, Float32BufferAttribute} from 'three'
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js'
import {SEAM, edgeY, lowerX} from './doors.mjs'

// The browser model merges its primitives by material. Recover the four
// mirror pieces by their shared envelope before classifying individual faces.
export function mirrorSide(material, {low, high}) {
  if (material !== 'chrome' && material !== 'trim') return 0
  if (low[1] < .75 || high[1] > .97 || low[2] < -.75 || high[2] > -.55) return 0
  if (low[0] > .74 && high[0] > .92 && high[0] < 1.04) return 1
  if (high[0] < -.74 && low[0] < -.92 && low[0] > -1.04) return -1
  return 0
}

const TUB_LOW = [-.6905, .330, -1.018]
const TUB_HIGH = [.6905, .694, 1.508]

export function isCabinTub(material, {low, high}) {
  return material === 'trim' &&
    low.every((value, i) => Math.abs(value - TUB_LOW[i]) < .0001) &&
    high.every((value, i) => Math.abs(value - TUB_HIGH[i]) < .0001)
}

export function cabinInterior() {
  const parts = []
  const black = 0x141619, leather = 0x3f261e
  const box = (tint, at, size, radius = 0) => {
    const mesh = radius ? new RoundedBoxGeometry(...size, 1, radius) : new BoxGeometry(...size)
    parts.push({tint, mesh: mesh.translate(...at)})
  }

  const width = TUB_HIGH[0] - TUB_LOW[0]
  const floor = .366
  // Inside the wheel wells (axle +-0.3695 m) stay inboard of the arch liners.
  const wells = [[-Infinity, -.8705, .452], [-.8705, .8705, width / 2], [.8705, Infinity, .555]]
  function tubSection(front, rear, bottom, top) {
    for (const [from, to, half] of wells) {
      const a = Math.max(front, from), b = Math.min(rear, to)
      if (b > a) box(black, [0, (bottom + top) / 2, (a + b) / 2], [2 * half, top - bottom, b - a])
    }
  }
  tubSection(TUB_LOW[2], TUB_HIGH[2], TUB_LOW[1], floor)
  tubSection(TUB_LOW[2], -.753, floor, TUB_HIGH[1])
  tubSection(.565, TUB_HIGH[2], floor, TUB_HIGH[1])

  box(black, [0, .471, -.065], [.206, .208, 1.258], .026)
  for (const side of [-1, 1]) {
    // The high seat backs are already present in the browser model.
    box(black, [side * .361, .437, .068], [.337, .16, .426], .024)
    box(leather, [side * .361, .544, .048], [.488, .166, .508], .05)

    // Carry the footwell out to the stamped sill. Stay just below the shut
    // line so the new edge and the inner door card can pass one another.
    const positions = [], indices = []
    const sill = SEAM.slice(3, 10)
    sill.forEach(([z, depth], i) => {
      const y = edgeY(z) - depth - .009
      positions.push(side * .687, Math.min(floor, y), z, side * (lowerX(z, y) - .008), y, z)
      if (!i) return
      const a = i * 2 - 2
      const faces = [a, a + 2, a + 1, a + 1, a + 2, a + 3]
      indices.push(...(side > 0 ? faces : faces.reverse()))
    })
    const mesh = new BufferGeometry()
    mesh.setAttribute('position', new Float32BufferAttribute(positions, 3))
    mesh.setIndex(indices)
    mesh.computeVertexNormals()
    parts.push({tint: black, mesh})
  }
  return parts
}
