import { createCast } from './citizens/cast.js'
import { dress, styles } from './citizens/profiles.js'
import { centerX, centerZ, lawn } from './park-walk.js'
import { blocks } from './city.js'
import { passViewer } from './citizens/passing.js'

const { PI, sin, cos, abs } = Math
const tau = PI * 2

// Paths use metres along the pavement. An arc joins each pair of tangents,
// so a walker turns the corner in stride and never cuts across a traffic lane.
function pavement(x, z, heading) {
  const sections = []
  let length = 0
  function section(distance, curvature) {
    const start = length
    sections.push({ start, x, z, heading, curvature })
    length += distance
    const end = point(length)
    x = end.x
    z = end.z
    heading = end.heading
  }
  function point(d) {
    let i = sections.length - 1
    while (i > 0 && sections[i].start > d) i--
    const s = sections[i], u = d - s.start
    const h = s.heading + u * s.curvature
    if (!s.curvature) return { x: s.x + u * sin(h), z: s.z + u * cos(h), heading: h }
    return {
      x: s.x + (cos(s.heading) - cos(h)) / s.curvature,
      z: s.z + (sin(h) - sin(s.heading)) / s.curvature, heading: h
    }
  }
  return {
    straight: distance => section(distance, 0),
    turn: (angle, radius) => section(abs(angle) * radius, Math.sign(angle) / radius),
    get length() { return length },
    point: distance => point((distance % length + length) % length)
  }
}

function circuit(block, offset) {
  const { x0, x1, z0, z1 } = block
  const corner = 9.47, radius = corner - offset
  const path = pavement(x0 + corner, z0 + offset, PI / 2)
  for (let i = 0; i < 2; i++) {
    path.straight(x1 - x0 - corner * 2)
    path.turn(-PI / 2, radius)
    path.straight(z1 - z0 - corner * 2)
    path.turn(-PI / 2, radius)
  }
  return path
}

// Stop short of the original tram street, which already has its own crowd.
// Follow the other three edges back in the opposite direction.
function oldTownPerimeter() {
  const path = pavement(11, -70.36, PI / 2)
  for (const dir of [-1, 1]) {
    const radius = dir < 0 ? 1.83 : .79
    path.straight(85.53)
    path.turn(dir * PI / 2, radius)
    path.straight(137.06)
    path.turn(dir * PI / 2, radius)
    path.straight(85.53)
    path.turn(-PI, .52)
  }
  return path
}

export function promenade(x, z, heading, length, radius) {
  const path = pavement(x, z, heading)
  for (let i = 0; i < 2; i++) {
    path.straight(length)
    path.turn(PI, radius)
  }
  return path
}

export function boulevardCrowd() {
  let seed = 62052
  const rand = () => (seed = Math.imul(1664525, seed) + 1013904223 >>> 0) / 4294967296
  const pick = list => list[Math.floor(rand() * list.length)]
  const coats = [0x885036,0x263e50,0x3c5044,0x504843,0x2d2726,0xad6e29,0x783338,0x64654b,
    0xb38f71,0x31403c,0x4f6168,0x352c38,0xc0ad8e,0x762933,0x345766,0x985e45]
  const slacks = [0x413b32,0x303134,0x344354,0x252a32,0x5c5145,0x25201f,0x496074]
  const knits = [0xdfc7a6,0xb36a42,0x4c2634,0xd3a44d,0x213748,0xdcd6c8,0x5d7563,0x8c263a]
  const skins = [0xe8b394,0xd69c78,0xc18667,0x945c42,0xe2a684,0xf0c3a3,0xce966f,0xedae89]
  const hair = [0x37221b,0x271c19,0x5d4434,0x8c4c28,0x412d22,0x302118,0xac8c57,0xb5ada0]
  const folk = []
  function add(data) {
    const p={
      phase: rand(), size: .932 + .145 * rand(), build: .88 + .25 * rand(),
      stride: 1.305 + .145 * rand(), style: Math.floor(rand() * styles.length),
      coat: pick(coats), pants: pick(slacks), skin: pick(skins), hair: pick(hair),
      scarf: pick(knits), shoe: pick([0x33231b,0x251f1e,0x261d1e,0x452619]),
      bag: pick(['none','none','none','pack','tote','none','satchel']),
      ...data
    }
    p.build*=styles[p.style].feminine?.922:1.013
    p.size*=styles[p.style].feminine?.972:1.023
    folk.push(p)
  }
  function walkers(path, count, speed, pairs = false, bank = false) {
    for (let i = 0; i < count; i++) {
      const start = (i + .16 + rand() * .57) * path.length / count
      const group = rand() * tau
      const pair = pairs && i % 3 === 1
      for (const lane of pair ? [-1, 1] : [0]) {
        add({ path, start: start + lane*.103, speed, lane, group, bank })
      }
    }
  }
  for (const b of blocks.slice(1)) {
    walkers(circuit(b, 7.89), b.park ? 15 : 12, 1.12 + .075 * rand(), true)
    walkers(circuit(b, 8.82), b.park ? 11 : 9, -1.285 - .14 * rand())
  }
  walkers(oldTownPerimeter(), 19, 1.22)
  walkers(promenade(10, -85.62, PI/2, 197, .53), 13, 1.207)
  walkers(promenade(207, 221.62, -PI/2, 197, .53), 11, 1.334)
  walkers(promenade(-7.62, 208, PI, 124, .52), 7, 1.243)
  walkers(promenade(218.58, -82, 0, 298, .36), 23, 1.117, false, true)

  // Keep the conversational groups at the curb between the street trees.
  // Members take alternate turns speaking and glance towards their partner.
  function meeting(x, z, heading) {
    const group=rand()*tau
    for (const side of [-1,1]) {
      add({
        x:x+side*.584*sin(heading), z:z+side*.584*cos(heading),
        heading:heading+(side>0?PI:0)+side*.17, side, group, action:'talk', bag:'none'
      })
    }
  }
  meeting(152.36,84.67,1.51)
  meeting(172.77,84.59,1.68)
  meeting(205.42,118,.085)
  meeting(112.6,179,.06)
  meeting(56.73,71.46,1.52)
  meeting(67,207.37,1.56)
  meeting(165,-71.36,1.61)
  meeting(99.41,-5,-.06)
  meeting(112.68,27,.03)
  meeting(205.37,9.5,-.14)
  meeting(6.6,151,0)
  meeting(219.91,94,.01)
  meeting(219.91,-8,.01)
  for (const [x,z,heading] of [
    [163.7,84.66,PI+.28],[135,71.45,.24],[34,-71.45,PI-.18],
    [75,-84.62,-.09],[185,220.65,PI-.4],[25,84.66,PI+.32],
    [99.38,154,1.38],[112.61,-22,-1.7],[205.36,163,1.4],
    [-6.6,110,1.37],[6.58,125,-1.34]
  ]) add({x,z,heading,action:pick(['guidebook','wait','wait']),bag:'none'})
  for (const z of [-55,-23,14,39,65,112,147,180,196]) {
    add({x:219.93,z,heading:PI/2+rand()*.45-.23,action:rand()<.52?'photo':'view',bag:'pack'})
  }
  return folk
}

export function buildBoulevard(scene) {
  return buildWalkers(scene,boulevardCrowd(),.148)
}

// The two flows on the garden path share the same rig and clothing as
// the surrounding streets. Offset their tracks by half a metre each.
export function buildPromenade(scene) {
  const path=pavement(centerX-21,centerZ-48,PI/2)
  for(let i=0;i<2;i++) {
    path.straight(42)
    path.turn(-PI/2,12)
    path.straight(72)
    path.turn(-PI/2,12)
  }
  let seed=587
  const rand=()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
  const coats=[0xa64a32,0xc28b46,0x304349,0x6a4836,0x583346,0x29443b,0x504233,0x715741]
  const walkers=Array.from({length:16},(_,i)=>({
    path, start:(i/16+.032*rand())*path.length, speed:i%2?1.074:-1.257, offset:.55,
    size:.914+.133*rand(), coat:coats[Math.floor(rand()*coats.length)],
    hair:rand()<.4?0xbb935c:0x382a23, skin:rand()<.72?0xebbc98:0xad7550,
    phase:(i*.357)%1, group:i*2.35, lane:0, stride:1.41, style:i%8,
    pants:0x303436, scarf:0xd9b991, shoe:0x2e2219, build:.94+i%5*.03
  }))
  return buildWalkers(scene,walkers,lawn)
}

export function positionWalker(p,time) {
  // A shared pace keeps companions together. Their steps and attention
  // vary independently, and different groups accelerate out of phase.
  const distance=p.speed*time+.49*sin(.237*time+p.group)
  const point=p.path.point(p.start+distance)
  p.heading=point.heading+(p.speed<0?PI:0)
  const lateral=(p.offset??p.lane*.321)+.026*sin((time+p.phase*13)*.833)
  p.x=point.x+lateral*cos(p.heading)
  p.z=point.z-lateral*sin(p.heading)
  if(p.route)p.route(p)
  p.beat=((p.phase+Math.sign(p.speed)*distance/(p.stride*p.size))%1+1)%1
}

export function buildWalkers(scene,people,floor=.148) {
  const crowd=people.map((p,i)=>dress({y:floor,...p},i))
  for(const [i,p] of crowd.entries()) {
    const handsFree=p.bag!=='tote'&&!['sit','guidebook','photo','cheer'].includes(p.action)
    p.shelter=handsFree&&(p.lane?p.lane<0:(i*17%13)<8)
  }
  const render=createCast(scene,crowd)
  const visible=[], nearby=[]
  function locate(p,time,player) {
    p.attention=0
    if(p.path)positionWalker(p,time)
    const d2=(p.x-player.x)**2+(p.z-player.z)**2
    if(d2<112*112)visible.push(p)
    if(d2<4*4)nearby.push(p)
  }

  const start={x:0,z:38}
  function update(time,player=start,camera,quality,night=0) {
    visible.length=nearby.length=0
    for(const p of crowd)locate(p,time,player)
    for(const p of visible) {
      p.night=night
      p.umbrella=night===1&&p.shelter
    }
    for(const p of nearby)passViewer(p,time,player,nearby)
    render(visible,time,player,camera,quality)
  }
  update(0)
  return update
}
