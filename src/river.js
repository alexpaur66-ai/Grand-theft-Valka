import * as T from 'three'
import { buildAvenueTrees } from './park.js'
import { Batch, landscapeIndexStream, patinaMap, randomLandscape } from './landscape.js'
import { townhouses, panels, paint, map, bank, quay, level, first, last, bridgeGate, moorings } from './quay.js'
import { churchPanels } from './skyline.js'
import { buildRidgeline } from './backdrop.js'
import { buildVltavaWater } from './vltava-water.js'

const iron=0x243638, brass=0xd4a445, stone=0xc3ac8f, cream=0xeee0bf
const slate=0x36434c,spireRoof=0x34414b,pierStone=0x9c9081
const opal=0xfff7d6, cabin=0x52636c
const cube=new T.BoxGeometry()

// Every playable camera and its wet-road reflection stay on the near
// bank. The east-facing backs on the opposite bank are always hidden.
function riverward() {
  const geo=new T.BufferGeometry()
  const keep=[]
  for(let i=0;i<cube.attributes.normal.count;i++)if(cube.attributes.normal.getX(i)<.5)keep.push(i)
  for(const [name,src] of Object.entries(cube.attributes)) {
    const dst=new T.BufferAttribute(new Float32Array(keep.length*src.itemSize),src.itemSize)
    for(let j=0;j<keep.length;j++)dst.copyAt(j,src,keep[j])
    geo.setAttribute(name,dst)
  }
  geo.setIndex(Array.from(cube.index.array,index=>keep.indexOf(index)).filter(i=>i!==-1))
  return geo
}
const quayBlock=riverward()

// One finish per bank. Materials are selected per casting, including the
// street lamps, brass highlights, cabin glazing and the belfry floodlights.
function riverFinish(twilight,clock) {
  const surface=new T.MeshLambertMaterial({vertexColors:true})
  surface.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.uniforms.uRiverClock=clock
    shader.uniforms.uPatina={value:patinaMap()}
    shader.vertexShader=`
      attribute float detail;
      uniform float uTwilight,uRiverClock;
      varying vec3 vSurface, vPoint;
    `+shader.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      if(detail==7.) {
        transformed.y+=.043*sin(uRiverClock*1.38+position.z*.21);
      } else if(detail>=8.) {
        // Each group strolls to the end of the span, slows, and returns.
        // Its members share the same pace with independent footfalls.
        float guest=floor((detail-8.)*.5);
        float party=floor(guest/3.);
        float phase=uRiverClock*(.041+.003*mod(party,3.))+party*2.399;
        float walk=28.11*sin(phase);
        transformed.x+=walk;
        transformed.y+=.036*sin(walk*8.63+guest*2.28);
        if(mod(detail,2.)>.5 && uTwilight<.8)transformed=vec3(0.,-100.,0.);
      }
      vPoint=(modelMatrix*vec4(transformed,1.)).xyz;
      vSurface=vec3(abs(normal.x)>.7?position.z:position.x,abs(normal.y)>.7?position.z:position.y,detail);
      if(detail==5.)vSurface.xy=uv*vec2(8.,1.);`)
    shader.fragmentShader=`
      uniform float uTwilight,uRiverClock;
      uniform sampler2D uPatina;
      varying vec3 vSurface, vPoint;
    `+shader.fragmentShader.replace('#include <opaque_fragment>',`
      vec3 wear=texture2D(uPatina,vSurface.xy*.253).rgb-.5;
      float type=vSurface.z;
      float y=vPoint.y;
      float night=uTwilight;
      outgoingLight*=.95+dot(wear,vec3(.42,.313,.22));
      if(type>.5 && type<1.5) {
        outgoingLight+=vec3(1.,.607,.25)*(.51+3.46*night);
      } else if(type>1.5 && type<2.5) {
        float pane=(vSurface.x+4.5)/1.18;
        float seat=floor(pane);
        float offset=fract(pane)-.5-.127*sin(seat*3.59);
        float altitude=vSurface.y-.113*cos(4.21*seat);
        float look=.037*sin(uRiverClock*.784+seat*3.6)+.026*cos(seat);
        float head=length(vec2((offset+look)*1.26,(altitude-1.824)*.936))-.147;
        float collar=length(vec2((offset+.6*look)*1.16,(altitude-1.653)*.765))-.104;
        float shoulders=length(vec2(offset*.908,(altitude-1.412)*1.166))-.27;
        float outline=min(min(head,shoulders),collar);
        float person=(1.-smoothstep(-.031,.032,outline))*step(-.47,cos(seat*1.84));
        float glare=pow(1.-smoothstep(.0,.24,abs(fract(pane)+.41*(vSurface.y-1.99)-.28-.36*sin(seat*.88+vPoint.x*.17))),2.);
        float shade=.29+.55*smoothstep(1.47,2.14,vSurface.y);
        float blind=.8+.2*sin(vSurface.x*11.+2.);
        outgoingLight*=vec3(.39,.73,.92)*shade;
        float lamp=1.-smoothstep(.016,.56,length(vec2((fract(pane)-.5)*.89,vSurface.y-2.091)));
        outgoingLight+=vec3(1.28,.732,.31)*night*blind*(.79+.69*lamp);
        vec3 face=vec3(.117,.048,.021)*(.53+night*.63);
        vec3 coat=mix(vec3(.027,.049,.064),vec3(.108,.036,.021),.47+.4*cos(seat*3.38));
        vec3 sitter=mix(face,coat,smoothstep(-.013,.023,head-shoulders));
        outgoingLight=mix(outgoingLight,sitter+outgoingLight*.084,person);
        outgoingLight+=vec3(.166,.273,.346)*(.034+.26*glare)*(1.-night*.78);
      } else if(type>2.5 && type<3.5) {
        float brass=.28+.38*night;
        outgoingLight+=vec3(.85,.51,.09)*brass;
      } else if(type>3.5 && type<4.5) {
        float pier=abs(mod(vPoint.x-220.4+9.5,19.)-9.5);
        float beam=exp(-pier*pier*.108)*(.43+.57*smoothstep(-3.,2.,y));
        float water=1.-smoothstep(-3.87,-2.61,y);
        outgoingLight*=1.-water*.54;
        outgoingLight+=diffuseColor.rgb*vec3(1.,.526,.17)*night*(.23+beam*1.04);
      } else if(type>4.5&&type<5.5) {
        // Lead ribs follow each facet of the steep slate tower roofs.
        float rise=clamp(vSurface.y,0.,1.);
        float seam=1.-smoothstep(.01,.081,abs(fract(vSurface.x+.5)-.5));
        seam*=1.-smoothstep(.812,.991,rise);
        float facing=.49+.51*fract(floor(vSurface.x)*.361);
        float wash=(1.08-.89*rise)*facing;
        outgoingLight*=.6+facing*.72;
        outgoingLight+=mix(vec3(.173,.114,.071),vec3(.049,.091,.126),rise)*night*wash;
        outgoingLight+=vec3(.144,.148,.111)*seam*(.22+night*.51);
        outgoingLight*=.97+dot(wear,vec3(.29,.23,.19));
      } else if(type>5.5&&type<6.5) {
        float spill=smoothstep(-4.,1.3,y);
        outgoingLight*=.51+.43*spill;
        outgoingLight+=vec3(.188,.098,.039)*night*spill;
      } else if(type>6.5) {
        outgoingLight+=diffuseColor.rgb*vec3(.238,.127,.062)*night;
      } else if(y>11. && vPoint.x>306.) {
        float flood=smoothstep(12.,27.,y)*(1.-smoothstep(41.,58.,y));
        float array=.58+.42*abs(sin(vPoint.z*.71+.82));
        outgoingLight+=diffuseColor.rgb*flood*array*night*vec3(.816,.472,.17);
      }
      #include <opaque_fragment>`)
  }
  return surface
}

// Stamp all trim, posts and carved stones of one landmark into a single
// cullable mesh. Use open shafts where the caps are hidden by the collars.
function castings(group,material,name,near=false,surface=0) {
  const batch=new Batch(),detail=[]
  const shaft=new T.CylinderGeometry(1,1,1,near?8:6,1,true)
  const tip=new T.ConeGeometry(1,1,8)
  const band=new T.CylinderGeometry(.986,1,1,8,1,true)
  const pearl=new T.IcosahedronGeometry(1)
  const ball=new T.IcosahedronGeometry(1,1)
  const disc=new T.CylinderGeometry(1,1,1,16).rotateZ(Math.PI/2)
  const ring=new T.TorusGeometry(1,.17,4,10).rotateY(Math.PI/2)
  function place(shape,color,x,y,z,w,h,d,rx=0,ry=0,rz=0,tag=surface){
    batch.add(shape,color,x,y,z,w,h,d,ry,rx,rz)
    let type=tag
    if(color===opal)type=1
    else if(color===cabin)type=2
    else if(color===brass)type=3
    else if(color===spireRoof&&shape===tip)type=5
    else if(color===pierStone)type=6
    const n=shape.attributes.position.count
    for(let i=0;i<n;i++)detail.push(type)
  }
  const box=(color,x,y,z,w,h,d,rx=0,ry=0,rz=0)=>{
    const shape=x>quay-1&&!ry&&!rz?quayBlock:cube
    place(shape,color,x,y,z,w,h,d,rx,ry,rz)
  }
  const post=(color,x,y,z,r,h)=>place(shaft,color,x,y,z,r,h,r)
  const collar=(color,x,y,z,r,h)=>place(band,color,x,y,z,r,h,r)
  const cone=(color,x,y,z,r,h)=>place(tip,color,x,y,z,r,h,r)
  const globe=(color,x,y,z,r)=>place(near&&r>.146?ball:pearl,color,x,y,z,r,r,r)
  const badge=(color,x,y,z,r)=>place(disc,color,x,y,z,.12,r,r)
  const torus=(color,x,y,z,r)=>place(ring,color,x,y,z,r,r,r)
  function finish() {
    const mesh=batch.build(group,name,material,false)
    mesh.geometry.setAttribute('detail',new T.Uint8BufferAttribute(detail,1))
    mesh.receiveShadow=near
    return mesh
  }
  return {box,post,collar,cone,globe,badge,torus,place,finish,mark:()=>batch.faces.length}
}

// Keep the 450 m parapet in one call, but submit only the visible stretches
// of lamp posts. Pad the horizontal view by an extra bay on either side so
// posts also cover the mirrored camera and the rails remain unbroken.
function railVisibility(mesh,ends) {
  const ranges=ends.map((end,i)=>[i===0?0:ends[i-1],end])
  const stream=landscapeIndexStream(mesh,ranges)
  const levels=new Uint8Array(ends.length).fill(1)
  const sight=new T.Vector3()
  return camera=>{
    if(!camera?.getWorldDirection||!camera.projectionMatrix)return
    camera.getWorldDirection(sight)
    const {x,y,z}=camera.position
    const slope=1.14/camera.projectionMatrix.elements[0]+.08
    const dx=bank+.247-x
    const margin=4.5+Math.abs(sight.y)*(5.5+Math.abs(y))
    let changed=false,count=0
    for(let i=1;i<levels.length;i++) {
      const dz=-155+(i-1)*4.5-z
      const depth=dx*sight.x+dz*sight.z+margin
      const lateral=Math.abs(dx*sight.z-dz*sight.x)
      const visible=depth>0&&lateral<depth*slope+5.5?1:0
      if(visible!==levels[i])changed=true
      levels[i]=visible
      count+=visible
    }
    mesh.visible=count>0
    if(changed&&mesh.visible)stream(levels)
  }
}

function embankment(group, material) {
  const { box, post, globe, cone, torus, finish,mark } = castings(group,material,'Riverfront · ironwork and candelabra',true)
  // The pierced ironwork uses an alpha-tested casting between solid steel rails.
  const art = paint(768, 224)
  const sheen = art.createLinearGradient(0,0,0,224)
  sheen.addColorStop(0, '#436364')
  sheen.addColorStop(.4, '#243337')
  sheen.addColorStop(1, '#162d2c')
  art.strokeStyle = sheen
  art.lineWidth = 9
  for (let i = 0; i < 6; i++) {
    const x = 64 + 128*i
    art.beginPath()
    art.moveTo(x-64,0)
    art.lineTo(x-64,224)
    art.moveTo(x,0)
    art.lineTo(x,224)
    art.stroke()
    for (const dir of [-1,1]) {
      art.beginPath()
      art.moveTo(x,6)
      art.bezierCurveTo(x,60,x+dir*60,65,x+dir*60,112)
      art.bezierCurveTo(x+dir*60,159,x,164,x,218)
      art.stroke()
      for (const y of [29,195]) {
        art.beginPath()
        art.arc(x+dir*42, y, 19, 0, Math.PI*2)
        art.stroke()
      }
    }
    art.beginPath()
    art.arc(x,112,29,0,Math.PI*2)
    art.stroke()
    art.fillStyle = '#bf8f4e'
    art.fillRect(x-8,103,16,18)
  }
  const panelsRail = panels()
  const x = bank + .15
  panelsRail.quad([x,.425,-155],[x,.425,295],[x,1.05,295],[x,1.05,-155],0,200)
  panelsRail.finish(group, { map:map(art,true), alphaTest:.5, alphaToCoverage:true })
  box(0x736962, bank+.21, -2.12, 70, .42, 4.65, 450)
  box(stone, x, .291, 70, .296, .21, 450)
  box(cream, x, .397, 70, .298, .063, 450)
  for (const y of [.44,1.052]) box(iron,x,y,70,.078,.054,450)
  box(0x455b53,x,1.089,70,.087,.026,450)
  const ends=[]
  for (let i = 0; i <= 100; i++) {
    ends.push(mark())
    const z = -155 + i * 4.5
    if (i%2) {
      box(iron,x,.752,z,.087,.69,.087)
      post(brass,x,1.115,z,.056,.055)
      continue
    }
    const p = bank + .247
    box(0xe4cba9,p,.64,z,.44,.966,.39)
    box(cream,p,.4,z,.47,.095,.46)
    box(0x987b62,p,1.047,z,.46,.081,.43)
    box(cream,p,1.123,z,.49,.108,.501)
    box(0xe2be90,p,.978,z,.472,.06,.465)
    box(0xf4debe,p,.706,z,.461,.42,.3)
    if (i%6) box(stone,p,1.194,z,.411,.042,.41)
    if (i%6) continue
    // Enamelled iron candelabra with twin opal lights.
    post(iron,p,1.35,z,.148,.388)
    post(iron,p,2.77,z,.064,2.65)
    for (const y of [1.54,1.71,3.55,3.72,4.07]) post(0x425554,p,y,z,.091,.073)
    for (const y of [1.27,1.497,3.761]) post(brass,p,y,z,y < 1.5 ? .15 : .09,.013)
    post(iron,p,1.731,z,.081,.31)
    cone(brass,p,4.32,z,.059,.42)
    for (const side of [-1,1]) {
      box(iron,p,3.41,z+side*.321,.06,.053,.889,-side*.73)
      box(iron,p,3.675,z+side*.326,.068,.071,.668)
      torus(iron,p,3.501,z+side*.235,.119)
      post(iron,p,3.765,z+side*.641,.086,.2)
      globe(opal,p,4.043,z+side*.641,.215)
      cone(iron,p,4.29,z+side*.641,.135,.103)
      globe(brass,p,4.372,z+side*.641,.039)
    }
  }
  ends.push(mark())
  return railVisibility(finish(),ends)
}

function spires({box, post, collar, cone, globe, badge}, panel, x, z, y, h) {
  // Clustered, two-tiered slate spires over a pair of tall belfries.
  const roof=spireRoof
  const face=x-h*.467
  box(0xbca381,x,y/2,z,h*.93,y,h*.93)
  for(const s of [-1,1]) {
    const mid=z+s*h*.19
    for(const row of [y-4.9,y-12]) {
      const tile=row>y-8 ? 2 : 3
      panel(tile,face-.051,row,mid,h*.303,5.73,-Math.PI/2)
      box(stone,face-.17,row-2.67,mid,.34,.21,h*.264)
      for(const flank of [-1,1]) {
        panel(tile,x+s*h*.19,row,z+flank*h*.473,h*.294,5.65,flank<0?Math.PI:0)
      }
    }
    const edge=z+s*h*.422
    if(y>38) {
      panel(3,face-.051,y-19.33,mid,h*.271,5.95,-Math.PI/2)
      box(cream,face-.081,y-19.3,edge,.58,6.8,.472)
    }
    box(cream,face,y-8.3,edge,.49,16.3,.646)
    for(const row of [y-8.42,y-1.42]) {
      box(0xb39d7e,face-.091,row,edge,.72,.69,.832)
      box(cream,face-.144,row+.48,edge,.76,.275,.859)
    }
    box(stone,face,y-1.11,mid,.32,.7,.76)
    badge(brass,face-.28,y-1.13,mid,.211)
  }
  for(const row of [y-15.35, y-8.45,y-.132]) {
    box(0x886b4c,x,row-.37,z,h*.98,.29,h*.98)
    box(cream,x,row,z,h,.5,h)
  }
  if(y<34) {
    // Recessed passage through the bridge gate, with a gilt town clock.
    box(0x847159,face-.042,6.31,z,.88,12.6,h*.82)
    box(0x362b28,face-.241,5.08,z,1.02,10.22,h*.57)
    badge(0x362b28,face-.794,10.2,z,h*.284)
    badge(stone,face-.311,y-8.42,z,1.878)
    panel(0,face-.43,y-8.42,z,3.892,3.892,-Math.PI/2)
    for(const s of [-1,1]) {
      box(stone,face-.41,6.24,z+s*3.59,.979,12.48,.774)
      box(cream,face-.41,12.5,z+s*3.59,1.18,.366,.861)
      cone(roof,face-.41,13.43,z+s*3.59,.465,1.47)
    }
  }
  cone(roof,x,y+1.25*h,z,h*.567,h*2.52)
  for(const at of [.06,.463,1.146]) {
    const r=h*.567*(2.51-at)/2.52+.073
    collar(0x997a52,x,y+h*at,z,r,.163)
    collar(0x2c322e,x,y+h*at-.137,z,r+.047,.13)
  }
  for(const dx of [-1,1]) for(const dz of [-1,1]) {
    const px=x+dx*h*.435,pz=z+dz*h*.435
    post(stone,px,y+.12*h,pz,.095*h,.34*h)
    post(cream,px,y+.246*h,pz,.119*h,.408)
    post(roof,px,y+.108*h,pz,.098*h,.377)
    cone(roof,px,y+.776*h,pz,.138*h,1.035*h)
    globe(brass,px,y+1.289*h,pz,.181)
    post(roof,x+dx*h*.223,y+h*1.146,z+dz*h*.223,.048*h,.52*h)
    cone(roof,x+dx*h*.223,y+h*1.675,z+dz*h*.223,h*.092,h*.61)
    globe(brass,x+dx*h*.223,y+1.989*h,z+dz*h*.223,.136)
  }
  post(brass,x,y+h*2.51,z,.083,h*.25)
  globe(brass,x,y+h*2.48,z,.295)
  box(brass,x,y+h*2.583,z,.112,.123,.99)
}

function nave({box,cone,badge,post,globe},panel) {
  const x=328.9,z=42
  box(stone,x+9,15.2,z,18,30.4,11)
  box(slate,x+9.39,30.29,z,18,9.3,9.3,Math.PI/4)
  box(0xe7d2af,x+.52,30.29,z,.89,9.4,9.4,Math.PI/4)
  box(cream,x,28.37,z,.71,.36,9.47)
  box(0x877666,x,28.037,z,.38,.31,9.43)
  badge(stone,x-.122,31.54,z,2.218)
  panel(1,x-.212,31.54,z,4.48,4.48,-Math.PI/2)
  post(brass,x,37.46,z,.094,2.84)
  box(brass,x,38.09,z,.143,.161,1.31)
  globe(brass,x,36.98,z,.322)
  for(const s of [-1,1]) {
    box(cream,x-.11,33.44,z+s*3.23,.57,.45,9.19,s*Math.PI/4)
    for(let i=1;i<=3;i++) {
      const a=i*1.59,mid=z+s*a
      post(cream,x-.33,36.63-a,mid,.326,2.53)
      post(stone,x-.33,36.61-a,mid,.371,.36)
      cone(slate,x-.33,38-a,mid,.371,2.57)
      globe(brass,x-.33,39.27-a,mid,.113)
    }
    box(cream,x-.12,25.9,z+s*2.34,.33,5.51,.39)
    panel(3,x-.33,24.36,z+s*1.08,2.052,6.84,-Math.PI/2)
  }
}

function masonry(tone, seam) {
  const stones=paint(512,256)
  const rand=randomLandscape(3591)
  const line=[0,31,62,89,126,154,185,223,256]
  const color=(b,r=1)=>'rgb('+b+' '+(b*.936)+' '+(b*r*.855)+')'
  stones.fillStyle=seam
  stones.fillRect(0,0,512,256)
  for(let i=0;i<8;i++) {
    const y=line[i],height=line[i+1]-y
    const stone=Array.from({length:9},()=>tone(i))
    const mean=stone.reduce((a,b)=>a+b)/stone.length
    const left=stone.map((_,j)=>j*64+(i%2)*32+rand()*24)
    left[8]=left[0]+512
    for(let j=-1;j<8;j++){
      const k=j===-1?7:j
      const x=left[k]-(j<0?512:0),w=left[k+1]-left[k]
      const b=mean*.54+stone[k]*.46
      const shade=stones.createLinearGradient(x,y,x+1,y+height)
      shade.addColorStop(0,color(b*.77))
      shade.addColorStop(.078,color(b*1.236))
      shade.addColorStop(.193,color(b*1.086))
      shade.addColorStop(.931,color(b*.957,.953))
      shade.addColorStop(1,color(b*.719))
      stones.fillStyle=shade
      stones.fillRect(x+.31,y+.19,w-1.18,height-.89)
      stones.fillStyle='#eee1bc40'
      stones.fillRect(x+.87,y+2.15,1.08,height-5.3)
      for(let k=0;k<19;k++) {
        stones.fillStyle=k%3?'#382d251f':'#efcbae34'
        stones.fillRect(x+rand()*(w-3),y+rand()*(height-1),.71+rand()*3.17,.43+rand()*2.1)
      }
    }
  }
  for(let i=0;i<48;i++){
    const x=rand()*496,w=rand()*14+2
    const drip=stones.createLinearGradient(x,0,x+w,0)
    drip.addColorStop(0,'#271e1600')
    drip.addColorStop(.24,'#271e1621')
    drip.addColorStop(1,'#382b1e00')
    stones.fillStyle=drip
    stones.fillRect(x,0,w,256)
  }
  return map(stones,true)
}

function skiffs(place) {
  const hull=new T.CylinderGeometry(1,.72,1,10)
  const lid=new T.CylinderGeometry(1,1,1,10)
  for(const shape of [hull,lid]){
    const p=shape.attributes.position
    for(let i=0;i<p.count;i++){
      const front=Math.max(0,p.getZ(i))
      p.setX(i,p.getX(i)*(1.09-.44*front))
      if(shape===hull)p.setY(i,p.getY(i)+.119*p.getZ(i)**2)
    }
    shape.computeVertexNormals()
  }
  const canvas=new T.SphereGeometry(1,8,3,0,Math.PI*2,0,Math.PI/2)
  for(const {z,hull:paint,cover} of moorings){
    const boat=(shape,color,x,y,v,w,h,d,yaw=0)=>
      place(shape,color,quay-3.99+x,level+y,z+v,w,h,d,0,yaw,0,7)
    boat(hull,paint,0,.22,0,.821,.79,3.42)
    boat(lid,cream,0,.633,0,.844,.107,3.43)
    boat(cube,0x774733,0,.703,-.218,1.23,.081,4.37)
    boat(canvas,cover,0,.73,-1.03,.679,.66,1.26)
    for(const s of [-1,1]) {
      boat(cube,0xd1aa77,0,.786,1.133+s*.581,1.37,.114,.33)
      boat(cube,0x482817,1.048,.667,s*2.11,1.43,.048,.047,-s*.536)
    }
  }
}

function oppositeQuay(group, {box,post,place}, rand,twilight) {
  const facing=panels()
  const x=quay-.05
  facing.quad([x,level,first],[x,level,last],[x,.32,last],[x,.32,first],0,(last-first)/9)
  const wall=facing.finish(group,{map:masonry(i=>95+rand()*32-i*4,'#403830')})
  wall.material.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.fragmentShader='uniform float uTwilight;\n'+shader.fragmentShader.replace(
      '#include <opaque_fragment>',`
      float offset=(fract(vMapUv.x*.6+.5)-.5)*15.;
      float wet=smoothstep(.02,.28,vMapUv.y);
      float glow=exp(-offset*offset*.067)*vMapUv.y*vMapUv.y;
      outgoingLight*=mix(vec3(.33,.426,.341),vec3(.936,.95,.906),wet);
      outgoingLight+=vec3(.139,.073,.028)*uTwilight*glow;
      #include <opaque_fragment>`)
  }
  box(0x7d7572, quay+4.8, -2.1, 65, 9.6, 5, last-first)
  box(stone, quay+4.8, .36, 65, 9.82, .33, last-first)
  box(iron, quay+.23, 1.31, 65, .141,.162,last-first)
  for(let i=0;i<190;i++) {
    const z=first+i*3
    box(iron,quay+.23,.876,z,.13,.86,.135)
    if(i%5===0) {
      box(pierStone,quay-.22,-1.3,z,.74,4.79,1.55)
      box(stone,quay-.22,1.14,z,.847,.265,1.76)
      post(iron,quay-.22,2.75,z,.104,3.25)
      box(opal,quay-.22,4.73,z,.478,.74,.439)
      box(iron,quay-.22,5.12,z,.611,.163,.561)
    }
  }
  for(const {pier:z} of moorings) {
    box(0x6d6154,quay-1.42,-3.77,z,2.84,.93,34.67)
    for(let j=0;j<20;j++) {
      const h=(j+1)*.19
      box(0x9b9282,quay-1.42,-3.29+h*.5,z-12-.32*j,2.81,h,.33)
    }
    for(let j=0;j<7;j++)post(iron,quay-2.37,-3.13,z-11+4.46*j,.172,.72)
  }
  skiffs(place)
}

// The distant walkers are only visible above the high parapet. Low-detail
// shoulders, heads and umbrellas fit in the same batch as the bridge trim.
function visitors({place},z,deck) {
  const north=z<0
  const coat=new T.CylinderGeometry(1,.78,1,6,1,true)
  const head=new T.IcosahedronGeometry(1)
  const hair=new T.SphereGeometry(1,5,2,0,2*Math.PI,0,Math.PI*.53)
  const rain=new T.ConeGeometry(1,1,8,1,true)
  const cloth=[0x365445,0x993826,0x2d3e53,0x3a4443,0xc59868,0x233035]
  const faces=[0xc69271,0x965d3a,0xd2a586,0x723e2a]
  const caps=[0x383026,0x4b372c,0xb79154,0x27201d,0x5c4d32]
  const rand=randomLandscape(north?12132:4287)
  const sizes=north?[2,3,1,2,3]:[2,1,2]
  for(let i=0;i<sizes.length;i++) {
    for(let j=0;j<sizes[i];j++) {
      const guest=3*(i+(north?0:5))+j,tag=8+2*guest
      const x=268.5+1.28*(j+.19*rand()),p=z+(i-2)*1.14+rand()*.058
      const y=deck+.091+.177*rand()
      const tone=cloth[guest%cloth.length]
      place(coat,tone,x,y+1.108,p,.201,.821,.248,0,0,0,tag)
      place(head,faces[guest%4],x,y+1.606,p,.122,.158,.127,0,0,0,tag)
      place(hair,caps[guest%5],x,y+1.633,p,.138,.153,.134,0,0,0,tag)
      place(rain,cloth[(guest+2)%cloth.length],x,y+1.976,p,.536,.286,.536,0,0,0,tag+1)
    }
  }
}

// Five shallow masonry vaults, with wedge-shaped cutwaters and wooden ice guards.
function bridge(group, parts, rand, z, twilight) {
  const {box,post,cone,globe} = parts
  const north = z < 0
  const halo=north?new T.TorusGeometry(1,.086,3,9):null
  const ashlar = masonry(()=>92+rand()*53+(north?0:31),'#756656')
  const span = 19, radius = 8.3, half = north ? 4.1 : 5
  const deck = north ? 2.26 : 2.56
  const vault = panels()
  const cap = north?0x9b8b76:0xc2aa99
  const point = (center,angle,r=0) => [
    center-(radius+r)*Math.cos(angle), -3.73+(deck+1.79+r)*Math.sin(angle)
  ]
  for (let i=0;i<5;i++) {
    const center=bank+span*(i+.5)
    for (let j=0;j<20;j++){
      const a=j*Math.PI/20, b=(j+1)*Math.PI/20
      const [x0,h0]=point(center,a), [x1,h1]=point(center,b)
      const [u0,v0]=point(center,a,.67), [u1,v1]=point(center,b,.67)
      vault.quad([x0,h0,z-half],[x0,h0,z+half],[x1,h1,z+half],[x1,h1,z-half],
        0,1.9,j/6,(j+1)/6)
      const width=Math.hypot(u1-u0,v1-v0)
      for (const s of [-1,1]) {
        const d=z+half*s
        vault.quad([x0,h0,d],[x1,h1,d],[x1,deck,d],[x0,deck,d],
          (x0-bank)/5,(x1-bank)/5,h0/2.5,deck/2.5,h1/2.5)
        const tint=(north?[0xa0907f,0x948679,0xa99e8d]:[0xbea38c,0xd1b7a3,0xc5ac90])[j%3]
        box(tint,(x0+x1+u0+u1)/4,(h0+h1+v0+v1)/4,d,
          width+.013,.71,.32,0,0,Math.atan2(v1-v0,u1-u0))
      }
    }
    const p = bank + span*(i+1)
    if(i===4) continue
    box(cap,p,deck*.5-2.22,z,2.4,deck+4.44,half*2)
    for(const s of [-1,1]){
      const near=z+s*half
      box(cap,p,-1.42,near,2.15,5.04,2.15,0,Math.PI/4)
      box(stone,p,1.115,near,2.26,.19,2.26,0,Math.PI/4)
      for (let j=-2;j<=2;j++){
        box(0x513b30,p+j*.49,-2.36,near+s*(3.52-.5*Math.abs(j)),.191,5.8,.218,-s*.75)
      }
      const d=near-s*.52
      box(cap,p,deck+.71,d,1.31,1.39,1.36)
      box(stone,p,deck+1.45,d,1.52,.23,1.62)
      if(north){
        // Bronze figures above each pier.
        const handed=i%2?s:-s
        const staff=p+.723*handed, head=p+handed*(i%3-.88)*.17
        const robe=i%2?0x42534a:0x394040
        box(0x514539,p,deck+1.67,d,1.15,.297,1.28)
        cone(robe,p,deck+2.85,d,.648,2.62)
        post(robe,p,deck+3.39,d,.389,1.11)
        cone(robe,p,deck+3.657,d,.513,.449)
        globe(robe,head,deck+4.217,d,.321)
        if(i===1)parts.place(halo,brass,head,deck+4.267,d-s*.11,.486,.486,.486,0,s*.16)
        post(iron,head,deck+3.956,d,.175,.42)
        box(robe,p-handed*.412,deck+3.29,d,.236,1.15,.332,-s*.286,0,-handed*.147)
        box(robe,p+handed*.425,deck+3.56,d,.241,.947,.323,0,0,-handed*(.75+i*.239))
        if(i%2) {
          post(iron,staff,deck+3.77,d,.048,2.82)
          if(i===1)box(brass,staff,deck+4.938,d,.604,.064,.082)
          globe(brass,staff,deck+5.25,d,.089)
        } else {
          box(0x6a7660,p+handed*.49,deck+3.47,d+s*.316,.543,.651,.152,-s*.42,0,-handed*.28)
          cone(robe,head,deck+4.55,d,.296,.622)
        }
      } else {
        post(iron,p,deck+2.96,d,.085,2.91)
        globe(opal,p,deck+4.67,d,.367)
        cone(iron,p,deck+5.13,d,.263,.22)
      }
    }
  }
  const wall=new T.MeshLambertMaterial({side:T.DoubleSide,map:ashlar})
  wall.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.vertexShader='varying vec3 surface;\n'+shader.vertexShader.replace(
      '#include <begin_vertex>', '#include <begin_vertex>\n surface=position;')
    shader.fragmentShader='varying vec3 surface; uniform float uTwilight;\n'+shader.fragmentShader.replace(
      '#include <opaque_fragment>',`float gap=abs(mod(surface.x-220.4+9.5,19.)-9.5);
      float edge=abs(surface.z-(surface.z<0.?-112.:255.));
      float wash=.38+.62*exp(-gap*gap*.075);
      float ao=.21+.79*smoothstep(.03,4.14,edge);
      float wet=.43+.57*smoothstep(-3.81,-2.64,surface.y);
      outgoingLight=(outgoingLight+vec3(1.38,.68,.21)*diffuseColor.rgb*uTwilight*wash)*ao*wet;
      #include <opaque_fragment>`)
  }
  vault.finish(group,wall,north?'Vltava · sandstone vaults':'Vltava · limestone vaults')
  for (const x of [bank+.61,bank+span*5-.61])
    box(cap,x,deck*.5-2,z,1.22,deck+4,half*2)
  box(cap,bank+span*2.5,deck,z,span*5,.371,half*2)
  for (const s of [-1,1]) {
    const d=z+s*(half-.19)
    box(cap,bank+span*2.5,deck+.67,d,span*5,1.1,.45)
    box(stone,bank+span*2.5,deck+1.16,d,span*5,.22,.59)
  }
  // Taper the approach down to the promenade beyond the playable area.
  const toward = north ? 1 : -1
  for(let j=0;j<20;j++){
    const y=deck-(deck-.16)*j/19
    const stop=z+toward*(half+.35+j*.69)
    box(cap,bank+1.62,y*.5-2,stop,3.24,y+4,.71)
    box(stone,bank+1.64,y+.056,stop,3.28,.116,.71)
    if(j%2===0) post(iron,bank+3.03,y+.59,stop,.058,1.15)
  }
  box(iron,bank+3.03,deck*.5+1.19,z+toward*(half+6.92),.082,.083,13.95,
    toward*Math.atan((deck-.16)/13.11))
  visitors(parts,z,deck)
}

function launch(group,material,clock) {
  const ferry = new T.Group()
  ferry.name = 'River launch'
  const parts = castings(ferry,material,'Launch · hull and wheelhouse')
  const {box,post,torus,globe} = parts
  const navy = 0x163446, ivory = 0xfff3d9, red = 0xa43d2e
  box(navy,0,.24,-1.22,3.54,.95,10.36)
  const hull = panels()
  for(const s of [-1,1]){
    hull.quad([s*1.77,-.18,3.94],[0,.277,6.42],[0,.892,6.72],[s*1.77,.715,3.94])
    hull.quad([0,.715,3.94],[0,.892,6.72],[s*1.77,.715,3.94],[0,.715,3.94])
    box(cream,1.77*s,.649,-1.22,.059,.13,10.37)
    box(ivory,1.546*s,.84,-1.34,.08,.51,9.52)
    for (let i=0;i<7;i++) {
      box(ivory,1.45*s,1.775,-4.5+i*1.18,.091,1.73,.143)
      if(i%2) {
        const z=-4.5+i*1.18
        torus(red,1.714*s,1.26,z,.278)
        for(const t of [-1,1]) {
          box(ivory,1.751*s,1.26+t*.265,z,.038,.092,.146)
          box(ivory,1.751*s,1.26,z+t*.277,.038,.147,.089)
        }
      }
      box(cabin,1.461*s,1.881,-3.91+i*1.18,.051,.77,.937)
    }
    for(let i=0;i<9;i++)post(iron,1.644*s,.989,-5.64+i*1.16,.031,.74)
    box(iron,1.644*s,1.36,-1.02,.08,.07,9.44)
    box(0xdee6d9,1.13*s,1.79,3.41,.102,2.22,1.71)
    box(cabin,1.19*s,2.11,3.41,.054,.79,1.21)
    box(iron,1.232*s,2.226,3.41,.034,.054,1.221)
    box(iron,1.232*s,2.11,3.54,.034,.79,.039)
    box(0x9b5b39,1.634*s,1.346,-1.02,.087,.08,9.44)
    box(brass,1.774*s,.51,-1.22,.043,.039,10.36)
    box(ivory,1.48*s,2.064,-.408,.063,.048,8.059)
    box(brass,1.714*s,2.385,-1.06,.044,.036,8.34)
    for(let i=0;i<6;i++) {
      const z=-4.865+i*1.48
      globe(opal,1.723*s,2.399,z,.056)
    }
    for(let i=0;i<3;i++) {
      const z=-5.979+i*.668
      post(iron,1.14*s,.976,z,.031,.633)
      box(0xa56638,1.06*s,.962,z,.533,.106,.596)
      box(0xa56638,1.351*s,1.178,z,.114,.366,.604)
    }
    box(0xb57443,.92*s,1.131,5.183,3.12,.071,.061,0,s*.922)
    globe(opal,.972*s,2.636,4.27,.086)
    for(let i=0;i<4;i++)torus(0x272623,1.821*s,.543,-5.27+i*2.82,.225)
    box(0xcfd4d9,.919*s,1.005,5.183,3.12,.042,.062,0,s*.922)
    post(iron,1.067*s,.861,4.97,.033,.44)
  }
  hull.finish(ferry,{color:navy})
  box(ivory,0,1,-1.02,3.18,.61,9.54)
  box(0x32424a,0,1.68,-1.02,2.89,1.311,7.77)
  box(ivory,0,2.401,-1.06,3.42,.176,8.31)
  box(red,0,2.535,-1.06,3.49,.143,8.47)
  box(ivory,0,1.81,3.42,2.28,2.02,1.61)
  box(cabin,0,2.13,4.27,2.03,.754,.071)
  box(iron,0,2.13,4.308,.061,.752,.032)
  box(red,0,2.83,3.42,2.66,.196,1.82)
  for(let i=0;i<3;i++) {
    box(0x803022,0,2.639,-2.681+i*1.93,2.854,.118,1.53)
    box(0xad4f35,0,2.71,-2.681+i*1.93,2.428,.034,1.273)
  }
  post(iron,0,3.532,3.254,.039,1.26)
  post(brass,0,3.977,3.254,.091,.268)
  globe(opal,0,4.118,3.254,.134)
  post(navy,0,2.98,-3.93,.366,1.09)
  post(red,0,3.226,-3.93,.381,.36)
  post(brass,0,2.061,-6.21,.039,2.82)
  const trim=paint(512,128)
  trim.fillStyle='#fff4d9'
  trim.fillRect(0,0,128,64)
  trim.fillStyle='#b62226'
  trim.fillRect(0,64,128,64)
  trim.fillStyle='#1f477c'
  trim.beginPath()
  trim.moveTo(0,0)
  trim.lineTo(64,64)
  trim.lineTo(0,128)
  trim.fill()
  trim.font='bold 82px Georgia, serif'
  trim.textAlign='center'
  trim.fillStyle='#f6d79d'
  trim.fillText('K A M P A',320,92,374)
  const pennant=panels()
  for(let i=0;i<12;i++)for(let j=0;j<2;j++) {
    const edge=-6.21-i*.095,y=2.647+j*.372
    pennant.quad([0,y,edge],[0,y,edge-.095],[0,y+.372,edge-.095],[0,y+.372,edge],
      i/48,(i+1)/48,j*.5,(j+1)*.5)
  }
  for(const s of [-1,1]){
    const u=s*1.781
    pennant.quad([u,.094,2.383],[u,.094,3.892],[u,.508,3.892],[u,.508,2.383],.257,1)
  }
  const flag=pennant.finish(ferry,{map:map(trim),alphaTest:.42},'Launch · flag and gilt lettering')
  flag.material.onBeforeCompile=shader=>{
    shader.uniforms.uRiverClock=clock
    shader.vertexShader='uniform float uRiverClock; varying float crease;\n'+shader.vertexShader.replace(
      '#include <begin_vertex>',`
        #include <begin_vertex>
        crease=1.;
        if(position.z<-6.) {
          float end=(-position.z-6.21)/1.14;
          float phase=uRiverClock*6.6-end*9.06+position.y*.58;
          transformed.x+=end*(.172*sin(phase)+.037*sin(phase*2.17));
          transformed.y+=end*(.062*cos(phase*.64)-.092);
          transformed.z+=end*.082;
          crease=.93+.233*cos(phase);
        }
      `)
    shader.fragmentShader='varying float crease;\n'+shader.fragmentShader.replace(
      '#include <opaque_fragment>','outgoingLight*=crease;\n#include <opaque_fragment>')
  }
  parts.finish()
  group.add(ferry)
  return ferry
}

// Black-tipped gulls bank above the water, alternating glides and short beats.
// Update the entire flock in one buffer to avoid per-wing draw calls.
function gulls(group) {
  const count=8, perBird=16
  const pos=new T.BufferAttribute(new Float32Array(count*perBird*3),3)
  pos.setUsage(T.DynamicDrawUsage)
  const geo=new T.BufferGeometry(), indices=[], colors=[]
  const feather=new T.Color(0xfaf6e6), tip=new T.Color(0x342f2b)
  for(let i=0;i<count;i++)for(let j=0;j<2;j++){
    const n=i*perBird+j*8
    indices.push(n,n+1,n+2, n,n+2,n+3, n+1,n+4,n+5, n+1,n+5,n+2, n+4,n+6,n+5, n+5,n+6,n+7)
    for(let k=0;k<8;k++)(k===7?tip:feather).toArray(colors,(n+k)*3)
  }
  geo.setAttribute('position',pos)
  geo.setAttribute('color',new T.Float32BufferAttribute(colors,3))
  geo.setIndex(indices)
  geo.boundingSphere=new T.Sphere(new T.Vector3(258,4,60),149)
  const mat=new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide})
  const flock=new T.Mesh(geo,mat)
  flock.name='Vltava · black-tipped gulls'
  group.add(flock)
  return (t,night)=>{
    mat.color.setRGB(1-.872*night,1-.833*night,1-.78*night)
    for(let i=0;i<count;i++){
      const a=t*.073+.153*(i%4)+(i<4?-.24:Math.PI), r=26+5*Math.sin(i*9)
      const x=258+r*Math.cos(a), z=60+132*Math.sin(a), y=4+3.1*Math.sin(a*4+i*8)
      const heading=Math.atan2(-r*Math.sin(a),132*Math.cos(a))
      const dx=Math.sin(heading), dz=Math.cos(heading)
      const flap=Math.sin(20*t+i)*Math.max(0,Math.sin(1.43*t-i))
      let n=i*perBird
      function v(span, lift, reach){
        pos.setXYZ(n++,x+span*dz+reach*dx,y+lift,z-span*dx+reach*dz)
      }
      for (const s of [-1,1]){
        v(0,0,.32); v(s*.065,.028,.11); v(s*.059,0,-.116); v(0,.067,-.347)
        const h=.113+flap*.21+s*.057*Math.sin(a*3)
        v(s*.421,h,.16); v(s*.42,h,-.058)
        v(s*.697,h-.04+flap*.136,.024); v(s*.876,h-.12+flap*.18,-.204)
      }
    }
    pos.needsUpdate=true
  }
}

export function buildRiver(scene) {
  const group=new T.Group()
  group.name='Vltava embankment'
  let seed=1342
  const rand=()=>(seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296
  const twilight={value:0},clock={value:0}
  const exterior=riverFinish(twilight,clock)
  const horizon=buildRidgeline(group,twilight)
  const rails=embankment(group,exterior)
  const town=castings(group,exterior,'Quay · houses and spires')
  oppositeQuay(group,town,rand,twilight)
  const {trees,panorama}=townhouses(group,town,rand,twilight)
  const glass=churchPanels(group,'Quay · louvres and gilt tracery',twilight)
  for(const dz of [-8,8])spires(town,glass.panel,334,42+dz,42,9.25)
  nave(town,glass.panel)
  spires(town,glass.panel,344,188,34,8.36)
  spires(town,glass.panel,bridgeGate.x,bridgeGate.z,bridgeGate.y,bridgeGate.w)
  town.finish()
  glass.build().receiveShadow=false
  const avenue=new T.Group()
  avenue.position.y=.375
  const wind=buildAvenueTrees(avenue,trees)
  avenue.traverse(mesh=>{mesh.castShadow=false;mesh.receiveShadow=false})
  group.add(avenue)
  for(const z of [-112,255]) {
    const parts=castings(group,exterior,z<0?'Bridge · bronze figures':'Bridge · lanterns',false,4)
    bridge(group,parts,rand,z,twilight)
    parts.finish()
  }
  const ferry=launch(group,exterior,clock)
  const fly=gulls(group)
  const water=buildVltavaWater(group,panorama,horizon,twilight)
  scene.add(group)
  function animate(seconds,night=0,camera,quality) {
    twilight.value=night
    clock.value=seconds
    fly(seconds,night)
    rails(camera)
    wind?.(seconds,night,camera,quality)
    const z=(seconds*3.13+241)%524-197
    const x=bank+1.5*19+1.31*Math.sin(seconds*.08)
    ferry.position.set(x,level+.058*Math.sin(seconds*1.52),z)
    ferry.rotation.set(.014*Math.sin(seconds*1.7),.033*Math.cos(seconds*.08),.018*Math.cos(seconds*1.25))
    water(seconds,ferry)
  }
  animate(0)
  return animate
}
