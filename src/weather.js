import * as T from 'three'

// One shared map of light falling on the pavement, evaluated in metres.
// The pools are baked once from the same lamp positions as the street props.
function lightMap(lamps){
  const canvas=document.createElement('canvas')
  canvas.width=1024
  canvas.height=1280
  const p=canvas.getContext('2d')
  p.fillStyle='#000'
  p.fillRect(0,0,1024,1280)
  p.scale(4,4)
  p.translate(19,91)
  p.globalCompositeOperation='lighter'
  for(const {x,z,lamp} of lamps){
    const r=lamp*1.72
    const light=p.createRadialGradient(x,z,0,x,z,r)
    light.addColorStop(0,'#ff9944')
    light.addColorStop(.24,'#df8438')
    light.addColorStop(.6,'#562907')
    light.addColorStop(1,'#000')
    p.fillStyle=light
    p.fillRect(x-r,z-r,r*2,r*2)
  }
  const map=new T.CanvasTexture(canvas)
  map.flipY=false
  return map
}
function patina(){
  const data=new Uint8Array(256*256*4)
  let seed=8078
  for(let i=0;i<data.length;i++){
    seed=Math.imul(seed,1664525)+1013904223>>>0
    data[i]=seed>>>24
  }
  const tex=new T.DataTexture(data,256,256,T.RGBAFormat)
  tex.magFilter=T.LinearFilter
  tex.minFilter=T.LinearMipMapLinearFilter
  tex.generateMipmaps=true
  tex.wrapS=tex.wrapT=T.RepeatWrapping
  tex.needsUpdate=true
  return tex
}

function lampGlare(scene,lamps){
  const g=new T.InstancedBufferGeometry().copy(new T.PlaneGeometry(1,1))
  const points=lamps.flatMap(b=>[b.x,b.lamp,b.z])
  g.setAttribute('lamp',new T.InstancedBufferAttribute(new Float32Array(points),3))
  g.instanceCount=lamps.length
  const mat=new T.ShaderMaterial({
    uniforms:{night:{value:0}},
    vertexShader:`
      attribute vec3 lamp;
      varying vec2 uv0;
      void main(){
        vec4 v=viewMatrix*vec4(lamp,1.);
        uv0=position.xy*2.;
        v.xy+=position.xy*3.4;
        v.z+=.29;
        gl_Position=projectionMatrix*v;
      }`,
    fragmentShader:`
      varying vec2 uv0;
      uniform float night;
      void main(){
        float d=dot(uv0,uv0);
        float a=exp(-d*5.)*.18+exp(-d*75.)*.62+exp(-d*255.)*.9;
        a+=.063*exp(-abs(uv0.y)*85.-abs(uv0.x)*2.7);
        vec3 hue=mix(vec3(1.,.51,.19),vec3(1.,.91,.73),exp(-d*60.));
        gl_FragColor=vec4(hue,a*night);
        #include <colorspace_fragment>
      }`,transparent:true,blending:T.AdditiveBlending,depthWrite:false
  })
  const glow=new T.Mesh(g,mat)
  glow.frustumCulled=false
  glow.renderOrder=6
  glow.layers.set(1)
  scene.add(glow)
  return glow
}

function drizzle(scene){
  // Falling streaks wrap around the camera in world space. A stationary
  // drop stays in the same place when the camera rotates.
  const g=new T.BufferGeometry()
  const data=[]
  let seed=2009
  function rnd(){return (seed=Math.imul(seed,16807)>>>0)/4294967296}
  for(let i=0;i<5300;i++){
    const x=rnd()*46,y=rnd()*18,z=rnd()*46
    data.push(x,y,z,x,y,z)
  }
  g.setAttribute('position',new T.Float32BufferAttribute(data,3))
  const rain=new T.LineSegments(g,new T.ShaderMaterial({
    uniforms:{seconds:{value:0}},
    vertexShader:`
      uniform float seconds;
      varying float strength;
      void main(){
        float end=mod(float(gl_VertexID),2.);
        float speed=11.+fract(position.y)*5.;
        vec3 p=position;
        p.xz=mod(p.xz+seconds*vec2(.65,.2)-cameraPosition.xz,46.)-23.+cameraPosition.xz;
        p.y=mod(p.y-seconds*speed,18.);
        p+=end*vec3(-.009,.12+speed*.006,-.003);
        vec4 v=viewMatrix*vec4(p,1.);
        strength=(1.-end*.83)*smoothstep(.85,3.,-v.z)*(1.-smoothstep(12.,23.,-v.z));
        // The zinc bandstand roof shelters the audience. Cast the short
        // lee downwind so drops don't reappear partway down the steps.
        vec2 drip=p.xz-vec2(159.,146.)-vec2(.65,.2)*max(6.02-p.y,0.)/speed;
        if(p.y<6.02)strength*=smoothstep(7.67,7.88,length(drip));
        gl_Position=projectionMatrix*v;
      }`,
    fragmentShader:`
      varying float strength;
      void main(){gl_FragColor=vec4(.71,.81,.94,strength*.225);}`,
    transparent:true,depthWrite:false,blending:T.AdditiveBlending
  }))
  rain.frustumCulled=false
  rain.renderOrder=7
  scene.add(rain)
  return rain
}

function wetMaterial(mat,uniforms){
  const kind=mat.userData.wetSurface
  const previousKey=mat.customProgramCacheKey()
  const previous=mat.onBeforeCompile
  mat.customProgramCacheKey=()=>'rain-'+kind+'-'+previousKey
  mat.onBeforeCompile=(shader,renderer)=>{
    previous.call(mat,shader,renderer)
    Object.assign(shader.uniforms,uniforms)
    shader.vertexShader=`
      varying vec3 asphaltPoint;
      varying vec4 roadClip;
      uniform mat4 reflectionVP;
    `+shader.vertexShader.replace('#include <project_vertex>',`
      #include <project_vertex>
      asphaltPoint=(modelMatrix*vec4(transformed,1.)).xyz;
      roadClip=reflectionVP*vec4(asphaltPoint,1.);
    `)
    shader.fragmentShader=`
      varying vec3 asphaltPoint;
      varying vec4 roadClip;
      uniform sampler2D roadView,streetLamps,grit;
      uniform vec4 autoPose,tramPose,trafficPose[3];
      uniform float surfaceWater,dusk,mirrorOn,clockRain,engineOn,braking;
      vec3 wetLamps(vec2 p,vec4 pose,float lengthToNose,float stopLight){
        vec2 delta=p-pose.xy;
        if(dot(delta,delta)>1100.)return vec3(0.);
        float a=dot(delta,pose.zw);
        float b=abs(dot(delta,vec2(-pose.w,pose.z)));
        float along=a-lengthToNose;
        float spread=.59+max(along,0.)*.29;
        float cones=smoothstep(-.1,2.52,along)*(1.-smoothstep(3.,21.,along))*
          (1.-smoothstep(.17,1.,abs(b-.61)/spread));
        float rear=smoothstep(-.14,.36,-a-lengthToNose)*(1.-smoothstep(.36,4.4,-a-lengthToNose))*
          (1.-smoothstep(.15,1.18,abs(b-.57)));
        return vec3(1.,.79,.47)*cones*.38+vec3(1.,.029,.007)*rear*(.12+.39*stopLight);
      }
    `+shader.fragmentShader.replace('#include <opaque_fragment>',`
      if(surfaceWater>0.){
        vec2 p=asphaltPoint.xz;
        vec4 stain=texture2D(grit,p*.0035);
        vec4 speckle=texture2D(grit,p*.045);
        vec2 jitter=texture2D(grit,p*.23).rg-.5;
        float depression=stain.x*.55+texture2D(grit,p*.011).g*.28+speckle.r*.17;
        float puddle=smoothstep(.395,.66,depression);
        vec3 toSurface=asphaltPoint-cameraPosition;
        vec3 ray=normalize(toSurface);
        float dist=length(toSurface);
        float grazing=pow(clamp(1.+ray.y,0.,1.),4.);
        vec3 pools=texture2D(streetLamps,(p+vec2(19.,91.))/vec2(256.,320.)).rgb;
        vec2 proj=roadClip.xy/max(.01,roadClip.w)*.5+.5;
        vec2 wobble=(speckle.gb-.5)*vec2(.014,.032)+jitter*vec2(.011,.029);
        #ifdef USE_NORMALMAP
          vec2 smallSlope=texture2D(normalMap,vNormalMapUv).xy-.5;
          wobble+=smallSlope*vec2(.076,.124);
        #endif
        if(dusk>.9 && dist<24.){
          // A short expanding capillary wave. The phase and origin are
          // constant in world coordinates, even as the vehicle moves.
          vec2 q=p*2.7;
          vec4 cell=texture2D(grit,(floor(q)+.5)/256.);
          float t=fract(cell.z+clockRain*(1.12+.83*cell.w));
          vec2 delta=fract(q)-mix(vec2(.28),vec2(.72),cell.xy);
          float r=length(delta);
          float ring=r-t*.37;
          float amp=(1.-smoothstep(.0,.8,t))*(1.-smoothstep(.17,.28,r));
          amp*=puddle*(1.-smoothstep(8.,23.,dist));
          float wave=sin(85.*ring)*exp(-abs(ring)*21.);
          wobble+=delta/max(.018,r)*wave*amp*.044;
        }
        vec2 lookup=proj+wobble*mix(1.05,.235,puddle)*mix(.99,.27,smoothstep(4.,39.,dist));
        float edge=min(min(lookup.x,lookup.y),min(1.-lookup.x,1.-lookup.y));
        vec3 shine=vec3(.29,.32,.38)*(1.-.78*dusk);
        if(mirrorOn>.5){
          float mip=.26+(1.-puddle)*1.71+smoothstep(10.,55.,dist)*.55;
          vec2 uv=clamp(lookup,.003,.997);
          vec3 reflected=textureLod(roadView,uv,mip).rgb;
          if(mirrorOn>1.5){
            // Fine grooves spread bright reflections mostly along the
            // sightline. Retain the silhouettes on the smoother puddles.
            vec2 d=vec2(0.,(.0015+.007*(1.-puddle)));
            reflected=reflected*.54+.23*(textureLod(roadView,uv+d,mip).rgb+
               textureLod(roadView,uv-d,mip).rgb);
          }
          shine=mix(shine,reflected,smoothstep(0.,.052,edge));
        }
        float gloss=(.047+.24*puddle+(.128+.31*puddle)*grazing)*${(kind==='walk'||kind==='trim')?'.48':kind==='stone'?'.95':'1.'};
        float gritLoss=.46+.22*speckle.b+.105*(1.-puddle);
        vec3 dampSurface=outgoingLight*gritLoss;
        vec3 lampColor=pools*(.089+.09*puddle);
        lampColor+=wetLamps(p,autoPose,2.1,braking)*engineOn;
        lampColor+=wetLamps(p,tramPose,7.,.025)*.8;
        for(int beam=0;beam<3;beam++){
          lampColor+=wetLamps(p,trafficPose[beam],2.08,.06)*.57;
        }
        dampSurface+=lampColor*(.23+.72*dusk)*(.6+speckle.r*.4);
        outgoingLight=mix(outgoingLight,mix(dampSurface,shine,gloss),surfaceWater*${kind==='trim'?'.37':'1.'});
      }
      #include <opaque_fragment>
    `)
  }
}

export function createWeather(scene,renderer,solids,tram){
  const lamps=solids.filter(o=>o.lamp)
  scene.traverse(group=>{
    if(group.userData.wallLamps)lamps.push(...group.userData.wallLamps)
  })
  const traffic=solids.filter(o=>o.traffic)
  const glow=lampGlare(scene,lamps)
  const rain=drizzle(scene)
  const reflected=new T.PerspectiveCamera()
  const vp=new T.Matrix4(),up=new T.Vector3(0,1,0),aim=new T.Vector3()
  const target=new T.WebGLRenderTarget(640,360,{
    depthBuffer:true,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter,
    type:renderer.extensions.has('EXT_color_buffer_float')?T.HalfFloatType:T.UnsignedByteType
  })
  const surfaces=[]
  let last=-Infinity,weather=0,night=0,opponent=null
  const fields={
    reflectionVP:{value:vp},roadView:{value:target.texture},
    streetLamps:{value:lightMap(lamps)},grit:{value:patina()},
    trafficPose:{value:[new T.Vector4(),new T.Vector4(),new T.Vector4()]},
    tramPose:{value:new T.Vector4(1e4,1e4,0,1)},
    autoPose:{value:new T.Vector4()},surfaceWater:{value:0},dusk:{value:0},
    speed:{value:0},engineOn:{value:0},braking:{value:0},mirrorOn:{value:0},clockRain:{value:0}
  }
  const materials=new Set()
  scene.traverse(child=>{
    if(!child.material?.userData?.wetSurface)return
    surfaces.push(child)
    materials.add(child.material)
  })
  for(const mat of materials)wetMaterial(mat,fields)
  function select(index){
    weather=index
    night=[0,.47,1][index]
    glow.visible=true
    rain.visible=weather===2
    fields.surfaceWater.value=weather===0?0:1
    glow.material.uniforms.night.value=night||.12
    fields.dusk.value=night
    last=-Infinity
  }
  function drive(car,rival=null,rail=tram){
    opponent=rival
    if(!car)return
    fields.autoPose.value.set(car.x,car.z,Math.sin(car.heading),-Math.cos(car.heading))
    fields.engineOn.value=+car.active
    fields.speed.value=car.speed||0
    fields.braking.value=+car.brake
    if(rail)fields.tramPose.value.set(rail.x,rail.z,0,1)
  }
  function draw(camera,time,quality){
    fields.clockRain.value=rain.material.uniforms.seconds.value=time
    fields.mirrorOn.value=quality==='low'?0:quality==='medium'?1:2
    const here=camera.position
    function d2(body){return (body.x-here.x)**2+(body.z-here.z)**2}
    traffic.sort((a,b)=>d2(a)-d2(b))
    for(const [i,pose] of fields.trafficPose.value.entries()){
      // A sanctioned race clears the regular traffic. Slot one now
      // follows the RS so its headlights sweep across wet stone on turns.
      const vehicle=i===0&&opponent?.active&&opponent.phase<.8?opponent:traffic[i]
      if(!vehicle||d2(vehicle)>55**2)pose.set(1e4,1e4,0,1)
      else{
        const h=vehicle===opponent?vehicle.heading:vehicle.ahead(0).h
        pose.set(vehicle.x,vehicle.z,Math.sin(h),-Math.cos(h))
      }
    }
    if(!weather||quality==='low')return
    const width=Math.min(renderer.domElement.width,quality==='high'?960:512)
    const height=Math.round(width/Math.max(.7,camera.aspect))
    if(target.width!==width||target.height!==height){
      target.setSize(width,height)
      last=-Infinity
    }
    const interval=quality==='high'?1/30:1/18
    // A frozen photo still needs to update when the user orbits the car.
    if(time>last&&time-last<interval-1e-5)return
    last=time
    camera.updateMatrixWorld()
    reflected.position.copy(camera.position)
    reflected.position.y*=-1
    camera.getWorldDirection(aim).reflect(up).add(reflected.position)
    reflected.up.copy(camera.up).applyQuaternion(camera.quaternion).reflect(up)
    reflected.lookAt(aim)
    reflected.projectionMatrix.copy(camera.projectionMatrix)
    reflected.projectionMatrixInverse.copy(camera.projectionMatrixInverse)
    reflected.layers.mask=camera.layers.mask
    reflected.layers.disable(2)
    reflected.updateMatrixWorld()
    vp.multiplyMatrices(reflected.projectionMatrix,reflected.matrixWorldInverse)
    const previous=renderer.getRenderTarget()
    const old=renderer.shadowMap.autoUpdate
    const hidden=[...surfaces,rain,scene.getObjectByName('Navigation')].filter(o=>o?.visible)
    for(const obj of hidden)obj.visible=false
    renderer.shadowMap.autoUpdate=false
    try{
      renderer.setRenderTarget(target)
      renderer.render(scene,reflected)
    }finally{
      renderer.setRenderTarget(previous)
      renderer.shadowMap.autoUpdate=old
      for(const obj of hidden)obj.visible=true
    }
  }
  select(0)
  return {draw,drive,select,fields,get night(){return night}}
}
