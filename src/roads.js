import * as T from 'three'
import { blocks, segments, nodes } from './city.js'
import { stonework, pavingRandom, asphaltMaterial, markingMaterial } from './paving-materials.js'
import { buildIronwork } from './paving-fixtures.js'
import { avenueLamps } from './street.js'
import { vergeLeaves } from './paving-leaves.js'
import { Surface, kerb } from './paving-layout.js'

// Sweep the wheel paths down each road rather than repeating an entire
// lane texture. They broaden and disappear where the traffic changes lane.
const wheelPaths = [
  [.33,.93], [1.32,.99], [1.71,.89], [2.13,.69], [2.52,.88], [2.97,.97],
  [3.47,.85], [3.81,.68], [4.24,.87], [4.83,1], [5.36,.91], [5.58,.65], [6,.25]
]
const crossSection = [
  ...wheelPaths.slice().reverse().map(([x, v]) => [-x, v]), [0, .76], ...wheelPaths
]

// A few resurfaced service cuts. Pinch the existing rows around the tar
// bead rather than floating a second, coplanar rectangle over the road.
function asphaltRows(start, end, n, random) {
  const length = end - start
  let rows = Array.from({length:n+1}, (_,i) => ({t:start+length*i/n}))
  if (length<60 || random()<.31) return rows
  const a = start+length*(.23+random()*.5)
  const b = a+1.6+random()*3.8
  const side = random()<.5 ? 1 : -1
  const first = 1+Math.floor(random()*4)
  const l = wheelPaths[first][0], r = wheelPaths[first+6][0]
  const band = [l,l+.041,l+.086,(l+r)*.5,r-.086,r-.041,r]
  const fill = .71 + .21*random()
  rows = rows.filter(({t})=>t<a-.8||t>b+.8)
  const stations = [a-.052,a,a+.063,b-.063,b,b+.052]
  stations.forEach((t,index) => {
    const boundary = index===1||index===4, inside = index===2||index===3
    rows.push({t,side,first,band,fill,boundary,inside})
  })
  return rows.sort((a,b)=>a.t-b.t)
}

function buildCarriageways(scene) {
  const random = pavingRandom(866), repairs = pavingRandom(217)
  const deck = new Surface(), paint = new Surface(), gutter = new Surface()
  function asphalt(x, z, value) {
    deck.point(x, -.014, z, x / 3.64, -z / 3.64, value)
  }
  function apron(x0, z0, x1, z1) {
    deck.strip(2, 1, (i, t) => asphalt(i ? x1 : x0, t ? z0 : z1, .87))
  }
  for (const {x, z} of nodes) apron(x - 6, z - 6, x + 6, z + 6)
  // The tram can still be seen when it moves into the vaulted portals.
  apron(-2.5, -118, 2.5, -84)
  apron(-2.5, 220, 2.5, 246)

  function stripe(x, z, w, length, vertical, tone) {
    const shift = random()
    paint.strip(2, 1, (i, t) => {
      const along = (t - .5) * length, across = (i - .5) * w
      const px = x + (vertical ? across : along), pz = z + (vertical ? -along : across)
      paint.point(px, .001, pz, i, t * length / 3.78 + shift, tone * (.86 + random() * .14))
    })
  }
  for (const {a, length, v} of segments) {
    const rails = v && a.x === 0, original = rails && a.z < 0
    const px = (t, s) => a.x + (v ? s : t), pz = (t, s) => a.z + (v ? t : s)
    const phase = random() * 6.28
    function course(start, end) {
      const n = Math.ceil((end - start) / 7.3)
      const fade = .95 + random() * .09
      const rows = asphaltRows(start, end, n, repairs)
      deck.strip(crossSection.length, rows.length-1, (i, _, j) => {
        const row = rows[j]
        let t = row.t, [offset, tone] = crossSection[i]
        if (row.band) {
          const k = (i - wheelPaths.length) * row.side - row.first - 1
          if (k>=0 && k<row.band.length) {
            offset = row.side * row.band[k] + (repairs()-.5)*.014
            t += (repairs()-.5)*.019
            if (k>0 && k<6) {
              if (row.boundary || (row.inside && (k===1 || k===5))) tone *= .42 + .29*repairs()
              else if (row.inside) tone *= row.fill
            }
          }
        }
        const drift = Math.sin(t * .17 + phase) * .11 + Math.sin(t * .34) * .056
        const s = (v ? -offset : offset) + (Math.abs(offset) < 4.36 ? drift : 0)
        const mix = .5 - Math.abs((t - start) / (end - start) - .5)
        const strength = Math.min(1, mix * 9)
        const value = (tone + (random() - .5) * .14) * fade
        asphalt(px(t,s), pz(t,s), .87 + strength * (value - .87))
      })
      for (const side of [-1, 1]) {
        gutter.strip(4, n, (i, f) => {
          const t = start + f * (end - start)
          const j = (v ? side < 0 : side > 0) ? i : 3 - i
          const s = side * [5.565, 5.77, 5.928, 6][j]
          const tone = [.36, .66, .52, .23][j] * (.85 + .21 * random())
          gutter.point(px(t, s), -.009, pz(t, s), t / 4, (Math.abs(s) - 5.565) / 2.61, tone, .018)
        })
      }
    }
    if (original) {
      course(6, 13)
      course(length - 13, length - 6)
    } else {
      course(6, length - 6)
      for (const offset of [-5.47, 5.47]) {
        stripe(px(length / 2, offset), pz(length / 2, offset), .118, length - 22, v, .77)
      }
      if (!rails) {
        for (let t = 16; t < length - 14; t += 6) {
          stripe(px(t, 0), pz(t, 0), .144, 2.95, v, .84 + random() * .16)
        }
      }
    }
    // Leave the flange ways unpainted. Each stop bar is on the incoming lane.
    for (const dir of [1, -1]) {
      const t = dir === 1 ? 8.7 : length - 8.7
      for (let i = 0; i < 12; i++) {
        const s = (i - 5.5) * .91
        if (rails && Math.abs(s) < .8) continue
        stripe(px(t,s), pz(t,s), .49, 2.75, v, .84 + random() * .16)
      }
      const lane = dir * (v ? 3.2 : -3.2), stop = t + dir * 2.15
      stripe(px(stop,lane), pz(stop,lane), .28, 4.35, !v, .97)
    }
  }
  deck.add(scene, 'District · asphalt', asphaltMaterial())
  gutter.add(scene, 'District · sett gutters', stonework(scene).street)
  paint.add(scene, 'District · worn road paint', markingMaterial())
}

function buildPavements(scene) {
  const lips = new Surface(), tiles = new Surface()
  const random = pavingRandom(6396)
  const { curb, walk } = stonework(scene)

  function block(x0, z0, x1, z1) {
    const reach = Math.min(3.55, (x1 - x0) * .5, (z1 - z0) * .5)
    function edge(x, z, dx, dz, length) {
      // The border and the painted diamonds turn with the street. Mitre
      // the corners at 45 degrees rather than cutting across the pattern.
      function piece(start, end) {
        const n = Math.ceil((end - start) / 18)
        function sample(surface, s, t, y, u, shade, period) {
          const lip = surface === lips ? s * .26 / .29 : .26
          const a = start === 0 ? s : start - lip, b = end === length ? length - s : end + lip
          const d = a + t * (b - a)
          const age = .92 + random() * .16
          surface.point(x + dx * d - dz * s, y, z + dz * d + dx * s, u, d / period, shade * age, .013)
        }
        lips.strip(kerb.length, n, (i, t) => {
          const [s, y, shade, u] = kerb[i]
          sample(lips, s * .29 / .26, t, y, u, shade, 4.2)
        })
        tiles.strip(5, n, (i, t) => {
          const u = [0, .16, .51, .87, 1][i]
          const shade = [.58, .86, .92, .76, .46][i]
          sample(tiles, .29 + u * (reach - .29), t, i ? .148 : .15, u, shade, 3.34)
        })
      }
      // The old street owns its own mosaic and raised kerbs, a metre closer
      // to the tracks than the kerbs through the rest of the district.
      if (Math.abs(x) === 6 && dz && z0 < -65 && z1 > 65) {
        piece(0, Math.abs(z) - 65)
        piece(Math.abs(z) + 65, length)
      } else piece(0, length)
    }
    edge(x0, z0, 1, 0, x1 - x0)
    edge(x1, z0, 0, 1, z1 - z0)
    edge(x1, z1, -1, 0, x1 - x0)
    edge(x0, z1, 0, -1, z1 - z0)
    // The footprint behind the fronts extends below the gardens and shops.
    if (x1 - x0 > reach * 2 && z1 - z0 > reach * 2) {
      tiles.strip(2, 1, (i, t) => {
        const x = i ? x1 - reach : x0 + reach, z = t ? z0 + reach : z1 - reach
        tiles.point(x, .148, z, x / 3.34, -z / 3.34, .6)
      })
    }
  }
  for (const b of blocks) block(b.x0 + 6, b.z0 + 6, b.x1 - 6, b.z1 - 6)
  block(-23, -84, -6, 220)
  // There is room for a single band of smaller marble cubes between the
  // road and parapet on the quay. Keep the stones square here, too.
  for (const side of [-1,1]) {
    lips.strip(kerb.length, 23, (i, t) => {
      const [s, y, shade, u] = kerb[side < 0 ? i : kerb.length - 1 - i]
      const x = side === -1 ? 218 + s * .29 / .26 : 220.47 - s * .29 / .26
      lips.point(x, y, 295 - t * 443, u, t * 443 / 4.2, shade)
    })
  }
  tiles.strip(5, 23, (i, t) => {
    const u = i * .25
    const age = [.56, .92, .99, .82, .42][i] * (.92 + random() * .16)
    tiles.point(218.29 + u * 1.89, .15, 295 - t * 443, u, t * 443 / 1.89, age, .013)
  })
  for (const [a, b] of [[-118, -84], [220, 246]]) {
    block(-25, a, -2.5, b)
    block(2.5, a, 218, b)
  }
  for (const sx of [-1,1]) for (const sz of [-1,1]) {
    // Mitred return where the historic street opens into the broader one.
    lips.strip(kerb.length, 1, (i, t) => {
      const [s,y,shade,u] = kerb[sx * sz > 0 ? kerb.length - 1 - i : i]
      const x = sx * (t ? 6 + s * .29 / .26 : 5 + s)
      lips.point(x, y, sz * (65-s), u, x / 4.2, shade)
    })
  }
  tiles.add(scene, 'District · marble paving', walk)
  lips.add(scene, 'District · granite kerbs', curb)
}

export function buildRoads(scene,solids){
  buildCarriageways(scene)
  buildPavements(scene)
  // Fill the rear of the set below the skyline on wide camera turns.
  const floor = new T.Mesh(new T.PlaneGeometry(368,590).rotateX(-Math.PI/2),new T.MeshLambertMaterial({color:0x736859}))
  floor.position.set(36,-.18,68)
  scene.add(floor)

  const cube=new T.BoxGeometry()
  const pole=new T.CylinderGeometry(1,1,1,10)
  const instances=new Map()
  const obj=new T.Object3D()
  function place(shape,color,x,y,z,w,h,d,ry=0,rz=0){
    obj.position.set(x,y,z)
    obj.scale.set(w,h,d)
    obj.rotation.set(0,ry,rz)
    obj.updateMatrix()
    if(!instances.has(shape))instances.set(shape,[])
    instances.get(shape).push([obj.matrix.clone(),new T.Color(color)])
  }
  const stone=0xb9a892, iron=0x293030
  // Painted ochre portals at the two rail entrances.
  for(const sign of [-1,1]){
    const z=sign<0?-92:221.3
    for(const side of [-1,1]){
      place(cube,stone,side*4.52,4,z+sign*2,4,8,4)
      place(cube,0x423e36,side*2.46,3.2,z+sign*1.6,.15,6.4,3.23)
      place(cube,0x2d2726,side*2.54,.48,z+sign*.2,.36,.95,.5)
    }
    place(cube,0x282522,0,6.21,z+sign*1.6,5,.3,3.25)
    place(cube,stone,0,7.17,z+sign*1.94,5.4,1.86,3.85)
    place(cube,0xdac6a0,0,8.07,z+sign*2,13.4,.46,4.49)
    place(cube,0x675c51,0,6.35,z,6,.22,.21)
    place(cube,0x141619,0,3.02,z+sign*2.03,5.4,6.25,.25)
    for(const side of [-1,1])for(let n=0;n<3;n++)place(cube,0xecc995,side*2.65,5.17+n*.47,z,.23+n*.23,.49,.21)
    for(const side of [-1,1])for(const x of [2.66,3.6]){
      const px=side*x,pz=sign<0?-84.45:220.45
      place(pole,iron,px,.52,pz,.085,.93,.085)
      place(pole,0xe9c968,px,.81,pz,.093,.13,.093)
      solids.push({x:px,z:pz,hx:.12,hz:.12})
    }
  }
  const trees=[], bases=[], signs=[]
  for(const {a,v,length} of segments){
    if(v && a.x===0 && a.z<0)continue
    for(const side of [-1,1]){
      if(v&&side===1&&a.x===212)continue
      const count=Math.floor(length/24)
      for(let i=0;i<count;i++){
        const t=15+(length-30)*i/(count-1), offset=side*6.86
        const x=a.x+(v?offset:t),z=a.z+(v?t:offset)
        if(z>84 && z<209 && x>112 && x<206)continue
        if(Math.abs(x-159)<5&&Math.abs(z-78)<10)continue
        if(i%2===1){
          trees.push({x,z})
          place(cube,0x352e26,x,.153,z,1.28,.021,1.28)
          solids.push({x,z,hx:.22,hz:.22})
        }else{
          bases.push([x,z,.88])
          // Use only existing columns on the right of a marked approach.
          const entry=i===0?1:i===count-1?-1:0
          if(side===(v?entry:-entry)){
            const angle=v?(entry===1?0:Math.PI):entry*Math.PI/2
            signs.push([x,2.77,z,angle])
          }
          solids.push({x,z,hx:.14,hz:.14,lamp:4.66})
        }
      }
    }
  }
  for(const [geom,rows] of instances){
    const batch=new T.InstancedMesh(geom,new T.MeshStandardMaterial({roughness:.69}),rows.length)
    rows.forEach(([matrix,col],i)=>{
      batch.setMatrixAt(i,matrix)
      batch.setColorAt(i,col)
    })
    batch.castShadow=batch.receiveShadow=true
    scene.add(batch)
  }
  buildIronwork(scene, trees)
  avenueLamps(scene, bases, signs)
  vergeLeaves(scene, trees)
  return trees
}
