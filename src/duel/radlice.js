import * as T from 'three'
import { carLamps, vehicleSky } from '../vehicle-finish.js'
import { contactTexture, vehicleLevels } from '../vehicle-geometry.js'
import { axle, Batch, blue, buildBody, ivory, rubber, scarlet, track, tyre } from './bodywork.js'

// Keep the tungsten bulbs and red brake filament in linear light. Both
// the post-processing renderer and the direct-to-screen fallback apply
// their tone curves once, at the end of each respective pipeline.
function lenses(){
  return new T.ShaderMaterial({
    vertexColors:true,side:T.DoubleSide,
    uniforms:{power:{value:new T.Vector2()}},
    vertexShader:`
      varying vec3 channel,point;
      void main(){
        channel=color;
        point=position;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }
    `,
    fragmentShader:`
      varying vec3 channel,point;
      uniform vec2 power;
      void main(){
        float night=power.x;
        float brake=power.y;
        vec2 face=vec2(abs(point.x),point.y);
        vec2 prism=face*vec2(533.,734.);
        vec2 lines=cos(prism)*(1.-smoothstep(vec2(.72),vec2(3.8),fwidth(prism)));
        float rib=lines.x+.56*lines.y;
        vec2 rect=(face-vec2(.437,.548))*vec2(9.9,13.97);
        float hot=exp(-2.2*dot(rect,rect));
        float seal=smoothstep(.75,.99,max(abs(rect.x),abs(rect.y)));
        vec3 stop=vec3(.32+.239*hot,.008,.003)+vec3(1.,.026,.007)*(.79*night+2.42*brake)*(.64+.82*hot);
        stop*=1.-.56*seal;
        vec2 bowl=(face-vec2(face.x<.535?.433:.625,.508))/.075;
        float r=length(bowl);
        float ring=cos(17.5*r)*(1.-smoothstep(.81,3.15,fwidth(17.5*r)));
        float diffuser=smoothstep(.11,1.,1.-r);
        vec3 white=vec3(.55,.593,.656)*(.81+.18*ring-.36*bowl.y)+
          vec3(1.,.81,.537)*(.27+.66*diffuser+night*3.13);
        white*=1.-.61*smoothstep(.85,1.,r);
        float fog=length((face-vec2(.449,.291))/.074);
        vec3 gold=vec3(.85,.214,.018)*(point.z<0.?.68+.81*exp(-2.4*fog*fog)+2.34*night:.635);
        vec3 lamp=stop*channel.r+white*channel.g+gold*channel.b;
        gl_FragColor=vec4(lamp*(1.+.238*rib),1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `
  })
}

// A bespoke small body preserves the roof, livery, wheelbase and rear
// lamps in wet-road reflections, mirrors and the far end of each straight.
function proxy(light){
  const skin=new Batch(),lamps=new Batch(),black=0x1c2226,glass=0x334a54
  const side=[-1,1]
  function section(color,y0,y1,w0,w1,z0,z1,end0,end1){
    skin.grid(color,4,1,(u,v,i)=>{
      const w=v?w1:w0
      return [[-w,w,w,-w,-w][i],v?y1:y0,[0,1,4].includes(i)?(v?z1:z0):(v?end1:end0)]
    },true)
  }
  section(blue,.186,.75,.746,.822,-2.015,-2.006,2.015,2.006)
  skin.box(blue,[0,.729,0],[1.619,.068,3.976])
  section(glass,.754,1.289,.811,.624,-.909,-.345,1.391,.651)
  skin.box(ivory,[0,1.292,.154],[1.256,.07,1.016])
  skin.box(scarlet,[.365,1.331,.154],[.037,.011,1.017])
  skin.box(black,[0,.852,1.919],[1.636,.094,.223])
  skin.box(rubber,[0,.533,2.018],[1.483,.268,.062])
  skin.box(rubber,[0,.51,-2.023],[1.46,.232,.054])
  for(const s of side){
    skin.box(ivory,[0,s>0?.54:.312,2.062*s],[.502,.116,.018])
    skin.box(black,[0,.29,2.018*s],[1.612,.096,.071])
    skin.box(ivory,[.231,.772,1.617*s],[.203,.011,.738])
    skin.box(ivory,[.832*s,.644,.207],[.019,.084,2.252],0,[-.067,0,0])
    skin.box(scarlet,[.831*s,.58,.197],[.017,.026,2.231],0,[-.067,0,0])
    const face=[0,s*Math.PI/2,0]
    skin.disc(ivory,[.851*s,.517,-.105],.221,.019,10,face)
    skin.box(black,[.864*s,.523,-.105],[.01,.188,.243])
    skin.box(black,[.898*s,.899,-.591],[.166,.081,.127])
    for(const z of [-axle,axle]){
      skin.disc(rubber,[s*track,tyre,z],tyre,.227,14,face)
      skin.disc(ivory,[s*.881,tyre,z],.195,.017,12,face)
      skin.disc(black,[s*.895,tyre,z],.078,.016,8,face)
    }
    lamps.box(0xff0000,[s*.437,.548,2.062],[.203,.152,.036])
    lamps.box(0x0000ff,[s*.591,.548,2.062],[.091,.152,.036])
    for(const x of [.433,.625])lamps.disc(0x00ff00,[s*x,.508,-2.058],.078,.021,8)
  }
  const m=skin.mesh(new T.MeshStandardMaterial({
    vertexColors:true,roughness:.48,metalness:.098,side:T.DoubleSide
  }),'Radlice silhouette')
  m.add(lamps.mesh(light,'Distant lamps'))
  return m
}

// The car normally races as a solid object. If a late block would trap
// both drivers, turn the surface into an airy outline for just the overlap.
// Screen-door coverage avoids making the opaque cabin sort through its shell.
function safePass(full,shape){
  const fade={value:0}
  const head=full.getObjectByName('Irena Černá')
  const materials=new Set()
  head.visible=false
  full.traverseVisible(o=>{if(o.isMesh)materials.add(o.material)})
  head.visible=true
  for(const mat of materials){
    const patch=mat.onBeforeCompile.bind(mat),key=mat.customProgramCacheKey.bind(mat)
    mat.onBeforeCompile=(shader,renderer)=>{
      patch(shader,renderer)
      shader.uniforms.contactFade=fade
      shader.fragmentShader='uniform float contactFade;\n'+shader.fragmentShader.replace('void main(){','void main() {')
        .replace('void main() {',`void main() {
          if(contactFade>0.){
            vec2 pixel=floor(gl_FragCoord.xy);
            float d=fract(52.9829*fract(dot(pixel,vec2(.06711056,.00583715))));
            if(d<contactFade)discard;
          }`)
    }
    mat.customProgramCacheKey=()=>key()+'-radlice'
  }
  const material=new T.ShaderMaterial({
    transparent:true,side:T.DoubleSide,depthWrite:false,forceSinglePass:true,
    uniforms:{amount:fade},
    vertexShader:`
      varying vec3 n,eye;
      varying float y;
      void main(){
        vec4 v=modelViewMatrix*vec4(position,1.);
        eye=-v.xyz;
        n=normalMatrix*normal;
        y=position.y;
        gl_Position=projectionMatrix*v;
      }
    `,
    fragmentShader:`
      varying vec3 n,eye;
      varying float y;
      uniform float amount;
      void main(){
        float rim=pow(1.-min(1.,abs(dot(normalize(n),normalize(eye)))),2.);
        float edge=smoothstep(.57,.625,y)*(1.-smoothstep(.67,.723,y));
        vec3 sky=mix(vec3(.045,.393,.597),vec3(.571,1.41,1.91),rim);
        sky=mix(sky,vec3(1.,.881,.588),edge);
        gl_FragColor=vec4(sky,(.079+.297*rim+.097*edge)*amount);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `
  })
  const echo=new T.Mesh(shape,material)
  echo.name='Passing outline'
  echo.visible=false
  echo.renderOrder=10
  function set(phase){
    fade.value=T.MathUtils.smoothstep(phase,0,1)
    head.visible=phase<.54
    echo.visible=phase>0
  }
  return {echo,set}
}

export function buildRadlice(solids){
  const root=new T.Group(),full=new T.Group()
  root.name='Radlice RS · 1976'
  const lights=carLamps(solids)
  const {body,lamps,animate}=buildBody(full,lights)
  const lens=lenses()
  body.add(lamps.mesh(lens,'Rally lights'))
  const simple=proxy(lens)
  const model=vehicleLevels(full,simple,37)
  const pass=safePass(full,simple.geometry)
  const mat=new T.MeshBasicMaterial({
    map:contactTexture(),transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1
  })
  const shade=new T.Mesh(new T.PlaneGeometry(2.633,4.729).rotateX(-Math.PI/2),mat)
  shade.position.y=.019
  root.add(model,shade,pass.echo)
  let sky,lastQuality
  function draw(r,time,night,quality){
    const index=night>=.81?2:night>.01?1:0
    if(index!==sky||quality!==lastQuality){
      vehicleSky(root,index,quality)
      sky=index
      lastQuality=quality
      model.levels[1].distance=quality==='high'?37:quality==='medium'?28:21
    }
    root.position.set(r.x,0,r.z)
    root.rotation.y=-r.heading
    lights.move(r)
    animate(r,time,night)
    lens.uniforms.power.value.set(night,r.brake?1:0)
    pass.set(r.phase)
    mat.opacity=1-.8*r.phase
    model.visible=r.phase<1
  }
  return {root,draw}
}
