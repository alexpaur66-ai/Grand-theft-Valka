import * as THREE from 'three'
import { terraces } from './gardens.js'

const TAU = 2 * Math.PI
const { sin, cos } = Math

// Elliptical sections [height, half width, half depth, forward offset] in metres.
function loft(sections, sides = 12) {
  const vertices = [], indices = []
  sections.forEach(([y, width, depth, z = 0], i) => {
    for (let j = 0; j < sides; j++) {
      const t = TAU * j / sides
      vertices.push(width * sin(t), y, z + depth * cos(t))
      if (i) {
        const a = (i - 1) * sides + j, b = (i - 1) * sides + (j + 1) % sides
        indices.push(a, b, a + sides, b, b + sides, a + sides)
      }
    }
  })
  const end = (sections.length - 1) * sides
  for (let j = 1; j < sides - 1; j++) {
    indices.push(0, j + 1, j, end, end + j, end + j + 1)
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

function shadowMaterial() {
  const data = new Uint8Array(32 * 32 * 4)
  for (let i = 0; i < 1024; i++) {
    const d2 = ((i % 32 - 15.5) ** 2 + (Math.floor(i / 32) - 15.5) ** 2) / 256
    data[i * 4 + 1] = 255 * Math.max(0, 1 - d2) ** 3
  }
  const map = new THREE.DataTexture(data, 32, 32)
  map.magFilter = THREE.LinearFilter
  map.needsUpdate = true
  return new THREE.MeshBasicMaterial({
    alphaMap: map, transparent: true, depthWrite: false, opacity: .46
  })
}

// Jacket, trousers, neckwear, hair. The colours refer to a stable roster so that
// geometry instance indices and their colours can stay paired across frames.
const outfits = [
  [0x9a4933, 0x384051, 0xe7d9bb, 0x37221c],
  [0x203949, 0x292a30, 0xc28b46, 0x665045],
  [0x45473c, 0x233541, 0x88867b, 0x3e271f],
  [0xc8a17c, 0x333139, 0x762434, 0x382119],
  [0x37534c, 0x454240, 0xcebd9a, 0xb9a894],
  [0x493640, 0x202432, 0xb35843, 0xa06037],
  [0x76343a, 0x343b47, 0xe1caaa, 0xc1996c],
  [0x353942, 0x584b41, 0x8e907f, 0x271815],
  [0x344459, 0x36414c, 0xcc9b5b, 0x4c3021],
  [0x696b58, 0x24272b, 0x836044, 0x281813],
  [0xbf8135, 0x2a3644, 0xe0d5c6, 0x7d4328],
  [0x363434, 0x675b51, 0xa4372d, 0x4f3426],
  [0x64787b, 0x38313a, 0xede0c7, 0xa29075],
  [0x956f4e, 0x31343b, 0x493837, 0x281913],
  [0x352d30, 0x454c5a, 0xb39168, 0x332220],
  [0x5c3240, 0x292931, 0xc1bca6, 0xc6a069]
]

export function buildPeople(scene) {
  const batches = []
  const fabric = new THREE.MeshStandardMaterial({ roughness: .88 })
  function batch(name, geo, perPerson = 1, material = fabric) {
    const mesh = new THREE.InstancedMesh(geo, material, outfits.length * perPerson)
    mesh.name = 'Pedestrians / ' + name
    mesh.castShadow = mesh.receiveShadow = material === fabric
    mesh.frustumCulled = false
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
    scene.add(mesh)
    batches.push(mesh)
    return mesh
  }
  const contact = batch('contact shadows', new THREE.PlaneGeometry(1, 1), 3, shadowMaterial())
  const oval = batch('details', new THREE.SphereGeometry(1, 10, 7), 23)
  const block = batch('trim', new THREE.BoxGeometry(), 4)
  const coat = batch('coats', loft([
    [-.09, .168, .122], [-.08, .17, .124], [.09, .151, .109],
    [.19, .145, .105], [.32, .172, .122, .007], [.42, .17, .103],
    [.47, .19, .085, -.009], [.5, .156, .068], [.533, .066, .068]
  ], 16))
  const thigh = batch('thighs', loft([
    [-.455, .057, .065], [-.39, .061, .07], [-.29, .064, .074, -.005],
    [-.13, .079, .099, -.01], [0, .082, .098], [.053, .068, .081]
  ]), 2)
  const shin = batch('trousers', loft([
    [-.453, .058, .068], [-.429, .059, .072], [-.399, .052, .063],
    [-.35, .056, .064], [-.175, .063, .073, -.011], [-.115, .063, .071, -.009],
    [0, .059, .066], [.039, .05, .052]
  ]), 2)
  const shoe = batch('shoes', loft([
    [-.075, .055, .128, .057], [-.048, .057, .133, .052], [-.027, .053, .113, .039],
    [.006, .051, .071, .003], [.033, .049, .061]
  ]), 2)
  const upper = batch('upper arms', loft([
    [-.32, .051, .058], [-.258, .055, .057], [-.146, .063, .066],
    [-.038, .064, .073], [.007, .057, .067], [.04, .033, .045], [.046, .01, .01]
  ]), 2)
  const lower = batch('cuffs', loft([
    [-.258, .043, .048], [-.236, .043, .048], [-.225, .047, .052],
    [-.11, .053, .059], [-.02, .055, .058], [.036, .045, .048]
  ]), 2)
  const face = batch('faces', loft([
    [-.109, .032, .041, .037], [-.084, .055, .064, .018],
    [-.031, .07, .084, .008], [.01, .074, .089, .003],
    [.064, .072, .084], [.092, .053, .06], [.103, .023, .03]
  ], 16))
  const zip = batch('zips', loft([
    [-.084, .0035, .0035, .124], [.09, .0035, .0035, .109], [.19, .0035, .0035, .105],
    [.32, .0035, .0035, .129], [.42, .0035, .0035, .103], [.47, .0035, .0035, .076]
  ], 6))
  const strap = batch('straps', loft([
    [.17, .02, .012, .038], [.25, .02, .012, .079], [.335, .021, .011, .094],
    [.42, .021, .012, .079], [.475, .021, .015, .062],
    [.502, .021, .033, .018], [.505, .019, .032, -.007]
  ], 8), 2)
  const pack = batch('backpacks', loft([
    [-.165, .089, .055], [-.14, .125, .075], [.093, .117, .067],
    [.153, .093, .059], [.168, .064, .042]
  ]))
  const root = new THREE.Matrix4(), torso = new THREE.Matrix4(), head = new THREE.Matrix4()
  const limb = new THREE.Matrix4(), part = new THREE.Matrix4()
  const scale = new THREE.Vector3(), rotation = new THREE.Euler(), tint = new THREE.Color()
  function pose(matrix, parent, x, y, z, pitch = 0, yaw = 0, roll = 0) {
    matrix.makeRotationFromEuler(rotation.set(pitch, yaw, roll, 'YXZ'))
    matrix.setPosition(x, y, z)
    if (parent) matrix.premultiply(parent)
  }
  let first = true
  function draw(batch, color, parent, x, y, z, w = 1, h = 1, d = 1, pitch = 0, yaw = 0, roll = 0) {
    pose(part, parent, x, y, z, pitch, yaw, roll)
    part.scale(scale.set(w, h, d))
    if (first) batch.setColorAt(batch.count, tint.setHex(color))
    batch.setMatrixAt(batch.count++, part)
  }

  function walk(time, player) {
    for (const mesh of batches) mesh.count = 0
    outfits.forEach(([jacket, pants, accent, hair], index) => {
      const lane = index % 4, side = lane < 2 ? -1 : 1
      const dir = (lane % 2 ? -1 : 1) * side
      const speed = [1.32, 1.18, 1.44, 1.24][lane]
      const distance = speed * time
      const z = dir * ((32 * Math.floor(index / 4) + [14, 23, 4, 16][lane] + distance) % 128 - 64)
      const size = .936 + .025 * ((index * 5) % 6)
      const slender = index % 3 === 0 || index % 5 === 0
      const breadth = slender ? .91 : 1.035
      const skin = [0xe3ab86, 0xc58968, 0x9d6243, 0xe7b394, 0xd09877, 0xedb590][index % 6]
      const bag = index % 3 === 1
      const leather = index % 2 ? 0x422d25 : 0x262524
      let detour = 0
      if (side > 0) {
        for (const table of terraces) {
          detour = Math.max(detour, 1 - THREE.MathUtils.smoothstep(Math.abs(z - table), 1.24, 3.74))
        }
      }
      const x = side * (lane % 2 ? 7.04 - .665 * detour : 6.1 - .308 * detour)
        + .045 * sin(index + time * .65)
      const yieldAmount = player ? Math.max(0, 1 - Math.abs(player.x - x)) *
        Math.max(0, 1 - ((player.z - z) / 2.2) ** 2) : 0
      const stride = 1.35 + (index % 4) * .028
      const cycle = (index * .323 + distance / (stride * size)) % 1
      const beat = TAU * cycle, swing = cos(beat - .19)
      const hips = .903 - .018 * cos(beat * 2 - .32)
      const footpath = THREE.MathUtils.clamp(side * x - side * dir * yieldAmount * .47, 5.79, 7.09 - .667 * detour)
      pose(root, null, side * footpath, .15, z, 0, dir > 0 ? 0 : Math.PI)
      root.scale(scale.setScalar(size))
      draw(contact, 0x1b1416, root, 0, .006, 0, 1.13, 1.63, 1, -Math.PI / 2)
      pose(torso, root, .019 * sin(beat), hips, 0, .052, .105 * swing, -.043 * sin(beat))
      const hem = index % 4 === 3 || index % 5 === 0 ? -.035 : -.088
      draw(coat, jacket, torso, 0, -.81 * hem, 0, breadth, 1 + 1.55 * hem, 1)
      draw(oval, skin, torso, 0, .537, .002, .057, .082, .059)
      draw(oval, accent, torso, 0, .506, .004, .102, .042, .091)
      if (index % 2) draw(block, accent, torso, .023, .416, .112, .067, .198, .021, .04, 0, -.139)
      draw(zip, leather, torso, 0, -.81 * hem, .001, 1, 1 + 1.55 * hem, 1)
      draw(oval, pants, root, 0, -.025 + hips, -.002, .154, .092, .103)
      if (bag) {
        draw(pack, leather, torso, 0, .286, -.16)
        draw(oval, jacket, torso, 0, .227, -.229, .103, .09, .04)
      }

      pose(head, torso, 0, .647, .028, -.041 + .037 * sin(time * 1.64 + index),
        -.085 * swing + .26 * sin(.79 * time + index * 2))
      draw(face, skin, head, 0, 0, 0)
      draw(oval, hair, head, 0, .069, -.009, .083, .066, .101)
      draw(oval, hair, head, 0, .014, -.052, .078, .094, .061)
      draw(oval, hair, head, -.013, .081, .046, .069, .044, .058, .2, .31, .12)
      if (slender) {
        draw(oval, hair, head, 0, -.075, -.088, .088, .146, .06, .23)
      } else if (index % 4 === 1) {
        draw(oval, accent, head, 0, .093, -.018, .092, .082, .108)
        draw(oval, accent, head, 0, .054, -.005, .096, .039, .111)
      }
      draw(oval, skin, head, 0, -.026, .089, .012, .023, .017, -.31)
      draw(oval, 0x894d40, head, 0, -.065, .087, .021, .003, .003)

      for (const sign of [-1, 1]) {
        draw(oval, skin, head, sign * .072, -.019, -.002, .014, .028, .017)
        draw(oval, 0x392920, head, sign * .03, -.004, .086, .011, .005, .004)
        draw(oval, hair, head, sign * .031, .012, .084, .018, .004, .005, 0, .29 * sign)
        if (bag) draw(strap, leather, torso, sign * .114 * breadth, 0, 0)
        const armX = sign * .181 * breadth
        const armZ = sign * .104
        const pitch = .29 * sign * swing + .064
        pose(limb, torso, armX, .442, 0, pitch, 0, armZ)
        draw(upper, jacket, limb, 0, 0, 0)
        const elbow = pitch - .26 - .075 * sign * swing
        pose(limb, torso, armX + .029 * sign, .442 - .298 * cos(pitch), -.298 * sin(pitch), elbow, 0, -.058 * sign)
        draw(lower, jacket, limb, 0, 0, 0)
        draw(oval, skin, limb, 0, -.304, .003, .028, .067, .041)
        draw(oval, skin, limb, -sign * .018, -.292, .035, .014, .035, .018, -.4)

        // Hold the foot still in world space during stance. Solve backwards from
        // the raised ankle during toe-off and swing to bend the knee forwards.
        const p = (cycle + (sign < 0 ? .5 : 0)) % 1
        const lift = Math.max(0, (p - .55) / .45)
        const ankleZ = stride * (.275 - p + lift ** 2 * (3 - 2 * lift))
        const footPitch = .62 * sin(THREE.MathUtils.clamp((p - .39) * 10, 0, Math.PI))
          - .14 * cos(Math.min(p * 21, Math.PI / 2))
          - .14 * Math.max(0, 1 - (1 - p) * 8)
        const ankleY = .094 + .105 * sin(lift * Math.PI) + .129 * Math.max(0, footPitch)
        const hipZ = .021 * sign * swing
        const dy = hips - ankleY, dz = ankleZ - hipZ
        const angle = -Math.atan2(dz, dy)
        const bend = Math.acos(Math.min(1, Math.hypot(dy, dz) / .86))
        const hipX = sign * .079
        const kneeY = hips - .43 * cos(angle - bend), kneeZ = hipZ - .43 * sin(angle - bend)
        draw(thigh, pants, root, hipX, hips, hipZ, 1, 1, 1, angle - bend)
        draw(shin, pants, root, hipX, kneeY, kneeZ, 1, 1, 1, angle + bend)
        pose(limb, root, hipX, ankleY, ankleZ, footPitch, sign * .084)
        draw(shoe, leather, limb, 0, 0, 0)
        draw(oval, index % 3 ? 0x242020 : 0xc9c1ae, limb, 0, -.076, .056, .058, .018, .133)
        draw(contact, 0x1c1514, root, hipX, .007, ankleZ + .044, .344, .59, 1, -Math.PI / 2)
      }
    })
    for (const mesh of batches) mesh.instanceMatrix.needsUpdate = true
    first = false
  }
  walk(0)
  return walk
}
