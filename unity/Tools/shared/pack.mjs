// Named Unity mesh batches for the Prague Drive project. Positions and normals
// are supplied in Unity coordinates. The writer normalizes the front winding.
import { gzipSync } from 'node:zlib'
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname } from 'node:path'

const modes = new Set(['solid', 'cutout', 'glass', 'unlit'])
const floats = (array, size, label) => {
  if (array.length !== size) throw Error(`${label}: expected ${size} components, found ${array.length}`)
  const result = Buffer.allocUnsafe(size * 4)
  for (let i = 0; i < size; i++) {
    if (!Number.isFinite(array[i])) throw Error(`${label}: non-finite value at ${i}`)
    result.writeFloatLE(array[i], i * 4)
  }
  return result
}

// A face pointing at a Unity camera looking along +Z must be clockwise in
// screen space. Its (B-A) x (C-A) then agrees with the outward normals (-Z).
// Mirroring Three's Z reverses that sign. Test the final coordinates so both
// mirrored sources and meshes authored directly in Unity axes work.
function outward(p, n, a, b, c) {
  const x = p[b] - p[a], y = p[b+1] - p[a+1], z = p[b+2] - p[a+2]
  const u = p[c] - p[a], v = p[c+1] - p[a+1], w = p[c+2] - p[a+2]
  return (y*w - z*v) * (n[a] + n[b] + n[c]) +
    (z*u - x*w) * (n[a+1] + n[b+1] + n[c+1]) +
    (x*v - y*u) * (n[a+2] + n[b+2] + n[c+2]) >= 0
}

export function writePack(filename, meshes) {
  const buffers = [], batches = []
  if (!meshes.length) throw Error('Cannot export empty scene')
  for (const mesh of meshes) {
    const { name, part = 'static', texture = '', mode = 'solid', doubleSided = false,
      smoothness = .24, metallic = 0, positions, normals, uvs, colors, indices } = mesh
    const nv = positions.length / 3, ni = indices.length
    if (!name || !part || !Number.isInteger(nv) || nv < 3 || !ni || ni % 3 ||
        !modes.has(mode) || ![smoothness,metallic].every(x=>Number.isFinite(x) && x >= 0 && x <= 1))
      throw Error(`Invalid mesh metadata: ${name} ${part} ${mode} ${nv} vertices ${ni} indices`)
    const hasUV = !!uvs?.length, hasColor = !!colors?.length
    batches.push({name, part, texture, mode, doubleSided: !!doubleSided, smoothness, metallic, nv, ni, hasUV, hasColor})
    buffers.push(floats(positions, nv * 3, name), floats(normals, nv * 3, name))
    if (hasUV) buffers.push(floats(uvs, nv * 2, name))
    if (hasColor) {
      if (colors.length !== 4 * nv || colors.some(c => !Number.isFinite(c) || c < 0 || c > 255))
        throw Error(`${name}: expected RGBA sRGB bytes for each vertex`)
      buffers.push(Buffer.from(colors))
    }
    const idx = Buffer.allocUnsafe(ni * 4)
    for (let i=0; i < ni; i++) {
      if (!Number.isInteger(indices[i]) || indices[i] < 0 || indices[i] >= nv)
        throw Error(`${name}: invalid index at ${i}`)
    }
    for (let i=0; i < ni; i+=3) {
      const a = indices[i], b = indices[i+1], c = indices[i+2]
      const keep = outward(positions, normals, 3*a, 3*b, 3*c)
      idx.writeUInt32LE(a, i*4)
      idx.writeUInt32LE(keep ? b : c, i*4+4)
      idx.writeUInt32LE(keep ? c : b, i*4+8)
    }
    buffers.push(idx)
  }
  const header = Buffer.from(JSON.stringify({batches}), 'utf8')
  const prefix = Buffer.alloc(8)
  prefix.write('PD01')
  prefix.writeUInt32LE(header.length, 4)
  const data = gzipSync(Buffer.concat([prefix, header, ...buffers]), {level: 7})
  mkdirSync(dirname(filename), {recursive:true})
  writeFileSync(filename, data)
  console.log(`Wrote ${batches.length} batches, ${batches.reduce((n,b)=>n+b.ni/3,0)} triangles and ${data.length} bytes to ${filename}`)
}
