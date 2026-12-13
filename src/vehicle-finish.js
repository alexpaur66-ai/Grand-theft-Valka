import * as T from 'three'

// A street-sized projection of the houses gives a moving reflection even
// when the buildings are off screen. The atlas is a simplified set, not a
// second rendering of the city. Both halves share the same windows.
let houses, beads
function streetAtlas(){
  if(houses)return houses
  const c=document.createElement('canvas')
  c.width=c.height=1024
  const p=c.getContext('2d')
  const rect=(color,x,y,w,h)=>{
    p.fillStyle=color
    p.fillRect(x,y,w,h)
  }
  for(const night of [true,false]){
    p.save()
    p.translate(0,night?0:512)
    const sky=p.createLinearGradient(0,0,0,245)
    sky.addColorStop(0,night?'#233249':'#b4d2ec')
    sky.addColorStop(1,night?'#54516a':'#ffe6c1')
    rect(sky,0,0,1024,512)
    for(let i=0;i<8;i++){
      const left=i*128
      const top=[112,67,85,99,66,119,70,94][i]
      const rows=top<100?5:4
      const height=(411-top)/rows
      const stone=night?'#36384a':['#edd6b8','#d6ab81','#af8770','#fee6b8','#c0b49a','#b79a83','#f1ca8c','#bbb3a7'][i]
      const cream=night?'#535971':'#fff4d4'
      const shadow=night?'#171a25':'#735843'
      rect(shadow,left,top-23,128,458-top)
      rect(night?'#322839':'#9e5331',left,top-22,127,23)
      rect(shadow,left+14,top-37,8,19)
      rect(cream,left+13,top-38,10,3)
      rect(stone,left,top,125,411-top)
      for(let j=0;j<rows;j++){
        const y=top+j*height
        rect(shadow,left,y,128,5)
        rect(cream,left,y,128,2)
        for(let k=0;k<3;k++){
          const x=left+11+k*40,h=height-25
          const on=(i*17+j*31+k*11)%7<3
          rect(cream,x-3,y+10,29,h+9)
          rect(shadow,x,y+14,24,h)
          const light=p.createLinearGradient(0,y+14,0,y+14+h)
          light.addColorStop(0,night?(on?'#fac581':'#131927'):'#a0a9b0')
          light.addColorStop(1,night?(on?'#a95324':'#090b13'):'#13202a')
          rect(light,x+2,y+16,20,h-4)
          rect(shadow,x+11,y+16,2,h-4)
          rect(shadow,x,y+25,24,2)
          rect(shadow,x-3,y+19+h,29,3)
        }
      }
      const shop=night?'#102028':['#1f3939','#532c1d','#242c27','#532224'][i%4]
      rect(shop,left,408,128,103)
      rect(cream,left,402,128,5)
      rect(shadow,left,406,128,3)
      rect(night?'#ffcd85':'#eed6b3',left+14,420,101,2)
      for(let j=0;j<4;j++){
        const x=left+6+30*j
        const pane=p.createLinearGradient(0,435,0,486)
        pane.addColorStop(0,night?'#fff5b4':'#97816e')
        pane.addColorStop(.47,night?'#eb8f46':'#484144')
        pane.addColorStop(1,night?'#7d411b':'#1f2226')
        rect(pane,x,435,24,53)
        rect(shop,x+6,460,12,28)
        rect(shop,x,474,24,3)
      }
      rect(cream,left,503,128,3)
      rect(shadow,left,506,128,6)
    }
    p.restore()
  }
  houses=new T.CanvasTexture(c)
  houses.colorSpace=T.SRGBColorSpace
  houses.wrapS=T.RepeatWrapping
  return houses
}

// A tile of capillary beads. RG stores the signed tangent of the water
// surface, B the glint along the lower edge and A the fine paint grain.
export function rainBeads(){
  if(beads)return beads
  const size=512,data=new Uint8Array(size*size*4)
  let seed=1974
  const rnd=()=>(seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296
  for(let i=0;i<data.length;i+=4){
    data[i]=data[i+1]=128
    data[i+3]=255*rnd()
  }
  for(let i=0;i<2700;i++){
    const x=rnd()*size,y=rnd()*size
    const radius=.56+4.57*rnd()**4,h=radius*(1+rnd()**3*.9)
    for(let v=Math.floor(y-h);v<=y+h;v++)for(let u=Math.floor(x-radius);u<=x+radius;u++){
      const dx=(u-x)/radius,dy=(v-y)/h,d=dx*dx+dy*dy
      if(d>1)continue
      const j=((u&(size-1))+size*(v&(size-1)))*4
      data[j]=128+122*dx
      data[j+1]=128+122*dy
      data[j+2]=240*Math.min(1,.14+.7*d+Math.max(0,-dy)*.24)
    }
  }
  beads=new T.DataTexture(data,size,size)
  beads.generateMipmaps=true
  beads.minFilter=T.LinearMipmapLinearFilter
  beads.magFilter=T.LinearFilter
  beads.wrapS=beads.wrapT=T.RepeatWrapping
  beads.needsUpdate=true
  return beads
}

// Sharing the four closest lamp positions avoids a city full of point lights.
// Only the player's car has an extra specular response to individual lamps.
export function carLamps(solids){
  const lamps=solids.filter(o=>o.lamp)
  const positions=Array.from({length:4},()=>new T.Vector4(0,1,0,0))
  const distances=new Float32Array(4)
  let x=Infinity,z=Infinity
  function move(car){
    if(!Number.isFinite(car?.x)||!Number.isFinite(car.z)||Math.abs(x-car.x)+Math.abs(z-car.z)<.32)return
    x=car.x
    z=car.z
    distances.fill(28**2)
    for(const light of positions)light.w=0
    for(const lamp of lamps){
      const d=(lamp.x-x)**2+(lamp.z-z)**2
      if(d>=distances[3])continue
      let k=3
      for(;k>0&&d<distances[k-1];k--){
        distances[k]=distances[k-1]
        positions[k].copy(positions[k-1])
      }
      distances[k]=d
      positions[k].set(lamp.x,lamp.lamp,lamp.z,1)
    }
  }
  return {positions,move}
}

// Materials share the current sky, including those created before the GT.
// Keep callbacks off userData so material clones remain serializable.
const receivers=new WeakMap()
export function watchSky(material,fn){
  receivers.set(material,fn)
  return material
}
export function vehicleSky(scene,index,quality){
  const changes=new Set()
  scene.traverse(o=>{
    const change=receivers.get(o.material)
    if(change)changes.add(change)
  })
  for(const change of changes)change(index,quality)
}

const reflectionGLSL=`
  varying vec3 carPoint,modelPoint;
  uniform sampler2D arcade;
  uniform vec3 vehicleLight;
  #ifdef VEHICLE_MIRROR
    uniform sampler2D rearFeed;
    uniform float liveFeed;
  #endif
  #ifdef GT_FINISH
    uniform sampler2D drops;
    uniform vec4 lampAt[4];
  #endif

  #ifdef VEHICLE_STUDIO
  uniform samplerCube workshop;
  uniform vec3 streetCentre;
  vec3 surroundings(vec3 p,vec3 r,float blur){
    if(streetCentre.y>0.){
      // Approximate the two street walls and ground where this reflection
      // lands. A single probe at the centre otherwise slides across doors
      // and chrome as if all the surrounding buildings were infinitely far.
      vec2 grid=vec2(106.*floor(p.x/106.+.5),p.z<0.?-78.:(p.z<146.?78.:214.));
      vec2 delta=p.xz-grid;
      vec2 width=vec2(grid.x<10.&&abs(p.z)<65.?8.15:9.5,9.5);
      vec2 castTo=(width-sign(r.xz)*delta)/max(vec2(.005),abs(r.xz));
      vec2 mask=1.-smoothstep(width-.5,width,abs(delta));
      if(grid.x>200.&&r.x>0.)castTo.x+=68./max(r.x,.01);
      castTo=mix(vec2(190.),castTo,mask);
      float t=min(castTo.x,castTo.y);
      if(r.y<-.025)t=min(t,-p.y/r.y);
      vec3 towards=normalize(p+max(t,.18)*r-streetCentre);
      vec3 bounced=textureCube(workshop,towards,blur*.43).rgb;
      return bounced*1.11;
    }
    return textureCube(workshop,r,.87*blur).rgb;
  }
  #else
  // Intersect a reflected ray with the two rows of façades enclosing
  // this block. Distances are in the same frame as the street layout.
  vec3 surroundings(vec3 p,vec3 r,float blur){
    float night=vehicleLight.x;
    float blueHour=vehicleLight.y;
    vec2 grid=vec2(106.*floor(p.x/106.+.5),p.z<0.?-78.:(p.z<146.?78.:214.));
    vec2 delta=p.xz-grid;
    vec2 width=vec2(grid.x<10.&&abs(p.z)<65.?8.15:9.5,9.5);
    vec2 castTo=(width-sign(r.xz)*delta)/max(vec2(.005),abs(r.xz));
    vec2 mask=1.-smoothstep(width-.5,width,abs(delta));
    // The eastern side of the quay looks across the river.
    if(grid.x>200.&&r.x>0.)castTo.x+=68./max(r.x,.01);
    castTo=mix(vec2(190.),castTo,mask);
    float t=min(castTo.x,castTo.y);
    vec3 hit=p+t*r;
    bool eastWest=castTo.x<castTo.y;
    float u=eastWest?hit.z:hit.x+22.;
    float gap=eastWest?min(abs(abs(u)-78.),abs(u-214.)):abs(mod(hit.x+53.,106.)-53.);
    float tree=step(114.,hit.x)*step(hit.x,204.)*step(86.,hit.z)*step(hit.z,206.);
    float height=mix(22.,11.,tree);
    vec2 uv=vec2(u/55.,.002+clamp(hit.y/height,0.,1.)*.495);
    vec3 day=texture2D(arcade,uv,blur).rgb;
    vec3 lit=texture2D(arcade,uv+vec2(0.,.5),blur).rgb;
    vec3 wall=mix(day*(eastWest&&r.x>0.?.72:1.04),lit*1.35,night);
    wall=mix(wall,vec3(.11,.205,.065)*(.28+day.g)*(1.-.84*night),tree);
    vec3 high=mix(vec3(.30,.57,.97),vec3(.095,.185,.34),blueHour);
    vec3 rim=mix(vec3(1.48,1.26,.97),vec3(1.31,.565,.23),blueHour);
    vec3 sky=mix(rim,high,smoothstep(.04,.9,r.y));
    sky=mix(sky,vec3(.069,.135,.26)*(.98-.57*max(0.,r.y)),night);
    float shown=smoothstep(.0,.48,hit.y)*(1.-smoothstep(height*.83,height,hit.y));
    #ifdef VEHICLE_MIRROR
      shown*=(.73+.27*smoothstep(8.9,10.4,gap))*(1.-smoothstep(41.,78.,t));
    #else
      shown*=smoothstep(8.9,10.4,gap)*(1.-smoothstep(58.,136.,t));
    #endif
    vec3 pavement=mix(vec3(.114,.096,.082),vec3(.021,.025,.041),night);
    return mix(pavement,mix(sky,wall,shown),smoothstep(-.074,.018,r.y));
  }
  #endif
`

// A custom specular lobe complements Three's direct sun and shadow lighting.
// It is expressed in linear light and runs before tone mapping in either pass.
const finishGLSL=`
  vec3 normalWorld=inverseTransformDirection(normal,viewMatrix);
  vec3 incident=normalize(carPoint-cameraPosition);
  float night=vehicleLight.x;
  vec3 ray=reflect(incident,normalWorld);
  float grazing=pow(1.-clamp(dot(normalWorld,-incident),0.,1.),4.);
  vec3 localLight=vec3(0.);
  float grain=0.,bead=0.;
  #ifdef GT_FINISH
    if(vehicleLight.z>.5){
      vec2 uv=modelPoint.xy+modelPoint.z*vec2(.793,-.533);
      vec4 water=texture2D(drops,uv*2.35);
      grain=water.a-.5;
      if(night>.0||vehicleLight.y>.0){
        float wet=night>.5?1.:.63;
        ray=normalize(ray+vec3(water.rg-.502,0.)*wet*.19);
        bead=max(0.,water.b-.131)*wet;
      }
    }
    if(night>.0||vehicleLight.y>.0){
      for(int i=0;i<4;i++){
        vec3 light=lampAt[i].xyz-carPoint;
        float d2=max(dot(light,light),.01);
        light*=inversesqrt(d2);
        float spec=clamp(dot(ray,light),0.,1.);
        float ndl=max(0.,dot(normalWorld,light));
        float strength=(.19+.81*night)*lampAt[i].w/(d2+4.);
        localLight+=vec3(1.,.51,.188)*(pow(spec,91.)*13.+pow(spec,553.)*58.+ndl*1.38)*strength;
      }
    }
  #endif
  vec3 sheen=surroundings(carPoint,ray,VEHICLE_BLUR)+localLight;
  vec3 flake=vec3(.83,.88,1.)*bead*(.039+max(ray.y,0.)*.32);
  #ifdef VEHICLE_MIRROR
    // A very small convex quarter mirror. Its wide rear-facing field and the
    // body-coloured shoulder are independent of the polished chrome frame.
    vec2 uv=vec2((modelPoint.x+.667)/.077,(modelPoint.y+.117)/.053);
    vec3 eyeRay=normalize(vec3(-.295+uv.x*.577,.069+uv.y*.40,1.));
    vec3 rear=inverseTransformDirection(eyeRay,viewMatrix);
    vec3 scene=surroundings(carPoint,rear,-.72);
    vec3 foot=carPoint-rear*carPoint.y/min(rear.y,-.014);
    float rails=abs(abs(foot.x)-.712);
    float line=(1.-smoothstep(.028,.083,rails))*(1.-smoothstep(66.,76.,abs(foot.z)));
    vec3 road=mix(vec3(.128,.134,.137),vec3(.023,.037,.063),night);
    road+=vec3(.34,.38,.42)*line*(1.-.83*night);
    scene=mix(road,scene,smoothstep(-.112,.018,rear.y));
    if(liveFeed>.5){
      vec2 at=vec2(.727-.264*uv.x,.495+.443*uv.y);
      at+=vec2(.018,-.015)*dot(uv,uv);
      scene=texture2D(rearFeed,clamp(at,vec2(.003),vec2(.997))).rgb;
    }
    float edge=.821+.166*uv.y;
    float shoulder=smoothstep(edge-.025,edge+.025,uv.x)*(1.-smoothstep(.14,.37,uv.y));
    vec3 side=diffuseColor.rgb*(.65-.45*night)*(.72+uv.y*.24);
    side+=vec3(.67,.58,.47)*(1.-smoothstep(.01,.08,abs(uv.y-.112)))*(1.-.54*night);
    outgoingLight=mix(scene*vec3(.72,.84,.93),side,shoulder)+vec3(.009,.014,.017);
  #elif defined(VEHICLE_GLASS)
    // Feather the cabin tint at grazing angles. The transmitted image is
    // retained so the driver and the warm tram interior show through.
    outgoingLight=outgoingLight*.34+sheen*(.46+.33*grazing)+flake;
    diffuseColor.a=clamp(opacity+.36*grazing+.12*bead,.22,.94);
  #elif defined(VEHICLE_CHROME)
    outgoingLight=outgoingLight*.47+sheen*diffuseColor.rgb*(.91+.25*grazing)+flake;
  #else
    float dirt=1.-smoothstep(.16,.68,modelPoint.y);
    float depth=mix(.63,1.,smoothstep(.17,.72,modelPoint.y));
    outgoingLight*=depth*(1.+grain*(.024+.136*dirt));
    float brightness=max(max(diffuseColor.r,diffuseColor.g),diffuseColor.b);
    float gloss=smoothstep(.009,.058,brightness);
    float coat=(.081+.27*grazing)*(.15+.85*gloss)*(1.-dirt*.57);
    #ifdef VEHICLE_STUDIO
      coat*=1.33;
    #endif
    outgoingLight=outgoingLight*(1.-coat*.36)+sheen*coat+flake*.79;
    outgoingLight+=localLight*(.047+.29*gloss)*diffuseColor.rgb;
  #endif
`

export function enamel(kind,options={},lights){
  const glazing=kind==='glass'
  const mat=new T.MeshStandardMaterial({
    vertexColors:true,side:T.DoubleSide,
    roughness:glazing?.18:.26,metalness:glazing?.04:.17,
    transparent:glazing,opacity:glazing?.42:1,depthWrite:!glazing,...options
  })
  if(glazing)mat.forceSinglePass=true
  const uniforms={
    arcade:{value:streetAtlas()},
    vehicleLight:{value:new T.Vector3(0,0,1)}
  }
  if(kind==='mirror'){
    uniforms.rearFeed={value:null}
    uniforms.liveFeed={value:0}
    mat.setRearView=texture=>{
      uniforms.rearFeed.value=texture
      uniforms.liveFeed.value=texture?1:0
    }
  }
  // Retain both uniforms across program switches. Three caches the two
  // shader variants on the same material, including the striped kits.
  const workshop={value:null}
  if(lights){
    uniforms.workshop=workshop
    uniforms.streetCentre={value:new T.Vector3()}
    mat.setStudio=texture=>{
      const recompile=Boolean(texture)!==Boolean(workshop.value)
      workshop.value=texture
      const center=texture?.userData?.streetCentre
      if(center)uniforms.streetCentre.value.copy(center)
      else uniforms.streetCentre.value.set(0,0,0)
      if(recompile)mat.needsUpdate=true
    }
    uniforms.drops={value:rainBeads()}
    uniforms.lampAt={value:lights.positions}
  }
  const kindFlag=glazing?'#define VEHICLE_GLASS':kind==='chrome'?'#define VEHICLE_CHROME':kind==='mirror'?'#define VEHICLE_MIRROR':''
  const blur=glazing?'.72':kind==='chrome'?'1.29':lights?'1.17':'1.91'
  mat.customProgramCacheKey=()=>`vehicle-${kind}-${!!lights}-${!!workshop.value}`
  mat.onBeforeCompile=shader=>{
    Object.assign(shader.uniforms,uniforms)
    shader.vertexShader='varying vec3 carPoint,modelPoint;\n'+shader.vertexShader.replace(
      '#include <project_vertex>',`
        #include <project_vertex>
        modelPoint=position;
        #ifdef USE_INSTANCING
          carPoint=(modelMatrix*instanceMatrix*vec4(transformed,1.)).xyz;
        #else
          carPoint=(modelMatrix*vec4(transformed,1.)).xyz;
        #endif
      `)
    shader.fragmentShader=`
      ${kindFlag}
      ${workshop.value?'#define VEHICLE_STUDIO':''}
      ${lights?'#define GT_FINISH':''}
      #define VEHICLE_BLUR ${blur}
      ${reflectionGLSL}
    `+shader.fragmentShader.replace('#include <opaque_fragment>',finishGLSL+'\n#include <opaque_fragment>')
  }
  return watchSky(mat,(index,quality)=>{
    uniforms.vehicleLight.value.set([0,.31,1][index],index===1?1:0,quality==='low'?0:1)
  })
}
