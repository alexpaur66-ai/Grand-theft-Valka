import * as THREE from 'three'
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js'

// Hand-drawn signmaker's capitals, on a 100-unit cap height.
function signGeometry() {
  const outlines={
    F:['M4 0 L4 4 L14 7 L14 93 L4 96 L4 100 L79 100 L81 78 L77 78 L70 92 L32 93 L32 55 L60 55 L64 65 L68 65 L68 38 L64 38 L60 48 L32 48 L32 7 L44 4 L44 0'],
    O:['M50 102 C114 102 114 -2 50 -2 C-14 -2 -14 102 50 102',
       'M50 95 C14 95 14 5 50 5 C86 5 86 95 50 95'],
    T:['M27 0 L27 4 L40 7 L40 93 L13 93 L5 76 L1 76 L3 100 L95 100 L97 76 L93 76 L85 93 L58 93 L58 7 L71 4 L71 0'],
    G:['M93 70 L88 70 C78 106 23 105 23 51 C23 15 42 -3 73 10 L73 41 L61 44 L61 48 L99 48 L99 44 L91 41 L91 8 C51 -14 3 -1 3 49 C3 93 47 112 92 96'],
    R:['M4 0 L4 4 L14 7 L14 93 L4 96 L4 100 L50 100 C95 100 95 59 59 50 L86 7 L96 4 L96 0 L68 0 L41 47 L32 47 L32 7 L43 4 L43 0',
       'M32 54 L41 54 C70 54 70 93 41 93 L32 93'],
    A:['M1 0 L1 4 L10 7 L48 102 L54 102 L92 7 L101 4 L101 0 L61 0 L61 4 L72 7 L62 32 L29 32 L20 7 L30 4 L30 0',
       'M32 40 L59 40 L45 76'],
    I:['M1 0 L1 4 L13 7 L13 93 L1 96 L1 100 L43 100 L43 96 L31 93 L31 7 L43 4 L43 0'],
    E:['M4 0 L4 4 L14 7 L14 93 L4 96 L4 100 L79 100 L81 78 L77 78 L70 92 L32 93 L32 55 L60 55 L64 65 L68 65 L68 38 L64 38 L60 48 L32 48 L32 7 L72 8 L81 25 L85 25 L82 0']
  }
  let pen=0
  const letters=[...'FOTOGRAFIE'].map(ch=>{
    const shape=new THREE.Shape()
    outlines[ch].forEach((data,i)=>{
      const path=i===0?shape:new THREE.Path()
      if(i) shape.holes.push(path)
      for (const token of data.match(/[MLC][^MLC]+/g)){
        const args=token.slice(1).trim().split(' ').map(Number)
        const method={M:'moveTo',L:'lineTo',C:'bezierCurveTo'}[token[0]]
        for(let k=0;k<args.length;k+=2) args[k]+=pen
        path[method](...args)
      }
      path.closePath()
    })
    pen+=({I:46,E:86,F:82}[ch]??99)+28
    return shape
  })
  return new THREE.ExtrudeGeometry(letters,{
    steps:1,depth:8,curveSegments:9,bevelSegments:2,bevelSize:1.15,bevelThickness:1.8
  }).center()
}

// Cornice-to-cornice rows. The centre of each storefront is its accessible door.
// The last fields are a palette index, number of residential floors and a shop name.
const rows = [
  [-65, [-52, 4, 3], [-39, 2, 4, 'ANTIKVARIÁT'], [-26, 5, 3], [-15, 0, 3, 'PEKAŘSTVÍ'],
    [-3, 3, 4], [10, 1, 3], [22, 4, 3, 'FOTOGRAFIE'], [36, 0, 4, 'VINÁRNA'], [49, 2, 3], [65, 5, 4]],
  [-65, [-54, 2, 3], [-42, 3, 4], [-30, 0, 3, 'KAVÁRNA'], [-16, 5, 3], [-4, 1, 4, 'LÉKÁRNA'],
    [11, 4, 3], [24, 2, 4, 'KNIHY'], [37, 3, 3, 'CUKRÁRNA'], [52, 5, 4], [65, 1, 3, 'HOTEL']],
]
const paints = [
  ['#efcb8e', '#f9e6c6', '#a96f43', '#355251'],
  ['#e6a58e', '#ffebce', '#a65b42', '#304737'],
  ['#eeddbf', '#fff4da', '#ac9371', '#642522'],
  ['#afc4af', '#faf0d6', '#768b7c', '#20514d'],
  ['#e6ac72', '#ffedce', '#a35f42', '#472920'],
  ['#eacdc6', '#fbedda', '#aa7b70', '#3b4651'],
]
const iron = '#312d2a'
const gold = '#e9bb71'
const glass = '#25363e'
const slate = '#5c5851'
const stone = '#a4907d'
const dark = '#573f32'

function canvas(w, h) {
  const c = document.createElement('canvas')
  c.width = w
  c.height = h
  return c.getContext('2d')
}

function texture(ctx) {
  const map = new THREE.CanvasTexture(ctx.canvas)
  map.colorSpace = THREE.SRGBColorSpace
  map.anisotropy = 8
  return map
}

// Geometry uses local +Z out to the street, +X to the right as seen from outside.
// Only the deep relief is geometry. Finer joinery and plaster stains go in the
// wall maps, so even the entire row remains inexpensive at street level.
export function buildFacades(scene) {
  let seed = 12031
  const night={value:0}
  // Use one shader variant for the painted street, the small signs and the
  // two recessed displays. Read the existing paint once, including in puddles.
  function illuminate(material,display){
    material.customProgramCacheKey=()=>'townhouse-light'
    material.onBeforeCompile=shader=>{
      shader.uniforms.streetNight=night
      shader.uniforms.display={value:display}
      shader.fragmentShader=`
        uniform float streetNight;
        uniform float display;
      `+shader.fragmentShader.replace('#include <emissivemap_fragment>',`
        #include <emissivemap_fragment>
        if(streetNight>0.){
          float pane=clamp(2.16*(1.-diffuseColor.a),0.,1.);
          float light=dot(diffuseColor.rgb,vec3(.62,.32,.06));
          vec3 amber=vec3(1.,.51,.207)*(.099+1.91*light);
          vec3 shelf=diffuseColor.rgb*vec3(1.47,1.12,.8);
          totalEmissiveRadiance+=streetNight*(pane*(amber+shelf*.76)+display*shelf);
        }
      `)
    }
  }
  function rand() {
    seed = Math.imul(1664525, seed) + 1013904223 >>> 0
    return seed / 4294967296
  }
  const group = new THREE.Group()
  group.name = 'Malá Strana – townhouses'
  scene.add(group)
  const cube = new THREE.BoxGeometry()
  const cylinder = new THREE.CylinderGeometry(1,1,1,16)
  const turned = new THREE.MeshLambertMaterial()
  const luminous = new THREE.MeshBasicMaterial()
  const plane = new THREE.PlaneGeometry()
  const photoLetters=signGeometry()
  const batches = new Map()
  function radial(stops, blending=THREE.NormalBlending) {
    const c=canvas(128,128)
    const g=c.createRadialGradient(64,64,0,64,64,64)
    for (const [t,color] of stops) g.addColorStop(t,color)
    c.fillStyle=g
    c.fillRect(0,0,128,128)
    return new THREE.MeshBasicMaterial({
      map:texture(c), transparent:true, depthWrite:false, blending
    })
  }
  const lampHalo=radial([[0,'#fffadaec'],[.16,'#ffe19683'],[.46,'#ffb05036'],[1,'#ff943400']],THREE.AdditiveBlending)
  const contact=radial([[0,'#0f0604ff'],[.43,'#130905eb'],[.72,'#19090499'],[1,'#200b0000']])
  const bevel=new RoundedBoxGeometry(1,1,1,1,.078)
  const bead=new THREE.SphereGeometry(1,12,8)
  const lampShade=new THREE.LatheGeometry([
    [.024,.162],[.062,.137],[.076,.077],[.16,.024],[.196,0],
    [.205,-.015],[.192,-.027],[.145,-.028],[.055,-.002],[0,-.002]
  ].map(p=>new THREE.Vector2(...p)),16)
  const finishes=new Map()
  function finish(geo,kind) {
    const key=geo.id+kind
    if(!finishes.has(key)) {
      const mat=new THREE.MeshLambertMaterial()
      mat.userData.finish=kind
      finishes.set(key,mat)
    }
    return finishes.get(key)
  }
  const reflection = new THREE.ShaderMaterial({
    transparent:true, depthWrite:false,
    uniforms:{opposite:{value:null},night},
    vertexShader:`
      varying vec3 point;
      void main(){
        vec4 p=modelMatrix*vec4(position,1.);
        point=p.xyz;
        gl_Position=projectionMatrix*viewMatrix*p;
      }`,
    fragmentShader:`
      uniform sampler2D opposite;
      uniform float night;
      varying vec3 point;
      void main(){
        vec3 ray=normalize(point-cameraPosition);
        float angle=max(.02,abs(ray.x));
        vec2 wall=point.zy+ray.zy*(16.8/angle);
        vec3 reflected=texture2D(opposite,vec2(wall.x/14.,clamp(wall.y/16.,.01,.99))).rgb;
        reflected=mix(reflected,vec3(.62,.85,1.),smoothstep(15.,17.,wall.y));
        reflected=mix(vec3(.055,.058,.068),reflected,smoothstep(.15,.55,wall.y));
        reflected*=mix(vec3(1.),vec3(.11,.18,.32),night*night);
        gl_FragColor=vec4(reflected*vec3(.75,.86,1.)+.022,.16+.55*pow(1.-angle,3.));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  // Keep the dense trim geometry in short blocks. Frustum culling can then
  // discard the houses behind a pedestrian or across from a shop close-up.
  const trimBlocks = Array.from({length: 10}, () => new THREE.MeshLambertMaterial())
  const awning = new THREE.MeshLambertMaterial({side: THREE.DoubleSide})
  const roof = canvas(512, 512)
  for (let j = 0; j < 32; j++) {
    for (let i = 0; i < 32; i++) {
      const col = 105 + rand() * 38
      const grd = roof.createLinearGradient(i * 16, 0, i * 16 + 16, 0)
      grd.addColorStop(0, '#632f23')
      grd.addColorStop(.42, 'rgb(' + (col + 70) + ',' + (col - 25) + ',' + (col - 57) + ')')
      grd.addColorStop(1, '#914a36')
      roof.fillStyle = grd
      roof.fillRect(i * 16, j * 16, 16, 16)
      roof.fillStyle = '#44140677'
      roof.fillRect(i * 16, j * 16 + 14, 16, 2)
    }
  }
  const tile = new THREE.MeshLambertMaterial({ map: texture(roof) })
  tile.map.wrapS = THREE.RepeatWrapping
  tile.map.repeat.x = 2

  const grain = canvas(512, 512)
  const noise = grain.createImageData(512, 512)
  for (let i = 0; i < noise.data.length; i += 4) {
    const value = rand() * 110 + 96
    noise.data[i] = noise.data[i+1] = noise.data[i+2] = value
    noise.data[i+3] = 255
  }
  grain.putImageData(noise, 0, 0)
  for (let i = 0; i < 1000; i++) {
    grain.fillStyle = rand() > .5 ? '#27181113' : '#f9dfb913'
    grain.fillRect(rand()*512, rand()*512, rand()*12, rand()*60)
  }

  // One scratch canvas for all the night-time shop displays. Silhouettes
  // interrupt the glow behind the glass without painting over the day scene.
  const displayMask=canvas(320,192)
  function displayLight(shop,amount){
    const p=displayMask
    p.clearRect(0,0,320,192)
    const glow=p.createLinearGradient(0,0,0,192)
    for (const [t,factor] of [[0,.26],[.4,.74],[.7,1],[1,.44]])
      glow.addColorStop(t,'rgba(0,0,0,'+amount*factor+')')
    p.fillStyle=glow
    p.fillRect(0,0,320,192)
    p.save()
    p.globalCompositeOperation='destination-out'
    p.fillStyle='#0009'
    for(const x of [6,228]){
      for(const y of [42,75,108]){
        p.fillRect(x,y,86,3)
        const books=shop==='KNIHY'||shop==='ANTIKVARIÁT'
        const pastry=shop==='PEKAŘSTVÍ'||shop==='CUKRÁRNA'
        const count=books?14:pastry?4:8
        const slot=81/count
        for(let i=0;i<count;i++){
          const xx=x+2+i*slot
          const h=13+Math.sin(4*i+2*x+y)*3.2
          if(pastry){
            p.beginPath()
            p.ellipse(xx+slot/2,y+7,slot*.42,h*.32,0,0,Math.PI*2)
            p.fill()
          }else{
            const height=books?h*1.41:h
            p.fillRect(xx,y+3,slot-2,height)
            if(!books)p.fillRect(xx+slot*.23,y+3+height,slot*.32,5.5)
          }
        }
      }
      p.fillRect(x,36,2,111)
      p.fillRect(x+84,36,2,111)
    }
    // The pendant shades leave pools of light just below them.
    p.fillStyle='#000c'
    for(const x of [53,266]){
      p.fillRect(x-1,141,2,52)
      p.beginPath()
      p.moveTo(x-17,140)
      p.lineTo(x-5,153)
      p.lineTo(x+5,153)
      p.lineTo(x+17,140)
      p.fill()
    }
    p.restore()
    return p.canvas
  }

  function house(side, mid, width, palette, count, shop) {
    const photo = shop === 'FOTOGRAFIE'
    const cafe = shop === 'KAVÁRNA' || shop === 'CUKRÁRNA'
    const detailed = photo || shop === 'KAVÁRNA'
    const plain = trimBlocks[(side === 1 ? 5 : 0) + Math.floor((mid+65)/26)]
    const [paint, trim, accent, timber] = paints[palette]
    const openings=[]
    const base = 4.8
    const storey = 3.28 + .36 * rand()
    const height = base + count * storey + .4
    const half = width / 2
    const n = Math.round((width - .5) / 2.92)
    const bay = (width - .52) / n
    const orientation = -side * Math.PI / 2
    const local = new THREE.Matrix4().makeRotationY(orientation)
    local.setPosition(side * 8.4, 0, mid)
    const item = new THREE.Object3D()
    function shape(geo, mat, color, x,y,z, w,h,d, rx=0, ry=0, rz=0) {
      item.position.set(x,y,z)
      item.scale.set(w,h,d)
      item.rotation.set(rx,ry,rz,'XYZ')
      item.updateMatrix()
      if (!batches.has(mat)) batches.set(mat, {geo, parts: []})
      batches.get(mat).parts.push([new THREE.Matrix4().multiplyMatrices(local, item.matrix), new THREE.Color(color)])
    }
    function box(color, x,y,z, w,h,d, rz=0) {
      let mat=plain
      if(photo && y<4.6){
        const kind = color===stone||color===slate?'stone':color===iron?'metal':
          [gold,'#cca76e','#ccad70','#b99461','#b48b52','#bda26a','#9c6834','#d7af69'].includes(color)?'brass':'wood'
        mat=finish(cube,kind)
      }
      shape(cube, mat, color, x,y,z, w,h,d, 0,0,rz)
    }
    function round(color,x,y,z,r,h) {
      shape(cylinder,photo?finish(cylinder,'brass'):turned,color,x,y,z,r,h,r)
    }
    function detail(geo,kind,color,x,y,z,w,h,d,rx=0,ry=0,rz=0){
      shape(geo,finish(geo,kind),color,x,y,z,w,h,d,rx,ry,rz)
    }
    function panel(ctx, x,y,z, w,h, ry=0,display=.56) {
      const mesh = new THREE.Mesh(plane, new THREE.MeshLambertMaterial({map: texture(ctx)}))
      if(display!==null)illuminate(mesh.material,display)
      mesh.scale.set(w,h,1)
      mesh.rotation.y = ry
      mesh.position.set(x,y,z)
      mesh.applyMatrix4(local)
      mesh.receiveShadow = true
      group.add(mesh)
      return mesh
    }
    function glazing(x,y,w,h) {
      const mesh = new THREE.Mesh(plane, reflection)
      mesh.position.set(x,y,.031)
      mesh.scale.set(w,h,1)
      mesh.applyMatrix4(local)
      group.add(mesh)
    }
    const pixels = detailed ? 136 : shop ? 72 : 56
    const ctx = canvas(Math.round(width * pixels), Math.round(height * pixels))
    const evening=[]
    ctx.translate(ctx.canvas.width/2, ctx.canvas.height)
    ctx.scale(ctx.canvas.width/width, -ctx.canvas.height/height)
    function rect(color,x,y,w,h) {
      ctx.fillStyle = color
      ctx.fillRect(x,y,w,h)
    }
    function gradient(x,y,w,h,top,bottom,across=false) {
      const g = ctx.createLinearGradient(x,y,across ? x + w : x, across ? y : y+h)
      g.addColorStop(0,bottom)
      g.addColorStop(1,top)
      rect(g,x,y,w,h)
    }
    function lettering(color, text, x,y,size,maxWidth,font='Georgia') {
      ctx.save()
      ctx.translate(x,y)
      ctx.scale(.01,-.01)
      ctx.fillStyle = color
      ctx.font = 'bold ' + Math.round(size*100) + 'px ' + font + ', serif'
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(text,0,0,maxWidth*100)
      ctx.restore()
    }
    function shade(x,y,w,h) {
      gradient(x,y-h,w,h,'#26110463','#26110400')
    }
    function masonry(x,y,w,h) {
      rect('#39271877', x,y,w,h)
      rect(trim,x+.01,y+.024,w-.02,h-.035)
      gradient(x+.01,y+.024,w-.02,h-.035,'#886e5244','#886e5200')
    }
    function pane(x, y, w, h, light, shopfront=false) {
      // Separate from the building generator so lighting never changes the
      // cornices, architecture or tenants on a street.
      const sample=Math.sin(x*147.74+y*89.14+mid*33.345+side*2.7)*4561
      const occupied=sample-Math.floor(sample)
      if(light || occupied<.21) {
        const strength=shopfront ? .387 : light ? .26+occupied*.19 : .28+occupied*.84
        evening.push([x+.043,y+.045,w-.086,h-.09,strength,shopfront&&w>2])
      }
      rect(iron,x,y,w,h)
      const reflection = ctx.createLinearGradient(x,y,x+w*.25,y+h)
      const shades = light ? (shopfront ? [
        ['#31261d','#885840','#ffca84','#745946'],
        ['#342225','#a0573d','#ebb376','#837060'],
        ['#2a2523','#684131','#f5ab5f','#817976'],
      ][palette%3] : ['#5b3325','#e39756','#ffd391','#ad6c47']) :
        (rand() > .45 ? ['#28262a','#403d3a','#7f8989','#bfc9cb'] : ['#1f2125','#3b3638','#465964','#91a3ac'])
      shades.forEach((s,i) => reflection.addColorStop([0,.44,.77,1][i],s))
      rect(reflection,x+.04,y+.04,w-.08,h-.08)
      // Reflected row across the street
      for (let k=0;k<4;k++) {
        const wy = y+h*(.48+k*.063)
        rect('#1f161733',x+w*k/4+.034, y+.05, w/4-.068,wy-y-.05)
        rect('#ffe1b23b',x+w*k/4+.034,wy,w/4-.068,.024)
      }
      if (!shopfront && rand() > .24) {
        const length = h*(.25+.68*rand())
        for (const dir of [-1,1]) {
          for (let i=0;i<9;i++) {
            const offset = w*(.061+i*.029)
            rect(i%2 === 0 ? '#f5ead77c' : '#fdfbf333',x+(dir===1 ? offset : w-offset-.035),y+h-length,.04,length-.04)
          }
        }
        rect('#fff7ed55',x+.04,y+h-.23,w-.08,.16)
      }
      if (light && shopfront) {
        rect('#47352e',x+w/2-.012,y+h*.67,.024,h*.31)
        const glow = ctx.createRadialGradient(x+w/2,y+h*.65,0,x+w/2,y+h*.65,.46)
        glow.addColorStop(0,'#fffae7')
        glow.addColorStop(.21,'#ffd182')
        glow.addColorStop(1,'#ff952600')
        rect(glow,x+w/2-.46,y+h*.65-.46,.92,.92)
        rect('#fff1bc',x+w/2-.14,y+h*.65,.28,.08)
      }
      shade(x,y+h,w,.24)
      gradient(x,y,.135,h,'#1b140c00','#1b140c77',true)
    }

    // Shell, rusticated piers, water stains and plaster wear
    box(paint,0,height/2,detailed ? -6.52 : -6.02,width,height,detailed ? 11 : 12)
    rect(paint,-half,0,width,height)
    for (let j=0;j<12;j++) {
      let x = -half
      while (x < half) {
        const w = Math.min(half-x,1.08+rand()*.63)
        masonry(x,j*.4,w,.4)
        x += w
      }
    }
    for (let i=0;i<350;i++) {
      gradient(rand()*width-half,rand()*height,rand()*.2+.01,rand()*3,'#57412d15','#421f0900')
    }
    for (const dir of [-1,1]) {
      const x = dir*(half-.19)
      gradient(x-.28,0,.56,height,dir===-1?'#5e3a1a00':'#35241058',dir===-1?'#35241058':'#5e3a1a00',true)
      for (let j=0;j<Math.floor((height-base)/.46);j++) {
        const w = j%2 === 0 ? .51 : .35
        box(trim,dir*(half-w/2),base+.22+j*.46,.033,w,.439,.09)
      }
      box(accent, x,2.4,.03,.28,4.8,.12)
    }
    for (const [y, color, h,d] of [
      [base-.23, accent,.18,.12], [base-.09,trim,.12,.19], [base+.05,trim,.17,.27],
      [height-.53,accent,.19,.15], [height-.415,trim,.09,.17],
      [height-.21,trim,.17,.32], [height-.065,trim,.15,.44], [height+.035,slate,.085,.48]
    ]) box(color,0,y,d/2,width,h,d)
    shade(-half,base,width,.55)
    shade(-half,height-.2,width,1)
    for (let x=.12-half;x<half-.08;x+=.32) box(trim,x,height-.36,.19,.15,.2,.17)

    const frames = palette%2 ? '#f6e5c7' : '#695140'
    const balcony = rand() > .22
    const pediment = palette === 2 || palette === 4 || palette === 5
    for (let j=0;j<count;j++) {
      const floor = base+j*storey
      if (palette%2 || j===0) {
        box(trim,0,floor+.49,.057,width,.107,.115)
        shade(-half,floor+.47,width,.22)
      }
      for (let i=0;i<n;i++) {
        const x = (i-(n-1)/2)*bay
        const hasBalcony = balcony && j===0 && Math.abs(x) < bay*.7
        const y = floor+(hasBalcony ? .21 : .65)
        const w = 1.33
        const top = floor+storey-.68
        const h = top-y
        const left = x-w/2
        rect(accent,left-.18,y-.10,w+.36,h+.31)
        pane(left,y,w,h,rand() < .19)
        for (const dir of [-1,1]) {
          box(trim,x+dir*(w/2+.088),y+h/2,.055,.16,h+.10,.115)
          box(frames,x+dir*(w/2-.035),y+h/2,.022,.07,h,.052)
        }
        if (!hasBalcony && (7*i+11*j+mid*2)%9===0) {
          // A few window boxes break up the long rows of cream stone sills.
          box('#aa5a38',x,y+.10,.226,1.14,.20,.267)
          box('#783825',x,y+.19,.226,1.17,.052,.29)
          for (let k=0;k<8;k++) {
            const fx=x-.48+.137*k
            const sy=Math.sin(mid+x+k*31)
            box(k%2 ? '#486133' : '#55753e',fx,y+.24+sy*.063,.264,.17,.178,.23,sy)
            box(k%3 ? '#c5342b' : '#fb705c',fx,y+.32+sy*.063,.354,.112,.127,.137,sy)
          }
        }
        box(frames,x,y+h/2,.031,.064,h,.065)
        box(frames,x,top-.62,.036,w,.079,.075)
        box(frames,x,y+h*.37,.03,w,.042,.065)
        box(trim,x,y-.06,.125,w+.55,.14,.27)
        box(trim,x,top+.06,.11,w+.47,.14,.24)
        shade(left-.21,y-.13,w+.42,.37)
        shade(left-.24,top+.08,w+.48,.26)
        if (j===0 && pediment) {
          for (const dir of [-1,1])
            box(trim,x+dir*.445,top+.29,.134,.99,.123,.27,-dir*.31)
        } else {
          box(trim,x,top+.17,.133,w+.58,.087,.27)
          box(trim,x,top+.21,.121,.24,.25,.25)
        }
        if (hasBalcony) {
          box(stone,x,y-.17,.45,2.32,.20,1.04)
          box(iron,x,y+.83,.95,2.26,.072,.062)
          for (let m=-7;m<=7;m++) {
            box(iron,x+m*.156,y+.38,.95,.032,.91,.032)
            box(iron,x+m*.156,y+.4,.95,.068,.14,.068)
          }
          for (const dir of [-1,1]) {
            box(iron,x+dir*1.1,y+.83,.48,.05,.066,.96)
            for (let m=1;m<=6;m++) box(iron,x+dir*1.1,y+.38,m*.155,.035,.94,.035)
            box(trim,x+dir*.84,y-.37,.32,.19,.27,.68)
          }
        }
      }
    }
    // Contact shadows, edge wear and exposed grain on old varnished timber.
    function wood(x,y,w,h) {
      const state=seed
      seed += Math.round((x+y)*4000)
      for (let i=0;i<320*w*h;i++) {
        const px=x+rand()*w
        const py=y+rand()*h
        rect(rand()<.5?'#edb98117':'#1c100e2c',px,py,Math.min(x+w-px,.5*rand()),.003+rand()*.009)
      }
      shade(x,y+h,w,.113)
      for (let k=0;k<65*w;k++){
        rect(rand()<.5?'#eabb7042':'#160c0960',x+rand()*w,y+rand()*.037,rand()*.063,.011)
      }
      seed=state
    }

    // Each print is a miniature in ink and sepia, with its own horizon,
    // river, masonry and spires. Draw it into a separate card for parallax.
    function photograph(index) {
      const art=canvas(200,254)
      art.fillStyle='#ffedd0'
      art.fillRect(0,0,200,254)
      art.save()
      art.beginPath()
      art.rect(11,11,178,204)
      art.clip()
      const sky=art.createLinearGradient(0,0,0,218)
      sky.addColorStop(0,['#443633','#717476','#a1886b'][index%3])
      sky.addColorStop(.63,'#fff1c8')
      sky.addColorStop(.77,'#746354')
      sky.addColorStop(1,'#c7a688')
      art.fillStyle=sky
      art.fillRect(11,11,178,204)
      function arch(color,x,y,r) {
        art.fillStyle=color
        art.beginPath()
        art.arc(x,y,r,0,Math.PI*2)
        art.fill()
      }
      arch('#fff8d4',40+rand()*116,38+rand()*48,13)
      for (let j=0;j<20;j++) {
        art.fillStyle='#ffdebb24'
        art.fillRect(rand()*180,rand()*130,rand()*66,rand()*6)
      }
      for (let j=0;j<2;j++) {
        const tone=j?'#342924':'#796a59'
        for(let i=0;i<14;i++){
          const x=i*15
          const y=95+rand()*30+j*16
          art.fillStyle=tone
          art.fillRect(x,y,15,164-y)
          if ((i+index)%7===0 || j===1 && i===index+2){
            const r=rand()*37+13
            art.fillRect(x,y-r,14,r)
            art.beginPath()
            art.moveTo(x-3,y-r)
            art.lineTo(x+7,y-r-33)
            art.lineTo(x+17,y-r)
            art.fill()
            art.fillRect(x+6,y-r-39,2,14)
            arch('#ffdfa8',x+7,y-r+8,3)
          }
          art.fillStyle='#ddbe8e'
          for(let m=0;m<3;m++) art.fillRect(x+2+4*m,y+6,2,5)
        }
      }
      for(let j=0;j<98;j++){
        art.fillStyle=rand()<.52?'#31232255':'#f0d7b279'
        art.fillRect(rand()*200,164+rand()*55,rand()*24+3,rand()*3)
      }
      if (index%2===0) {
        art.fillStyle='#241f21'
        for(let i=0;i<6;i++) {
          art.fillRect(36*i-3,161,9,37)
          art.beginPath()
          art.arc(36*i+19,190,17,Math.PI,0)
          art.lineTo(36*i+36,161)
          art.lineTo(36*i,161)
          art.fill()
        }
      }
      art.restore()
      art.fillStyle='#49372b'
      art.font='italic 16px Georgia, serif'
      art.fillText('Praha    /    č. 0'+(index+1),28,239)
      return art
    }

    // The cameras use metre coordinates relative to the shelf, with the
    // stance of each item rotated about its own centre rather than the case.
    function vintageCamera(col,index) {
      const twin=index===2||index===4
      const scale=[1,.72,.95,.9,.81,1.04][index]
      const yaw=[.23,-.07,-.32,.27,.12,-.22][index]
      const silver=['#e4d7b6','#b9bec2','#99866a','#d3c4a4','#c6bda8','#827059'][index]
      const hide=twin?'#272022':['#2a2520','#743c25','#31251d'][index%3]
      const height=twin ? .392 : .268
      const width=twin ? .271 : .422
      function part(geo,kind,color,x,y,z,w,h,d,pitch=0,roll=0) {
        const px=col+(Math.cos(yaw)*x+Math.sin(yaw)*z)*scale
        const pz=-.35+(Math.cos(yaw)*z-Math.sin(yaw)*x)*scale
        item.rotation.set(pitch,0,roll,'YXZ')
        item.rotation.y=yaw
        const a=item.rotation.clone().reorder('XYZ')
        detail(geo,kind,color,px,.925+y*scale,pz,w*scale,h*scale,d*scale,a.x,a.y,a.z)
      }
      const lens=(y,r)=>{
        const rings=[
          [1,.115,'#242328'],[.93,.137,silver],[.9,.155,'#251c18'],[.96,.171,'#161417'],
          [.91,.19,'#403a33'],[.9,.207,'#201e20'],[.86,.221,silver],[.79,.233,'#101119'],
          [.57,.237,'#45556a'],[.48,.24,'#0e1114']
        ]
        rings.forEach(([k,z,c],i)=>part(cylinder,'metal',c,0,y,z,r*k,i>6 ? .014 : .026,r*k,Math.PI/2))
        for(let i=0;i<23;i++){
          const a=.5+i*.169
          part(cube,'brass','#cba979',Math.sin(a)*r*.693,y+Math.cos(a)*r*.693,.242,.003,i%4 ? .005 : .012,.003,0,-a)
        }
        part(bead,'metal','#d5dfe6',-.022,y+.023,.249,.013,.007,.002,0,.68)
      }
      part(bevel,'metal',hide,0,height/2,0,width,height,.216)
      part(bevel,'metal',silver,0,.014,0,width+.009,.024,.22)
      part(bevel,'metal',silver,0,height-.032,0,width+.006,.064,.223)
      part(cube,'metal','#3a2a19',0,height-.014,0,width+.009,.003,.226)
      part(cube,'metal','#231c16',0,height-.065,0,width,.009,.221)
      for (const dir of [-1,1]) {
        part(cylinder,'metal',silver,dir*width*.346,height+.019,0,.042,.037,.042)
        part(cylinder,'metal','#251e18',dir*width*.346,height+.04,0,.033,.007,.033)
        part(cylinder,'brass',silver,dir*width*.346,height+.044,0,.026,.004,.026)
        part(cylinder,'metal','#28221f',dir*width*.398,height-.033,.114,.013,.011,.013,Math.PI/2)
        part(bead,'brass','#bb9451',dir*width*.511,height-.071,0,.017,.024,.013)
      }
      if (twin) {
        lens(.103,.087)
        lens(.272,.078)
        part(bevel,'metal','#231e1a',0,height+.027,.014,.165,.046,.183)
      } else {
        lens(.114,.112)
        part(bevel,'metal','#100e0e',-.094,height-.031,.116,.107,.041,.013)
        part(cube,'metal','#6e7576',-.109,height-.031,.124,.058,.031,.003)
        part(bevel,'metal','#3a2f28',.076,height-.031,.116,.051,.035,.01)
        part(cylinder,'brass','#a37d52',.136,.16,.114,.017,.014,.017,Math.PI/2)
      }
      // Narrow leather shoulder strap falling over one side of the body.
      const dx=width*.51
      const curve=new THREE.CatmullRomCurve3([
        [dx,height-.07,0],[dx+.055,height-.083,.012],
        [dx+.102,.033,.092],[dx+.193,.015,.048],[dx+.177,.027,-.096],[dx-.04,.013,-.118]
      ].map(v=>new THREE.Vector3(...v)))
      const pts=curve.getPoints(20)
      for(let j=1;j<pts.length;j++) {
        const p=pts[j].clone().lerp(pts[j-1],.5)
        const v=pts[j].clone().sub(pts[j-1])
        part(cube,'wood',j===3?'#ae9258':'#693d27',p.x,p.y,p.z,
          v.length()+.006,.012,.036,0,Math.atan2(v.y,v.x))
      }
    }

    function display(x,w,dir) {
      const state=seed
      seed+=Math.round((x+10)*1000)
      const centre=x+w/2
      const edge=x+w
      // Recessed rear wall. Draw inside the wall atlas before lifting it out.
      gradient(x,.785,w,2.48,'#49302a','#0d0e13')
      for(let i=0;i<19;i++) {
        const px=x+w*i/19
        gradient(px,.785,w/19-.009,2.48,'#9b503855','#190e0c11',true)
      }
      for (let i=0;i<3;i++) {
        const col=centre+(i-1)*w/3
        const glow=ctx.createRadialGradient(col,2.35,.03,col,2.35,.81)
        glow.addColorStop(0,'#ffdea4')
        glow.addColorStop(.3,'#fd95299e')
        glow.addColorStop(1,'#b7450f00')
        rect(glow,col-.81,1.54,1.62,1.62)
        box(iron,col,2.926,-.51,.018,.692,.018)
        round(gold,col,2.565,-.51,.053,.141)
        if(photo) {
          detail(lampShade,'brass','#d1a063',col,2.495,-.51,1,1,1)
          round('#57361e',col,2.48,-.51,.205,.013)
          round('#ffca70',col,2.469,-.51,.191,.011)
          shape(bead,luminous,'#fff1c6',col,2.446,-.51,.069,.083,.069)
          shape(plane,lampHalo,'#ffffff',col,2.427,-.429,.791,.761,1)
        } else {
          round('#462317',col,2.501,-.51,.148,.045)
          round('#cea462',col,2.475,-.51,.153,.011)
          shape(cylinder,luminous,'#fff2c0',col,2.42,-.51,.086,.111,.086)
        }
      }
      for (const y of (photo?[.986,1.443]:[.91,1.33,1.75])) {
        for (let i=0;i<27;i++) {
          const px=x+.041+(w-.082)*i/27
          const n=rand()*.137+.131
          const color=['#7b2c1d','#bb8847','#d4b294','#5a2c20','#937753'][Math.floor(rand()*5)]
          rect(color,px,y,.091,n)
          rect('#ffe5a297',px+.011,y+.055,.07,.092)
          rect('#3f200d',px+.024,y+.084,.041,.013)
          if(!photo) rect(color,px+.024,y+n,.044,.054)
        }
        rect('#4e2f1e',x,y-.068,w,.073)
        rect('#cf8552',x,y,w,.012)
        shade(x,y-.068,w,.29)
      }
      gradient(x,.785,.42,2.48,'#170c0900','#170c09c0',true)
      gradient(edge-.42,.785,.42,2.48,'#170c09c0','#170c0900',true)
      shade(x,3.265,w,.49)
      // Lined display case and brass edging.
      for (const s of [-1,1]) {
        box('#39291c',centre+s*w/2,2.025,-.43,.048,2.49,.902)
        box('#492f21',centre,2.025+s*1.24,-.43,w,.047,.902)
        box('#b88a47',centre+s*(w/2-.063),2.02,.083,.012,2.34,.019)
      }
      box('#9c6834',centre,.88,photo ? -.291 : -.25,w,.088,photo ? .534 : .438)
      box('#d7af69',centre,.895,-.017,w,.019,.016)
      if(photo) {
        box('#ccad70',centre,2.299,-.17,w,.015,.017)
        for(let i=0;i<3;i++) {
          const col=centre+(i-1)*w/3
          const y=1.77+rand()*.134
          const index=i+(dir===1 ? 3 : 0)
          panel(photograph(index),col,y,-.173,.631,.8,0,null).userData.print=index
          for (const s of [-1,1]) {
            const px=col+s*.206
            box('#b6884d',px,(2.299+y+.39)/2,-.172,.023,2.299-y-.356,.028)
            box('#cca76e',px,y+.39,-.147,.061,.084,.043)
          }
          vintageCamera(col,index)
          shape(plane,contact,'#ffffff',col,.927,-.296,i===1 ? .533 : .673,.434,1,-Math.PI/2)
          detail(bevel,'brass','#ca9757',col-.35,.963,-.127,.138,.081,.013,-.27)
          for (let j=0;j<3;j++) {
            detail(cube,'metal','#69482f',col-.35,.946+j*.016,-.11-j*.004,.077-j*.011,.004,.002,-.27)
          }
        }
      } else {
        const board=canvas(318,390)
        board.fillStyle='#201f1d'
        board.fillRect(0,0,318,390)
        board.strokeStyle=board.fillStyle='#f0e2c9'
        board.lineWidth=3
        board.strokeRect(12,12,294,366)
        board.textAlign='center'
        board.font='italic 47px Georgia,serif'
        board.fillText(dir<0?'Káva':'Zákusky',159,87)
        board.font='italic 26px Georgia,serif'
        const list=dir<0 ? ['Espresso     55','Cappuccino    75','Vídeňská      89','Kakao        79'] :
          ['Medovník     89','Štrúdl     95','Větrník     79','Dortík     89']
        list.forEach((v,i)=>board.fillText(v,159,153+i*53))
        panel(board,centre,1.768,-.187,.886,1.07)
        box('#845636',centre,1.768,-.215,.953,1.145,.046)
        for(const s of [-1,1]) {
          const col=centre+s*w/3
          box('#694530',col,1.286,-.312,.913,.043,.436)
          box('#c69854',col,1.289,-.09,.911,.017,.013)
          box('#bd996b',centre+s*.316,2.764,-.212,.013,.975,.013)
          for(const offset of [-.426,.426]) round('#ac885c',col+offset,.963,-.286,.017,.613)
          for(const y of [.943,1.326]){
            for(let i=-1;i<2;i++) {
              const px=col+i*.267
              const light=(y<1) !== (i===0)
              round('#fff1cf',px,y,-.242,.119,.036)
              round(light?'#b56533':'#713320',px,y+.072,-.242,.098,.11)
              round('#fae2a2',px,y+.068,-.242,.099,.017)
              round(light?'#f8db94':'#f1ba84',px,y+.132,-.242,.099,.027)
              for (const d of [-1,1]) round(light?'#bd3136':'#562a21',px+d*.029,y+.161,-.242,.022,.032)
            }
          }
        }
      }
      seed=state
    }

    // Solid walnut rails, fielded panels and stamped floral brass medallions.
    function rosette(x,y,z,r){
      detail(cylinder,'brass','#85613a',x,y,z,r,.026,r,Math.PI/2)
      for (let k=0;k<8;k++) {
        const a=k*Math.PI/4
        detail(bead,'brass','#e9ba62',x+Math.cos(a)*r*.59,y+Math.sin(a)*r*.59,z+.018,
          r*.36,r*.151,r*.135,0,0,a)
      }
      detail(bead,'brass','#ffd47d',x,y,z+.016,r*.26,r*.26,r*.18)
    }
    function raisedPanel(x,y,z,w,h){
      detail(cube,'wood','#3f2115',x,y,z,w,h,.027)
      detail(bevel,'wood','#81432a',x,y,z+.012,w-.135,h-.124,.062)
      for(const s of [-1,1]){
        detail(cube,'wood','#8d5434',x+s*(w/2-.022),y,z+.023,.039,h,.039)
        detail(cube,'wood','#8d5434',x,y+s*(h/2-.022),z+.023,w-.08,.039,.039)
        detail(cube,'brass','#ae7841',x,y+s*(h/2-.051),z+.031,w-.111,.008,.01)
        detail(cube,'brass','#ae7841',x+s*(w/2-.051),y,z+.031,.008,h-.097,.01)
      }
    }
    function shopFront(span,opening) {
      const mahogany='#75412b'
      const darkWood='#4a261a'
      const brass='#edbf73'
      detail(cube,'wood',mahogany,0,3.763,.071,span,.782,.138)
      detail(photoLetters,'brass','#ffce7c',0,3.765,.168,.00455,.00412,.0047)
      for(const s of [-1,1]){
        const y=3.765+s*.391
        detail(cube,'wood',darkWood,0,y,.171,span+.11,.084,.144)
        detail(cube,'brass',brass,0,y-s*.051,.185,span-.057,.023,.039)
        detail(cube,'wood','#92583a',0,y+s*.076,.195,span+.156,.067,.196)
        detail(cube,'brass','#b3834d',0,y+s*.116,.238,span+.195,.018,.112)
        rosette(s*4.388,3.765,.155,.172)
        for(const d of [-1,1]){
          detail(cube,'brass',brass,s*(4.388+d*.486),3.765,.15,.46,.014,.017)
          detail(bead,'brass','#eeba65',s*(4.388+d*.372),3.765,.155,.117,.037,.021)
          detail(bead,'brass','#eeba65',s*(4.388+d*.767),3.765,.155,.028,.029,.026)
        }
        const xc=s*(1.79+opening*.5)
        detail(cube,'wood',darkWood,xc,.453,.145,opening+.17,.557,.083)
        detail(cube,'wood',mahogany,xc,.732,.186,opening+.228,.069,.156)
        detail(cube,'brass',brass,xc,.694,.204,opening+.207,.018,.094)
        detail(cube,'wood',mahogany,xc,.222,.187,opening+.218,.104,.168)
        for(const k of [-1,0,1]) {
          raisedPanel(xc+k*opening/3,.476,.201,opening/3-.148,.364)
        }
        for(const d of [-1,1]) {
          const pier=xc+d*(opening/2+.014)
          detail(cube,'wood','#693521',pier,1.996,.128,.159,2.496,.165)
          for (const k of [-1,0,1]) {
            detail(cylinder,'wood','#9c5637',pier+k*.045,1.987,.211,.019,2.258,.019)
          }
          for (const y of [.812,3.171]) {
            detail(bevel,'wood','#92502c',pier,y,.152,.227,.098,.202)
            detail(cube,'brass',brass,pier,y+.067,.173,.206,.024,.143)
          }
          detail(cube,'brass','#be904c',xc+d*opening/6,1.736,.092,.012,1.868,.022)
          detail(cube,'wood','#915537',xc+d*opening/6,1.734,.084,.049,1.874,.021)
          detail(cube,'brass','#a47246',xc,2.721+d*.047,.146,opening,.015,.045)
        }
        // Door leaf with a recessed raised lower panel and transom grille.
        const leaf=s*.405
        raisedPanel(leaf,.663,.029,.64,.614)
        rosette(leaf,.663,.086,.091)
        detail(bevel,'brass','#c8924b',leaf,.264,.039,.691,.122,.019)
        detail(cube,'wood',mahogany,leaf,1.014,.042,.82,.078,.073)
        detail(cube,'brass',brass,leaf,1.045,.082,.761,.017,.024)
        for(const d of [-1,1]) {
          detail(cube,'wood',mahogany,leaf+d*.377,1.642,.048,.077,2.928,.073)
          detail(cube,'brass','#dab776',leaf+d*.359,1.642,.084,.011,2.94,.014)
          detail(cube,'brass','#cc9c54',leaf,2.941,.058,.695,.018,.025,0,0,d*.511)
          const column=s*.914+d*.086
          detail(cylinder,'wood','#944f2c',column,1.691,.223,.032,2.639,.032)
          for (const y of [.41,2.967]) {
            detail(cylinder,'brass',brass,column,y,.223,.044,.033,.044)
          }
        }
        rosette(leaf,2.942,.081,.069)
        detail(cube,'wood','#7f452b',s*.914,3.025,.245,.238,.202,.063)
        rosette(s*.914,3.025,.284,.085)
      }
    }

    // Shop fronts and deep-set timber portals.
    const doorWidth = shop ? 1.62 : 2.21
    const radius = doorWidth/2
    const jamb = shop ? timber : trim
    rect(timber,-radius-.06,.1,doorWidth+.12,3.18)
    box(dark,0,.163,.13,doorWidth+.29,.038,.39)
    for (const dir of [-1,1]) {
      const plinth = half-radius
      const plinthX = dir*(half-plinth/2)
      box(slate,plinthX,.33,.06,plinth,.65,.14)
      box(stone,plinthX,.69,.085,plinth,.09,.19)
      const doorCentre = dir*doorWidth/4
      const leaf = doorWidth/2-.133
      const x = doorCentre-leaf/2
      box(jamb,dir*(radius+.095),1.69,.105,.19,3.09,.23)
      if (detailed) {
        const px=dir*(radius+.095)
        const inset=photo?'#6c4131':'#4a6962'
        box(inset,px,1.708,.213,.096,2.65,.029)
        for(const s of [-1,1]) {
          box('#bda26a',px+s*.059,1.708,.22,.009,2.65,.016)
          box(inset,px,1.708+s*1.345,.141,.231,.085,.261)
          box(jamb,px,1.708+s*1.408,.153,.255,.055,.289)
        }
        gradient(dir<0?-1.42:.99,.717,.422,2.56,dir<0?'#37211655':'#37211600',dir<0?'#37211600':'#37211655',true)
      }
      for (const y of [.36,1.14]) {
        rect('#0b080677',x,y,leaf,.664)
        rect('#cda48355',x+.046,y+.037,leaf-.092,.587)
        rect(timber,x+.073,y+.067,leaf-.146,.527)
      }
      if (shop) {
        pane(x,1.06,leaf,2.1,true,true)
        if (detailed) {
          glazing(doorCentre,2.11,leaf,2.08)
          wood(x,.32,leaf,.69)
          for(const s of [-1,1]) {
            box('#9c6834',doorCentre+s*(leaf/2-.022),1.895,.019,.013,1.606,.026)
            box('#5c3821',dir*.102,1.32+s*.14,.043,.081,.072,.089)
          }
          box('#b48b52',doorCentre,.258,.019,leaf,.071,.036)
          const label=canvas(356,153)
          label.fillStyle=photo?'#643326':'#1c413f'
          label.fillRect(0,0,356,153)
          label.fillStyle=label.strokeStyle='#ffdda5'
          label.lineWidth=4
          label.strokeRect(8,8,340,137)
          label.textAlign='center'
          label.font='bold 47px Georgia, serif'
          label.fillText(dir<0?'OTEVŘENO':'09 – 18',178,86,286)
          label.font='23px Georgia, serif'
          label.fillText(dir<0?'✦    P R A H A    ✦':'PO – SO',178,122)
          panel(label,doorCentre,1.871,.044,.482,.207)
          for (const s of [-1,1]) {
            box('#b99461',doorCentre+s*.087,2.063,.043,.007,.271,.007,s*.762)
            shape(cylinder,turned,'#b99461',dir*.102,1.32+s*.14,.06,.035,.109,.035,Math.PI/2)
          }
          shape(cylinder,turned,'#d4ad74',dir*.102,1.068,.022,.031,.034,.031,Math.PI/2)
          box('#1c1511',dir*.102,1.068,.04,.008,.024,.004)
          round('#e4bd7e',dir*.102,1.32,.109,.023,.34)
          for(const y of [1.161,1.194,1.446,1.479]) round('#956333',dir*.102,y,.109,.027,.009)
        } else {
          rect('#d9c4a4cc',x+.099,1.78,leaf-.198,.18)
          lettering(timber,dir===-1?'OTEVŘENO':'09 — 18',doorCentre,1.871,.065,leaf-.23)
        }
        box(timber,doorCentre,2.71,.045,leaf,.061,.092)
      } else {
        rect('#0b080677',x,1.91,leaf,1.147)
        rect('#cda48355',x+.046,1.961,leaf-.092,1.056)
        rect(timber,x+.073,1.99,leaf-.146,.988)
      }
      if (!detailed) box(gold,dir*.102,1.32,.081,.037,.31,.069)
    }
    box(dark,0,1.64,.045,.055,2.99,.083)
    box(jamb,0,3.22,.12,doorWidth+.46,.17,.26)
    shade(-radius,.5+2.7,doorWidth,.41)
    const number = 112+Math.round(rand()*570)
    const addressX = radius+.542
    rect('#832a24',addressX-.225,2.424,.45,.312)
    rect('#f5dfc2',addressX-.211,2.438,.422,.284)
    rect('#982923',addressX-.199,2.449,.398,.262)
    lettering('#ffe7c0',String(number),addressX,2.578,.182,.346)
    rect('#1a486c',addressX-.155,2.131,.31,.269)
    lettering('#fff9dc',String(Math.abs(Math.round(mid))+2),addressX,2.263,.173,.24)
    if (shop) {
      const opening = Math.min(3.82,half-2.49)
      const span = 2*(opening+1.91)
      if(photo) shopFront(span,opening)
      box(timber,0,4.217,.104,span+.18,.115,.23)
      box(timber,0,3.33,.096,span,.097,.195)
      rect(timber,-span/2,3.302,span,.926)
      rect(gold,-span/2+.088,3.404,span-.176,.730)
      rect(timber,-span/2+.101,3.42,span-.202,.70)
      lettering('#f9daa1',shop.split('').join(' '),0,3.744,.512,span*.7)
      lettering(gold,'✦',span*.425,3.755,.34,.45)
      lettering(gold,'✦',-span*.425,3.755,.34,.45)
      evening.push([-span*.5+.106,3.42,span-.212,.7,.181])
      if(detailed) {
        wood(-span/2,3.302,span,.926)
        for(const y of [3.405,4.14]) box(gold,0,y,.015,span-.18,.018,.036)
      }
      shade(-span/2,4.15,span,.25)
      for (const dir of [-1,1]) {
        const xc = dir*(1.79+opening/2)
        const x = xc-opening/2
        rect(timber,x-.09,.359,opening+.18,2.98)
        if (detailed) {
          ctx.save()
          ctx.beginPath()
          ctx.rect(x,.785,opening,2.48)
          ctx.clip()
          display(x,opening,dir)
          ctx.restore()
          openings.push([x,opening])
        } else pane(x,.785,opening,2.48,true,true)
        for (const sign of [-1,1]) {
          box(timber,xc+sign*opening/2,1.879,.075,.119,2.98,.16)
          box(timber,xc+sign*opening/6,1.98,.043,.071,2.54,.088)
        }
        box(timber,xc,2.721,.079,opening,.094,.164)
        box(timber,xc,.783,.073,opening,.104,.159)
        for (let l=0;l<3;l++) {
          const col = xc + (l-1)*opening/3
          rect('#19151199',col-opening/6+.099,.446,opening/3-.198,.232)
          rect(timber,col-opening/6+.132,.477,opening/3-.264,.17)
          if (detailed) {
            // Keep the architecture seed stable when changing the display.
            if(photo) for(let k=0;k<9;k++) rand()
          } else if (cafe || shop === 'VINÁRNA') {
            rect('#412115',col-.355,1,.71,.043)
            rect('#483325',col-.033,.801,.066,.199)
            rect('#fff4d8',col+.089,1.042,.125,.095)
            lettering('#fae7c2',l===1?'✦':shop,col,2.22,.119,opening*.23)
          } else {
            for (let k=0;k<8;k++) {
              const colors = ['#713322','#e6bc7e','#442c23','#b58c66','#352922']
              rect(colors[Math.floor(rand()*5)],col-.29+.071*k,.83,.063,.33+rand()*.34)
            }
          }
        }
        if (palette === 0 || cafe || shop === 'KNIHY') {
          const stripe = opening/12
          for (let m=0;m<12;m++) {
            const color = m%2 ? '#f3e1bd' : timber
            const sx = x+stripe*(m+.5)
            shape(plane,awning,color,sx,3.058,.694,stripe+.003,1.34,.04,-1.167)
            box(color,sx,2.719,1.31,stripe+.002,.18,.019)
          }
          shade(x,3.18,opening,.73)
        }
      }
      // Projecting merchant plaques readable along the street.
      const p = -side * (span*.464)
      box(iron,p,4.533,.719,.068,.07,1.49)
      box(iron,p,4.534,.076,.157,.486,.157)
      for (const z of [.57,1.19]) box(iron,p,4.382,z,.031,.252,.035)
      const sign = canvas(384,384)
      sign.fillStyle = timber
      sign.fillRect(0,0,384,384)
      sign.strokeStyle = sign.fillStyle = '#f6d590'
      sign.lineWidth = 6
      sign.strokeRect(12,12,360,360)
      sign.strokeRect(24,24,336,336)
      sign.textAlign = 'center'
      if (photo) {
        sign.fillRect(88,126,208,127)
        sign.fillRect(139,101,106,38)
        sign.beginPath()
        sign.arc(192,190,49,0,Math.PI*2)
        sign.fillStyle = timber
        sign.fill()
        sign.fillStyle = '#f6d590'
        sign.stroke()
        sign.font = 'bold 43px serif'
        sign.fillText('F O T O',192,320)
      } else if (cafe) {
        sign.beginPath()
        sign.arc(272,184,39,0,Math.PI*2)
        sign.stroke()
        sign.fillRect(97,139,166,96)
        sign.fillRect(66,247,252,11)
        sign.font = 'italic 54px serif'
        sign.fillText('Café',192,319)
        sign.fillText('∫ ∫ ∫',180,109)
      } else {
        sign.font = 'bold 220px serif'
        sign.fillText(shop[0],192,232)
        sign.font = 'bold 44px serif'
        sign.fillText(shop,192,319,279)
      }
      box(iron,p,3.81,.88,.087,.98,.98)
      for (const dir of [-1,1]) panel(sign,p+dir*.046,3.81,.88,.95,.95,dir*Math.PI/2)
    } else {
      ctx.fillStyle = glass
      ctx.beginPath()
      ctx.arc(0,3.23,radius,0,Math.PI)
      ctx.fill()
      for (let k=0;k<13;k++) {
        const a = (k+.5)*Math.PI/13
        const large = k===6 ? 1.33 : 1.24
        box(trim,Math.cos(a)*large,3.23+Math.sin(a)*large,.105,.295,k===6 ? .47 : .268,.235,a-Math.PI/2)
        if (k%2 === 0) box(dark,Math.cos(a)*.565,3.23+Math.sin(a)*.565,.058,1.13,.038,.08,a)
      }
      for (const dir of [-1,1]) {
        const numberBays = Math.max(1,Math.floor((half-1.6)/1.82))
        const available = (half-1.68)/numberBays
        for (let i=0;i<numberBays;i++) {
          const x = dir*(1.63+available*(i+.5))
          pane(x-.667,1.14,1.334,2.36,rand()>.69)
          box(trim,x,1.064,.109,1.72,.133,.24)
          box(trim,x,3.562,.109,1.73,.133,.24)
          for (const s of [-1,1]) box(trim,x+s*.718,2.33,.067,.135,2.41,.138)
          box(dark,x,2.32,.044,.081,2.36,.097)
          box(dark,x,2.73,.044,1.33,.084,.093)
          for (let j=-3;j<=3;j++) box(iron,x+j*.186,1.624,.104,.027,1.04,.031)
          box(iron,x,2.144,.104,1.34,.036,.035)
          shade(x-.84,.989,1.68,.36)
        }
      }
    }

    // Subtle surface grain after painting the joinery.
    gradient(-half,.04,width,.76,'#42281900','#26170e88')
    ctx.save()
    ctx.resetTransform()
    ctx.globalCompositeOperation = 'overlay'
    ctx.globalAlpha = .41
    rect(ctx.createPattern(grain.canvas,'repeat'),0,0,ctx.canvas.width,ctx.canvas.height)
    ctx.restore()
    // Opaque wall maps have alpha to spare. Encode a soft falloff inside the
    // glass, leaving the surrounding masonry, curtains and frame geometry
    // to shade normally. Only actual display openings fall below the cutout.
    ctx.save()
    ctx.globalCompositeOperation='destination-out'
    for (const [x,y,w,h,amount,display] of evening) {
      if(display){
        ctx.drawImage(displayLight(shop,amount),x,y,w,h)
        continue
      }
      const falloff=ctx.createLinearGradient(x,y,x,y+h)
      for (const [t,factor] of [[0,.29],[.21,.56],[.68,1],[.85,.94],[1,.46]])
        falloff.addColorStop(t,'rgba(0,0,0,'+amount*factor+')')
      rect(falloff,x,y,w,h)
    }
    ctx.restore()
    for (const [x,w] of openings) {
      const rear=canvas(Math.round(w*pixels),Math.round(2.48*pixels))
      rear.drawImage(ctx.canvas,(x+half)*pixels,(height-3.265)*pixels,w*pixels,2.48*pixels,0,0,rear.canvas.width,rear.canvas.height)
      ctx.clearRect(x,.785,w,2.48)
      panel(rear,x+w/2,2.025,-.881,w,2.48,0,1.59)
      glazing(x+w/2,2.025,w,2.48)
    }
    const facade=panel(ctx,0,height/2,0,width,height,0,0)
    if(detailed) facade.material.alphaTest=.5
    if(shop==='VINÁRNA') {
      const map=facade.material.map
      map.wrapS=THREE.RepeatWrapping
      reflection.uniforms.opposite.value=map
    }
    box(slate,half-.23,height/2,.196,.119,height,.135)
    for (let y=.63;y<height;y+=2.76) box(iron,half-.23,y,.173,.155,.066,.241)

    // Clay pantiles, ridge caps, dormer hoods, chimneypots.
    const rise = 4+rand()*1.34
    const pitch = Math.atan2(rise,6.43)
    const length = Math.hypot(rise,6.43)
    for (const dir of [-1,1])
      shape(cube,tile,'#ffffff',0,height+rise/2,-6+dir*3.215,width,length,.155,
        -dir*(Math.PI/2-pitch))
    box('#984b34',0,height+rise,-6,width,.26,.27)
    for (const dir of [-1,1]) {
      const x=dir*(half-1.66)
      box(paint,x,height+1.764,-5.24,.864,7.36,.92)
      box(stone,x,height+5.454,-5.24,1.056,.184,1.162)
      for (const d of [-1,1]) box(dark,x+d*.188,height+5.665,-5.24,.251,.31,.254)
    }
    for (let i=0;i<n;i+=2) {
      const x = (i-(n-1)/2)*bay
      const y = height+1.576
      box(trim,x,y,-2.671,1.492,1.633,3.66)
      box(glass,x,y,-.819,1.029,1.241,.071)
      box(frames,x,y,-.769,.062,1.241,.075)
      box(frames,x,y+.128,-.769,1.029,.064,.075)
      box(slate,x,y+.822,-2.521,1.711,.157,3.726)
    }
  }

  rows.forEach(([start, ...houses],index) => {
    let edge=start
    for (const [end,palette,count,shop] of houses) {
      house(index === 0 ? -1 : 1,(edge+end)/2,end-edge,palette,count,shop)
      edge=end
    }
  })
  let signMesh
  for (const [material,{geo,parts}] of batches) {
    const mesh = new THREE.InstancedMesh(geo,material,parts.length)
    if(geo===photoLetters)signMesh=mesh
    parts.forEach(([matrix,color],i) => {
      mesh.setMatrixAt(i,matrix)
      mesh.setColorAt(i,color)
    })
    mesh.castShadow = !material.transparent
    if (material.transparent) mesh.renderOrder=-1
    mesh.receiveShadow = true
    group.add(mesh)
  }
  // The brass lettering in front of the wall map shares a finish with all
  // the hinges and cameras. Isolate its glow after finishShop has run.
  let unlit,backlit
  return function setNight(strength){
    night.value=strength
    if(strength>0){
      if(!backlit){
        unlit=signMesh.material
        backlit=unlit.clone()
        backlit.emissive.setRGB(.63,.306,.088)
        backlit.envMapIntensity=.34
      }
      backlit.emissiveIntensity=strength
      signMesh.material=backlit
    }else if(unlit){
      signMesh.material=unlit
    }
  }
}
