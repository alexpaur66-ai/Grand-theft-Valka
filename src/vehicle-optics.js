import * as T from 'three'
import { watchSky } from './vehicle-finish.js'

// The four bowls at each end have a slightly convex glass cover. Concentric
// prisms on the rear lenses and straight flutes on the headlights are shaded
// analytically, fading out as they get smaller than a pixel.
function lenses(){
  const points=[],codes=[],indices=[]
  function vertex(x,y,z,u,v,kind,side){
    const i=points.length/3
    points.push(x,y,z)
    codes.push(u,v,kind,side)
    return i
  }
  function round(kind,side,x,y,z,r,depth){
    const centre=vertex(x,y,z+depth,0,0,kind,side)
    const n=28
    for(let j=1;j<=3;j++)for(let i=0;i<n;i++){
      const angle=Math.PI*2*i/n, d=j/3
      const u=d*Math.cos(angle),v=d*Math.sin(angle)
      const a=vertex(x+r*u,y+r*v,z+depth*(1-d*d),u,v,kind,side)
      const b=i===n-1?a-n+1:a+1
      if(j===1)indices.push(centre,a,b)
      else indices.push(a-n,a,b,b,b-n,a-n)
    }
  }
  function rectangle(side,kind,x,y,z,w,h,dx,dz){
    const a=points.length/3
    for(const v of [-1,1])for(const u of [-1,1]){
      vertex(side*x+dx*u*w,y+v*h,z+dz*u*w,u,v,kind,side)
    }
    indices.push(a,a+1,a+2,a+1,a+3,a+2)
  }
  for(const s of [-1,1]){
    round(0,s,.436*s,.506,-2.113,.067,-.017)
    round(0,s,.627*s,.506,-2.113,.085,-.021)
    round(1,s,.431*s,.558,2.105,.084,.019)
    round(2,s,.635*s,.558,2.105,.084,.019)
    rectangle(s,3,.546,.241,-2.092,.1,.019,1,0)
    rectangle(s,3,.866,.541,-1.757,.042,.017,.174*s,1)
  }
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute(points,3))
  geo.setAttribute('lampCode',new T.Float32BufferAttribute(codes,4))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

function lampMaterial(uniforms){
  const mat=new T.MeshStandardMaterial({roughness:.19,metalness:.14,side:T.DoubleSide})
  mat.customProgramCacheKey=()=> 'vltava-optics'
  mat.onBeforeCompile=shader=>{
    Object.assign(shader.uniforms,uniforms)
    shader.vertexShader='attribute vec4 lampCode;varying vec4 lens;\n'+shader.vertexShader.replace(
      '#include <begin_vertex>', '#include <begin_vertex>\n lens=lampCode;')
    shader.fragmentShader=`
      varying vec4 lens;
      uniform vec4 lighting;
      uniform float indicator;
      float fluting(float a,float width){
        return cos(a)*(1.-smoothstep(1.7,4.1,width));
      }
    `+shader.fragmentShader.replace('#include <opaque_fragment>',`
      vec2 q=lens.xy;
      float r=length(q);
      float px=length(fwidth(q));
      float rib=fluting(r*84.,px*64.);
      float stripe=fluting(q.x*51.,px*43.);
      float lowBeam=lighting.x,brake=lighting.y,reverse=lighting.z,night=lighting.w;
      float turn=step(.5,indicator*lens.w);
      float ring=1.-smoothstep(.046,.18,abs(r-.76));
      vec3 red=vec3(1.,.004,.0007);
      vec3 amber=vec3(1.,.35,.025);
      vec3 white=vec3(1.,.912,.69);
      vec3 bowl=vec3(0.);
      if(lens.z<.5){
        float spread=exp(-r*r*5.);
        float reflector=.29+.11*stripe+.14*ring+.22*spread;
        reflector*=1.-.39*smoothstep(.85,1.,r);
        float beam=lowBeam*(.29+1.31*night)*(.72+stripe*.29+spread*3.23+ring*.51);
        bowl=reflector*(1.-.84*night)*vec3(.69,.75,.81)+beam*white;
        // Narrow diffuser bars under the lamp filament.
        bowl*=1.-.22*smoothstep(.87,.982,cos(18.*q.y))*(1.-smoothstep(.1,.34,px));
      }else if(lens.z<2.5){
        float field=.126+.036*rib+.015*stripe+.095*ring-.046*q.y;
        float rear=lowBeam*(.047+night*.136)+brake*.569;
        float halo=rear*(1.+.23*rib+1.18*ring+exp(-r*r*5.));
        bowl=red*(field*(1.-.63*night)+halo);
        float edge=1.-smoothstep(.88,1.,r);
        bowl*=.42+.58*edge;
        float inset=1.-smoothstep(.38-px*.5,.40+px*.5,r);
        if(lens.z<1.5){
          vec3 clearLens=vec3(.283,.335,.37)*(.79+.16*stripe+.31*rib)*(1.-.82*night);
          bowl=mix(bowl,clearLens+white*reverse*(2.5+.55*stripe),inset);
        }else{
          vec3 reflector=red*(field+.38*rear)+amber*turn*(2.7+.55*stripe);
          bowl=mix(bowl,reflector,inset);
        }
        bowl+=vec3(.24,.18,.11)*(.67-.37*night)*(1.-smoothstep(.009,.027+px*.5,abs(r-.415)));
      }else{
        bowl=amber*((.39-.26*night)+turn*2.7)*(.86+.14*stripe);
      }
      float flare=exp(-64.*dot(q-vec2(-.21,.66),q-vec2(-.21,.66)));
      outgoingLight=bowl+totalSpecular*.47+vec3(flare*(.114-.093*night));
      #include <opaque_fragment>
    `)
  }
  return mat
}

// A single batch of soft, depth-tested halos. The rear lights are masked
// when the camera moves in front of the car, even at grazing angles.
function glow(uniforms){
  const xyz=[],codes=[]
  for(const s of [-1,1]){
    xyz.push(.431*s,.558,2.148,.635*s,.558,2.148,.627*s,.506,-2.15)
    codes.push(1,s,2,s,0,s)
  }
  const g=new T.InstancedBufferGeometry().copy(new T.PlaneGeometry())
  g.setAttribute('lamp',new T.InstancedBufferAttribute(new Float32Array(xyz),3))
  g.setAttribute('bulb',new T.InstancedBufferAttribute(new Float32Array(codes),2))
  g.instanceCount=xyz.length/3
  const mesh=new T.Mesh(g,new T.ShaderMaterial({
    transparent:true,blending:T.AdditiveBlending,depthWrite:false,uniforms,
    vertexShader:`
      attribute vec3 lamp;
      attribute vec2 bulb;
      uniform vec4 lighting;
      uniform float indicator;
      varying vec2 uv0;
      varying vec3 power;
      void main(){
        vec4 v=modelViewMatrix*vec4(lamp,1.);
        vec3 axis=normalize(modelViewMatrix[2].xyz)*sign(lamp.z);
        float face=smoothstep(.01,.83,dot(axis,normalize(-v.xyz)));
        float night=lighting.w;
        if(bulb.x<.5){
          power=lighting.x*vec3(1.,.724,.386)*(.155+.516*night);
        }else{
          power=vec3(1.,.024,.007)*(.027*lighting.x+night*.073*lighting.x+.32*lighting.y);
          if(bulb.x<1.5)power+=vec3(.57,.59,.56)*lighting.z;
          if(bulb.x>1.5)power+=vec3(.43,.15,.016)*step(.5,bulb.y*indicator);
        }
        power*=face;
        uv0=position.xy*2.;
        v.xy+=position.xy*(bulb.x<.5?1.16:.67);
        v.z+=.048;
        gl_Position=projectionMatrix*v;
      }`,
    fragmentShader:`
      varying vec2 uv0;
      varying vec3 power;
      void main(){
        float d=dot(uv0,uv0);
        float alpha=exp(-6.*d)*.37+exp(-29.*d)*.6;
        alpha+=.071*exp(-abs(uv0.y)*56.-abs(uv0.x)*2.5);
        gl_FragColor=vec4(power,alpha);
        #include <colorspace_fragment>
      }`
  }))
  g.boundingSphere=new T.Sphere(new T.Vector3(0,.52,0),2.84)
  mesh.layers.set(1)
  mesh.userData.cosmetic=true
  return mesh
}

export function coupeLamps(body){
  const lighting=new T.Vector4(0,0,0,0)
  const uniforms={lighting:{value:lighting},indicator:{value:0}}
  const mat=watchSky(lampMaterial(uniforms),index=>{lighting.w=[0,.44,1][index]})
  const covers=new T.Mesh(lenses(),mat)
  covers.name='Light clusters'
  const halos=glow(uniforms)
  body.add(covers,halos)
  let timer=0,turn=0,start=0
  return function update(dt,car,time){
    if(car.active&&Math.abs(car.steer)>.148&&!car.reversing){
      const s=Math.sign(car.steer)
      if(s!==turn)start=time
      turn=s
      timer=.46
    }else{
      timer=Math.max(0,timer-dt)
      if(!timer||!car.active||car.reversing)turn=0
    }
    const signal=(time-start)%.76<.38?turn:0
    uniforms.indicator.value=signal
    lighting.x=car.active?1:0
    lighting.y=car.brake?1:0
    lighting.z=car.reversing?1:0
    halos.visible=!!(car.active||car.brake||car.reversing)
    return signal
  }
}
