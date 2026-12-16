// Original Prague Drive textures, shared with the web game. Keep height detail
// in alpha on solid paving. The only alpha-tested finish here is paint.
import { deflateSync, crc32 } from 'node:zlib'
import { writeFileSync } from 'node:fs'
import { asphaltMaterial, stonework, pavingRandom, detail, markingMaterial,
         railMaterial } from '../../../src/paving-materials.js'

const out = new URL('../../Assets/PragueDrive/Resources/Smichov/', import.meta.url)
function chunk(name, data) {
  const size = Buffer.alloc(4), sum = Buffer.alloc(4)
  size.writeUInt32BE(data.length)
  const body = Buffer.concat([Buffer.from(name), data])
  sum.writeUInt32BE(crc32(body))
  return Buffer.concat([size, body, sum])
}

function tile(name, {width, height, data}, alpha=false) {
  const header = Buffer.alloc(13)
  header.writeUInt32BE(width, 0)
  header.writeUInt32BE(height, 4)
  header[8] = 8
  header[9] = alpha ? 6 : 2
  // The Three DataTextures start at the bottom of the texture.
  const channels = alpha ? 4 : 3
  const rows = Buffer.alloc(height * (width * channels + 1))
  let p = 0
  for (let y=height-1; y>=0; --y) {
    ++p
    for (let x=0, q=4*y*width; x<width; ++x, q+=4)
      for (let c=0; c<channels; ++c) rows[p++] = data[q+c]
  }
  const bytes = Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),
    chunk('IHDR',header), chunk('IDAT',deflateSync(rows,{level:9})), chunk('IEND',Buffer.alloc(0))])
  writeFileSync(new URL(name+'.png', out), bytes)
  console.log(name, width, height, bytes.length)
}

function verge() {
  const width = 768, height = width, random = pavingRandom(19740909)
  const layer = (x,y) => detail(width,height,x,y,random)
  const dry = layer(7,8), roots = layer(18,19), soil = layer(61,62)
  const blades = layer(363,185), moss = layer(134,118)
  const data = new Uint8ClampedArray(width*height*4)
  for (let i=0, p=0; i<dry.length; ++i, p+=4) {
    const v = 12*roots[i] + 11*soil[i] + 15*moss[i] + 27*blades[i] + 32*(random()+random()-1)
    const sun = dry[i]*20 + 8*moss[i]
    data[p] = 131 + v + sun
    data[p+1] = 145 + v + .27*sun
    data[p+2] = 89 + v - .11*sun
    data[p+3] = 255
  }
  return {width,height,data}
}

// Reconstruct local relief from the original normal field. The Poisson
// equation integrates the two slopes. Jacobi relaxation wraps at every
// edge, so filtering and distant mip levels keep the material seamless.
function relief(mat) {
  const {width:w,height:h,data} = mat.normalMap.image
  const length = w*h, rhs = new Float32Array(length)
  let previous = new Float32Array(length), next = new Float32Array(length)
  const dx = i => (127.5-data[4*i])/Math.max(12,data[4*i+2]-127.5)
  const dy = i => (127.5-data[4*i+1])/Math.max(12,data[4*i+2]-127.5)
  for(let y=0,k=0; y<h; ++y) {
    const lo = ((y+h-1)%h)*w, hi = ((y+1)%h)*w
    for(let x=0; x<w; ++x,++k) {
      const left = x ? k-1 : k+w-1, right = x===w-1 ? k-w+1 : k+1
      rhs[k] = (dx(right) - dx(left) + dy(hi+x) - dy(lo+x)) * .5
    }
  }
  for(let iteration=0; iteration<82; ++iteration) {
    for(let y=0,k=0; y<h; ++y) {
      const lo = ((y+h-1)%h)*w, hi = ((y+1)%h)*w
      for(let x=0; x<w; ++x,++k) {
        const left = x ? k-1 : k+w-1, right = x===w-1 ? k-w+1 : k+1
        next[k] = (previous[left]+previous[right]+previous[hi+x]+previous[lo+x]-rhs[k])*.25
      }
    }
    const swap = previous; previous = next; next = swap
  }
  return previous
}

const byte = x => Math.min(255,Math.max(0,Math.round(x)))
function paving(mat, weight, scale, bias) {
  const image = mat.map.image, values = relief(mat)
  const normal = mat.normalMap.image.data
  for (let i=0; i<normal.length; i+=4) {
    const light = 1 + weight*((normal[i]+normal[i+1]-255)*.00115 - (255-normal[i+2])*.0016)
    for (let c=0; c<3; ++c)
      image.data[i+c] = byte(image.data[i+c]*light)
    image.data[i+3] = byte(bias+scale*values[i>>2])
  }
  return image
}

const stone = stonework({})
tile('Asphalt', paving(asphaltMaterial(),.3,340,124),true)
tile('Setts', paving(stone.street,.68,64,163),true)
tile('Mosaic', paving(stone.walk,.6,143,156),true)
tile('Granite', paving(stone.curb,.9,95,148))
tile('Verge', verge())
tile('Rail', railMaterial().map.image)
tile('Paint', markingMaterial().map.image, true)
