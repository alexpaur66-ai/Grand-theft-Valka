import * as T from 'three'
import { blocks, inBox, roadLimits, walls, walkLimits } from './city.js'

const { PI, sin, cos, abs, min, max } = Math
const tau = PI * 2
const floor = .148
const { smoothstep, clamp } = T.MathUtils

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

function promenade(x, z, heading, length, radius) {
  const path = pavement(x, z, heading)
  for (let i = 0; i < 2; i++) {
    path.straight(length)
    path.turn(PI, radius)
  }
  return path
}

function population() {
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
    folk.push({
      phase: rand(), size: .932 + .145 * rand(), build: .88 + .25 * rand(),
      stride: 1.305 + .145 * rand(), style: Math.floor(rand() * 8),
      coat: pick(coats), pants: pick(slacks), skin: pick(skins), hair: pick(hair),
      scarf: pick(knits), shoe: pick([0x33231b,0x251f1e,0x261d1e,0x452619]),
      bag: pick(['none','none','none','pack','tote','none','satchel']),
      ...data
    })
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
  ]) add({x,z,heading,action:pick(['phone','wait','wait'])})
  for (const z of [-55,-23,14,39,65,112,147,180,196]) {
    add({x:219.93,z,heading:PI/2+rand()*.45-.23,action:rand()<.52?'photo':'view',bag:'pack'})
  }
  return folk
}

// Elliptical sections form the silhouettes of jackets, trousers and faces.
// The last component adds a little ambient occlusion under folds and hems.
function form(rows, sides) {
  const pos=[], colors=[], indices=[]
  rows.forEach(([y,w,d,z=0,c=1],i)=>{
    for(let j=0;j<sides;j++) {
      const t=tau*j/sides
      pos.push(w*sin(t),y,d*cos(t)+z)
      colors.push(c,c,c)
      if(i) {
        const a=(i-1)*sides+j,b=(i-1)*sides+(j+1)%sides
        indices.push(a,b,a+sides,b,b+sides,a+sides)
      }
    }
  })
  const end=(rows.length-1)*sides
  for(let i=1;i<sides-1;i++)indices.push(0,i+1,i,end,end+i,end+i+1)
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute(pos,3))
  geo.setAttribute('color',new T.Float32BufferAttribute(colors,3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

function shadowMaterial() {
  const pixels=new Uint8Array(32*32*4)
  for(let i=0;i<1024;i++){
    const r2=((i%32-15.5)**2+(Math.floor(i/32)-15.5)**2)/256
    pixels[i*4+1]=235*max(0,1-r2)**3
  }
  const map=new T.DataTexture(pixels,32,32)
  map.magFilter=T.LinearFilter
  map.needsUpdate=true
  return new T.MeshBasicMaterial({color:0x221814,alphaMap:map,opacity:.61,transparent:true,depthWrite:false})
}

export function buildBoulevard(scene) {
  const crowd=population()
  const batches=[]
  const plain=new T.MeshLambertMaterial()
  const shaded=new T.MeshLambertMaterial({vertexColors:true})
  function batch(name,geometry,capacity,material=shaded) {
    const mesh=new T.InstancedMesh(geometry,material,crowd.length*capacity)
    mesh.name='Boulevard · '+name
    mesh.castShadow=mesh.receiveShadow=material===plain||material===shaded
    mesh.frustumCulled=false
    mesh.count=0
    mesh.instanceMatrix.setUsage(T.DynamicDrawUsage)
    if(mesh.castShadow) {
      mesh.setColorAt(0,new T.Color())
      mesh.instanceColor.setUsage(T.DynamicDrawUsage)
    }
    scene.add(mesh)
    batches.push(mesh)
    return mesh
  }
  const shadows=batch('footfall',new T.PlaneGeometry(1,1),3,shadowMaterial())
  const box=batch('trim',new T.BoxGeometry(),18,plain)
  const distant=batch('silhouettes',form([[-.5,1,1],[.5,.87,.87]],5),18)
  const coat=batch('outerwear',form([
    [-.059,.192,.149,0,.62],[-.044,.189,.148],[.092,.157,.113,0,.88],
    [.19,.152,.108],[.327,.171,.124,.007],[.422,.183,.105],
    [.471,.19,.085,-.009],[.494,.154,.075],[.531,.067,.067,0,.6]
  ],10),1)
  const segment=batch('limbs',form([
    [-1,.82,.872,0,.71],[-.86,.883,.925],[-.34,1,1,-.027],
    [.012,.946,.943],[.119,.52,.587]
  ],6),10)
  const oval=batch('details',form([
    [-.998,.18,.18,0,.59],[-.58,.837,.837,0,.87],
    [0,1,1],[.65,.763,.763],[.998,.15,.15]
  ],7),23)
  const face=batch('portrait', form([
    [-.106,.037,.038,.039,.71],[-.086,.053,.066,.019],
    [-.036,.068,.084,.008],[.011,.074,.09,.003],
    [.064,.071,.082],[.092,.053,.062],[.101,.027,.039]
  ],12),1)
  const shoes=batch('shoes',form([
    [-.084,.057,.127,.056,.61],[-.059,.057,.132,.052],
    [-.023,.053,.107,.041],[.014,.051,.073,.004],[.031,.049,.062]
  ],8),2)

  const root=new T.Matrix4(),torso=new T.Matrix4(),head=new T.Matrix4()
  const arm=new T.Matrix4(),forearm=new T.Matrix4(),leg=new T.Matrix4(),foot=new T.Matrix4()
  const part=new T.Matrix4(), vector=new T.Vector3(), angles=new T.Euler(),tint=new T.Color()
  function pose(dst,parent,x,y,z,pitch=0,yaw=0,roll=0) {
    dst.makeRotationFromEuler(angles.set(pitch,yaw,roll,'YXZ')).setPosition(x,y,z)
    if(parent)dst.premultiply(parent)
  }
  function draw(batch,c,parent,x,y,z,w=1,h=1,d=1,pitch=0,yaw=0,roll=0) {
    pose(part,parent,x,y,z,pitch,yaw,roll)
    part.scale(vector.set(w,h,d))
    if(batch.instanceColor)batch.setColorAt(batch.count,tint.setHex(c))
    batch.setMatrixAt(batch.count++,part)
  }

  function portrait(p,near,glance,tilt) {
    pose(head,torso,0,.645,.029,tilt,glance)
    if(!near) {
      draw(distant,p.skin,head,0,-.013,0,.086,.205,.09)
      draw(distant,p.style===3||p.style===6 ? p.scarf : p.hair,head,0,.076,-.023,.098,.105,.106)
      draw(distant,p.scarf,torso,0,.516,.001,.097,.083,.086)
      return
    }
    draw(oval,p.skin,torso,0,.547,0,.058,.081,.063)
    draw(face,p.skin,head,0,0,0)
    if(p.style!==3&&p.style!==6)draw(oval,p.hair,head,0,.068,-.014,.084,.064,.102)
    draw(oval,p.hair,head,0,.016,-.052,.079,.094,.052)
    if(p.style!==3&&p.style!==6)draw(oval,p.hair,head,-.014,.083,.041,.067,.045,.059,.21,.32,.16)
    if(p.style===1 || p.style===5) {
      draw(oval,p.hair,head,0,-.061,-.076,.086,.142,.06,.22)
      draw(oval,p.hair,head,-.061,-.022,-.007,.03,.099,.063,.17)
    } else if(p.style===0) {
      draw(oval,p.hair,head,0,.091,-.083,.053,.054,.054)
    } else if(p.style===3 || p.style===6) {
      const brim=p.style===6
      draw(oval,p.scarf,head,0,.095,-.009,.102,brim ? .064 : .092,.114)
      if(brim)draw(oval,p.scarf,head,0,.059,.076,.084,.009,.083,.11)
      else draw(oval,p.scarf,head,0,.056,-.004,.104,.028,.115)
    }
    draw(oval,p.skin,head,0,-.026,.089,.012,.024,.016,-.29)
    draw(oval,0x984f40,head,0,-.063,.088,.019,.003,.004)
    for(const s of [-1,1]) {
      draw(oval,p.skin,head,.071*s,-.02,-.005,.014,.026,.016)
      draw(oval,0x39251d,head,.029*s,-.005,.086,.009,.005,.004,0,.33*s)
      draw(oval,p.hair,head,.031*s,.011,.085,.018,.0027,.004,0,.32*s,.077*s)
    }
  }

  function clothing(p,near) {
    if(!near) {
      draw(distant,p.coat,torso,0,.211,0,.203*p.build,.588,.139)
      if(p.bag==='pack')draw(distant,p.shoe,torso,0,.266,-.135,.121,.338,.081)
      return
    }
    draw(coat,p.coat,torso,0,0,0,p.build,1,1)
    draw(oval,p.pants,torso,0,-.025,-.004,.148,.098,.113)
    draw(box,0x352a26,torso,0,.024,.132,.007,.155,.006,-.251)
    draw(box,0x352a26,torso,0,.14,.113,.007,.105,.006,-.049)
    draw(box,0x352a26,torso,0,.26,.122,.007,.145,.006,.178)
    draw(box,0x352a26,torso,0,.388,.116,.007,.128,.006,-.231)
    draw(oval,p.scarf,torso,0,.509,.007,.107,.041,.091)
    if(p.style%2===1)draw(box,p.scarf,torso,.025,.392,.113,.069,.235,.025,-.27,0,-.119)
    if(p.bag==='pack') {
      draw(segment,p.shoe,torso,0,.437,-.165,.168,.34,.087)
      draw(segment,p.coat,torso,0,.277,-.224,.139,.129,.054)
      draw(box,0xb98d5a,torso,.048,.253,-.277,.011,.036,.009)
      for(const s of [-1,1]) {
        draw(box,p.shoe,torso,.116*s*p.build,.364,.088,.033,.272,.024,-.045,0,.064*s)
        draw(box,p.shoe,torso,.116*s*p.build,.483,-.02,.034,.031,.208,.11)
        draw(box,p.shoe,torso,.108*s*p.build,.429,-.134,.034,.118,.027,.342,0,-s*.238)
      }
    } else if(p.bag==='satchel') {
      draw(box,p.shoe,torso,0,.222,.121,.037,.589,.021,-.021,0,.52)
      draw(box,p.shoe,torso,.147,.015,.083,.182,.176,.121,.049,-.34,.1)
      draw(box,0xb18352,torso,.121,.036,.148,.029,.028,.012,.049,-.34,.1)
    }
  }

  function arms(p,near,side,swing,gesture,looking,far) {
    const s=side
    const talking=p.action==='talk'&&s===p.side
    const holding=p.action==='phone'&&s===1
    const carrying=p.bag==='tote'&&s===-1
    const photo=p.action==='photo'
    // Shoulder and elbow angles are relative to the torso. Hands, bags and
    // held objects share the same wrist transform while the actor is in motion.
    let upper=.298*s*swing+.069, lower=upper-.23, yaw=0
    if(talking) {
      upper=-.19-.22*gesture
      lower=-.92-.77*gesture
      yaw=.156*s*gesture
    } else if(holding) {
      upper=-.39
      lower=-2.021-.165*looking
      yaw=-.235
    } else if(photo) {
      // Solve for a shared grip so the lens stays level at both hands.
      const dy=.445-(.331+looking*.294), dz=.398-.176*looking
      const axis=-Math.atan2(dz,dy), flex=Math.acos(Math.hypot(dy,dz)/.604)
      upper=axis+flex
      lower=axis-flex
      if(near&&s===1) {
        draw(box,0x312c29,torso,0,.445-dy,dz,.177,.104,.07)
        draw(oval,0x171818,torso,0,.445-dy,dz+.049,.044,.044,.058)
        draw(oval,0x384849,torso,0,.445-dy,dz+.102,.029,.029,.009)
        draw(box,0x1d1b19,torso,0,.507-dy,dz,.085,.031,.063)
      }
    } else if(carrying) {
      upper*=.29
      lower=upper-.112
    }
    if(far) {
      const pitch=(upper+lower)*.5
      draw(distant,p.coat,torso,s*.181*p.build,.445-.269*cos(pitch),-.269*sin(pitch),.065,.597,.069,pitch)
      return
    }
    pose(arm,torso,s*.181*p.build,.445,0,upper,yaw,photo ? 0 : s*.125)
    pose(forearm,arm,0,-.301,0,lower-upper,0,photo ? -s*(.181*p.build-.091)/.3 : s*-.17)
    if(near) {
      draw(segment,p.coat,arm,0,0,0,.069,.319,.075)
      draw(segment,p.coat,forearm,0,0,0,.058,.252,.061)
      draw(oval,p.skin,forearm,0,-.296,0,.028,.065,.044)
      if(holding) {
        draw(box,0x252326,forearm,-.004,-.316,.042,.071,.139,.014,-.28)
        draw(box,0xc0caca,forearm,-.004,-.314,.051,.064,.121,.006,-.28)
      }
      if(carrying) {
        for(const z of [-.04,.04])draw(box,p.shoe,forearm,-.012,-.365,z,.012,.14,.012,z*10)
        draw(box,0xc89b6c,forearm,-.047,-.56,0,.131,.289,.289)
        draw(box,0x996949,forearm,-.046,-.42,0,.134,.016,.294)
      }
    } else {
      draw(distant,p.coat,arm,0,-.137,0,.071,.353,.081)
      draw(distant,p.coat,forearm,0,-.133,0,.05,.281,.06)
    }
  }

  function step(p,near,s,hip,phase) {
    // At ground contact the foot moves opposite the body's translation.
    // The knee is derived from the lengths of the thigh and shin.
    const u=(phase+(s<0 ? .5 : 0))%1
    const swing=max(0,(u-.55)/.45)
    const z=p.path ? p.stride*(.275-u+swing*swing*(3-2*swing)) : .051*s
    const roll=p.path ? .61*sin(clamp((u-.39)*10,0,PI))-.121*max(0,1-min(u,1-u)*16) : 0
    const y=.088 + (p.path ? .096*sin(PI*swing)+.142*max(0,roll) : 0)
    const axis=-Math.atan2(z,hip-y)
    const flex=Math.acos(min(1,Math.hypot(hip-y,z)/.866))
    const thigh=axis-flex, calf=axis+flex
    const x=s*.075
    pose(leg,root,x,hip,0,thigh)
    if(near)draw(segment,p.pants,leg,0,-.041,0,.076,.412,.092)
    else draw(distant,p.pants,leg,0,-.214,0,.079,.467,.092)
    pose(leg,root,x,hip-.433*cos(thigh),-.433*sin(thigh),calf)
    if(near)draw(segment,p.pants,leg,0,0,0,.065,.451,.073)
    else draw(distant,p.pants,leg,0,-.22,0,.063,.451,.075)
    pose(foot,root,x,y,z,roll,.094*s)
    if(near) {
      draw(shoes,p.shoe,foot,0,0,0)
      draw(shadows,0,root,x,.006,z+.045,.33,.544,1,-PI/2)
    } else {
      draw(distant,p.shoe,foot,0,-.034,.046,.071,.093,.141)
    }
  }

  const visible=[], nearby=[]
  function locate(p,time,player) {
    if(p.path) {
      // A shared pace keeps companions together. Their steps and attention
      // vary independently, and different groups accelerate out of phase.
      const distance=p.speed*time+.49*sin(.237*time+p.group)
      const point=p.path.point(p.start+distance)
      p.heading=point.heading+(p.speed<0?PI:0)
      const lateral=p.lane*.321+.026*sin((time+p.phase*13)*.833)
      p.x=point.x+lateral*cos(p.heading)
      p.z=point.z-lateral*sin(p.heading)
      p.beat=((p.phase+Math.sign(p.speed)*distance/(p.stride*p.size))%1+1)%1
    }
    const d2=(p.x-player.x)**2+(p.z-player.z)**2
    if(d2<86*86)visible.push(p)
    if(d2<4*4)nearby.push(p)
  }

  // Sidestep the player only when there is room between the other walkers,
  // the building line and the strip of lampposts just inside the curb.
  const test={x:0,z:0}
  function sidestep(p,player) {
    const rx=cos(p.heading),rz=-sin(p.heading)
    const along=(p.x-player.x)*rz-(p.z-player.z)*rx
    const across=(p.x-player.x)*rx+(p.z-player.z)*rz
    if(abs(along)>2.13||abs(across)>.7)return
    const amount=(1-smoothstep(abs(along),.17,2.13))*(1-smoothstep(abs(across),.09,.7))
    const preferred=across<0?-1:1
    for(const dir of [preferred,-preferred]) {
      if(dir!==preferred&&abs(across)>.17)break
      const offset=dir*amount*.443
      test.x=p.x+rx*offset
      test.z=p.z+rz*offset
      if(p.bank) {
        if(test.x<218.43||test.x>219.4)continue
      } else {
        if(!roadLimits.some(b=>inBox(test,b,-1.519)))continue
        if(walls.some(b=>inBox(test,b,.634)))continue
        if(test.z<walkLimits.minZ+.28||test.z>walkLimits.maxZ-.28)continue
      }
      if(nearby.some(q=>q!==p&&(test.x-q.x)**2+(test.z-q.z)**2<.54**2))continue
      p.x=test.x
      p.z=test.z
      break
    }
  }

  function person(p,time,player) {
    const clock=time+p.phase*13
    const {x,z,heading:yaw,beat:phase=0}=p
    const dx=x-player.x,dz=z-player.z
    const d2=dx*dx+dz*dz
    if(d2<.29*.29)return
    const near=d2<16*16
    const beat=phase*tau
    const swing=p.path?cos(beat-.18):.043*sin(clock)
    const hip=p.path ? .917-.026*cos(beat*2-.34) : .949+.003*sin(clock*2)
    const turn=p.action==='talk' ? sin(time*1.41+p.group)*p.side : 0
    const gesture=smoothstep(turn,-.25,.78)*(.76+.24*cos(time*6+p.phase))
    const looking=smoothstep(sin(clock*.626),-.31,.14)
    const chat=p.lane?sin(time*.751+p.group):0
    let glance=p.lane ? -.693*p.lane*smoothstep(chat,-.43,.52) : .229*sin(.822*clock)
    let tilt=.035*sin(clock*2.7)-.058
    if(p.action==='talk') {
      glance=-.14*p.side+.126*sin(.851*clock)
      tilt+=.08*sin(4*clock)*(1-gesture)
    } else if(p.action==='phone') {
      tilt=.28+.194*looking
      glance=.164
    } else if(p.action==='photo') {
      tilt=.35-.41*looking
      glance=.068
    }
    pose(root,null,x,floor,z,0,yaw)
    root.scale(vector.setScalar(p.size))
    draw(shadows,0,root,0,.005,0,1.08,1.26,1,-PI/2)
    pose(torso,root,.017*sin(p.path?beat:clock),hip,0,.046,.128*swing+.053*turn,-.033*sin(beat))
    clothing(p,near)
    portrait(p,near,glance,tilt)
    for(const s of [-1,1]) {
      arms(p,near,s,swing,gesture,looking,d2>43*43)
      step(p,near,s,hip,phase)
    }
  }

  const start={x:0,z:38}
  function update(time,player=start) {
    for(const mesh of batches)mesh.count=0
    visible.length=nearby.length=0
    for(const p of crowd)locate(p,time,player)
    for(const p of nearby)if(p.path)sidestep(p,player)
    for(const p of visible)person(p,time,player)
    for(const mesh of batches) {
      mesh.visible=mesh.count>0
      if(!mesh.visible)continue
      // Only upload the visible prefix. Instances beyond count are untouched.
      for(const attr of [mesh.instanceMatrix,mesh.instanceColor]) {
        if(!attr)continue
        attr.clearUpdateRanges()
        attr.addUpdateRange(0,mesh.count*attr.itemSize)
        attr.needsUpdate=true
      }
    }
  }
  update(0)
  return update
}
