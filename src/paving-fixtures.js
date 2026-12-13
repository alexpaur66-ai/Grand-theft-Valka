import * as T from 'three'
import { segments } from './city.js'
import { Surface } from './paving-layout.js'
import { detail, pavingRandom, reliefMap, tileTexture } from './paving-materials.js'

// Stamped plate, slotted drain and square tree grate. Draw a height template
// in grayscale so light catches the lettering and raised edges as you pass.
function castIron() {
  const size = 256, w = size * 3, h = size
  const canvas = document.createElement('canvas')
  canvas.width = w
  canvas.height = h
  const p = canvas.getContext('2d')
  p.translate(128, 128)
  function circle(r, shade) {
    p.fillStyle = shade
    p.beginPath()
    p.arc(0, 0, r, 0, Math.PI * 2)
    p.fill()
  }
  function frame(r, shade) {
    p.fillStyle = shade
    p.fillRect(-r, -r, 2 * r, 2 * r)
  }
  for (const [r, value] of [[121,'#232323'],[113,'#969696'],[108,'#131313'],
      [103,'#b8b8b8'],[98,'#646464'],[45,'#adadad'],[42,'#424242'],[39,'#656565']]) {
    circle(r, value)
  }
  p.save()
  p.fillStyle = '#acacac'
  for (let i = 0; i < 48; i++) {
    p.rotate(Math.PI / 24)
    p.fillRect(-3, 83, 6, 12)
    p.fillRect(-2, 67, 4, 12)
    if (i % 2) p.fillRect(-3, 49, 6, 14)
  }
  p.restore()
  p.fillStyle = '#dbdbdb'
  p.textAlign = 'center'
  p.font = 'bold 19px sans-serif'
  p.fillText('PRAHA', 0, 7)
  p.fillRect(-21, -13, 42, 2)
  p.fillRect(-21, 11, 42, 2)
  p.fillStyle = '#222222'
  for (const side of [-1, 1]) p.fillRect(85 * side - 6, -12, 12, 24)

  p.translate(size, 0)
  frame(127, '#151515')
  frame(121, '#6d6d6d')
  frame(113, '#242424')
  frame(109, '#959595')
  frame(102, '#171717')
  p.fillStyle = '#929292'
  for (let i = -94; i <= 94; i += 21) p.fillRect(i - 6, -105, 12, 210)
  p.fillRect(-105, -5, 210, 10)
  p.fillStyle = '#343434'
  for (const x of [-111, 102]) for (const y of [-111, 102]) p.fillRect(x, y, 9, 9)

  p.translate(size, 0)
  frame(127, '#191919')
  frame(122, '#808080')
  frame(115, '#323232')
  frame(108, '#6c6c6c')
  frame(104, '#191919')
  p.save()
  for (let i = 1; i <= 32; i++) {
    p.rotate(Math.PI / 16)
    const outer = 105 / Math.max(Math.abs(Math.cos(i * Math.PI / 16)),Math.abs(Math.sin(i * Math.PI / 16)))
    p.fillStyle = '#777777'
    p.fillRect(33, -2, outer - 33, 4)
    if (!(i % 8)) p.fillRect(39, -5, 72, 10)
  }
  p.restore()
  for (const r of [42, 62, 85, 100]) {
    p.strokeStyle = '#868686'
    p.lineWidth = r === 42 ? 6 : 3
    p.beginPath()
    p.arc(0, 0, r, 0, Math.PI * 2)
    p.stroke()
  }
  circle(38, '#171717')

  const pixels = p.getImageData(0, 0, w, h).data
  const heights = new Float32Array(w * h)
  const random = pavingRandom(116)
  const rust = detail(w, h, 53, 17, random)
  for (let k = 0; k < heights.length; k++) {
    const i = 4 * k, raised = pixels[i] / 255, corrosion = rust[k] + .3
    const grit = random() + random() - 1
    heights[k] = raised * 4.1 + .21 * grit
    const value = 14 + raised * 148 + grit * 34
    pixels[i] = value + 11 + corrosion * 17
    pixels[i + 1] = value + corrosion * 4
    pixels[i + 2] = value - 5 - corrosion * 4
  }
  return new T.MeshStandardMaterial({
    map: tileTexture(pixels, w, h, true), normalMap: reliefMap(heights, w, h),
    metalness: .21, roughness: .61, alphaTest: .45, vertexColors: true, userData: { wetSurface: 'trim' }
  })
}

function cover(surface, index, x, y, z, width, length, angle, shade) {
  const c = Math.cos(angle), s = Math.sin(angle)
  surface.strip(2, 1, (i, t) => {
    const px = (i - .5) * width, pz = (.5 - t) * length
    surface.point(x + px * c + pz * s, y, z + pz * c - px * s,
      (index + i * .988 + .006) / 3, .994 - t * .988, shade)
  })
}

export function buildIronwork(scene, trees) {
  const plates = new Surface()
  const random = pavingRandom(921)
  for (let i = 0; i < 6; i++) {
    cover(plates, 0, (i % 2 ? 1 : -1) * 2.32, .006, i * 23 - 62, .83, .83, random() * 6.28, 1)
  }
  for (let i = 0; i < 22; i++) {
    cover(plates, 1, (i % 2 ? 1 : -1) * 4.74, .004, i * 6 - 64, .44, .44, 0, .87)
  }
  for (const {a, length, v} of segments) {
    if (v && a.x === 0 && a.z < 0) continue
    for (const side of [-1, 1]) {
      const along = length * (.22 + random() * .52), offset = side * (1.55 + random() * 2.75)
      const x = a.x + (v ? offset : along), z = a.z + (v ? along : offset)
      cover(plates, 0, x, -.004, z, .8, .8, random() * 6.28, .9 + .2 * random())
      for (let d = 13 + random() * 4; d < length - 10; d += 11 + random() * 6) {
        const x = a.x + (v ? 5.779 * side : d), z = a.z + (v ? d : 5.779 * side)
        cover(plates, 1, x, -.003, z, .4, .58, v ? 0 : Math.PI / 2, .88)
      }
    }
  }
  for (const {x,z} of trees) cover(plates, 2, x, .168, z, 1.24, 1.24, 0, 1)
  plates.add(scene, 'Prague · cast iron covers', castIron())
}

// Soft dirt at pole bases stays visible under diffuse light and on the Low
// preset. The post locations are the same ones used for collision.
export function footings(scene, locations) {
  const size = 64
  const pixels = new Uint8ClampedArray(size * size * 4)
  for (let i = 0; i < size * size; i++) {
    const x = (i % size + .5) / size * 2 - 1
    const z = (Math.floor(i / size) + .5) / size * 2 - 1
    const d = x * x + z * z
    pixels[4 * i] = 45
    pixels[4 * i + 1] = 33
    pixels[4 * i + 2] = 26
    pixels[4 * i + 3] = 234 * Math.exp(-3.75 * d) * Math.max(0, 1 - d)
  }
  const material = new T.MeshBasicMaterial({
    map: tileTexture(pixels, size, size, true), transparent: true, depthWrite: false
  })
  const batch = new T.InstancedMesh(new T.PlaneGeometry(1,1).rotateX(-Math.PI / 2), material, locations.length)
  batch.name = 'Ironwork · footings'
  const m = new T.Matrix4()
  locations.forEach(([x, z, diameter], i) => {
    batch.setMatrixAt(i, m.makeScale(diameter, 1, diameter).setPosition(x, .157, z))
  })
  scene.add(batch)
}
