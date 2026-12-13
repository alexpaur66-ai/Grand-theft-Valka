import * as T from 'three'
import { Batch, landscapeTexture as texture, patinaMap, randomLandscape as random } from './landscape.js'
import { centerX, centerZ, lawn, pavilionPosts, pavilionSteps } from './park-walk.js'

const { PI,cos,sin }=Math
const tau=2*PI
const stone=0xc3ac8b,ivory=0xe7d2ac,brass=0xddad57,iron=0x203533
const ball=new T.IcosahedronGeometry(1)
const opal=new T.IcosahedronGeometry(1,1)
const point=(a,r,y)=>[centerX+r*sin(a),y,centerZ+r*cos(a)]

// A shared atlas for the twelve bays of the bandstand. The upper square
// is a radial painted ceiling. The lower strips are lace-like iron castings.
function pavilionArt(p) {
  const rand=random(35590)
  const gold='#d2a35a',amber='#9d6336',teal='#204740',ink='#213837'
  function circle(x,y,r,width,color) {
    p.beginPath()
    p.arc(x,y,r,0,tau)
    if(width) {
      p.strokeStyle=color
      p.lineWidth=width
      p.stroke()
    } else {
      p.fillStyle=color
      p.fill()
    }
  }
  function leaf(x,y,angle,length,color) {
    p.save()
    p.translate(x,y)
    p.rotate(angle)
    p.beginPath()
    p.moveTo(0,0)
    p.bezierCurveTo(-length*.337,-length*.42,-length*.138,-length*.754,0,-length)
    p.bezierCurveTo(length*.209,-length*.697,length*.314,-length*.3,0,0)
    p.fillStyle=color
    p.fill()
    p.restore()
  }
  function rosette(x,y,r,n) {
    p.save()
    p.translate(x,y)
    for(let i=0;i<n;i++) {
      p.rotate(tau/n)
      leaf(0,0,0,r,i%2?gold:'#e9c384')
    }
    circle(0,0,r*.31,0,ink)
    circle(0,0,r*.194,0,gold)
    p.restore()
  }
  // Ochre stencils and a twelve-point rosette between varnished rafters.
  p.save()
  p.translate(512,512)
  const warm=p.createRadialGradient(0,0,41,0,0,512)
  warm.addColorStop(0,'#dfa86c')
  warm.addColorStop(.64,'#ac6542')
  warm.addColorStop(1,'#754024')
  circle(0,0,512,0,warm)
  for(let i=0;i<144;i++) {
    p.rotate(tau/144)
    p.fillStyle=i%2?'#39251470':'#f6ce833f'
    p.fillRect(-.91,-506,1.82,456)
    for(let j=0;j<36;j++) {
      p.fillStyle=rand()<.49?'#47281039':'#e8c48633'
      p.fillRect(rand()*14,-475+rand()*352,.72+rand(),rand()*73+13)
    }
  }
  for(const [r,w,color] of [[406,63,teal],[368,4,gold],[442,6,gold],
    [450,3,ink],[341,2,amber],[218,9,amber],[188,42,teal],[160,4,gold],
    [213,4,gold],[108,27,ink],[127,4,gold],[77,0,teal],[81,7,gold]]) {
    circle(0,0,r,w,color)
  }
  for(let i=0;i<12;i++) {
    p.rotate(PI/6)
    rosette(0,-186,18,8)
    rosette(0,-406,27,10)
    circle(0,-289,47,5,'#724328')
    circle(0,-289,40,0,teal)
    circle(0,-289,41,4,gold)
    rosette(0,-289,32,12)
    for(const side of [-1,1]) {
      p.save()
      p.scale(side,1)
      for(let j=0;j<3;j++) {
        leaf(29+j*17,-406,.94,23,gold)
        leaf(29+j*17,-406,2.1,23,'#bc8145')
      }
      circle(78,-399,5,0,gold)
      leaf(0,-229,.93,61,'#763e25')
      leaf(0,-229,.87,52,gold)
      leaf(0,-352,2.09,69,'#763e25')
      leaf(0,-352,2.15,59,gold)
      p.restore()
    }
  }
  p.restore()

  // Above the handrail the open ironwork is much finer than the load-bearing
  // posts. Its silhouette remains double-sided when looking out from the stage.
  function line(color,width,...points) {
    p.strokeStyle=color
    p.lineWidth=width
    p.beginPath()
    p.moveTo(...points[0])
    for(const pt of points.slice(1)) {
      if(pt.length===2)p.lineTo(...pt)
      else p.bezierCurveTo(...pt)
    }
    p.stroke()
  }
  p.save()
  p.translate(512,1024)
  for(const s of [-1,1]) {
    p.save()
    p.scale(s,1)
    line(ink,15,[0,18],[260,18,356,28,499,232])
    line(ink,12,[35,8],[489,8],[490,231])
    line(gold,4,[56,20],[260,20,354,33,489,224])
    line(ink,13,[462,147],[357,26,365,31,390,21],[426,3,471,35,442,56])
    line(ink,11,[410,95],[304,37,278,54,300,17])
    line(ink,11,[153,23],[178,69,279,83,236,16])
    circle(404,56,31,10,ink)
    circle(404,56,12,0,gold)
    circle(132,37,18,8,ink)
    p.restore()
  }
  circle(0,38,33,9,ink)
  rosette(0,38,29,8)
  p.translate(0,256)
  for(let j=-4;j<4;j++) {
    const x=j*118
    line(ink,9,[x,11],[x,244])
    line(ink,9,[x+59,17],[x+59,237])
    line(ink,8,[x+59,20],[x+36,71,x+6,91,x+6,128],[x+6,163,x+44,178,x+59,237])
    line(ink,8,[x+59,20],[x+82,71,x+112,91,x+112,128],[x+112,163,x+74,178,x+59,237])
    circle(x+59,128,26,9,ink)
    circle(x+59,128,11,0,gold)
  }
  line(ink,9,[472,11],[472,244])
  p.restore()
}

function castingPanel(batch,index,angle,y,width,height) {
  const geometry=new T.PlaneGeometry()
  const uv=geometry.attributes.uv
  for(let j=0;j<4;j++)uv.setY(j,(index+.012+.976*uv.getY(j))/6)
  batch.add(geometry,0xffffff,...point(angle,6.055,y),width,height,1,angle)
}

function cofferedCeiling(batch,structure,lights) {
  const inner=1.09
  const shape=new T.CylinderGeometry(inner,7.77,1.31,12,1,true)
  batch.add(shape,0xffffff,centerX,6.675,centerZ,1,1,1,PI/12)
  batch.add(new T.CircleGeometry(inner,12,PI/12),0xffffff,centerX,7.33,centerZ,1,1,1,0,-PI/2)
  for(let i=0;i<batch.points.length;i+=3) {
    batch.uv[i/3*2]=(batch.points[i]-centerX)/16+.5
    batch.uv[i/3*2+1]=2/3-(batch.points[i+2]-centerZ)/24
  }
  for(const {angle} of pavilionPosts) {
    structure.rod(point(angle,7.771,5.984),point(angle,1.053,7.273),.103,0x563925,1,5)
    structure.rod(point(angle,7.732,5.927),point(angle,1.066,7.205),.033,brass,1,4)
  }
  const hub=(height,radius,h,c)=>structure.rod(
    [centerX,height,centerZ],[centerX,height+h,centerZ],radius,c,1,12)
  hub(7.178,1.118,.16,iron)
  hub(7.13,1.13,.052,brass)
  hub(5.96,.053,1.27,brass)
  lights.add(opal,0xffd692,centerX,5.694,centerZ,.356,.418,.356)
  for(let i=0;i<6;i++) {
    const a=PI*i/3
    structure.rod(point(a,.196,7.219),point(a,1.482,5.98),.029,brass,1,5)
    structure.rod(point(a,1.482,5.98),point(a+PI/3,1.482,5.98),.084,iron,1,6)
    structure.rod(point(a,1.482,5.875),point(a,1.482,6.065),.16,brass,.61,7)
    lights.add(opal,0xffdc9e,...point(a,1.482,5.71),.188,.24,.188)
    structure.add(ball,brass,...point(a,1.482,5.481),.055,.084,.055)
  }
}

function domeTrim(batch,scene,twilight) {
  const trim=new T.MeshLambertMaterial({
    map:texture(1024,1536,pavilionArt),side:T.DoubleSide,alphaTest:.437,alphaToCoverage:true
  })
  trim.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.fragmentShader='uniform float uTwilight;\n'+shader.fragmentShader
      .replace('#include <opaque_fragment>',`
        float ceiling=step(.33333,vMapUv.y);
        vec2 uv=(vMapUv-vec2(.5,.66667))*vec2(1.,1.5);
        float centre=1.-smoothstep(.0,.51,length(uv));
        float light=ceiling*(.31+.93*centre)+.183;
        outgoingLight+=diffuseColor.rgb*light*(vec3(.11,.094,.069)+uTwilight*vec3(1.37,.761,.307));
        #include <opaque_fragment>`)
  }
  batch.build(scene,'Pavilion · painted ceiling and ornamental castings',trim)
}

// The lanterns are small emissive meshes. Their falloff on the entrance
// stonework is evaluated in metres, so the fence and its gate share a pool
// of light without adding another moving light or shadow pass.
const parkPosition=`varying vec3 gardenPoint;
`
const gateProjection=`
  vec2 sides=abs(gardenPoint.xz-vec2(${centerX.toFixed(2)},${centerZ.toFixed(2)}));
  float drop=abs(gardenPoint.y-3.335);
  float nearGate=min(length(sides-vec2(3.45,58.15)),length(sides-vec2(43.15,3.45)));
  float gate=exp(-nearGate*nearGate*.273-drop*drop*.347);
`

export function gateFinish(material,twilight) {
  material.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.vertexShader=parkPosition+shader.vertexShader.replace(
      '#include <begin_vertex>','#include <begin_vertex>\n gardenPoint=position;')
    shader.fragmentShader=parkPosition+'uniform float uTwilight;\n'+shader.fragmentShader
      .replace('#include <opaque_fragment>',`
        ${gateProjection}
        float header=step(2.77,gardenPoint.y)*step(nearGate,3.74);
        float flood=.154*header+gate*1.41;
        outgoingLight+=diffuseColor.rgb*uTwilight*vec3(1.,.648,.284)*flood;
        #include <opaque_fragment>`)
  }
  return material
}

function pavilionFinish(twilight) {
  const mat=new T.MeshLambertMaterial({vertexColors:true})
  mat.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.uniforms.uPatina={value:patinaMap()}
    shader.vertexShader=parkPosition+'varying vec3 gardenSurface;\n'+shader.vertexShader
      .replace('#include <begin_vertex>',`
        #include <begin_vertex>
        gardenPoint=position;
        gardenSurface=vec3(dot(position.xz,vec2(1.,.84)),abs(normal.y)>.71?position.z:position.y,abs(normal.y));
      `)
    shader.fragmentShader=parkPosition+`
      varying vec3 gardenSurface;
      uniform sampler2D uPatina;
      uniform float uTwilight;
    `+shader.fragmentShader.replace('#include <opaque_fragment>',`
      ${gateProjection}
      vec3 wear=texture2D(uPatina,gardenSurface.xy*.341).rgb-.5;
      float radius=length(sides);
      float y=gardenPoint.y;
      float u=atan(sides.x,max(sides.y,.001));
      float night=uTwilight;
      vec3 color=diffuseColor.rgb;
      float rough=dot(wear,vec3(.385,.235,.193));
      float focus=0.;
      if(radius<8.921) {
        float post=pow(abs(sin(u*6.)),4.);
        float fixture=.55+.45*post;
        float strip=exp(-pow(abs(y-5.67),2.)*.43);
        focus=fixture*(.438+strip*.954);
        if(y<1.548) {
          // Individually jointed treads and weathered stair risers.
          float joint=abs(fract(u*7.63944+.5)-.5);
          float seam=smoothstep(.002,.021+fwidth(u)*3.,joint);
          float riser=fract((y-.16)/.1725+.002);
          float ambient=mix(.55+.45*smoothstep(.0,.56,riser),1.,step(.86,gardenSurface.z));
          rough*=1.32;
          outgoingLight*=ambient*(.493+.507*seam);
          focus*=ambient*1.46;
        } else if(y>=6.01&&color.g>color.r*1.19) {
          // Overlapping copper sheets, darker at the turned seams.
          float seam=abs(fract(y*2.35)-.5);
          outgoingLight*=.79+.21*smoothstep(.0,.028+fwidth(y),seam);
          outgoingLight+=vec3(.012,.036,.029)*(.61+wear.g);
          rough*=1.78;
          focus*=.741;
        }
      } else {
        focus=1.28*gate;
        if(color.r>color.g*1.78&&y<1.29) {
          rough+=.11*sin((gardenSurface.y+wear.r*.014)*361.);
          focus+=.17;
        }
      }
      if(color.r>.613&&color.b<.156) {
        outgoingLight+=vec3(.35,.187,.041)*(.51+.96*night);
      }
      outgoingLight+=color*vec3(1.19,.637,.213)*focus*night;
      outgoingLight*=.974+rough;
      #include <opaque_fragment>`)
  }
  return mat
}

// At walking distance the stage shows the joints between the oak boards
// and the brass inlay at the edge, so the final riser is easy to see.
function stageFloor(scene,twilight) {
  const {radius,top}=pavilionSteps.at(-1)
  const rand=random(750)
  const map=texture(1024,1024,p=>{
    p.fillStyle='#422815'
    p.fillRect(0,0,1024,1024)
    for(let row=0; row<64; row++) {
      const y=row*16
      for(let x=-Math.floor(rand()*234);x<1024;x+=256) {
        p.fillStyle=['#a56739','#935932','#aa7448','#95623c','#b57f50'][Math.floor(rand()*5)]
        p.fillRect(x,y,255,15)
        for(let i=0;i<42;i++) {
          p.fillStyle=rand()<.4?'#4b231a2d':'#fff0c51e'
          p.fillRect(x+rand()*172,y+rand()*14,8+rand()*72,.81)
        }
        p.fillStyle='#372418c7'
        for(const pin of [4,248]) p.fillRect(x+pin,y+7,2,2)
      }
    }
    const edge=p.createRadialGradient(512,512,277,512,512,512)
    edge.addColorStop(0,'#2c140800')
    edge.addColorStop(1,'#2c140870')
    p.fillStyle=edge
    p.fillRect(0,0,1024,1024)
    for(const [r,w,color] of [[478,31,'#64311a'],[465,3,'#daac66'],[492,3,'#c39652']]) {
      p.strokeStyle=color
      p.lineWidth=w
      p.beginPath()
      for(let i=0;i<12;i++){
        const a=PI/12+i*PI/6
        p.lineTo(512+r*sin(a),512+r*cos(a))
      }
      p.closePath()
      p.stroke()
    }
  })
  const boards=new T.MeshLambertMaterial({map,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1})
  boards.onBeforeCompile=shader=>{
    shader.uniforms.uTwilight=twilight
    shader.fragmentShader='uniform float uTwilight;\n'+shader.fragmentShader.replace(
      '#include <opaque_fragment>',`
      float radius=length(vMapUv-.5);
      float chandelier=1.-smoothstep(.0,.48,radius);
      outgoingLight+=diffuseColor.rgb*vec3(1.42,.84,.311)*uTwilight*(.414+.89*chandelier);
      #include <opaque_fragment>`)
  }
  const floor=new T.Mesh(new T.CircleGeometry(radius,12,PI/12),boards)
  floor.name='Kampa · oak stage'
  floor.rotation.x=-PI/2
  floor.position.set(centerX,top,centerZ)
  floor.receiveShadow=true
  scene.add(floor)
}

// Twelve-bay cast-iron music pavilion. Each roof seam follows the same profile
// as its adjacent copper sheet, from the rolled eave to the brass finial.
function bandstand(structure,lights,lace) {
  function drum(radius,top,y,h,color,n=12) {
    const shape=new T.CylinderGeometry(top,radius,h,n,1,true)
    structure.add(shape,color,centerX,y+h/2,centerZ,1,1,1,PI/n)
  }
  for (const [i,{radius,top}] of pavilionSteps.entries()) {
    const bottom=i ? pavilionSteps[i-1].top : lawn
    const last=i===pavilionSteps.length-1
    const tint=i%2?0xcbb696:0xbba687
    drum(radius,radius,bottom,top-bottom,last?0x976a41:tint)
    if(!last) {
      const tread=new T.RingGeometry(pavilionSteps[i+1].radius-.002,radius,12,1,PI/12)
      structure.add(tread,tint,centerX,top,centerZ,1,1,1,0,-PI/2)
      drum(radius+.003,radius+.003,top-.029,.029,ivory)
    }
  }
  const roof=[
    [7.77,6.02,0x244237], [7.81,6.14,0xb58a44],
    [7.85,6.23,0x2a463f], [7.09,6.43,0x36645b], [5.45,7.16,0x438075],
    [5.26,7.27,0xd1a85d], [5.11,7.45,0x2b4d48], [5.07,7.8,0x488878],
    [4.88,8.35,0x518875], [4.47,8.9,0x52877d], [3.84,9.44,0x619883],
    [2.77,9.98,0x659683], [1.32,10.43,0x5d927d], [.87,10.76,0x36554a],
    [.89,10.97,brass], [.95,11.06,0x36554a]
  ]
  for (let i=1;i<roof.length;i++) {
    const [r1,h1]=roof[i-1],[r2,h2,color]=roof[i]
    drum(r1,r2,h1,h2-h1,color)
  }
  cofferedCeiling(lace,structure,lights)
  for(const [i,{angle:a,opening}] of pavilionPosts.entries()) {
    const post=(y,r,h,c,taper=1)=>structure.rod(point(a,6.28,y),point(a,6.28,y+h),r,c,taper,8)
    post(1.48,.204,.45,iron,.91)
    post(1.93,.19,.61,0x496456,.86)
    post(2.54,.19,.115,brass)
    post(2.655,.145,.165,0x538170,.82)
    post(2.82,.122,2.38,0xe9dabc,.84)
    post(5.2,.131,.126,0x558573,1.19)
    post(5.313,.156,.085,brass)
    post(5.398,.131,.35,iron,1.8)
    post(5.748,.253,.34,0x688172)
    for (let j=3;j<roof.length;j++) {
      const [r1,h1]=roof[j-1],[r2,h2]=roof[j]
      structure.rod(point(a,r1,h1+.035),point(a,r2,h2+.035),.044,0x365f51,1,4)
    }
    const b=a+PI/6
    const mid=a+PI/12
    const rail=(h,r,c)=>structure.rod(point(a,6.28,h),point(b,6.28,h),r,c,1,5)
    rail(5.64,.114,iron)
    castingPanel(lace,1,mid,5.095,3.127,1.1)
    rail(5.91,.14,ivory)
    for (const aa of [a,b]) {
      structure.rod(point(aa,6.28,4.639),point((aa+mid)/2,6.116,5.629),.046,0x425d50)
      structure.add(ball,brass,...point((aa+mid)/2,6.116,5.425),.125,.125,.125)
    }
    if(!opening) {
      rail(2.49,.062,brass)
      rail(1.67,.058,iron)
      castingPanel(lace,0,mid,2.08,3.124,.82)
      structure.add(ball,brass,...point(mid,6.066,2.08),.132,.132,.132)
    }
    if (i%2===1) {
      structure.rod(point(a,6.96,5.59),point(a,6.96,6.11),.038,iron)
      structure.rod(point(a,6.96,5.581),point(a,6.96,5.716),.207,brass,.564,7)
      lights.add(opal,0xffd98b,...point(a,6.96,5.439),.192,.234,.192)
      structure.add(ball,iron,...point(a,6.96,5.217),.072,.061,.072)
    }
  }
  drum(.95,.56,11.06,.16,0x305b50)
  drum(.56,.36,11.22,.39,iron)
  structure.add(ball,brass,centerX,11.77,centerZ,.409,.458,.409)
  drum(.146,.012,12.12,1.73,brass)
}


export function buildPavilion(scene,structure,lights,twilight) {
  const lace=new Batch()
  bandstand(structure,lights,lace)
  stageFloor(scene,twilight)
  domeTrim(lace,scene,twilight)
  structure.build(scene,'Kampa · stonework, lamps and pavilion',pavilionFinish(twilight))
  const bulbs=new T.MeshBasicMaterial({vertexColors:true,toneMapped:false})
  bulbs.onBeforeCompile=shader=>{
    shader.vertexShader='varying float opal;\n'+shader.vertexShader.replace(
      '#include <begin_vertex>',`
        #include <begin_vertex>
        vec3 face=normalize(normalMatrix*normal);
        vec3 eye=normalize((modelViewMatrix*vec4(position,1.)).xyz);
        opal=abs(dot(face,eye));
      `)
    shader.fragmentShader='varying float opal;\n'+shader.fragmentShader.replace(
      '#include <opaque_fragment>',`
        outgoingLight*=vec3(.644,.483,.37)+vec3(.793,.922,1.11)*opal;
        #include <opaque_fragment>
      `)
  }
  lights.build(scene,'Kampa · lit globes',bulbs,false)
  return night=>bulbs.color.setScalar(.87+2.17*night)
}
