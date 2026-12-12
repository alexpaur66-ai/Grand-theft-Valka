import * as THREE from 'three'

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
  const batches = new Map()
  const reflection = new THREE.ShaderMaterial({
    transparent:true, depthWrite:false,
    uniforms:{opposite:{value:null}},
    vertexShader:`
      varying vec3 point;
      void main(){
        vec4 p=modelMatrix*vec4(position,1.);
        point=p.xyz;
        gl_Position=projectionMatrix*viewMatrix*p;
      }`,
    fragmentShader:`
      uniform sampler2D opposite;
      varying vec3 point;
      void main(){
        vec3 ray=normalize(point-cameraPosition);
        float angle=max(.02,abs(ray.x));
        vec2 wall=point.zy+ray.zy*(16.8/angle);
        vec3 reflected=texture2D(opposite,vec2(wall.x/14.,clamp(wall.y/16.,.01,.99))).rgb;
        reflected=mix(reflected,vec3(.62,.85,1.),smoothstep(15.,17.,wall.y));
        reflected=mix(vec3(.055,.058,.068),reflected,smoothstep(.15,.55,wall.y));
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
      item.rotation.set(rx,ry,rz)
      item.updateMatrix()
      if (!batches.has(mat)) batches.set(mat, {geo, parts: []})
      batches.get(mat).parts.push([new THREE.Matrix4().multiplyMatrices(local, item.matrix), new THREE.Color(color)])
    }
    function box(color, x,y,z, w,h,d, rz=0) {
      shape(cube, plain, color, x,y,z, w,h,d, 0,0,rz)
    }
    function round(color,x,y,z,r,h) {
      shape(cylinder,turned,color,x,y,z,r,h,r)
    }
    function panel(ctx, x,y,z, w,h, ry=0) {
      const mesh = new THREE.Mesh(plane, new THREE.MeshLambertMaterial({map: texture(ctx)}))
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
      art.fillText('Praha    /    19'+(38+index*3),28,239)
      return art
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
        round('#462317',col,2.501,-.51,.148,.045)
        round('#cea462',col,2.475,-.51,.153,.011)
        shape(cylinder,luminous,'#fff2c0',col,2.42,-.51,.086,.111,.086)
      }
      for (const y of [.91,1.33,1.75]) {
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
      box('#9c6834',centre,.88,-.25,w,.088,.438)
      box('#d7af69',centre,.895,-.017,w,.019,.016)
      if(photo) {
        box('#ccad70',centre,2.299,-.17,w,.015,.017)
        for(let i=0;i<3;i++) {
          const col=centre+(i-1)*w/3
          const y=1.77+rand()*.134
          const index=i+(dir===1 ? 3 : 0)
          panel(photograph(index),col,y,-.173,.631,.8)
          for (const s of [-1,1]) {
            const px=col+s*.206
            box('#b6884d',px,(2.299+y+.39)/2,-.172,.023,2.299-y-.356,.028)
            box('#cca76e',px,y+.39,-.147,.061,.084,.043)
          }
          // Vintage camera bodies and metal lenses on the sill.
          box('#191819',col,1.047,-.267,.427,.247,.25)
          box('#b18f64',col,.941,-.267,.431,.027,.257)
          round('#967055',col+.142,1.231,-.266,.046,.026)
          box('#af9877',col,1.198,-.267,.431,.05,.255)
          box('#1b1a1e',col-.114,1.199,-.129,.105,.049,.03)
          for (let k=0;k<4;k++) {
            const r=[.121,.103,.085,.044][k]
            const color=[iron,'#ae966d','#16171b','#344452'][k]
            shape(cylinder,turned,color,col,1.061,-.133+k*.033,r,.047,r,Math.PI/2)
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
      box(timber,0,4.217,.104,span+.18,.115,.23)
      box(timber,0,3.33,.096,span,.097,.195)
      rect(timber,-span/2,3.302,span,.926)
      rect(gold,-span/2+.088,3.404,span-.176,.730)
      rect(timber,-span/2+.101,3.42,span-.202,.70)
      lettering('#f9daa1',shop.split('').join(' '),0,3.744,.512,span*.7)
      lettering(gold,'✦',span*.425,3.755,.34,.45)
      lettering(gold,'✦',-span*.425,3.755,.34,.45)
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
    for (const [x,w] of openings) {
      const rear=canvas(Math.round(w*pixels),Math.round(2.48*pixels))
      rear.drawImage(ctx.canvas,(x+half)*pixels,(height-3.265)*pixels,w*pixels,2.48*pixels,0,0,rear.canvas.width,rear.canvas.height)
      ctx.clearRect(x,.785,w,2.48)
      panel(rear,x+w/2,2.025,-.881,w,2.48)
      glazing(x+w/2,2.025,w,2.48)
    }
    const facade=panel(ctx,0,height/2,0,width,height)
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
  for (const [material,{geo,parts}] of batches) {
    const mesh = new THREE.InstancedMesh(geo,material,parts.length)
    parts.forEach(([matrix,color],i) => {
      mesh.setMatrixAt(i,matrix)
      mesh.setColorAt(i,color)
    })
    mesh.castShadow = true
    mesh.receiveShadow = true
    group.add(mesh)
  }
}
