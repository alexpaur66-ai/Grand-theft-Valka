import * as T from 'three'
import { carLamps, enamel, vehicleSky } from '../vehicle-finish.js'
import { contactTexture, vehicleLevels } from '../vehicle-geometry.js'
import { axle, Batch, blue, buildBody, ivory, profile, rubber, scarlet, track, tyre } from './bodywork.js'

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
function proxy(light,stickers){
  const skin=new Batch(),lamps=new Batch(),black=0x1c2226,glass=0x354d5b
  const {span,waist,deck,roof,screen}=profile
  const sides=[-1,1],stations=[-2.008,-1.669,-.922,0,.703,1.385,1.72,2.008]
  const circle=(batch,color,at,r,angle,n=10)=>{
    batch.add(new T.CircleGeometry(r,n),color,at,[0,angle,0])
  }
  // Tapered body, raked glass and the same badges as the detailed car.
  skin.grid(blue,2,stations.length-1,(u,v,i,j)=>deck(2.18*(u-.5),stations[j]),true)
  skin.box(black,[0,.215,0],[1.45,.092,3.796])
  skin.grid(ivory,8,2,(u,v)=>roof(2*u-1,v),true)
  skin.grid(scarlet,1,2,(u,v)=>roof(.563+.051*u,v,.003),true)
  for(const s of sides){
    skin.grid(blue,stations.length-1,1,(u,v,i)=>{
      const z=stations[i]
      return [s*(span(z)-.055+.044*v),v?waist(z):.185,z]
    },s>0)
    skin.grid(blue,2,1,(u,v)=>{
      const z=s*2.008
      return [(2*u-1)*(span(z)-.055+.044*v),v?waist(z):.185,z]
    },s<0)
    skin.grid(glass,4,2,(u,t)=>screen(s,2*u-1,t),s<0)
    const side=(u,t)=>{
      const p=screen(-1,s,t),q=screen(1,s,t)
      return p.map((v,i)=>T.MathUtils.lerp(v,q[i],u))
    }
    skin.grid(glass,3,1,(u,t)=>side(.04+.79*u,t),s>0)
    skin.grid(blue,1,1,(u,t)=>side(.04*u,t),s>0)
    skin.grid(blue,1,1,(u,t)=>side(.83+.17*u,t),s>0)
    skin.tube(black,[side(.621,0),side(.621,1)],.027,1,4)
    const start=s<0?-2.008:1.385,end=s<0?-.922:2.008
    for(const [center,width,tint] of [[.23,.2,ivory],[.357,.036,scarlet]]){
      skin.grid(tint,1,2,(u,v)=>{
        const z=T.MathUtils.lerp(start,end,v)
        return deck((center+width*(u-.5))/(span(z)-.072),z,.011)
      },true)
    }
    for(const [base,h,tint] of [[.626,.084,ivory],[.592,.025,scarlet]]){
      skin.grid(tint,9,1,(u,v)=>{
        const z=T.MathUtils.lerp(-.797,1.847,u)
        return [s*(span(z)+.004),base+.067*z+h*v,z]
      },s>0)
    }
    skin.box(black,[0,.29,2.018*s],[1.612,.096,.071])
    skin.box(black,[.9*s,.899,-.591],[.166,.081,.127])
    const face=s*Math.PI/2
    for(const z of [-axle,axle]){
      skin.disc(rubber,[s*track,tyre,z],tyre,.227,14,[0,face,0])
      circle(skin,ivory,[s*.883,tyre,z],.195,face,14)
      circle(skin,black,[s*.891,tyre,z],.148,face,14)
      for(let k=0;k<8;k++){
        const a=k*Math.PI/4
        skin.grid(ivory,1,1,(u,v)=>{
          const angle=a+.31*(u-.5),r=.041+.111*v
          return [s*.896,tyre+r*Math.cos(angle),z+r*Math.sin(angle)]
        },s>0)
      }
      circle(skin,ivory,[s*.896,tyre,z],.061,face)
      circle(skin,scarlet,[s*.898,tyre,z],.028,face)
    }
    lamps.box(0xff0000,[s*.437,.548,2.062],[.203,.152,.036])
    lamps.box(0x0000ff,[s*.591,.548,2.062],[.091,.152,.036])
    for(const x of [.433,.625])circle(lamps,0x00ff00,[s*x,.508,-2.063],.078,Math.PI)
    circle(lamps,0x0000ff,[s*.449,.291,-2.084],.07,Math.PI)
  }
  skin.box(black,[0,.885,1.921],[1.636,.087,.223])
  skin.box(rubber,[0,.542,2.008],[1.483,.246,.067])
  skin.box(rubber,[0,.51,-2.023],[1.46,.232,.054])
  const m=skin.mesh(enamel('paint',{roughness:.47,metalness:.072}),'Radlice silhouette')
  m.add(lamps.mesh(light,'Distant lamps'),stickers)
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
  const {body,lamps,animate,stickers}=buildBody(full,lights)
  const lens=lenses()
  body.add(lamps.mesh(lens,'Rally lights'))
  const simple=proxy(lens,stickers)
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
