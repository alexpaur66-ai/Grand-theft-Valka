import * as THREE from 'three'

const { PI, sin, cos } = Math
export const terraces = [27, -31]

// Build each parasol in eight gores with a curved valance and a sewn stripe.
function canopy() {
  const pos = [], colors = [], indices = []
  for (let panel = 0; panel < 8; panel++) {
    const cream = new THREE.Color(panel % 2 ? 0xf3daaa : 0xffedc4)
    const piping = new THREE.Color(0x955532)
    for (let s = 0; s <= 12; s++) {
      const t = s / 12, sag = sin(t * PI)
      const theta = (panel + .5) * PI / 4
      const u = (2 * t - 1) * Math.tan(PI / 8)
      const a = pos.length / 3
      const sections = [[0, 2.544], [.49, 2.424 - sag * .019], [1, 2.253 - sag * .027],
        [1.01, 2.174 - sag * .061], [1.011, 2.155 - sag * .061], [1.012, 2.137 - sag * .061]]
      sections.forEach(([r, h], j) => {
        pos.push(r * (cos(theta) - u * sin(theta)), h, r * (sin(theta) + u * cos(theta)))
        colors.push(...(j === 4 ? piping : cream).toArray())
        if (s && j) indices.push(a + j - 7, a + j - 1, a + j, a + j - 7, a + j, a + j - 6)
      })
    }
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

export function buildGardens(scene, solids) {
  let seed = 4983
  const rand = () => (seed = Math.imul(seed, 1664525) + 1013904223 >>> 0) / 4294967296
  const choose = list => list[Math.floor(rand() * list.length)]
  const batches = new Map(), item = new THREE.Object3D()
  const m = new THREE.MeshLambertMaterial()
  function place(geo, color, x, y, z, w = 1, h = 1, d = 1, pitch = 0, yaw = 0, roll = 0) {
    item.position.set(x, y, z)
    item.rotation.set(pitch, yaw, roll, 'YXZ')
    item.scale.set(w, h, d)
    item.updateMatrix()
    if (!batches.has(geo)) batches.set(geo, [])
    batches.get(geo).push([item.matrix.clone(), new THREE.Color(color)])
  }
  const round = new THREE.CylinderGeometry(1, 1, 1, 24)
  const rod = new THREE.CylinderGeometry(1, 1, 1, 7)
  const pearl = new THREE.IcosahedronGeometry(1)
  const ring = new THREE.TorusGeometry(1, .063, 5, 28)
  const cloth = canopy()
  const pot = new THREE.LatheGeometry([
    [.167, 0], [.174, .028], [.168, .045], [.207, .109], [.243, .316], [.244, .364],
    [.23, .389], [.241, .417], [.261, .419], [.266, .466], [.228, .468], [.227, .43]
  ].map(p => new THREE.Vector2(...p)), 22)
  const leaf = new THREE.BufferGeometry()
  leaf.setAttribute('position', new THREE.Float32BufferAttribute([
    0, 0, 0, -.38, .11, .43, .38, .11, .43, 0, .23, .51, 0, .12, 1
  ], 3))
  leaf.setIndex([0, 1, 3, 0, 3, 2, 1, 4, 3, 3, 4, 2])
  leaf.computeVertexNormals()
  const greens = [0x385527, 0x63833b, 0x44622a, 0x819740, 0x233d24, 0x4e7126]
  const blooms = [[0xd4321b, 0xff5836, 0xb61b34], [0xfaafa7, 0xec6087, 0xffd5bd], [0xe7d9a1, 0xfffbdf, 0xf8d77b]]

  function planter(side, z, tall, palette) {
    const x = side * 7.77
    solids.push({x, z, hx: .28, hz: .28})
    place(pot, choose([0xab6946, 0xbc7751, 0x9e5e3d, 0xb59a78]), x, .15, z)
    place(round, 0x443020, x, .579, z, .227, .024, .227)
    place(ring, 0x84472e, x, .52, z, .238, .238, .166, PI / 2)
    if (tall) {
      place(rod, 0x613f29, x, .926, z, .028, .72, .028)
      place(pearl, 0x2f4822, x, 1.335, z, .261, .347, .261)
      for (let i = 0; i < 260; i++) {
        const a = i * 2.39996, b = 2 * rand() - 1, r = .249 * Math.sqrt(1 - b * b)
        place(leaf, choose(greens), x + r * sin(a), 1.335 + .316 * b, z + r * cos(a),
          .106, .115, .072 + rand() * .086, -b * 1.6 + rand() * .6, a + rand() - .5, rand() * 2)
      }
    }
    place(pearl, 0x2c481a, x, .64, z, .254, .119, .254)
    for (let i = 0; i < 112; i++) {
      const a = i * 2.39996, r = Math.sqrt(rand()) * .222
      place(leaf, choose(greens), x + sin(a) * r, .615 + rand() * .103, z + cos(a) * r,
        .134, .11, .09 + rand() * .12, 6 * r - .861 + rand() - .53, a + rand() - .5, rand() * 2)
    }
    for (let i = 0; i < (tall ? 6 : 13); i++) {
      const a = i * 2.39996, r = tall ? .187 : Math.sqrt(i / 13) * .301
      const px = x + sin(a) * r, py = .864 - r * .38 + rand() * .094, pz = z + cos(a) * r
      place(rod, 0x537525, px, (py + .62) / 2, pz, .006, py - .62, .006)
      for (let k = 0; k < 6; k++) {
        const t = k * 2 * PI / 5, offset = k === 5 ? 0 : .036
        place(pearl, choose(blooms[palette]), px + offset * sin(t), py - offset + .013 * rand(),
          pz + offset * cos(t), .032, .027, .031, 0, t)
      }
    }
  }
  for (const [side, centers] of [[-1, [-45.5, -20.5, 16, 29]], [1, [-36, -10, 17.5, 30.5, 58.5]]]) {
    for (const z of centers) {
      const color = choose([0, 0, 1, 1, 2])
      const tall = rand() > .52
      for (const s of [-1, 1]) {
        const where = z + 3.31 * s
        if (side > 0 && terraces.some(t => Math.abs(t - where) < 2)) continue
        planter(side, where, tall, color)
      }
    }
  }

  const copper = 0xae763d, wood = 0x663817, iron = 0x343032
  const back = new THREE.TorusGeometry(.181, .016, 7, 20, PI)
  for (const z of terraces) {
    const x = 7.16
    solids.push({x, z, hx: .432, hz: .92})
    place(round, iron, x, .174, z, .262, .048, .262)
    place(round, iron, x, .533, z, .056, .689, .056)
    place(round, wood, x, .876, z, .401, .048, .401)
    place(round, 0xf3dfbc, x, .902, z, .388, .013, .388)
    place(ring, copper, x, .877, z, .396, .396, .336, PI / 2)
    place(round, wood, x, 1.732, z, .022, 1.697, .022)
    place(cloth, 0xffffff, x, 0, z)
    place(pearl, copper, x, 2.559, z, .052, .038, .052)
    for (let i = 0; i < 8; i++) {
      const a = i * PI / 4
      place(rod, wood, x + .541 * sin(a), 2.391, z + .541 * cos(a), .009, 1.119, .009, 1.835, a)
      place(rod, copper, x + .263 * sin(a), 2.236, z + .263 * cos(a), .007, .631, .007, 1.005, a)
    }
    for (const s of [-1, 1]) {
      const cz = z + s * .623
      // Bentwood bistro chairs and porcelain cups.
      for (const i of [-1, 1]) {
        for (const j of [-1, 1]) {
          place(rod, wood, x + i * .146, .378, cz + j * .146, .014, .46, .014, -.104 * j, 0, .104 * i)
        }
        place(rod, copper, x + i * .18, .732, cz + s * .166, .016, .337, .016, .18 * s)
      }
      place(round, copper, x, .596, cz, .217, .033, .217)
      place(round, 0x492323, x, .618, cz, .203, .023, .203)
      place(ring, wood, x, .383, cz, .211, .211, .211, PI / 2)
      place(back, copper, x, .892, cz + s * .194, 1, 1, 1, .18 * s)
      place(ring, wood, x, .864, cz + s * .187, .12, .188, .13, .18 * s)
      place(rod, wood, x, .649, cz + s * .148, .012, .089, .012, .18 * s)
      const cup = z + s * .25
      place(round, 0xffedcd, x - .046, .917, cup, .085, .011, .085)
      place(round, 0xfff8ec, x - .046, .96, cup, .048, .083, .048)
      place(round, 0x502f18, x - .046, 1.002, cup, .041, .003, .041)
      place(ring, 0xfff8ec, x - .102, .964, cup, .026, .026, .07)
    }
  }
  for (const [geometry, parts] of batches) {
    const material = geometry === cloth || geometry === leaf
      ? new THREE.MeshLambertMaterial({side: THREE.DoubleSide, vertexColors: geometry === cloth}) : m
    const mesh = new THREE.InstancedMesh(geometry, material, parts.length)
    mesh.name = 'Café terraces and planters'
    parts.forEach(([matrix, tint], i) => { mesh.setMatrixAt(i, matrix); mesh.setColorAt(i, tint) })
    mesh.castShadow = mesh.receiveShadow = true
    scene.add(mesh)
  }
}
