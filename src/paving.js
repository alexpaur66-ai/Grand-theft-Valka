import { stonework, railMaterial, pavingRandom } from './paving-materials.js'
import { Surface, kerb } from './paving-layout.js'
export { stoneMaterial } from './paving-materials.js'

// Darker bed at the tracks, two subtly polished wheel paths, and an apron
// of inset granite at each gutter. The driving surface remains at y = 0.
const roadEdge = [
  [.33,.96], [.52,.83], [.64,.32], [.798,.32], [.91,.78], [1.32,.96],
  [1.93,.89], [2.4,.74], [2.68,.79], [3.18,.98], [3.78,.78], [4.06,.71],
  [4.33,.81], [4.6,.71], [4.72,.47], [4.73,.19]
]
const railProfile = [
  [.622,.001,.27], [.643,.002,.52], [.654,.005,.72], [.661,.004,.37],
  [.663,.012,.68], [.667,.014,.84], [.677,.013,.93], [.68,.009,.46],
  [.682,.001,.24], [.715,.001,.21], [.7175,.014,.62], [.724,.017,.89],
  [.743,.018,1], [.761,.017,.92], [.776,.013,.56], [.78,.005,.38],
  [.79,.004,.42], [.807,.002,.51], [.827,.001,.29]
]
const promenade = [
  [5.26,.15,.65,0], [5.53,.15,.79,.27 / 3.34], [6.4,.15,.95,1.14 / 3.34],
  [7.6,.15,.82,2.34 / 3.34], [8.14,.15,.52,2.88 / 3.34], [8.6,.15,.11,1]
]

export function buildPaving(scene) {
  const { street, walk, curb } = stonework(scene)
  const random = pavingRandom(788)
  const road = new Surface(), footway = new Surface()
  const tracks = new Surface(), edges = new Surface()

  const cross = [...roadEdge.slice().reverse().map(([x, v]) => [-x, v]), ...roadEdge]
  road.strip(cross.length, 114, (i, t) => {
    const [x, brightness] = cross[i], z = 65 - 130 * t
    const stain = .98 + .084 * Math.sin(z * .65 + x * 2.45)
      + .075 * Math.cos(z * 1.4 - x * .87) + .21 * (random() - .5)
    road.point(x, 0, z, x / 4, (100 - z) / 4, brightness * stain)
  })

  for (const side of [-1, 1]) {
    const index = (list, i) => list[side === 1 ? i : list.length - 1 - i]
    road.strip(3, 41, (i, t) => {
      const x = index([4.73, 4.93, 5], i)
      const v = x === 4.73 ? .34 : x === 5 ? .2 : .69
      road.point(side * x, 0, 65 - 130 * t, 130 * t / 4, (x - 4.73) / 3.22, v, .016)
    })
    footway.strip(promenade.length, 82, (i, t) => {
      const [x, y, shade, u] = index(promenade, i)
      const z = (65 - .26) * (1 - 2 * t)
      const age = .99 + .075 * Math.sin(z * .65 + side * x * 1.832) + .2 * (random() - .5)
      footway.point(x * side, y, z, u, (100 - z) / 3.34, shade * age, .013)
    })
    edges.strip(kerb.length, 28, (i, t) => {
      const [x, y, shade, u] = index(kerb, i)
      edges.point((5 + x) * side, y, (65 - x) * (1 - 2 * t), u, t * 130 / 4.2, shade * (.93 + .14 * random()))
    })
    // A narrow sett riser closes the 14 mm step onto rolled asphalt.
    road.strip(2, 1, (i,t) => {
      const x = t * 10 - 5, y = side > 0 ? 1 - i : i
      road.point(x, (y - 1) * .02, side * 65, x / 4, y * .005, .32)
    })
    // The opposing running faces remain at ±0.7175 m (standard gauge).
    tracks.strip(railProfile.length, 24, (i, t) => {
      const [x, y, shade] = index(railProfile, i)
      tracks.point(x * side, y, 231 - 336 * t, (x - .622) / .205, t * 28, shade)
    })
  }
  road.add(scene, 'Karmelitská · setts and gutters', street)
  footway.add(scene, 'Karmelitská · marble paving', walk)
  edges.add(scene, 'Karmelitská · granite kerbs', curb)
  tracks.add(scene, 'Karmelitská · grooved tram rails', railMaterial())
}
