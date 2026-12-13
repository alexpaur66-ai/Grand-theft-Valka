import * as T from 'three'

// Join strips into one indexed mesh per finish. A strip is sampled across
// the profile (left to right), then along the road (south to north or west
// to east). With this ordering the top faces always wind towards +Y.
export class Surface {
  positions = []
  uvs = []
  colors = []
  indices = []

  point(x, y, z, u, v, value = 1, warmth = 0) {
    this.positions.push(x, y, z)
    this.uvs.push(u, v)
    this.colors.push(value + warmth, value, value - warmth)
  }

  strip(points, sections, sample) {
    for (let j = 0; j <= sections; j++) {
      const row = this.positions.length / 3
      for (let i = 0; i < points; i++) {
        sample(i, j / sections, j)
        if (j < sections && i < points - 1) {
          const a = row + i, b = a + points
          this.indices.push(a, a + 1, b, a + 1, b + 1, b)
        }
      }
    }
  }

  add(scene, name, material) {
    const geo = new T.BufferGeometry()
    geo.setAttribute('position', new T.Float32BufferAttribute(this.positions, 3))
    geo.setAttribute('uv', new T.Float32BufferAttribute(this.uvs, 2))
    geo.setAttribute('color', new T.Float32BufferAttribute(this.colors, 3))
    geo.setIndex(this.indices)
    geo.computeVertexNormals()
    const mesh = new T.Mesh(geo, material)
    mesh.name = name
    mesh.receiveShadow = true
    scene.add(mesh)
    return mesh
  }
}

// Fine dust at the outer edge, cooler granite chips along the dressed lip.
// Each kerbstone is roughly 84 cm long, with a 2 cm bevel above the gutter.
export const kerb = [[0, -.02, .19, 0], [0, .027, .61, .10],
  [0, .121, .8, .30], [.009, .142, .93, .35], [.024, .15, 1, .40],
  [.05, .15, .97, .44], [.255, .15, .85, .96], [.26, .15, .62, 1]]
