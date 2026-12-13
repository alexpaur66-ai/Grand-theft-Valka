import * as THREE from 'three'

// Light limestone and dark marble cubes in the diamond patterns of Pražská mozaika.
function darkCube(x, y) {
  const edge = Math.min(x, 39 - x)
  if (edge < 6) return edge === 1 || edge === 3 || edge === 4
  const d = Math.abs(x - 19.5) + Math.abs(y % 20 - 9.5)
  return d < 3 || (d >= 7 && d <= 9) || (d >= 17 && d <= 19)
}

function tileTexture(bytes, w, h, color) {
  const texture = new THREE.DataTexture(bytes, w, h)
  if (color) texture.colorSpace = THREE.SRGBColorSpace
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping
  texture.magFilter = THREE.LinearFilter
  texture.minFilter = THREE.LinearMipmapLinearFilter
  texture.generateMipmaps = true
  texture.anisotropy = 8
  texture.needsUpdate = true
  return texture
}

// Generate paired diffuse and tangent-normal maps. The stone boundaries wrap,
// including the half-block offset on alternate courses of street cobbles.
export function stoneMaterial(kind, columns, rows, dx, dy, random) {
  const street = kind === 'street'
  const mosaic = kind === 'mosaic'
  const w = columns * dx, h = rows * dy
  const rgb = new Uint8ClampedArray(4 * w * h)
  const height = new Float32Array(w * h)
  const normal = new Uint8ClampedArray(4 * w * h)
  const bevel = street ? 5 : mosaic ? 2 : 3
  for (let j = 0; j < rows; j++) {
    let seam = 0
    const offset = street && (j % 2) ? dx / 2 : 0
    for (let i = 0; i < columns; i++) {
      const start = i * dx + seam
      seam = i === columns - 1 ? 0 : Math.round((random() - .5) * dx * .28)
      const end = (i + 1) * dx + seam
      const dark = mosaic && darkCube(i, j)
      const tone = street ? 115 : dark ? 63 : mosaic ? 182 : 158
      const base = tone + (random() - .5) * (street ? 48 : 32)
      const warmth = (random() - .45) * 13 + (mosaic && !dark ? 7 : 0)
      const radius = bevel * (.6 + random())
      const tilt = (random() - .5) * .3
      for (let y = 0; y < dy; y++) {
        const ey = Math.min(y, dy - 1 - y)
        const row = w * (j * dy + y)
        for (let x = start; x < end; x++) {
          const index = row + (x + offset) % w
          const ex = Math.min(x - start, end - 1 - x)
          const corner = Math.max(0, radius - Math.max(ex, ey))
          const edge = Math.min(ex, ey) - corner * corner / (2 * radius)
          const noise = random() + random() - 1
          const f = Math.max(0, Math.min(1, (edge + noise * 1.65) / bevel))
          const relief = f * (2 - f)
          const value = 52 + (base - 52) * (.22 * f + .78 * relief) + noise * 40
          height[index] = relief * (1 + tilt * y / dy) + noise * .105
          rgb[4 * index] = value + warmth
          rgb[4 * index + 1] = value + warmth * .23
          rgb[4 * index + 2] = value - warmth * .75
          rgb[4 * index + 3] = 255
        }
      }
    }
  }
  for (let y = 0; y < h; y++) {
    const next = ((y + 1) % h) * w
    const prev = ((y + h - 1) % h) * w
    for (let x = 0; x < w; x++) {
      const p = (y * w + x) * 4
      normal[p] = 128 + (height[y * w + (x + w - 1) % w] - height[y * w + (x + 1) % w]) * 94
      normal[p + 1] = 128 + (height[prev + x] - height[next + x]) * 94
      normal[p + 2] = normal[p + 3] = 255
    }
  }
  return new THREE.MeshStandardMaterial({
    map: tileTexture(new Uint8Array(rgb.buffer), w, h, true),
    normalMap: tileTexture(new Uint8Array(normal.buffer), w, h, false),
    vertexColors: true, roughness: street ? .61 : .79
  })
}

// Cross-section points are [x, y, linear brightness, u]. Vertex shading places
// dirt alongside the curb and rails, and long soft shadows below the shop fronts.
function strip(scene, material, points, period, irregular = false, rails = false) {
  const positions = [], uvs = [], colors = [], indices = []
  const count = irregular ? 320 : rails ? 168 : 1
  const n = points.length
  for (let i = 0; i <= count; i++) {
    const z = rails ? 231 - i * 336 / count : 65 - i * 130 / count
    for (let k = 0; k < n; k++) {
      const [x, y, brightness, u] = points[k]
      const patina = irregular
        ? .95 + .07 * Math.sin(z * .65 + x * 2.45) + .065 * Math.cos(z * 1.4 - x * .87)
        : 1
      const c = brightness * patina
      positions.push(x, y, z)
      uvs.push(u, (100 - z) / period)
      colors.push(c, c, c)
      if (i < count && k < n - 1) {
        const a = i * n + k
        indices.push(a, a + 1, a + n, a + 1, a + n + 1, a + n)
      }
    }
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2))
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  const mesh = new THREE.Mesh(geo, material)
  mesh.receiveShadow = true
  scene.add(mesh)
}

function drainCovers(scene, round) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 256
  const ctx = canvas.getContext('2d')
  ctx.translate(128, 128)
  ctx.fillStyle = '#292824'
  if (round) {
    ctx.beginPath()
    ctx.arc(0, 0, 128, 0, 2 * Math.PI)
    ctx.fill()
    ctx.strokeStyle = '#6f665d'
    for (const radius of [119, 106, 52, 45]) {
      ctx.lineWidth = radius === 119 ? 9 : 4
      ctx.beginPath()
      ctx.arc(0, 0, radius, 0, 2 * Math.PI)
      ctx.stroke()
    }
    ctx.fillStyle = '#756960'
    for (let i = 0; i < 48; i++) {
      ctx.rotate(Math.PI / 24)
      ctx.fillRect(-3, 83, 6, 15)
      if (i % 2) ctx.fillRect(-4, 59, 8, 17)
    }
    ctx.textAlign = 'center'
    ctx.font = 'bold 19px sans-serif'
    ctx.fillText('PRAHA', 0, 7)
  } else {
    ctx.fillRect(-128, -128, 256, 256)
    ctx.strokeStyle = '#5c554e'
    ctx.lineWidth = 12
    ctx.strokeRect(-117, -117, 234, 234)
    ctx.fillStyle = '#71685d'
    for (let i = -98; i < 108; i += 23) ctx.fillRect(i, -112, 11, 224)
    ctx.fillRect(-112, -5, 224, 10)
  }
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  map.anisotropy = 4
  const size = round ? .76 : .44
  const instances = new THREE.InstancedMesh(
    new THREE.PlaneGeometry(size, size).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ map, alphaTest: .5, roughness: .63 }), round ? 6 : 22
  )
  for (let i = 0; i < instances.count; i++) {
    const x = (round ? 2.32 : 4.74) * (i % 2 ? 1 : -1)
    const z = round ? i * 23 - 62 : i * 6 - 64
    instances.setMatrixAt(i, new THREE.Matrix4().makeTranslation(x, .006, z))
  }
  instances.receiveShadow = true
  scene.add(instances)
}

export function buildPaving(scene) {
  let seed = 3759
  const random = () => (seed = Math.imul(1664525, seed) + 1013904223 >>> 0) / 4294967296
  const street = stoneMaterial('street', 20, 24, 48, 40, random)
  const walk = stoneMaterial('mosaic', 40, 40, 17, 17, random)
  street.userData.wetSurface='stone'
  walk.userData.wetSurface='walk'
  const curb = stoneMaterial('curb', 1, 3, 72, 196, random)
  const rail = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .33, metalness: .35 })
  const edge = [[.38, .95], [.58, .69], [.66, .34], [.8, .34], [.89, .78],
    [1.32, .98], [1.68, .84], [2.26, 1], [3, .92], [3.36, .8], [4.25, .92], [4.86, .6], [5, .24]]
  strip(scene, street, [
    ...edge.slice().reverse().map(([x, c]) => [-x, 0, c, -x / 4]),
    ...edge.map(([x, c]) => [x, 0, c, x / 4])
  ], 4, true)

  for (const side of [-1, 1]) {
    const mirror = points => side === 1 ? points : points.slice().reverse().map(([x, ...rest]) => [-x, ...rest])
    strip(scene, walk, mirror([
      [5.26, .15, .74, 0], [5.6, .15, .96, .34 / 3.34], [6.82, .15, 1, 1.56 / 3.34],
      [7.6, .15, .84, 2.34 / 3.34], [8.14, .15, .59, 2.88 / 3.34], [8.6, .15, .13, 1]
    ]), 3.34, true)
    strip(scene, curb, mirror([
      [5, 0, .35, 0], [5, .128, .82, .32], [5.022, .15, 1, .40], [5.26, .15, .92, 1]
    ]), 2.4)

    // Grooved embedded rails. The two inner running faces are 1.435 m apart.
    strip(scene, rail, mirror([
      [.662, .004, .04, 0], [.663, .013, .21, .03], [.68, .013, .15, .13],
      [.681, .004, .013, .15], [.716, .004, .012, .35], [.7175, .015, .27, .38],
      [.726, .018, .75, .44], [.762, .018, .56, .8], [.775, .013, .19, .9],
      [.78, .005, .04, .96], [.792, .004, .04, 1]
    ]), 1, false, true)
  }
  drainCovers(scene, true)
  drainCovers(scene, false)
}
