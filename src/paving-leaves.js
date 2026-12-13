import * as T from 'three'
import { nearestRoad } from './city.js'
import { Surface } from './paving-layout.js'
import { detail, pavingRandom, tileTexture } from './paving-materials.js'

// Linden leaves, from yellow-green to dry copper. Include the short petiole,
// the raised midrib, fine veins and a little offset shade under the curl.
function lindenAtlas() {
  const tones = [[167,137,55], [213,148,47], [185,95,32], [137,77,38]]
  const w = 96 * tones.length, h = 128
  const pixels = new Uint8ClampedArray(w*h*4)
  const random = pavingRandom(579)
  const fleck = detail(w,h,47,19,random)
  function shape(x,y) {
    const t = Math.max(0,Math.min(1,(y-.147)/.8))
    const r = .483 * Math.sin(Math.PI * Math.pow(t,.63)) ** .71 * (1-.34*t)
    const notch = Math.max(0,.14 - Math.abs(x) * 1.26)
    return Math.min(t - notch, r - Math.abs(x))
  }
  for(let y=0;y<h;y++) for(let x=0;x<w;x++) {
    const cell = Math.floor(x/96), i = y*w+x, k = 4*i
    const v=(y+.5)/h
    const u=(x%96+.5)/96-.5+.023*Math.sin(v*5+cell)
    const stem = v>.021 && v<.37 && Math.abs(u)<.011
    const rim = shape(u,v) + Math.sin(v*117)*.008 + fleck[i]*.024
    if(stem || rim>0) {
      const [r,g,b] = tones[cell]
      const side = Math.abs(u)
      const vein = Math.abs(Math.sin((v-side*.82)*25+fleck[i]*.38))
      const rib = Math.max(0,1-Math.min(side*91,vein*6))
      const marks = Math.max(0,fleck[i]-.35)
      const grain = .98 + (random()-.5)*.24 + .11*fleck[i] - marks*marks*1.93
      const value = grain * Math.min(1,.68+Math.max(0,rim)*11)
      pixels[k] = r * value + 39 * rib
      pixels[k+1] = g * value + 29 * rib
      pixels[k+2] = b * value + 14 * rib
      pixels[k+3] = 255
    } else {
      const shadow=shape(u+.047,v-.033)
      pixels[k] = 23
      pixels[k+1] = 14
      pixels[k+2] = 7
      pixels[k+3] = 158*Math.min(1,Math.max(0,(shadow+.044)*13))
    }
  }
  return tileTexture(pixels,w,h,true)
}

export function vergeLeaves(scene, trees) {
  const leaves = new Surface()
  const random = pavingRandom(4560)
  function leaf(x,y,z) {
    const angle = random()*Math.PI*2
    const s = Math.sin(angle), c = Math.cos(angle)
    const size = .094+random()*.103
    const index = Math.floor(random()*4)
    const age = .53 + random()*.53
    const curl = .002 + random()*.015
    leaves.strip(3,1,(i,t) => {
      const px = (i-1)*size*.38, pz = (.5-t)*size
      const shade = age * (i===1 ? 1 : .79)
      leaves.point(x + px*c + pz*s, y + (i===1 ? curl : 0), z + pz*c - px*s,
        (index+i*.5)*.25, t, shade)
    })
  }
  for(const tree of trees) {
    const {x,z,road} = nearestRoad(tree)
    const side = Math.sign(road.v ? tree.x-x : tree.z-z)
    const drift = (random()-.5)*3.2
    // Most blown down into the channel, a few left around the grating.
    const count = 10 + Math.floor(random()*16)
    for(let i=0;i<count;i++) {
      const d = drift+(random()+random()-1)*(i%3===0 ? 1.27 : 4.12)
      const patch = random()
      let s, y
      if(patch<.54) {
        s = 5.67 + random()*.23
        y = .001
      } else if(patch<.89) {
        s = 6.14 + random()*2.2
        if(Math.hypot(s-6.86,d)<.37) continue
        y = Math.max(Math.abs(s-6.86),Math.abs(d))<.72 ? .171 : .155
      } else {
        s = 4.12 + random()*1.19
        y = -.009
      }
      leaf(x+(road.v?s*side:d),y,z+(road.v?d:s*side))
    }
  }
  // Windblown groups by the old bollards and drains.
  for(const side of [-1,1]) for(const station of [-60,-32,-12,8,24,41,57]) {
    const count = 3 + Math.floor(random()*8)
    for(let i=0;i<count;i++) {
      const z = station+(random()+random()-1)*2.65
      if(random()<.63) leaf(side*(4.51+random()*.39),.008,z)
      else leaf(side*(5.17+random()*1.22),.156,z)
    }
  }
  const material = new T.MeshLambertMaterial({
    map:lindenAtlas(),vertexColors:true,transparent:true,alphaTest:.02,depthWrite:false
  })
  leaves.add(scene,'District · fallen linden leaves',material)
}
