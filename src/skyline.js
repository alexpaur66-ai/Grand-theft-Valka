import * as THREE from 'three'

// Distant roofs frame both ends of the playable block. All dimensions in metres.
export function buildSkyline(scene) {
  const batches = new Map()
  const cube = new THREE.BoxGeometry()
  const drum = new THREE.CylinderGeometry(1, 1, 1, 24)
  const column = new THREE.CylinderGeometry(1, 1, 1, 8)
  const leaf = new THREE.IcosahedronGeometry(1, 0)
  const globe = new THREE.SphereGeometry(1, 10, 7)
  const matrix = new THREE.Matrix4()
  const rotation = new THREE.Quaternion()
  const vector = new THREE.Vector3()
  let seed = 43
  const rand = () => (seed = Math.imul(1664525, seed) + 1013904223 >>> 0) / 4294967296

  function place(shape, color, x, y, z, w, h, d, rx = 0, ry = 0, rz = 0) {
    rotation.setFromEuler(new THREE.Euler(rx, ry, rz, 'YXZ'))
    matrix.makeRotationFromQuaternion(rotation)
    matrix.scale(vector.set(w, h, d))
    matrix.setPosition(x, y, z)
    if (!batches.has(shape)) batches.set(shape, [])
    batches.get(shape).push({ transform: matrix.clone(), color: new THREE.Color(color) })
  }
  const box = (...args) => place(cube, ...args)
  const cyl = (c, x, y, z, radius, height) => place(drum, c, x, y, z, radius, height, radius)
  const disk = (c, x, y, z, radius, depth) => place(drum, c, x, y, z, radius, depth, radius, Math.PI / 2)
  function turned(c, x, z, points) {
    const profile = points.map(([r, y]) => new THREE.Vector2(r, y))
    place(new THREE.LatheGeometry(profile, 32), c, x, 0, z, 1, 1, 1)
  }

  const cream = '#ffedca', wall = '#e3c9a6', stone = '#b89c7e'
  const dark = '#342d31', gold = '#eda93d', copper = '#6ab099', verdigris = '#32685f'
  const tx = -1, tz = -112
  function arch(x, y, z, width, height) {
    const top = y + height - width / 2
    for (const [col, offset, extra] of [[cream, 0, .23], [stone, .09, .12], [dark, .16, 0]]) {
      const r = width / 2 + extra
      disk(col, x, top, z + offset, r, .14)
      box(col, x, (y + top) / 2, z + offset, 2 * r, top - y, .14)
    }
    for (let j = 0; j < 5; j++) box('#54413b', x, y + (j + .5) * (top - y) / 5, z + .26, width, .1, .1)
    box(cream, x, y, z + .16, width + .72, .21, .5)
    box(cream, x, y + height + .14, z + .21, .41, .47, .24)
  }

  // Set-back belfry with paired pilasters and a projecting balustrade.
  for (const [a, b, w] of [[0, 27, 8.6], [27, 37, 6.35]]) {
    box(wall, tx, (a + b) / 2, tz, w, b - a, w)
    const z = tz + w / 2
    const base = a || 16
    for (const side of [-1, 1]) {
      for (const gap of [.37, 1.02]) {
        const x = tx + side * (w / 2 - gap)
        box(cream, x, (base + b) / 2, z, .45, b - base, .58)
        for (const y of [base + .9, b - 1.1])
          box(cream, x, y, z, .7, .39, .87)
      }
    }
    for (const [dy, extra, col] of [[-.78, .35, stone], [-.46, .71, cream], [-.21, 1, stone], [0, 1.23, cream], [.48, .43, wall], [.86, .65, cream]])
      box(col, tx, b + dy, tz, w + extra, .29, w + extra)
    arch(tx, base + 1.72, z + .02, w * .32, b - base - 3.55)
  }
  for (let j = -8; j <= 8; j++) box(stone, tx + j * .52, 27.5, tz + 4.65, .25, .92, .23)
  box(cream, tx, 28.1, tz + 4.65, 9.1, .32, .43)

  // Gilded dial and hands, large enough to read from the street.
  box(wall, tx, 39.05, tz, 5.85, 3.5, 5.85)
  for (const [radius, col, d] of [[1.94, cream, 3.0], [1.71, gold, 3.14], [1.57, '#14191f', 3.28]])
    disk(col, tx, 39.01, tz + d, radius, .19)
  for (let j = 0; j < 12; j++) {
    const a = j * Math.PI / 6
    box(gold, tx + Math.sin(a) * 1.27, 39.01 + Math.cos(a) * 1.27, tz + 3.41, .145, .36, .12, 0, 0, -a)
  }
  box(gold, tx + .49, 39.32, tz + 3.52, .14, 1.21, .12, 0, 0, -1.03)
  box(gold, tx - .39, 39.28, tz + 3.52, .21, .95, .12, 0, 0, .94)
  for (const s of [-1, 1]) {
    const x = tx + s * 2.67
    box(cream, x, 39, tz + 2.88, .41, 3.11, .38)
    place(globe, gold, x, 41.3, tz + 2.88, .31, .46, .31)
  }
  box(verdigris, tx, 40.89, tz, 6.7, .47, 6.7)
  turned(copper, tx, tz, [[3.79, 41], [3.03, 41.58], [2.83, 42.12], [2.9, 42.77],
    [2.74, 43.56], [2.04, 44.12], [1.13, 44.71], [.56, 45.61], [.35, 46.5], [0, 47.15]])
  cyl(verdigris, tx, 42.11, tz, 3, .21)
  disk(verdigris, tx, 42.52, tz + 2.93, .77, .23)
  disk(dark, tx, 42.52, tz + 3.07, .55, .19)
  function finial(x, y, z) {
    cyl(gold, x, y + 1.36, z, .092, 2.94)
    place(globe, gold, x, y + .36, z, .43, .48, .43)
    box(gold, x, y + 2.02, z, 1.15, .16, .15)
  }
  finial(tx, 46.6, tz)

  const cx = 8.1, cz = -124
  cyl(wall, cx, 15, cz, 8.67, 30)
  for (let i = -4; i <= 4; i++) {
    const angle = i * Math.PI / 9
    cyl(cream, cx + Math.sin(angle) * 8.67, 23, cz + Math.cos(angle) * 8.67, .38, 13)
  }
  for (const dx of [-4.3, -1.5, 1.5, 4.3])
    arch(cx + dx, 20.4, cz + Math.sqrt(8.67 ** 2 - dx ** 2) + .25, 1.46, 7.9)
  for (const y of [19, 29.5, 30.38]) cyl(cream, cx, y, cz, 9.22, .47)
  cyl(stone, cx, 30, cz, 9.02, .38)
  const dome = [[9.45, 30.6], [8.44, 31.32], [7.85, 32.87], [6.9, 34.18],
    [5.51, 35.41], [3.7, 36.42], [2, 36.86], [0, 37.2]]
  turned(copper, cx, cz, dome)
  for (let i = -4; i <= 4; i++) {
    const a = i * Math.PI / 10
    for (let j = 1; j < dome.length; j++) {
      const [r, y] = dome[j], [r0, y0] = dome[j - 1]
      const dist = (r + r0) / 2
      box(verdigris, cx + dist * Math.sin(a), (y + y0) / 2, cz + dist * Math.cos(a),
        .13, Math.hypot(y - y0, r - r0) + .07, .18, Math.atan2(r - r0, y - y0), a)
    }
  }
  cyl(wall, cx, 38.19, cz, 1.86, 2.96)
  for (let i = -2; i <= 2; i++) {
    const a = i * .65
    box(dark, cx + 1.88 * Math.sin(a), 38.2, cz + 1.88 * Math.cos(a), .5, 1.69, .1, 0, a)
  }
  cyl(cream, cx, 39.68, cz, 2.09, .26)
  turned(verdigris, cx, cz, [[2.3, 39.84], [1.68, 40.24], [1.42, 40.82], [.54, 41.56], [0, 42.6]])
  finial(cx, 42.1, cz)

  const pastels = ['#fae3c2', '#efbe83', '#dfa694', '#d2c68d', '#ecd8c3']
  const roofs = ['#b54727', '#bd512b', '#a8432d', '#d16736']
  function house(x, z, width, floors, angle) {
    const cos = Math.cos(angle), sin = Math.sin(angle)
    const height = 1.15 + floors * 3.32
    function piece(color, u, v, w, a, b, d, pitch = 0) {
      box(color, x + u * cos + w * sin, v, z - u * sin + w * cos, a, b, d, pitch, angle)
    }
    const plaster = pastels[Math.floor(rand() * pastels.length)]
    const tile = roofs[Math.floor(rand() * roofs.length)]
    piece(plaster, 0, height / 2, -4.5, width, height, 9)
    for (const y of [.5, 3.71, height - .21]) piece(cream, 0, y, 0, width + .15, .31, .56)
    piece(tile, 0, height + 1.49, -4.5, width, 3, 5)
    for (const s of [-1, 1])
      piece(tile, 0, height + 1.69, -4.5 + s * 2.35, width + .21, .22, 6, s * .63)
    piece('#89321b', 0, height + 3.49, -4.5, width, .28, .34)
    const cols = Math.floor(width / 2.32)
    for (let i = 0; i < cols; i++) {
      const u = width * ((i + .5) / cols - .5)
      if (i % 2 === 0) {
        piece(plaster, u, height + 1.1, -1.72, 1.52, 1.49, 2)
        piece(dark, u, height + 1.1, -.69, .81, .97, .15)
        piece(tile, u, height + 1.98, -1.53, 1.8, .26, 2.23)
        piece(wall, u, height + 3.66, -4.7, .66, 2.42, .73)
      }
      for (let j = 0; j < floors; j++) {
        const y = 2.02 + j * 3.32
        piece(cream, u, y, .06, 1.54, 2.41, .15)
        piece(rand() < .1 ? '#c09463' : '#314148', u, y, .18, 1.17, 2.02, .12)
        piece(wall, u, y, .29, .08, 2.03, .07)
        piece(wall, u, y + .33, .29, 1.18, .092, .07)
        piece(cream, u, y + 1.21, .21, 1.74, .19, .45)
      }
    }
  }

  function linden(x, z, h) {
    place(column, '#57412d', x, h * .31, z, .16, h * .62, .16)
    const palette = ['#425a2d', '#637737', '#879438', '#abb241']
    for (let i = 0; i < 68; i++) {
      const angle = rand() * 2 * Math.PI
      const t = rand()
      const radius = Math.sqrt(t * (1 - t)) * h * .47 * Math.sqrt(rand())
      const s = h * (.07 + rand() * .07)
      const tone = Math.floor(Math.min(3, t * 1.65 + rand() * 2))
      place(leaf, palette[tone], x + Math.cos(angle) * radius, h * (.4 + t * .57),
        z + Math.sin(angle) * radius, s, s * 1.25, s, rand(), rand(), rand())
    }
  }
  for (const sign of [-1, 1]) {
    const angle = sign < 0 ? 0 : Math.PI
    for (const s of [-1, 1]) {
      house(s * 11.6, sign * 65.2, 12.8, 4, angle)
      house(s * 5.2, sign * 80.4, 22.8, 4, -s * Math.PI / 2)
      house(s * 14, sign * 94.2, 16, 5, angle)
      linden(s * 6.62, sign * 62.15, 7.72 + rand() * 2)
      linden(s * 4.94, sign * 91.25, 8.92)
    }
    house(0, sign * 97.82, 12.3, sign < 0 ? 3 : 5, angle)
  }

  const material = new THREE.MeshStandardMaterial({ roughness: .8 })
  const group = new THREE.Group()
  group.name = 'Prague skyline'
  for (const [geometry, parts] of batches) {
    const mesh = new THREE.InstancedMesh(geometry, material, parts.length)
    parts.forEach(({ transform, color }, i) => {
      mesh.setMatrixAt(i, transform)
      mesh.setColorAt(i, color)
    })
    mesh.receiveShadow = true
    group.add(mesh)
  }
  scene.add(group)
}
