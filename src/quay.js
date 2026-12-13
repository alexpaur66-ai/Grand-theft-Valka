import * as T from 'three'

// Cross sections of the Vltava used by the masonry, water and moving launch.
export const bank=220.4, quay=308, level=-3.8
export const first=-220, last=350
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
  function quad(a,b,c,d,u0=0,u1=1,v0=0,v1=1,nextV=v0) {
    const i=vertices.length/3
    vertices.push(...a,...b,...c,...d)
    uv.push(u0,v0, u1,nextV, u1,v1, u0,v1)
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
        if(rand()<.68){
          rect('#978167',u-half,top,drape,2*r)
          rect('#a1927f',u+half-drape,top,drape,2*r)
        }
        // The tint remains visible in daylight. Store the lamp level in the
        // unused alpha of the opaque wall, masked later by the mullions.
        if(lit){
          const power=.36+.51*rand()
          p.globalCompositeOperation='destination-out'
          rect('rgba(0,0,0,'+power+')',u-half+.04,top+.027,2*half-.08,2*r-.047)
          p.globalCompositeOperation='source-over'
          lights.fillStyle='rgb('+Math.round(power*254)+' 0 0)'
          lights.fillRect(u-half,-y-r,2*half,2*r)
        }
      }
      rect(wood,u-.051,top,.102,2*r)
      rect(wood,u-half,top+.619,2*half,.092)
      rect(trim,u-.03,top+.075,.036,2*r-.06)
      rect('#d6b484',u-half,top+.614,2*half,.048)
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
      }
    }
  }
  for(let i=0;i<w/.47;i++){
    rect('#4a291b7c',z+i*.47,-h+.216,.255,.251)
    rect(trim,z+i*.47,-h+.154,.228,.201)
  }
}

// The continental shelf of roofs and windows that is visible in the waves.
// Heights are measured from the river level. Alpha contains both coverage
// and a mask for the windows that actually light up on the opposite bank.
function reflectedTown(front,houses,lights) {
  const ctx=paint(2048,256)
  ctx.translate(0,256)
  ctx.scale(2048/range,-256/75)
  ctx.translate(-first,-level)
  for(const {z,w,back,color} of houses) {
    ctx.fillStyle=color
    ctx.fillRect(z,0,w,back)
    ctx.fillStyle='#76472f'
    ctx.fillRect(z,back,w,4.38)
    ctx.fillStyle='#534a42'
    for(let k=0;k<w-2;k+=3.56)ctx.fillRect(z+k+.76,back-10.72,1.41,9.731)
  }
  for(const [z,y,r] of [[-112,26.8,10],[34,42,9.25],[50,42,9.25],[188,34,8.36]]){
    ctx.fillStyle='#b89d7d'
    ctx.fillRect(z-r*.475,0,r*.95,y)
    ctx.fillStyle='#2e3031'
    ctx.beginPath()
    ctx.moveTo(z-r*.541,y)
    ctx.lineTo(z,y+r*2.56)
    ctx.lineTo(z+r*.541,y)
    ctx.fill()
    for(const s of [-1,1])ctx.fillRect(z+s*2-.82,y-9.17,1.31,7.63)
  }
  for(const {z,w,h,ridge,tree} of houses){
    ctx.fillStyle='#a35636'
    ctx.fillRect(z,h,w,ridge-h)
    if(tree){
      ctx.fillStyle='#4b552f'
      ctx.fillRect(z+w*.5-3.24,2.1,6.43,7.471)
    }
  }
  ctx.save()
  ctx.scale(1,-1)
  for(let i=0;i<2;i++)ctx.drawImage(front.canvas,0,i*256,4096,256,first+i*range*.5,-wallHeight,range*.5,wallHeight)
  ctx.restore()
  ctx.fillStyle='#534940'
  ctx.fillRect(first,level,range,4.22)
  ctx.fillStyle='#dad1b6'
  ctx.fillRect(first,.29,range,.31)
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
    tile.fillStyle=rand()<.52?'#ffe9dc':'#fff9e6'
    tile.fillRect(j*8,i*8,8,8)
    tile.fillStyle='#4b2c293a'
    tile.fillRect(j*8,i*8,2,8)
    tile.fillRect(j*8,i*8,8,1)
  }
  return map(tile,true)
}

// A narrow row of house fronts with a second layer climbing the distant hill.
export function townhouses(group,parts,rand,twilight) {
  const {box}=parts
  const trees=[],houses=[]
  const facade=panels(),roof=panels()
  const front=paint(4096,512)
  const lights=paint(2048,256)
  lights.translate(0,256)
  lights.scale(2048/range,-256/75)
  lights.translate(-first,-level)
  const palette=['#d3a282','#c4c49e','#efdbb8','#e6bd77','#d59979','#eee0cd','#d8b179','#b3bab9','#d5cab2','#ead5c2']
  const stone=0xb69c80, cream=0xe6cfb0, dark=0x3f4444
  const x=frontage
  for(let row=0;row<2;row++) {
    const start=row===0 ? first : split, end=start+range*.5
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
      const house={index,z,w,h,color,floors,n,ridge,back,tree}
      houses.push(house)
      elevation(front,lights,rand,house)
      const a=2*(z-start)/range,b=2*(z+w-start)/range
      const v0=(1-row)*.5,v1=v0+h/(2*wallHeight)
      facade.quad([x,0,z],[x,0,z+w],[x,h,z+w],[x,h,z],a,b,v0,v1)
      box(cream,x,h-.14,mid,.76,.44,w)
      box(cream,x,3.74,mid,.58,.21,w)
      box(0x87664d,x,h-.48,mid,.36,.25,w)
      if(index%3)box(index%2?0x85352c:0x33564c,x-.583,3.16,mid,1.74,.242,w*.77,0,0,.3)
      box(cream,x,h*.5,z+.1,.44,h,.47)
      box(stone,x+4.48,h*.5,mid,8.29,h,w)
      roof.quad([x-.42,h,z],[x-.42,h,z+w],[x+4,ridge,z+w],[x+4,ridge,z],0,w/8)
      roof.quad([x+4,ridge,z],[x+4,ridge,z+w],[x+9,h,z+w],[x+9,h,z],0,w/8)
      if(index%3===0) {
        const g=3.15,y=h+2.189
        box(cream,x-.104,h+.928,mid,.366,1.91,g*2)
        box(stone,x-.312,h+.862,mid,.184,1.436,g*1.854)
        box(dark,x-.443,h+.922,mid,.131,1.132,1.442)
        for(const s of [-1,1]) {
          box(cream,x-.19,y,mid+1.619*s,.74,.43,3.61,s*.387)
          box(0x8c4a32,x+.396,y+.187,mid+1.634*s,1.87,.142,3.83,s*.387)
        }
      }
      for(const s of [-1,1]) {
        const u=mid+s*w*.343
        box(stone,x+4,ridge+.66,u,.744,2.66,.86)
        box(cream,x+4,ridge+2.056,u,.91,.232,1.02)
        const v=mid+s*w*(index%3?.186:.312)
        box(cream,x+.95,h+.917,v,1.7,1.82,1.51)
        box(dark,x+.042,h+1.05,v,.11,.866,.773)
        box(0x743627,x+.79,h+1.881,v,2.1,.195,1.81)
      }
      facade.quad([350,back-h,z],[350,back-h,z+w],[350,back,z+w],[350,back,z],a,b,v0,v1)
      box(0xcebba8,358.3,back/2,mid,16,back,w)
      const pitch=back+3.46+rand()*3.92
      roof.quad([349.74,back,z],[349.74,back,z+w],[357,pitch,z+w],[357,pitch,z],0,w/8)
      box(0x9e5337,361.6,back+1.05,mid,9.24,2.31,w)
      box(0x64473b,353.43,back+1.84,mid,.66,4.52,.88)
      box(0xbd6337,359.51,(pitch+back)/2,mid,5.08,pitch-back,w-.21)
      if(tree)trees.push({x:quay+3.45,z:mid})
      z+=w
    }
    front.restore()
  }
  facade.finish(group,windowMaterial(front,twilight),'Riverfront · apartments and shop windows')
  roof.finish(group,{color:0xb74c2d,map:roofTile(rand)},'Riverfront · tiled roofs')
  return {trees,panorama:reflectedTown(front,houses,lights)}
}
