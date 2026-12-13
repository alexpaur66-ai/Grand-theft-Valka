import * as T from 'three'

// All road textures are generated locally. A repeatable source keeps the
// quarry, asphalt and tree positions independent of the order of construction.
export function pavingRandom(seed) {
  return () => (seed = Math.imul(1664525, seed) + 1013904223 >>> 0) / 4294967296
}

const unit = v => Math.min(1, Math.max(0, v))

// Periodic, smooth value noise at arbitrary texel densities. The lattice
// wraps in both directions so the edges survive normal filtering and mipmaps.
export function detail(w, h, nx, ny, random) {
  const lattice = new Float32Array(nx * ny)
  for (let i = 0; i < lattice.length; i++) lattice[i] = random() * 2 - 1
  const out = new Float32Array(w * h)
  const left = new Int32Array(w), right = new Int32Array(w), mix = new Float32Array(w)
  for (let x = 0; x < w; x++) {
    const u = x * nx / w
    left[x] = Math.floor(u)
    right[x] = (left[x] + 1) % nx
    const f = u - left[x]
    mix[x] = f * f * (3 - 2 * f)
  }
  for (let y = 0; y < h; y++) {
    const v = y * ny / h
    const iy = Math.floor(v), a = iy * nx, b = (iy + 1) % ny * nx
    const f = v - iy, dy = f * f * (3 - 2 * f)
    for (let x = 0, k = y * w; x < w; x++, k++) {
      const i = left[x], j = right[x], dx = mix[x]
      const r0 = lattice[a + i] * (1 - dx) + lattice[a + j] * dx
      const r1 = lattice[b + i] * (1 - dx) + lattice[b + j] * dx
      out[k] = r0 + dy * (r1 - r0)
    }
  }
  return out
}

export function tileTexture(bytes, w, h, color = false) {
  const tex = new T.DataTexture(new Uint8Array(bytes.buffer), w, h)
  if (color) tex.colorSpace = T.SRGBColorSpace
  tex.wrapS = tex.wrapT = T.RepeatWrapping
  tex.magFilter = T.LinearFilter
  tex.minFilter = T.LinearMipmapLinearFilter
  tex.generateMipmaps = true
  tex.anisotropy = 8
  tex.needsUpdate = true
  return tex
}

// Heights in texels. Differentiate across the wrap as well as within a tile.
export function reliefMap(height, w, h) {
  const normal = new Uint8ClampedArray(4 * w * h)
  for (let y = 0; y < h; y++) {
    const next = ((y + 1) % h) * w
    const prev = ((y + h - 1) % h) * w
    for (let x = 0; x < w; x++) {
      const i = y * w + x, p = i * 4
      const u = (height[y * w + (x ? x - 1 : w - 1)] - height[y * w + (x + 1) % w]) * .5
      const v = (height[prev + x] - height[next + x]) * .5
      const len = 127.5 / Math.sqrt(1 + u * u + v * v)
      normal[p] = 127.5 + u * len
      normal[p + 1] = 127.5 + v * len
      normal[p + 2] = 127.5 + len
      normal[p + 3] = 255
    }
  }
  return tileTexture(normal, w, h)
}

// Use the linear alpha of an opaque sRGB map for roughness. The weather
// shader can still use the standard tangent-space normals for reflections.
function pavement(rgb, height, w, h) {
  const mat = new T.MeshStandardMaterial({
    map: tileTexture(rgb, w, h, true), normalMap: reliefMap(height, w, h),
    vertexColors: true, roughness: 1
  })
  mat.customProgramCacheKey = () => 'paving'
  mat.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <roughnessmap_fragment>', `
      #include <roughnessmap_fragment>
      roughnessFactor *= sampledDiffuseColor.a;
      diffuseColor.a = opacity;
    `)
  }
  return mat
}

// Light limestone and dark marble cubes in the diamonds of Pražská mozaika.
function darkCube(x, y) {
  const edge = Math.min(x, 39 - x)
  if (edge < 6) return edge === 1 || edge === 3 || edge === 4
  const d = Math.abs(x - 19.5) + Math.abs(y % 20 - 9.5)
  return d < 3 || (d >= 7 && d <= 9) || (d >= 17 && d <= 19)
}

export function stoneMaterial(kind, columns, rows, dx, dy, random) {
  const street = kind === 'street', mosaic = kind === 'mosaic'
  const w = columns * dx, h = rows * dy
  const rgb = new Uint8ClampedArray(4 * w * h)
  const height = new Float32Array(w * h)
  const drift = detail(w, h, Math.ceil(w / 91), Math.ceil(h / 93), random)
  const fleck = detail(w, h, Math.ceil(w / 19), Math.ceil(h / 17), random)
  const grain = detail(w, h, Math.ceil(w / 4), Math.ceil(h / 4), random)

  // Each course has independent starts, joint spacing and stone profiles.
  // A continuous field deforms both sides of every joint equally.
  const beds = []
  for (let j = 0; j < rows; j++) {
    const shift = street ? dx * ((j % 2) * .5 + (random() - .5) * .39) : 0
    const row = { shift, blocks: [] }
    let right = 0
    for (let i = 0; i < columns; i++) {
      const left = right
      right = (i + 1) * dx
      if (i < columns - 1) right += dx * (random() - .5) * (street ? .38 : .18)
      const dark = mosaic && darkCube(i, j)
      const base = (street ? 114 : dark ? 79 : mosaic ? 172 : 153)
        + (random() + random() - 1) * (street ? 49 : 27)
      const warmth = (random() - .42) * (street ? 26 : 15) + (mosaic && !dark ? 7 : 0)
      const worn = random()
      row.blocks.push({
        left, right, base, warmth,
        radius: (street ? 6.8 : mosaic ? 1.65 : 3.3) * (.5 + random()),
        gap: (street ? 1 : mosaic ? .36 : .82) * (.3 + random()),
        bevel: (street ? 4.85 : mosaic ? 1.77 : 3.55) * (.66 + worn * .65),
        height: (street ? 3.1 : mosaic ? 1.48 : 2.45) * (.69 + random() * .52),
        pitch: random() - .5, roll: random() - .5,
        roughness: (street ? .43 : mosaic ? .59 : .62) + .21 * (1 - worn)
      })
    }
    beds.push(row)
  }

  const scale = street ? 1 : mosaic ? .38 : .23
  const sideShift = Math.floor(w * h * .423)
  for (let y = 0, k = 0; y < h; y++) {
    for (let x = 0; x < w; x++, k++) {
      const k2 = (k + sideShift) % (w * h)
      const grit = random() + random() - 1
      const waveX = 4.7 * drift[k] + 1.7 * fleck[k] + grain[k]
      const waveY = 4.4 * drift[k2] + 2.2 * fleck[k2] + grain[k2]
      let v = y + .5 + scale * waveY
      if (v >= h) v -= h
      if (v < 0) v += h
      const j = Math.floor(v / dy), row = beds[j]
      v -= j * dy
      let u = x + .5 + scale * waveX + row.shift
      if (u >= w) u -= w
      if (u < 0) u += w
      const i = Math.floor(u / dx)
      let stone = row.blocks[i]
      if (u < stone.left) stone = row.blocks[i - 1]
      else if (u >= stone.right) stone = row.blocks[i + 1]

      const ex = Math.min(u - stone.left, stone.right - u)
      const ey = Math.min(v, dy - v)
      const r = stone.radius
      let edge = Math.min(ex, ey)
      if (ex < r && ey < r) edge = r - Math.sqrt((r - ex) ** 2 + (r - ey) ** 2)
      const chips = Math.max(0, -grain[k] - .49) * 2.8
      const f = unit((edge - stone.gap + grit * .72 - chips) / stone.bevel)
      const face = f * (2 - f)
      const a = (u - stone.left) / (stone.right - stone.left) - .5, b = v / dy - .5
      const crown = 1 - 4 * (a * a + b * b)
      const slope = stone.pitch * a + stone.roll * b
      const profile = 1 + .26 * crown + .59 * slope + fleck[k] * .12
      height[k] = face * stone.height * profile + grain[k] * .23 + grit * .14 - chips * .23

      const lichen = unit((-fleck[k] - .35) * 2.4) * (1 - face)
      const mortar = (street ? 42 : 62) + drift[k] * 11
      const highlights = face * (1 - face) * 20
      const mineral = fleck[k2] * 7 + grain[k] * 12 + (street ? 36 : 43) * grit
      const value = mortar + (stone.base - mortar) * face + highlights + mineral + .75 * crown
      const warm = stone.warmth * face + 5.3 * drift[k2] + 3
      const p = k * 4
      rgb[p] = value + warm - 4 * lichen
      rgb[p + 1] = value + warm * .23 + 6 * lichen
      rgb[p + 2] = value - warm * .75 - 6 * lichen
      rgb[p + 3] = 255 * (.92 + (stone.roughness - .92) * face + grain[k2] * .09 + .041 * grit)
    }
  }
  const mat = pavement(rgb, height, w, h)
  mat.name = street ? 'Granite setts' : mosaic ? 'Pražská mozaika' : 'Granite kerbstones'
  if (street || mosaic) mat.userData.wetSurface = street ? 'stone' : 'walk'
  if (kind === 'curb') mat.userData.wetSurface = 'trim'
  return mat
}

// The same stone is laid on the two sides of the street and beyond each
// junction. Keep these shared within a scene, including their GPU resources.
const surfaces = new WeakMap()
export function stonework(scene) {
  if (!surfaces.has(scene)) {
    const random = pavingRandom(3759)
    surfaces.set(scene, {
      street: stoneMaterial('street', 18, 24, 54, 40, random),
      walk: stoneMaterial('mosaic', 40, 40, 17, 17, random),
      curb: stoneMaterial('curb', 1, 5, 96, 182, random)
    })
  }
  return surfaces.get(scene)
}

// Polished faces, a dark wheel flange groove and rusty shoulders. The
// height field describes scratches only, the groove is real geometry.
export function railMaterial() {
  const random = pavingRandom(6126), w = 128, h = 512
  const rgb = new Uint8ClampedArray(4 * w * h)
  const height = new Float32Array(w * h)
  const rust = detail(w, h, 11, 64, random)
  const grit = detail(w, h, 77, 156, random)
  for (let i = 0; i < w; i++) {
    const x = .622 + (i + .5) / w * .205
    const thread = random() - .5
    const polish = unit(1.65 - Math.abs(x - .744) * 55)
    const inner = unit(1.58 - Math.abs(x - .672) * 131)
    const groove = unit(1.49 - Math.abs(x - .699) * 78)
    const steel = Math.max(polish, inner * .66) * (1 - groove)
    for (let y = 0; y < h; y++) {
      const k = y * w + i, p = 4 * k
      const v = rust[k] * 24 + grit[k] * 16
      const joint = y === 100 || y === 103 ? .79 : y === 101 || y === 102 ? 1.18 : 1
      const l = joint * (1 - groove * .7)
      const alloy = 217 + thread * 55 + v * .37
      const oxide = 98 + 1.35 * v + thread * 14
      rgb[p] = l * ((oxide + 19) * (1 - steel) + alloy * steel)
      rgb[p + 1] = l * ((oxide - 7) * (1 - steel) + alloy * steel)
      rgb[p + 2] = l * ((oxide - 25) * (1 - steel) + (alloy + 7) * steel)
      rgb[p + 3] = 255 * (.68 - steel * .43 + grit[k] * .06)
      height[k] = (grit[k] + .58 * rust[k]) * (.23 - steel * .18) + thread * .14
    }
  }
  const mat = pavement(rgb, height, w, h)
  mat.name = 'Rolled steel · worn running face'
  mat.metalness = .42
  mat.userData.wetSurface = 'trim'
  return mat
}

// A second, oblique projection spans a much larger area than the asphalt grain.
// Repaired seams and frost cracks cross repeat boundaries without a visible grid.
function roadWear(random) {
  const size = 768
  const patina = detail(size, size, 10, 12, random)
  const dust = detail(size, size, 52, 50, random)
  const scuff = detail(size, size, 185, 168, random)
  const map = new Uint8ClampedArray(size * size * 4)
  for (let i = 0; i < patina.length; i++) {
    const k = i * 4
    map[k] = 149 + patina[i] * 27 + dust[i] * 14 + scuff[i] * 12
    map[k + 1] = 131 + patina[i] * 93 + dust[i] * 23
    map[k + 2] = 134 + scuff[i] * 54
    map[k + 3] = 255
  }
  function crack(x, y, a, n, width, branch) {
    for (let j = 0; j < n; j++) {
      const px = Math.floor(x), py = Math.floor(y)
      for (let row = py - 1; row <= py + 1; row++) {
        for (let col = px - 1; col <= px + 1; col++) {
          const i = ((col + size) % size + (row + size) % size * size) * 4
          const r = (x - col) ** 2 + (y - row) ** 2
          const f = unit((width - r) * .8)
          map[i] *= 1 - f * .64
          map[i + 1] *= 1 - f
          map[i + 2] *= 1 - f
        }
      }
      if (branch && random() < .035) {
        crack(x, y, a + (random() < .5 ? 1 : -1), 5 + random() * 27, .61, false)
      }
      a += (random() - .5) * .43
      x += Math.cos(a) + random() * .8 - .4
      y += Math.sin(a) + random() * .8 - .4
    }
  }
  for (let i = 0; i < 41; i++) {
    crack(random() * size, random() * size, random() * 6.28, 12 + random() * 76, .52 + random() * .65, true)
  }
  const tex = tileTexture(map, size, size)
  tex.anisotropy = 4
  return tex
}

export function asphaltMaterial() {
  const random = pavingRandom(1567), w = 768, h = 768
  const gravel = detail(w, h, 313, 331, random)
  const powder = detail(w, h, 56, 59, random)
  const rgb = new Uint8ClampedArray(4 * w * h)
  const height = new Float32Array(w * h)
  for (let i = 0, p = 0; i < height.length; i++, p += 4) {
    const grain = random() + random() - 1
    const chip = Math.max(0, gravel[i] + grain * .5 - .72)
    const v = 88 + 32 * grain + 15 * gravel[i] + 6 * powder[i] + chip * 95
    rgb[p] = v + 3 * powder[i]
    rgb[p + 1] = v
    rgb[p + 2] = v + 1 - 4 * powder[i]
    rgb[p + 3] = 184 + 17 * powder[i] - 33 * gravel[i] - chip * 77
    height[i] = grain * .18 + gravel[i] * .18 + powder[i] * .28 + chip * .39
  }
  const asphalt = pavement(rgb, height, w, h)
  asphalt.userData.wetSurface = 'asphalt'
  asphalt.name = 'Rolled asphalt · quartz and tar'
  const wear = roadWear(random)
  const prepare = asphalt.onBeforeCompile
  asphalt.customProgramCacheKey = () => 'paving-asphalt'
  asphalt.onBeforeCompile = shader => {
    prepare(shader)
    shader.uniforms.streetWear = { value: wear }
    shader.fragmentShader = 'uniform sampler2D streetWear;\n' + shader.fragmentShader.replace(
      '#include <normal_fragment_begin>', `
      vec2 maintenanceUv = mat2(.174, .042, -.036, .168) * vMapUv;
      vec3 wear = texture2D(streetWear, maintenanceUv).rgb;
      diffuseColor.rgb *= (.24 + 1.3 * wear.r) * mix(vec3(.94,.98,1.04), vec3(1.06,1.,.96), wear.g);
      roughnessFactor *= .81 + .37 * wear.b;
      #include <normal_fragment_begin>
    `)
  }
  return asphalt
}

// White aggregate stays exposed where the paint has worn through. The
// eroded edges are authored across a stripe and repeat only along its length.
export function markingMaterial() {
  const random = pavingRandom(7180), w = 128, h = 1024
  const rgb = new Uint8ClampedArray(w * h * 4)
  const cloud = detail(w, h, 5, 39, random)
  const fray = detail(w, h, 24, 195, random)
  const height = new Float32Array(w * h)
  for (let i = 0; i < height.length; i++) {
    const x = i % w
    const grit = random() + random() - 1
    const d = Math.min(x, w - x) - 2
    const flake = cloud[i] + fray[i] * .56 + grit * .86
    const paint = unit((flake + .89) * 5) * unit(d * .22 + flake)
    const value = 209 + cloud[i] * 16 + fray[i] * 20 + grit * 34
    const k = i * 4
    rgb[k] = value + 6
    rgb[k + 1] = value
    rgb[k + 2] = value - 17
    rgb[k + 3] = 246 * paint
    height[i] = grit * .24 + fray[i] * .19 + paint * .51
  }
  return new T.MeshStandardMaterial({
    name: 'Faded street paint', userData: { wetSurface: 'trim' }, map: tileTexture(rgb, w, h, true), normalMap: reliefMap(height, w, h),
    roughness: .8, opacity: .84, depthWrite: false, transparent: true, vertexColors: true
  })
}
