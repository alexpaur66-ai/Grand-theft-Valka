import * as T from 'three'
import { paper, printMap, gradient, line, pool, patina } from './paint.js'
import { detail, pavingRandom, reliefMap } from '../paving-materials.js'

function inspectionBay(p,random) {
  const ink=paper(768)
  ink.translate(384,384)
  ink.scale(64,64)
  for(const side of [-1,1]) {
    ink.fillStyle='#caa55a'
    ink.fillRect(side*1.79-.057,-3.23,.114,6.46)
    for(const dir of [-1,1]) {
      ink.fillRect(side*1.29-.53,dir*3.175-.055,1.06,.11)
      ink.fillRect(side*1.79-.117,dir*1.31-.042,.234,.084)
      ink.fillStyle='#dbc081'
      ink.fillRect(side*1.67-.029,dir*2.813-.009,.058,.018)
      ink.fillStyle='#caa55a'
    }
    // A few diagonal warnings by the two ends of the bay.
    for(let j=0;j<4;j++) {
      const z=2.28+j*.21
      for(const dir of [-1,1]) line(ink,'#cc9e47',.092,
        [[side*1.94,dir*z],[side*2.16,dir*(z+.21)]])
    }
  }
  ink.globalCompositeOperation='destination-out'
  for(let i=0;i<1060;i++) {
    const edge=i%4 !== 0
    const x=(random()<.5 ? 1 : -1)*(edge ? 1.651+random()*.23 : .69+random()*1.41)
    const z=edge ? (random()-.5)*6.52 : (random()<.5 ? 1 : -1)*(3.02+random()*.232)
    ink.globalAlpha=.24+.76*random()
    ink.fillRect(x,z,.009+.067*random(),.012+.104*random())
  }
  ink.resetTransform()
  p.globalAlpha=.76
  p.drawImage(ink.canvas,-6,-6,12,12)
  p.globalAlpha=1
}

function concrete() {
  const size=1536, random=pavingRandom(7143)
  const p=paper(size)
  p.fillStyle='#7d7972'
  p.fillRect(0,0,size,size)
  patina(p,size,size,208,[[17,.064],[42,.054],[110,.047],[292,.057],[691,.108]])
  p.translate(size/2,size/2)
  p.scale(size/24,size/24)

  // Slightly different pours, sealed joints and a broken edge here and there.
  const seams=[-12,-9.17,-5.62,-2.36,1.36,5.03,8.48,12]
  for(let i=1;i<seams.length;i++) for(let j=1;j<seams.length;j++) {
    p.fillStyle=random()>.5?'rgba(246,242,217,.035)':'rgba(34,24,16,.061)'
    p.fillRect(seams[i-1],-seams[j],seams[i]-seams[i-1],seams[j]-seams[j-1])
  }
  for(let axis=0;axis<2;axis++) {
    for(const x of seams) {
      p.fillStyle='#413d38'
      p.fillRect(x-.009,-12,.018,24)
      p.fillStyle='#a6a399'
      p.fillRect(x+.01,-12,.012,24)
      for(let i=0;i<114;i++) {
        const z=24*random()-12
        p.fillStyle='rgba(29,20,19,.3)'
        p.fillRect(x-.028*random(),z,.015+random()*.046,random()*.12)
      }
    }
    p.rotate(Math.PI/2)
  }
  function split(x,z,dir,steps,thickness) {
    const points=[[x,z]]
    for(let i=0;i<steps;i++) {
      dir+=(random()-.5)*.8
      x+=Math.cos(dir)*.086+(random()-.5)*.05
      z+=Math.sin(dir)*.086+(random()-.5)*.05
      points.push([x,z])
      if(thickness>.012 && random()<.071) split(x,z,dir+.79,7,.009)
    }
    line(p,'rgba(38,28,21,.56)',thickness,points)
  }
  for(let i=0;i<54;i++) {
    split(seams[Math.floor(random()*7)],random()*22-11,random()*6.28,5+random()*22,.021)
  }
  p.rotate(Math.PI)
  inspectionBay(p,pavingRandom(391))

  // Pressed black rubber, oil from previous jobs, and the polished path
  // leading in through the two rolling doors.
  for(const side of [-1,1]) {
    for(let i=0;i<64;i++) {
      const drift=side*.755+(random()-.5)*.54
      const end=(random()-.5)*3.3
      const start=-12+random()*8
      const opacity=.008+random()*.04
      line(p,'rgba(26,21,17,'+opacity+')',.042+random()*.13,
        [[drift+(random()-.5)*.49,start],[drift,-3.4],[drift,end]])
    }
    for(const z of [-1.22,1.22]) {
      pool(p,side*.748,z,.233,.445,'rgba(18,16,13,.61)')
    }
  }
  for(let i=0;i<182;i++) {
    const x=(random()-.5)*22,z=(random()-.5)*22
    const radius=.07+random()*.8
    pool(p,x,z,radius,radius*(.5+random()),'rgba(36,31,25,.22)',random()*3)
    p.fillStyle='rgba(41,32,28,.32)'
    for(let n=0;n<21;n++) {
      const r=random()*.029
      p.beginPath()
      p.arc(x+(random()-.5)*radius,z+(random()-.5)*radius,r,0,Math.PI*2)
      p.fill()
    }
  }
  for(let i=0;i<2450;i++) {
    const x=(random()-.5)*24,z=(random()-.5)*24
    line(p,i%3?'rgba(38,31,25,.24)':'rgba(231,228,203,.29)',.005+random()*.011,
      [[x,z],[x+(random()-.5)*.27,z+(random()-.5)*.32]])
  }
  for(let side=0;side<4;side++) {
    p.fillStyle=gradient(p,0,-12,0,-7.1,[[0,'rgba(12,13,12,.96)'],[.32,'rgba(31,25,19,.61)'],[1,'rgba(32,23,20,0)']])
    p.fillRect(-12,-12,24,4.9)
    for(let i=0;i<30;i++) pool(p,random()*24-12,-11.03,1.3,1.67,'rgba(14,12,11,.42)')
    p.rotate(Math.PI/2)
  }
  return printMap(p)
}

function chips() {
  const n=512, r=pavingRandom(761)
  const h=detail(n,n,169,184,r)
  const rough=detail(n,n,16,19,r)
  const grain=new Float32Array(h.length)
  for(let i=0;i<h.length;i++) {
    const grit=r()+r()-1
    grain[i]=.32*grit+.17*h[i]+.175*rough[i]
  }
  const map=reliefMap(grain,n,n)
  for(let i=0;i<grain.length;i++) {
    map.image.data[4*i+3]=T.MathUtils.clamp(126+grain[i]*136+rough[i]*23,0,255)
  }
  map.repeat.set(7.75,7.75)
  return map
}

export function workshopFloor(group) {
  const material=new T.MeshStandardMaterial({
    map:concrete(), normalMap:chips(), normalScale:new T.Vector2(.44,.44),
    roughness:.58, metalness:.08
  })
  const uniforms={
    floorReflection:{value:null},
    reflectionVP:{value:new T.Matrix4()},
    reflectReady:{value:0}
  }
  material.customProgramCacheKey=()=> 'service-bay'
  material.onBeforeCompile=shader=>{
    Object.assign(shader.uniforms,uniforms)
    shader.vertexShader=`
      uniform mat4 reflectionVP;
      varying vec4 floorClip;
      varying vec3 floorPoint;
    `+shader.vertexShader.replace('#include <project_vertex>',`
      #include <project_vertex>
      floorPoint=(modelMatrix*vec4(transformed,1.)).xyz;
      floorClip=reflectionVP*vec4(floorPoint,1.);
    `)
    shader.fragmentShader=`
      uniform sampler2D floorReflection;
      uniform float reflectReady;
      varying vec4 floorClip;
      varying vec3 floorPoint;
    `+shader.fragmentShader
      .replace('#include <roughnessmap_fragment>',`
        #include <roughnessmap_fragment>
        vec4 grit=texture2D(normalMap,vNormalMapUv);
        float polish=1.-smoothstep(2.4,8.7,length(floorPoint.xz));
        roughnessFactor=clamp(.65-.17*polish + (grit.a-.5)*.48,.29,.86);
        diffuseColor.rgb*=.809+.398*grit.a;
      `)
      .replace('#include <opaque_fragment>',`
        if(reflectReady>.5) {
          vec2 uv=floorClip.xy/max(.01,floorClip.w)*.5+.5;
          float edge=min(min(uv.x,1.-uv.x),min(uv.y,1.-uv.y));
          vec2 bend=(grit.xy-.5)*vec2(.041,.085);
          vec3 ray=normalize(cameraPosition-floorPoint);
          float angle=pow(1.-clamp(ray.y,0.,1.),4.);
          float mip=1.56+1.46*roughnessFactor;
          vec3 gloss=textureLod(floorReflection,uv+bend,mip).rgb;
          float amount=(.029+.102*polish+.216*angle)*(.57+.59*grit.a);
          outgoingLight=mix(outgoingLight,gloss,amount*smoothstep(.0,.09,edge));
        }
        #include <opaque_fragment>
      `)
  }
  const mesh=new T.Mesh(new T.PlaneGeometry(24,24).rotateX(-Math.PI/2),material)
  mesh.name='Workshop · polished concrete'
  mesh.receiveShadow=true
  group.add(mesh)
  return {mesh,uniforms}
}
