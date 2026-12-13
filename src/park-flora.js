import * as T from 'three'
import { Batch, landscapeIndexStream, landscapeTexture as texture, randomLandscape as random } from './landscape.js'
import { centerX, centerZ, lawn, parkSides, parkLamps, parkTrees, parkBenches, pavilionPosts } from './park-walk.js'

const { PI,cos,sin,abs }=Math
const tau=2*PI
const width=87,depth=117

function dataMap(pixels,w,h,tile) {
  const map=new T.DataTexture(new Uint8Array(pixels.buffer),w,h,T.RGBAFormat)
  if(tile)map.wrapS=map.wrapT=T.RepeatWrapping
  map.generateMipmaps=true
  map.minFilter=T.LinearMipmapLinearFilter
  map.magFilter=T.LinearFilter
  map.anisotropy=tile?4:1
  map.needsUpdate=true
  return map
}

// Broad changes are unique to this garden. Bake the light under each
// lantern and the contact shade of the trees, beds, walls and furniture
// directly into the landscape, including on the lowest graphics setting.
function gardenAtlas(beds) {
  const rand=random(132)
  const w=512,h=688, pixels=new Uint8ClampedArray(w*h*4)
  for(let i=0;i<pixels.length;i+=4) {
    pixels[i]=128
    pixels[i+1]=0
    pixels[i+2]=255
    pixels[i+3]=124
  }
  function spot(x,z,rx,rz,channel,value) {
    const u=((x-centerX)/width+.5)*w,v=(.5-(z-centerZ)/depth)*h
    const sx=rx*w/width,sy=rz*h/depth
    const x0=Math.max(0,Math.floor(u-sx)),x1=Math.min(w,Math.ceil(u+sx))
    const y0=Math.max(0,Math.floor(v-sy)),y1=Math.min(h,Math.ceil(v+sy))
    for(let j=y0;j<y1;j++) {
      const row=(v-j-.5)/sy
      for(let i=x0;i<x1;i++) {
        const col=(u-i-.5)/sx
        const d=1-col*col-row*row
        if(d>0)pixels[4*(j*w+i)+channel]+=value*d*d
      }
    }
  }
  for(let i=0;i<1640;i++) {
    const x=centerX+(rand()-.5)*width,z=centerZ+(rand()-.5)*depth
    const size=.68+rand()**2*9.1
    spot(x,z,size,size*(.71+.62*rand()),0,(rand()-.51)*124)
    spot(x,z,size*.74,size*.87,3,(rand()-.47)*133)
  }
  for(const {x,z} of parkTrees) {
    spot(x,z,1.36,1.34,2,-184)
    spot(x+.18,z+.54,3.8,4.12,2,-87)
    spot(x+1.23,z+3.1,5.51,6.21,2,-92)
    spot(x,z,2.4,2.71,3,118)
  }
  for(const {x,z,h} of beds)spot(x,z,1.47*h,1.26*h,2,-132)
  for(const {x,z,yaw} of parkBenches) {
    const long=abs(cos(yaw))>.5
    spot(x,z,long?1.83:1.04,long?1.04:1.83,2,-203)
  }
  function light(x,z,power) {
    spot(x,z,7.44,7.44,1,power*.53)
    spot(x,z,4.26,4.26,1,power*.61)
    spot(x,z,.477,.477,2,-189)
  }
  for(const {x,z} of parkLamps)light(x,z,207)
  for(const {x,z} of pavilionPosts)light(x,z,103)
  for(const {at} of parkSides) {
    for(const s of [-1,1]) {
      const {x,z}=at(s*3.48)
      light(x,z,174)
    }
  }
  for(let y=0;y<h;y++)for(let x=0;x<w;x++) {
    const i=4*(y*w+x)
    const dx=((x+.5)/w-.5)*width,dz=((y+.5)/h-.5)*depth
    const distance=Math.sqrt(dx*dx+dz*dz)
    const stage=Math.max(0,1-abs(distance-8.52)/2.74)
    const edge=Math.min(width*.5-abs(dx),depth*.5-abs(dz))
    const walls=abs(dx)>3.22&&abs(dz)>3.22?Math.max(0,1-edge/1.76):0
    pixels[i+2]-=166*stage*stage+138*walls*walls
  }
  return dataMap(pixels,w,h,false)
}

// A tile spans just under four metres. Red contains chips of quartz and
// crushed stone, green contains blades, blue autumn litter, alpha fine grit.
function groundDetail() {
  const rand=random(3145),n=512
  const pixels=new Uint8ClampedArray(n*n*4)
  for(let i=0;i<pixels.length;i+=4) {
    pixels[i]=76+rand()*99
    pixels[i+1]=62+rand()*57
    pixels[i+3]=rand()*255
  }
  const index=(x,y)=>4*((x&511)+n*(y&511))
  for(let i=0;i<18200;i++) {
    const x=rand()*n|0,y=rand()*n|0
    const r=rand()**2*2.7+.66,elongation=.68+.81*rand()
    const size=Math.ceil(r*1.35)
    const tone=61+rand()*132
    for(let dy=-size;dy<=size;dy++)for(let dx=-size;dx<=size;dx++) {
      const d=(dx*dx+dy*dy*elongation)/(r*r)
      if(d<1)pixels[index(x+dx,y+dy)]=tone+dy*31/r-dx*14/r
    }
  }
  for(let i=0;i<30982;i++) {
    const x=rand()*n,y=rand()*n, a=rand()*tau
    const vx=cos(a),vy=sin(a)
    const r=3+rand()**2*16
    const tone=56+rand()*136
    for(let j=0;j<r;j++) {
      const u=x+vx*j|0,v=y+vy*j|0
      pixels[index(u,v)+1]=tone+j/r*27
    }
  }
  for(let i=0;i<26;i++) {
    const x=rand()*n|0,y=rand()*n|0,a=rand()*tau
    const vx=cos(a),vy=sin(a)
    const r=4+rand()*5.13
    for(let j=-10;j<=10;j++)for(let k=-10;k<=10;k++) {
      const along=(vx*j+vy*k)/r,across=(vy*j-vx*k)/r
      const d=Math.hypot(along,across)
      const w=.76+.162*cos(Math.atan2(across,along)*5.45)
      if(d<w) pixels[index(x+j,y+k)+2]=across<0?232:146
      else if(abs(across)<.077&&along>-.997&&along<0)pixels[index(x+j,y+k)+2]=119
    }
  }
  return dataMap(pixels,n,n,true)
}

export function gardenFloor(scene,beds,twilight) {
  const material=new T.MeshLambertMaterial({map:gardenAtlas(beds)})
  const detail=groundDetail()
  material.onBeforeCompile=shader=>{
    shader.uniforms.uDetail={value:detail}
    shader.uniforms.uTwilight=twilight
    shader.fragmentShader='uniform sampler2D uDetail; uniform float uTwilight;\n'+shader.fragmentShader
      .replace('#include <map_fragment>',`
        vec4 field=texture2D(map,vMapUv);
        vec2 point=(vMapUv-.5)*vec2(87.,-117.);
        vec4 close=texture2D(uDetail,point*vec2(.274,-.274));
        vec4 grain=texture2D(uDetail,point.yx*vec2(.157,.157));
        vec2 a=abs(point);
        vec2 c=a-vec2(21.,36.);
        float arc=length(max(c,vec2(0.)))+min(max(c.x,c.y),0.)-12.;
        float walk=min(a.x,a.y)-2.34;
        float ring=abs(arc)-1.81;
        float plaza=length(point)-16.75;
        float edge=min(walk,min(ring,plaza));
        float blur=min(.28,fwidth(edge))+.007;
        float irregular=edge+(close.g+grain.g-1.)*.174+(field.a-.5)*.123;
        float grass=smoothstep(-blur,blur,irregular);
        float lane=1.-smoothstep(-.197-blur,-.197+blur,edge);
        float cobble=walk<ring&&walk<plaza?(a.x<a.y?point.y:point.x):a.x+a.y;
        float cut=abs(fract(cobble*1.71)-.5);
        float seam=1.-smoothstep(.0,.017+blur,cut);
        float groove=1.-smoothstep(.003,.027+blur,abs(edge+.172));
        vec3 chips=vec3(.543,.437,.308)*(.297+close.r+.34*grain.r+.128*close.a);
        vec3 verge=vec3(.437,.382,.292)*(.718+.353*grain.r+.156*close.a);
        verge*=1.-.517*seam;
        vec3 paths=mix(verge,chips,lane)*(1.-groove*.46);
        float dry=clamp(field.r*1.67-.32,0.,1.);
        vec3 green=mix(vec3(.056,.107,.026),vec3(.194,.201,.058),dry);
        green*=.113+close.g*1.53+grain.g*.433;
        green*=.83+.316*smoothstep(.0,.31,edge);
        float autumn=max(close.b,grain.b*step(.61,field.a));
        vec3 leaf=mix(vec3(.486,.16,.036),vec3(.733,.454,.102),field.a);
        vec3 ground=mix(paths,green,grass);
        ground=mix(ground,leaf*(.39+autumn),smoothstep(.07,.55,autumn));
        ground*=.778+.314*field.a+.118*grain.a;
        float wet=smoothstep(.26,.64,uTwilight)*smoothstep(.24,.79,field.a);
        ground*=1.-wet*(.21+.19*lane);
        diffuseColor.rgb=ground*(.183+.817*field.b);
      `)
      .replace('#include <opaque_fragment>',`
        float lamp=field.g*uTwilight;
        outgoingLight+=diffuseColor.rgb*vec3(1.47,.774,.267)*lamp;
        vec3 view=normalize(cameraPosition-vec3(point.x+${centerX.toFixed(2)},${lawn.toFixed(2)},point.y+${centerZ.toFixed(2)}));
        float sheen=pow(max(0.,1.-view.y),4.);
        outgoingLight+=mix(vec3(.061,.083,.101),vec3(.42,.21,.066),lamp)*sheen*wet*(1.-grass);
        #include <opaque_fragment>
      `)
  }
  const mesh=new T.Mesh(new T.PlaneGeometry(width,depth),material)
  mesh.name='Kampa · lawn and crushed gravel'
  mesh.rotation.x=-PI/2
  mesh.position.set(centerX,lawn,centerZ)
  mesh.receiveShadow=true
  scene.add(mesh)
}

export function roseBeds() {
  const rand=random(8981278)
  const plots=[]
  const shrub=(x,z,a,h)=>plots.push({x,z,a,h})
  for(const s of [-1,1]) {
    for(const dir of [-1,1]) {
      for (const t of [5,6.6,8.2,9.7,16,17.4,23.1,24.5,26,34,35.6,37.1,38.5]) {
        const height=1.16+rand()*.61
        const ox=dir*(t+rand()*.31)
        shrub(centerX+ox,centerZ+(55.9+rand()*.33)*s,0,height)
        shrub(centerX+(41.1+rand()*.33)*s,centerZ+ox,PI/2,height)
      }
      for(const t of [45,46.6,48.2,49.8,51.4,53]) {
        shrub(centerX+(40.9+rand()*.42)*s,centerZ+t*dir,PI/2,1.3+rand()*.31)
      }
      for(let j=0;j<12;j++) {
        const a=.33+j*.08
        shrub(centerX+sin(a)*17.65*s,centerZ+cos(a)*17.65*dir,a,.92+rand()*.36)
      }
    }
  }
  return plots
}

// A spray fans out from a narrow woody stem. Keeping every edge except
// the rooted one transparent avoids a hard rectangular cut at eye level.
function botanicalSheet(p) {
  const rand=random(99176)
  const palette=[
    ['#55152a','#92203b','#cb3e5a','#ee7786','#ffb8a5'],
    ['#873c26','#c96142','#f5935f','#ffca97','#fff1bb'],
    ['#4c263f','#8a385a','#c0587b','#f1a9ba','#ffd6c9'],
    ['#836d45','#bba883','#e5cc98','#fff1c8','#ffffed']
  ]
  function ellipse(color,x,y,w,h,angle) {
    p.fillStyle=color
    p.beginPath()
    p.ellipse(x,y,w,h,angle,0,tau)
    p.fill()
  }
  function bloom(x,y,size,variant) {
    const colors=palette[variant]
    p.save()
    p.translate(x,y)
    p.rotate(rand()*1.97-.976)
    p.scale(size,size*(.71+rand()*.31))
    for(let i=0;i<16;i++) {
      const t=i/16, a=i*2.39+rand()*.47
      const u=sin(a)*(.694-.67*t),v=cos(a)*(.694-.67*t)
      const r=(.47-.288*t)*(.81+.43*rand())
      const bright=rand()>.63?4:3
      ellipse(colors[i%2],u,v,r*1.14,r*.92,-a)
      ellipse(colors[2],u,v-r*.22,r*.96,r*.693,-a)
      ellipse(colors[bright],u,v-r*.476,r*.78,r*.359,-a)
    }
    ellipse(variant===3?'#ffc044':colors[1],0,0,.148,.117,.4)
    p.restore()
  }
  function spray(single,paletteIndex) {
    const count=single?4:31
    const flowers=[]
    for(let j=0;j<count;j++) {
      const t=single?rand()-.5:(j+.14)/count*2-1
      const x=single?192+t*198:192+t*157
      const y=single?108+rand()*133:38+128*t*t+rand()*136
      const base=192+t*(single?46:68)
      const dx=x-base,dy=y-386
      const angle=Math.atan2(dy,dx)
      const bend=rand()*37-18
      p.beginPath()
      p.moveTo(base,388)
      p.quadraticCurveTo(base+dx*.44+bend,y-dy*.54,x,y)
      p.strokeStyle=single?'#45502a':'#43412b'
      p.lineWidth=single?4.7:3.14
      p.stroke()
      for(let i=0;i<(single?11:22);i++) {
        const f=.17+rand()*.812,side=i%2?1:-1
        const a=angle+side*(.42+.75*rand())
        const size=single?15+rand()*10:8+rand()*10
        const u=base+dx*f+cos(a)*size+bend*2*f*(1-f)
        const v=386+dy*f+sin(a)*size
        if(abs(u-192)>165) continue
        const light=13+rand()*13+(1-v/384)*18
        const hue=71+rand()*31
        p.save()
        p.translate(u,v)
        p.rotate(a)
        const w=size*1.17
        for(const half of [0,1]) {
          p.fillStyle='hsl('+hue+',37%,'+(light*(half?.76:1))+'%)'
          p.beginPath()
          p.moveTo(-w,0)
          p.bezierCurveTo(-w*.343,-w*.61,w*.322,-w*.446,w,0)
          p.fill()
          p.scale(1,-1)
        }
        p.fillStyle='rgba(200,218,121,.42)'
        p.fillRect(-w,-.46,w*1.842,.96)
        p.restore()
      }
      if(rand()<.298||(single&&j===0))flowers.push([x,y,single?19+rand()*11:9+rand()*10.67,
        rand()<.77?paletteIndex:paletteIndex===0?2:3])
    }
    for(const f of flowers)bloom(...f)
  }
  for(let i=0;i<6;i++) {
    p.save()
    p.translate(i%3*384,i<3?0:384)
    if(i===5) {
      for(let j=0;j<196;j++) {
        const x=33+rand()*318,y=rand()*284+26
        const end=x+rand()*58-29
        const light=18+rand()*39
        p.fillStyle='hsl('+(64+rand()*21)+',41%,'+light+'%)'
        p.beginPath()
        p.moveTo(x,383)
        p.quadraticCurveTo(x,y+21,end,y)
        p.lineTo(x+2+rand()*4.1,383)
        p.fill()
      }
    } else spray(i>=3,i%3)
    p.restore()
  }
}

function leafCards() {
  const cards=[]
  for(let i=0;i<6;i++) {
    const card=new T.PlaneGeometry()
    const {uv}=card.attributes
    for(let j=0;j<4;j++) {
      const u=(i%3+.007+uv.getX(j)*.986)/3
      const v=((i<3?1:0)+.007+uv.getY(j)*.986)*.5
      uv.setXY(j,u,v)
    }
    cards.push(card)
  }
  return cards
}

export function plantBorders(scene,plots,twilight) {
  const rand=random(66451),plants=new Batch(),cards=leafCards()
  const leaves=[],ranges=[],patches=[...plots]
  const grass=(x,z,a)=>patches.push({x,z,a,h:.086+rand()*.137,grass:true})
  for(const s of [-1,1]) {
    for(const q of [-1,1]) {
      for(let i=0;i<32;i++) {
        const r=16.93+rand()*.81,a=.201+rand()*1.14
        grass(centerX+sin(a)*s*r,centerZ+cos(a)*q*r,a*s*q)
      }
      for(let i=0;i<56;i++) {
        const u=17.44+rand()*24.62,v=2.414+rand()*.61
        grass(centerX+s*u,centerZ+q*v,0)
        grass(centerX+s*v,centerZ+q*(u+rand()*12),PI/2)
      }
    }
  }
  for(const {x,z,a,h,grass} of patches) {
    const range=[plants.faces.length]
    const tint=rand()>.42?0:rand()>.48?1:2
    let glow=0
    for(const lamp of parkLamps) {
      const d=(lamp.x-x)**2+(lamp.z-z)**2
      glow=Math.max(glow,Math.exp(-d/28))
    }
    function add(tile,cx,cy,cz,w,d,angle,pitch,roll,light) {
      plants.add(cards[tile],new T.Color(light,light,light),cx,cy,cz,w,d,1,angle,pitch,roll)
      for(let i=0;i<4;i++)leaves.push(255*glow)
    }
    if(grass) {
      range.push(plants.faces.length)
      add(5,x,lawn+h*.456,z,h*2.13,h,a+rand()-.5,rand()*.28,.018,.8)
      range.push(plants.faces.length)
      add(5,x,lawn+h*.458,z,h*1.62,h,a+1.67,.147,-.046,.65)
    } else {
      for(let j=0;j<6;j++) {
        const direction=a+j*1.15
        const radius=(j<2?.093:.33)*h
        const y=h*(.84+rand()*.198)
        const cx=x+sin(direction)*radius,cz=z+cos(direction)*radius
        const tile=j%2===1?(tint===0?2:0):tint
        const width=h*(1.16+rand()*.248)
        const pitch=j===0?.077:-.16-rand()*.44
        const light=.617+.32*rand()-.157*cos(direction)
        add(tile,cx,lawn+y*.434,cz,width,y,direction,pitch,rand()*.21-.1,light)
        if(j===1||j===3)range.push(plants.faces.length)
      }
      // A few individual stems extend beyond the main bush at walking range.
      for(let j=0;j<4;j++) {
        const angle=a+j*1.74
        const r=(.27+rand()*.371)*h
        const w=h*(.637+rand()*.26),y=h*(.67+rand()*.49)
        add(3+tint%2,x+r*sin(angle),lawn+y*.43,z+r*cos(angle),w,y,
          angle+.23,-.111-rand()*.31,.14-rand()*.28,.84+rand()*.24)
      }
    }
    range.push(plants.faces.length)
    ranges.push(range)
  }
  const clock={value:0}
  const mat=new T.MeshBasicMaterial({
    map:texture(1152,768,botanicalSheet),vertexColors:true,
    side:T.DoubleSide,alphaTest:.378,alphaToCoverage:true
  })
  mat.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.uniforms.uClock=clock
    shader.vertexShader='uniform float uClock; uniform float uTwilight; attribute float lantern;\n'+shader.vertexShader
      .replace('#include <begin_vertex>',`
        #include <begin_vertex>
        float phase=uClock*1.7+position.z*.91+position.x*.57;
        float breeze=sin(phase)+.47*sin(phase*1.42+position.x*1.71);
        transformed.x+=.028*position.y*breeze;
        transformed.z+=.014*position.y*sin(phase*.467);
      `)
      .replace('#include <color_vertex>',`
        #include <color_vertex>
        vec3 light=mix(vec3(1.,.98,.93),vec3(.113,.148,.247),uTwilight);
        light+=lantern*uTwilight*vec3(1.47,.72,.24);
        vColor.rgb*=light*mix(.57,1.14,smoothstep(.22,1.36,position.y));
      `)
  }
  const mesh=plants.build(scene,'Kampa · flower borders and grass',mat)
  mesh.geometry.setAttribute('lantern',new T.Uint8BufferAttribute(leaves,1,true))
  mesh.receiveShadow=false
  const stream=landscapeIndexStream(mesh,ranges)
  const levels=new Uint8Array(patches.length)
  levels.fill(3)
  return (time,camera,quality)=>{
    clock.value=time
    if(!camera?.position)return
    const near=quality==='low'?10:20,mid=quality==='low'?26:48
    const {x,z}=camera.position
    let dirty=false
    for(let j=0;j<patches.length;j++) {
      const p=patches[j]
      const distance=(p.x-x)**2+(p.z-z)**2
      const level=distance<near*near?3:distance<mid*mid?2:1
      if(levels[j]===level)continue
      levels[j]=level
      dirty=true
    }
    if(dirty)stream(levels)
  }
}
