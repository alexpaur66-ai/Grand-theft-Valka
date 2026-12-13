import * as T from 'three'
import { finishElevation, frontageDetails } from './quay-detail.js'
import { randomLandscape } from './landscape.js'

// Cross sections of the Vltava used by the masonry, water and moving launch.
export const bank=220.4, quay=308, level=-3.8
export const first=-220, last=350
export const bridgeGate={x:313,z:-112,y:26.8,w:10}
export const moorings=[
  {pier:-20,z:-6.94,hull:0x923827,cover:0x294148},
  {pier:154,z:149.31,hull:0x193c3a,cover:0xaa8852}
]
const frontage=quay+8.8
const range=last-first
const split=(first+last)/2
const wallHeight=21.3333333333

export function paint(width,height) {
  const c=document.createElement('canvas')
  c.width=width
  c.height=height
  return c.getContext('2d')
}
export function map(ctx,repeat=false) {
  const tex=new T.CanvasTexture(ctx.canvas)
  tex.colorSpace=T.SRGBColorSpace
  tex.anisotropy=4
  if(repeat)tex.wrapS=tex.wrapT=T.RepeatWrapping
  return tex
}

// Indexed strips for the walls, arches, roof planes and hull.
export function panels() {
  const vertices=[], uv=[], indices=[]
  function quad(a,b,c,d,u0=0,u1=1,v0=0,v1=1,nextV=v0,endV=v1) {
    const i=vertices.length/3
    vertices.push(...a,...b,...c,...d)
    uv.push(u0,v0, u1,nextV, u1,endV, u0,v1)
    indices.push(i,i+1,i+2,i,i+2,i+3)
  }
  function finish(group,options,name) {
    const geo=new T.BufferGeometry()
    geo.setIndex(indices)
    geo.setAttribute('position',new T.Float32BufferAttribute(vertices,3))
    geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
    geo.computeVertexNormals()
    const mat=options.isMaterial ? options : new T.MeshLambertMaterial({side:T.DoubleSide,...options})
    const mesh=new T.Mesh(geo,mat)
    mesh.name=name??''
    mesh.receiveShadow=!!options.alphaTest
    group.add(mesh)
    return mesh
  }
  return {quad,finish}
}

// Front elevations occupy two 285 m runs in the same texture. The paint is
// in metres, with each floor, shop and roof aligned to the actual 3D parcel.
function elevation(p,lights,rand,house) {
  const {z,w,h,floors,color,n,index}=house
  const interiors=randomLandscape(index*353+6347)
  const dark=index%4===0
  const trim=dark?'#d2b58d':'#f3e5c4'
  const lintel=dark?'#9a7359':'#ab886e'
  const wood=index%3?'#3b3e39':'#68503a'
  const rect=(tint,x,y,width,height)=>{
    p.fillStyle=tint
    p.fillRect(x,y,width,height)
  }
  const shade=p.createLinearGradient(0,-h,0,0)
  shade.addColorStop(0,'#705540')
  shade.addColorStop(.081,color)
  shade.addColorStop(.62,color)
  shade.addColorStop(1,'#805e47')
  rect(shade,z-.026,-h,w+.052,h+.1)
  for(let i=0;i<32;i++) {
    const x=z+rand()*w
    rect(rand()<.46?'#6a3a250f':'#fff6dc0e',x,-h+.28,Math.min(w+z-x,.06+rand()*.63),rand()*(h-.29))
  }
  for(const s of [-1,1]) {
    const x=z+(s<0?.03:w-.508)
    rect(lintel,x-.028,-h,.533,h)
    rect(trim,x+.079,-h,.422,h)
    for(let i=0;i<h/.54;i++){
      rect('#7e624e',x+.019,-h+i*.54,.466,.044)
      rect('#e8d0b1',x+.019,-h+i*.54+.052,.466,.042)
    }
  }
  rect('#675140',z,-.8,w,.83)
  rect('#362f29',z,-3.958,w,.244)
  rect(trim,z,-4.046,w,.129)
  for(let j=0;j<floors;j++){
    const ground=j===0
    const y=ground?-1.98:-2.61-j*3.43
    const r=ground?1.44:1.074
    if(!ground){
      rect('#876554',z,y+1.341,w,.164)
      rect(trim,z,y+1.207,w,.176)
    }
    for(let k=0;k<n;k++){
      const u=z+(k+.5)*w/n
      const centre=k===Math.floor(n/2)
      const half=ground?.86:centre?.726:.607
      const edge=half+.183
      const top=y-r
      rect('#603c2862',u-edge+.062,top+.036,2*edge+.037,2*r+.444)
      rect(trim,u-edge,top-.166,2*edge,2*r+.342)
      rect(lintel,u-edge+.074,top-.091,2*edge-.148,2*r+.203)
      const glass=p.createLinearGradient(0,top,0,y+r)
      glass.addColorStop(0,'#212026')
      glass.addColorStop(.29,ground?'#655647':'#5c6870')
      glass.addColorStop(.34,ground?'#392d29':'#2e3b45')
      glass.addColorStop(1,ground?'#4b3226':'#313331')
      rect(glass,u-half,top,2*half,2*r)
      const lit=rand()<(ground?.71:.29)
      if(ground&&centre){
        rect(wood,u-half,top,2*half,2*r)
        for(const s of [-1,1])for(const offset of [1.01,2.067]) {
          const x=u+(s<0?-.75:.061)
          rect('#251e19',x,top+offset,.674,.91)
          rect('#614934',x+.082,top+offset+.078,.516,.74)
        }
      } else {
        const drape=.067+rand()*.296
        const curtains=rand()<.68
        if(curtains){
          rect('#978167',u-half,top,drape,2*r)
          rect('#a1927f',u+half-drape,top,drape,2*r)
        }
        // The tint remains visible in daylight. Store the lamp level in the
        // unused alpha of the opaque wall, masked later by the mullions.
        if(lit){
          const power=.36+.51*rand()
          const room=p.createLinearGradient(0,top,0,y+r)
          const shade=amount=>'rgba(0,0,0,'+(power*amount)+')'
          room.addColorStop(0,shade(.41))
          room.addColorStop(.193+interiors()*.363,shade(1))
          room.addColorStop(.73,shade(.676))
          room.addColorStop(1,shade(.297))
          p.globalCompositeOperation='destination-out'
          rect(room,u-half+.04,top+.027,2*half-.08,2*r-.047)
          p.globalCompositeOperation='source-over'
          if(curtains){
            rect('#564139a0',u-half,top,drape,2*r)
            rect('#70523d75',u+half-drape,top,drape,2*r)
          }
          if(ground||interiors()<.37) {
            const offset=ground?.31:0
            rect('#26180fd8',u-half,y+.403+offset,2*half,r-.407-offset)
            for(let i=0;i<5;i++){
              const height=interiors()*.527
              rect('#422e21db',u-.56+.225*i,y+.423+offset-height,.14,height)
            }
          }
          lights.fillStyle='rgb('+Math.round(power*188)+' 0 0)'
          lights.fillRect(u-half,-y-r,2*half,2*r)
        }
      }
      rect(wood,u-.051,top,.102,2*r)
      rect(wood,u-half,top+.619,2*half,.092)
      rect(trim,u-.03,top+.075,.036,2*r-.06)
      rect('#d6b484',u-half,top+.614,2*half,.048)
      if(ground)rect(wood,u-half,y+.006,2*half,.091)
      if(!ground&&index%4===2&&(k+j)%3===1) {
        for(const s of [-1,1]){
          const left=u+s*(edge+.165)-.192
          rect('#28433c',left,top,.384,2*r)
          for(let l=0;l<9;l++)rect('#576756',left,top+.074+l*.242,.376,.071)
        }
      }
      if(j===1&&index%3!==2){
        rect(lintel,u-edge-.128,top-.253,2*edge+.256,.202)
        rect(trim,u-edge-.173,top-.279,2*edge+.346,.12)
        p.fillStyle=trim
        p.beginPath()
        p.moveTo(u-edge-.116,top-.278)
        p.lineTo(u,top-.684)
        p.lineTo(u+edge+.116,top-.278)
        p.fill()
      }
      if(!ground&&((j===1&&index%2)||centre)){
        rect('#4e382920',u-edge-.08,y+.613,2*edge+.16,1.015)
        rect('#553e2c',u-edge-.113,y+1.02,2*edge+.226,.156)
        rect(trim,u-edge-.113,y+1.14,2*edge+.226,.158)
        for(let l=0;l<=8;l++)rect('#322c29',u-edge+l*.25*edge,y+.39,.079,.67)
        rect('#362a21',u-edge-.067,y+.287,2*edge+.134,.109)
        if(index%4&&k%3===1){
          rect('#8e4026',u-edge*.57,y+.02,1.14*edge,.23)
          for(let i=0;i<20;i++) {
            const x=u+edge*(interiors()-.5)*1.19
            rect(i%4?'#364824':'#a52221',x,y+.13-interiors()*.363,.17,.174)
          }
        }
      }
    }
  }
  for(let i=0;i<w/.47;i++){
    rect('#4a291b7c',z+i*.47,-h+.216,.255,.251)
    rect(trim,z+i*.47,-h+.154,.228,.201)
  }
  finishElevation(p,house)
}

// The continental shelf of roofs and windows that is visible in the waves.
// Heights are measured from the river level. Alpha contains both coverage
// and a mask for the windows that actually light up on the opposite bank.
function reflectedTown(front,houses,lights) {
  const ctx=paint(2048,256)
  ctx.translate(0,256)
  ctx.scale(2048/range,-256/75)
  ctx.translate(-first,-level)
  for(const {z,w,back,color,pitch,rearColor} of houses) {
    ctx.fillStyle=color
    ctx.fillRect(z,0,w,back)
    ctx.fillStyle='#'+rearColor.toString(16)
    ctx.fillRect(z,back,w,pitch-back)
    ctx.fillStyle='#534a42'
    for(let k=0;k<w-2;k+=3.56)ctx.fillRect(z+k+.76,back-10.72,1.41,9.731)
  }
  // Lamp levels live in the red plane until the atlas is packed. Keep
  // both the lit bays of the belfries and the dark, projecting roof caps.
  function belfry(z,y,r,foot) {
    ctx.fillStyle='#aa8d71'
    ctx.fillRect(z-r*.475,0,r*.95,y)
    const wash=lights.createLinearGradient(z,foot,z,y+r*2.46)
    wash.addColorStop(0,'#260000')
    wash.addColorStop(.319,'#5a0000')
    wash.addColorStop(.54,'#1f0000')
    wash.addColorStop(1,'#050000')
    lights.fillStyle=wash
    lights.fillRect(z-r*.48,foot,r*.96,y-foot)
    for(const p of [ctx,lights]){
      if(p===ctx)p.fillStyle='#34383a'
      p.beginPath()
      p.moveTo(z-r*.541,y)
      p.lineTo(z,y+r*2.52)
      p.lineTo(z+r*.541,y)
      p.fill()
    }
    for(const s of [-1,1]){
      const x=z+s*r*.19
      ctx.fillStyle='#534438'
      ctx.fillRect(x-1.21,y-14.82,2.42,12.68)
      lights.fillStyle='#180000'
      lights.fillRect(x-1.06,y-14.48,2.12,12.28)
      for(const k of [y-14.48,y-7.51]) {
        lights.fillStyle='#b00000'
        lights.fillRect(x-1.24,k,.34,5.39)
        lights.fillRect(x+.91,k,.34,5.39)
      }
    }
  }
  for(const [z,y,r] of [[34,42,9.25],[50,42,9.25],[188,34,8.36]])belfry(z,y,r,21)
  lights.fillStyle='#640000'
  lights.fillRect(37.35,20,9.29,13.02)
  ctx.fillStyle='#bb9672'
  ctx.fillRect(37.35,20,9.29,13.02)
  for(const {z,w,h,ridge,roofColor} of houses){
    ctx.fillStyle='#'+roofColor.toString(16)
    ctx.fillRect(z,h,w,ridge-h)
    lights.fillStyle='#080000'
    lights.fillRect(z,h,w,ridge-h)
  }
  ctx.save()
  ctx.scale(1,-1)
  // Copy only the exposed floors. The unused space above the roofs in the
  // source now stores the bridge passage, striped awnings and gable carvings.
  for(const {z,w,h} of houses) {
    const row=z<split?0:1
    const u=(z-(row?split:first))*8192/range, height=h*256/wallHeight
    ctx.drawImage(front.canvas,u,(row+1)*256-height,w*8192/range,height,z,-h,w,h)
  }
  ctx.restore()
  belfry(bridgeGate.z,bridgeGate.y,bridgeGate.w,0)
  ctx.fillStyle='#2a2019'
  ctx.fillRect(bridgeGate.z-2.74,1.98,5.48,10.76)
  lights.fillStyle='#0b0000'
  lights.fillRect(bridgeGate.z-2.74,1.98,5.48,10.76)
  lights.fillStyle='#e20000'
  lights.fillRect(bridgeGate.z-1.61,17.16,3.22,3.22)
  for(const {z,w,tree} of houses)if(tree) {
    const mid=z+w*.5
    // Planted trees obscure both the glass and the lamps behind them.
    for(const p of [ctx,lights]) {
      p.fillStyle=p===ctx?'#383b23':'#040000'
      p.fillRect(mid-.29,0,.58,8.4)
      p.beginPath()
      p.ellipse(mid,8.82,3.08,3.741,0,0,Math.PI*2)
      p.fill()
    }
  }
  ctx.fillStyle='#534940'
  ctx.fillRect(first,level,range,4.22)
  ctx.fillStyle='#dad1b6'
  ctx.fillRect(first,.29,range,.31)
  for(let z=first;z<last;z+=15) {
    ctx.fillStyle='#918164'
    ctx.fillRect(z-.74,level,1.48,4.76)
    ctx.fillStyle='#272c2a'
    ctx.fillRect(z-.113,1,.226,3.37)
    const spill=lights.createRadialGradient(z,.49,.7,z,.49,4.54)
    spill.addColorStop(0,'#2b0000')
    spill.addColorStop(1,'#20000000')
    lights.fillStyle=spill
    lights.fillRect(z-4.52,level,9.04,4.47)
  }
  for(const {z,hull,cover} of moorings) {
    ctx.fillStyle='#'+hull.toString(16)
    ctx.fillRect(z-3.36,level,6.72,.661)
    ctx.fillStyle='#d2bb9c'
    ctx.fillRect(z-3.36,level+.567,6.72,.116)
    ctx.fillStyle='#'+cover.toString(16)
    ctx.fillRect(z-2.19,level+.657,2.36,.676)
    lights.fillStyle='#010000'
    lights.fillRect(z-3.36,level,6.72,1.23)
  }
  const pixels=ctx.getImageData(0,0,2048,256).data
  const radiance=lights.getImageData(0,0,2048,256).data
  for(let i=0;i<pixels.length;i+=4) {
    pixels[i+3]=pixels[i+3] ? 63+Math.round(.75*radiance[i]) : 0
  }
  const tex=new T.DataTexture(pixels,2048,256,T.RGBAFormat)
  tex.colorSpace=T.SRGBColorSpace
  tex.flipY=true
  tex.magFilter=T.LinearFilter
  tex.minFilter=T.LinearMipmapLinearFilter
  tex.generateMipmaps=true
  tex.needsUpdate=true
  return tex
}

function windowMaterial(front,twilight) {
  const material=new T.MeshLambertMaterial({map:map(front)})
  material.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.fragmentShader='uniform float uTwilight;\n'+shader.fragmentShader.replace(
      '#include <map_fragment>',`
        #include <map_fragment>
        float lamp=1.-diffuseColor.a;
        vec3 hue=mix(vec3(1.,.51,.18),vec3(1.,.76,.46),smoothstep(.57,.84,lamp));
        totalEmissiveRadiance+=hue*pow(lamp,1.38)*uTwilight*1.52;
        diffuseColor.a=1.;
      `)
  }
  return material
}

function roofTile(rand) {
  const tile=paint(256,192)
  for(let i=0;i<24;i++)for(let j=0;j<32;j++){
    tile.fillStyle=rand()<.52?'#f6e8dd':'#fff9f0'
    tile.fillRect(j*8,i*8,8,8)
    tile.fillStyle='#231d1a59'
    tile.fillRect(j*8,i*8,1.78,8)
    tile.fillRect(j*8,i*8,8,1.24)
    tile.fillStyle='#ffffff9d'
    tile.fillRect(j*8+2.36,i*8+2,.78,5.9)
  }
  return map(tile,true)
}

function makeRoofs() {
  const mesh=panels(),tone=new T.Color(),colors=[]
  function slope(paint,a,b,c,d,repeat) {
    mesh.quad(a,b,c,d,0,repeat)
    tone.setHex(paint)
    for(const f of [.731,.849,.996,.879]){
      colors.push(Math.round(255*f*tone.r),Math.round(255*f*tone.g),Math.round(255*f*tone.b))
    }
  }
  function top({z,w,index,h,back,ridge,pitch,roofColor,rearColor},far=false) {
    const x=far?350:frontage
    const tile=far?rearColor:roofColor
    const y=far?back:h,peak=far?pitch:ridge
    const knee=!far&&index%6===2
    const hip=far?Math.min(4.12,.22*w):index%4===1?Math.min(2.47,.15*w):0
    const eave=[x-.42,y,0],join=[x+1.09,y+.72*(peak-y),0]
    const crown=[x+(far?7:4),peak,hip],rear=[x+(far?16.5:9),y,0]
    const point=([px,y,step],side)=>[px,y,z+(side?w-step:step)]
    function face(a,b) {
      slope(tile,point(a,0),point(a,1),point(b,1),point(b,0),w/8)
    }
    if(knee)face(eave,join)
    face(knee?join:eave,crown)
    face(crown,rear)
    for(const s of [0,1]){
      slope(hip?tile:0xbda186,point(eave,s),point(knee?join:crown,s),point(crown,s),point(rear,s),.96)
    }
  }
  function finish(group,rand) {
    const sheet=mesh.finish(group,{vertexColors:true,map:roofTile(rand)},'Riverfront · tiled roofs')
    sheet.geometry.setAttribute('color',new T.Uint8BufferAttribute(colors,3,true))
  }
  return {top,finish}
}

// A narrow row of house fronts with a second layer climbing the distant hill.
export function townhouses(group,parts,rand,twilight) {
  const {box}=parts
  const trees=[],houses=[]
  const facade=panels(),roof=makeRoofs()
  const roofs=[0xb4522b,0x9d3c24,0x55645f,0xbb4e27,0x913023,0xc86138]
  const chimneys=randomLandscape(13447)
  let gate=bridgeGate
  const front=paint(4096,512)
  const lights=paint(2048,256)
  lights.translate(0,256)
  lights.scale(2048/range,-256/75)
  lights.translate(-first,-level)
  const palette=['#d08a66','#a5b5a0','#f1dfbd','#e6b672','#c98268','#eee0cd','#d8b179','#99b0b6','#d5cab2','#ead5c2']
  const stone=0xb69c80, cream=0xe6cfb0, dark=0x3f4444
  const x=frontage
  for(let row=0;row<2;row++) {
    const start=row===0 ? first : split, end=start+range*.5
    const placement={x,u:z=>2*(z-start)/range,v:y=>(1-row)*.5+y/(2*wallHeight)}
    front.save()
    front.translate(0,(row+1)*256)
    front.scale(4096/(range*.5),256/wallHeight)
    front.translate(-start,0)
    for(let z=start;z<end;) {
      const index=houses.length
      const w=end-z<31 ? end-z : 14+rand()*12
      const floors=3+Math.floor(rand()*3)
      const h=floors*3.43+1.34
      const color=palette[Math.floor(rand()*palette.length)]
      const n=Math.max(1,Math.floor(w/2.63))
      const mid=z+w*.5
      const ridge=h+3+rand()*2.2
      const back=17+4.4*Math.cos((mid+49)*.043)+rand()*11
      const tree=index%4!==1&&Math.abs(mid+112)>9
      const roofColor=roofs[index%roofs.length],rearColor=roofs[(index+3)%roofs.length]
      const house={index,z,w,h,color,floors,n,ridge,back,tree,roofColor,rearColor}
      houses.push(house)
      elevation(front,lights,rand,house)
      const {gable,hasGate}=frontageDetails(front,facade,house,placement,gate)
      if(hasGate)gate=null
      const a=2*(z-start)/range,b=2*(z+w-start)/range
      const v0=(1-row)*.5,v1=v0+h/(2*wallHeight)
      facade.quad([x,0,z],[x,0,z+w],[x,h,z+w],[x,h,z],a,b,v0,v1)
      box(cream,x,h-.14,mid,.76,.44,w)
      box(cream,x,3.74,mid,.58,.21,w)
      box(0x87664d,x,h-.48,mid,.36,.25,w)
      box(cream,x,h*.5,z+.1,.44,h,.47)
      box(stone,x+4.48,h*.5,mid,8.29,h,w)
      roof.top(house)
      for(const s of [-1,1]) {
        const u=mid+s*w*(.24+chimneys()*.174)
        const stack=1.08+chimneys()*1.65
        box(stone,x+4,ridge+(stack-.93)/2,u,.744,stack+.93,.86)
        box(cream,x+4,ridge+stack,u,.91,.232,1.02)
        box(dark,x+4,ridge+stack+.29,u,.411,.397,.487)
        const v=mid+s*Math.max(w*(index%3?.184:.313),gable+1.04)
        box(cream,x+.95,h+.917,v,1.7,1.82,1.51)
        box(dark,x+.042,h+1.05,v,.11,.866,.773)
        box(roofColor,x+.79,h+1.881,v,2.1,.195,1.81)
      }
      facade.quad([350,back-h,z],[350,back-h,z+w],[350,back,z+w],[350,back,z],a,b,v0,v1)
      box(0xcebba8,358.3,back/2,mid,16,back,w)
      house.pitch=back+3.46+rand()*3.92
      roof.top(house,true)
      const flue=mid+.26*w*Math.sin(index*4.21),base=back+.551*(house.pitch-back)
      box(0x8f664a,353.67,base+.36,flue,.721,2.41,.88)
      box(0xd9be99,353.67,base+1.57,flue,.836,.214,1.12)
      if(tree)trees.push({x:quay+3.45,z:mid})
      z+=w
    }
    front.restore()
  }
  facade.finish(group,windowMaterial(front,twilight),'Riverfront · apartments and shop windows')
  roof.finish(group,rand)
  return {trees,panorama:reflectedTown(front,houses,lights)}
}
