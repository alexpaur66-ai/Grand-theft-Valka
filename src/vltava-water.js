import * as T from 'three'
import { bendNorth, bendSouth, ridgeBounds } from './backdrop.js'
import { bank, quay, level, first, last } from './quay.js'

// A periodic wave spectrum. R/G are the two derivatives of the same height
// field, B is the height itself and A breaks the foam up into small flecks.
// All wave vectors are integral so each octave tiles over the entire river.
function currentMap() {
  const size=256,n=size*size
  const dx=new Float32Array(n), dz=new Float32Array(n), h=new Float32Array(n)
  const data=new Uint8Array(4*n)
  const sine=Float32Array.from({length:size},(_,i)=>Math.sin(i*Math.PI*2/size))
  let seed=275
  const random=()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
  for(let i=0;i<24;i++) {
    const k=3+i*1.83
    const a=2.69+i*1.77+random()*.72
    const x=Math.round(Math.sin(a)*k),z=Math.round(Math.cos(a)*k)
    const start=random()*size|0, wave=(.62+.38*random())/k
    for(let j=0;j<size;j++) {
      const row=start+j*z
      for(let u=0;u<size;u++) {
        const sample=(row+u*x)&255, index=j*size+u
        const rise=wave*sine[(sample+64)&255]
        dx[index]+=x*rise
        dz[index]+=z*rise
        h[index]+=wave*sine[sample]
      }
    }
  }
  const byte=v=>Math.max(0,Math.min(255,128+v))
  for(let i=0;i<n;i++) {
    data[i*4]=byte(dx[i]*25)
    data[i*4+1]=byte(dz[i]*25)
    data[i*4+2]=byte(h[i]*172)
    data[i*4+3]=255*random()
  }
  const tex=new T.DataTexture(data,size,size,T.RGBAFormat)
  tex.wrapS=tex.wrapT=T.RepeatWrapping
  tex.minFilter=T.LinearMipmapLinearFilter
  tex.magFilter=T.LinearFilter
  tex.generateMipmaps=true
  tex.needsUpdate=true
  return tex
}

const fragmentShader=`
  varying vec3 pos;
  uniform sampler2D waves,skyline,hills;
  uniform vec3 boat;
  uniform mat2 heading;
  uniform float clock,night;
  const float west=${bank.toFixed(2)}, east=${quay.toFixed(2)};
  const float start=${first.toFixed(2)}, lengthZ=${(last-first).toFixed(2)};

  const float north=${bendNorth.toFixed(2)}, south=${bendSouth.toFixed(2)};

  // Sample an elevation of the buildings at the reflected ray, letting
  // the near quay and the far towers move at their own parallax depths.
  vec3 town(vec2 p, vec3 view, vec3 sky, vec3 light, float glow) {
    float x=max(.01,view.x);
    float t=(east+8.8-p.x)/x;
    float height=t*view.y;
    t+=mix(-8.8,0.,smoothstep(3.,7.,height))/x;
    t+=18.*smoothstep(25.,40.,height)/x;
    float z=p.y+t*view.z;
    vec2 uv=vec2((z-start)/lengthZ,clamp(t*view.y/75.,.001,.999));
    // Wave normals can differ by a whole window between adjacent pixels.
    // Their derivatives describe the distortion, not the footprint on the
    // façade. Resolve a broader horizontal stripe only on grazing rays.
    float blur=1.36+1.22*(1.-smoothstep(.021,.381,view.y))+.24*night;
    vec4 farBank=textureLod(skyline,uv,blur);
    float cover=smoothstep(.014,.231,farBank.a)*smoothstep(0.,.03,min(uv.x,1.-uv.x));
    float interior=max(0.,(farBank.a-.247)*1.333);
    vec3 surface=farBank.rgb*light+vec3(1.,.556,.247)*glow*interior;
    vec3 reflected=mix(sky,surface,cover);
    float wall=(east-p.x)/x;
    float column=abs(mod(p.y+wall*view.z-start+7.5,15.)-7.5);
    float high=wall*view.y-8.51;
    float streak=exp(-column*column*.653-high*high*.026);
    float pin=exp(-column*column*2.68-high*high*.289);
    reflected+=vec3(1.,.536,.237)*(streak*.34+pin*1.73)*glow;

    // Beyond a bend, the reflected skyline becomes the far wooded hill.
    float turn=((view.z<0.?north:south)-p.y)/max(abs(view.z),.001)*sign(view.z);
    if(turn>0. && turn<wall) {
      float u=(p.x+view.x*turn-(${ridgeBounds.left.toFixed(2)}))/${(ridgeBounds.right-ridgeBounds.left).toFixed(2)};
      float v=.001+.32*clamp((turn*view.y+${(level-ridgeBounds.base).toFixed(3)})/${(ridgeBounds.top-ridgeBounds.base).toFixed(2)},0.,1.);
      vec4 ridge=textureLod(hills,view.z<0.?vec2(u,v+.666667):vec2(1.-u,v),blur-.38);
      float lamp=smoothstep(.011,.62,ridge.b-ridge.g*1.15);
      vec3 hill=mix(vec3(ridge.r,ridge.g,min(ridge.g,ridge.b))*light,sky,.19);
      hill+=glow*vec3(1.,.53,.216)*lamp;
      reflected=mix(sky,hill,smoothstep(.26,.65,ridge.a));
    }

    float bridge=view.z<0.?-107.9:250.;
    float along=(bridge-p.y)/(abs(view.z)>.0001?view.z:.0001);
    if(along>=0. && along<wall) {
      float span=abs(mod(p.x+view.x*along-west,19.)-9.5);
      float pier=9.5-span;
      span/=8.3;
      float radius=bridge<0.?4.05:4.35;
      float rise=along*view.y;
      float arch=radius*sqrt(max(0.,1.-span*span));
      if(rise>arch && rise<radius+3.26) {
        float facing=smoothstep(0.,2.8,rise);
        float edge=1.-smoothstep(.39,.88,rise-arch);
        float pillar=exp(-pier*pier*.164);
        reflected=mix(vec3(.043,.034,.027),vec3(.246,.197,.141),facing)*light;
        reflected+=vec3(.172,.122,.068)*edge*light;
        float wet=.061+.94*smoothstep(.046,4.47,rise);
        reflected+=glow*vec3(.401,.179,.059)*(.124+.136*edge+pillar)*wet;
        // Reflect the row of slanted timber ice guards ahead of the stone.
        float front=along-(3.52+.925*(1.44-rise))/max(.001,abs(view.z));
        float post=abs(mod(p.x+view.x*front-west+9.5,19.)-9.5);
        float wood=1.-smoothstep(.19,.46,abs(fract(post/.49+.5)-.5));
        wood*=(1.-smoothstep(1.04,1.26,post))*(1.-smoothstep(2.91,3.68,rise));
        reflected=mix(reflected,vec3(.063,.038,.027)*light,.91*wood);
      } else if(rise>radius+3.26 && rise<radius+7.16 && pier<1.97) {
        if(pier<.62)reflected*=.21;
        if(bridge>0.)reflected+=vec3(1.41,.731,.274)*glow*exp(-pier*pier-(rise-11.)*(rise-11.));
      }
    }
    return reflected;
  }

  void main() {
    vec3 ray=pos-cameraPosition;
    float distanceToEye=length(ray);
    ray/=distanceToEye;
    vec2 p=pos.xz;
    float rain=smoothstep(.51,1.,night);
    float late=smoothstep(.03,.46,night);
    float sun=1.-rain;
    float glow=night*1.36;
    vec2 flow=p-vec2(.11,.465)*clock;
    vec4 swell=texture2D(waves,flow*vec2(.031,.021),-.91);
    vec4 ripple=texture2D(waves,(p.yx-vec2(-.171,.143)*clock)*vec2(.049,.114),-.41);
    vec4 chop=texture2D(waves,flow*vec2(.173,.259)-vec2(.014,.028)*clock,.19);
    vec2 slope=(swell.rg-.5)*vec2(.102,.081)
        +(ripple.gr-.5)*vec2(.083,.053)+(chop.rg-.5)*(.047+.052*rain);

    // Diverging bow waves and the strip of aerated water from the propeller
    // use boat-local coordinates so the wake follows both heading and sway.
    vec2 wake=heading*(p-boat.xy);
    float lateral=abs(wake.x);
    float back=6.53-wake.y;
    float edge=lateral-.11-.779*clamp(back,.0,2.33)-.245*max(.0,back-2.33);
    float foam=0.;
    float ridge=0.;
    float hull=1.;
    if(back>-.6 && back<54. && lateral<17.) {
      float taper=smoothstep(-.19,1.18,back)*(1.-smoothstep(15.,54.,back));
      float side=edge+.51*(swell.b-.5)+.73*(ripple.b-.5);
      float crest=exp(-abs(side)*1.69)*taper;
      float curl=cos(side*6.43);
      slope+=(vec2(sign(wake.x),-.23)*heading)*curl*crest*.15;
      ridge=crest*(.5+.5*curl);
      float width=.89+.091*max(0.,back-12.);
      float stern=smoothstep(11.91,13.67,back)*(1.-smoothstep(18.,51.,back));
      float turbulence=lateral+.77*(chop.r-.5)+.82*(ripple.b-.5);
      float trails=abs(turbulence-1.69-.059*max(.0,back-11.));
      float wash=(1.-smoothstep(.2,width,turbulence)+.38*(1.-smoothstep(.0,.649,trails)))*stern;
      slope+=(chop.rg-.5)*.177*wash;
      foam=(.79*ridge+.93*wash)*smoothstep(.19,.794,.61*ripple.b+.39*chop.a);
      hull=.31+.69*smoothstep(.13,2.77,length(max(vec2(lateral-1.68,abs(wake.y)-5.29),0.)));
    }
    vec3 normal=normalize(vec3(slope.x,1.,slope.y));
    vec3 view=reflect(ray,normal);
    view.y=max(0.,view.y);

    vec3 daySky=mix(vec3(1.14,.96,.772),vec3(.218,.49,.839),smoothstep(.015,.496,view.y));
    vec3 duskSky=mix(vec3(1.25,.525,.232),vec3(.278,.247,.426),smoothstep(.0,.39,view.y));
    vec3 nightSky=mix(vec3(.117,.126,.177),vec3(.026,.046,.078),smoothstep(.0,.41,view.y));
    vec3 sky=mix(mix(daySky,duskSky,late),nightSky,rain);
    vec3 light=mix(mix(vec3(.774,.772,.717),vec3(.704,.497,.373),late),vec3(.096,.124,.193),rain);
    vec3 reflected=town(p,view,sky,light,glow);

    vec2 course=heading*view.xz;
    float crossAt=(-1.76-wake.x)/max(.001,course.x);
    float wobble=smoothstep(.0,2.1,crossAt);
    float height=view.y*crossAt+(.62*(swell.b-.5)+.28*(chop.g-.5))*wobble;
    float along=wake.y+course.y*crossAt+(2.31*(ripple.r-.5)+1.17*(chop.b-.5))*wobble;
    if(crossAt>0. && abs(along)<6.31 && height<2.66 && (along<3.96||height<1.04)) {
      vec3 paint=height<.602 ? vec3(.009,.036,.058) : vec3(.806,.733,.588);
      if(height>1.17 && height<2.3) paint=vec3(.05,.074,.11)*(.76+.57*step(.16,fract(along*.844)));
      if(height>2.31) paint=vec3(.54,.054,.021);
      vec3 side=paint*light;
      if(height>1.31 && height<2.39 && abs(along+.96)<3.89) {
        float pane=abs(fract((along+4.5)/1.18)-.5);
        float lamp=(1.-smoothstep(.313,.476,pane))*(1.-smoothstep(.179,.544,abs(height-1.863)));
        side+=vec3(1.29,.727,.292)*glow*lamp;
      }
      reflected=mix(reflected,side,.88);
    }

    float incidence=clamp(-dot(ray,normal),0.,1.);
    float fresnel=.068+.912*pow(1.-incidence,3.83);
    vec3 body=mix(vec3(.018,.067,.074),vec3(.062,.128,.111),swell.b);
    body*=mix(vec3(1.),vec3(.184,.254,.315),night);
    vec3 color=mix(body,reflected*vec3(.819,.944,1.),fresnel);
    color*=mix(.49,1.,smoothstep(.0,4.7,min(p.x-west,east-p.x)));
    color*=mix(.44,1.,smoothstep(2.4,9.,min(abs(p.y+112.),abs(p.y-255.))));
    color*=hull;

    vec3 axis=normalize(mix(mix(vec3(-.31,.55,-1.),vec3(-.32,.21,-1.),late),vec3(-.48,.65,-1.),rain));
    float align=max(0.,dot(view,axis));
    float flash=pow(align,48.)*(.172+chop.g*.68)+pow(align,370.)*4.74;
    float glint=smoothstep(.769,.929,ripple.r)*smoothstep(.488,.763,chop.g);
    color+=mix(vec3(1.6,1.22,.84),vec3(.29,.437,.791),rain)*(flash+glint*(.056+.224*align));
    color+=vec3(.63,.704,.726)*(.68*foam+.204*ridge)*(.31+.69*sun);
    vec3 haze=mix(mix(vec3(1.,.783,.558),vec3(.951,.532,.283),late),vec3(.083,.153,.232),rain);
    color=mix(color,haze,1.-exp(-distanceToEye*distanceToEye*(.0000115+night*.000021)));
    gl_FragColor=vec4(color,1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`

export function buildVltavaWater(group,panorama,horizon,twilight) {
  const uniforms={
    night:twilight, waves:{value:currentMap()}, skyline:{value:panorama}, hills:{value:horizon},
    boat:{value:new T.Vector3()}, heading:{value:new Float32Array(4)}, clock:{value:0}
  }
  const mat=new T.ShaderMaterial({
    uniforms,
    vertexShader:`
      varying vec3 pos;
      void main(){
        vec4 p=modelMatrix*vec4(position,1.);
        pos=p.xyz;
        gl_Position=projectionMatrix*viewMatrix*p;
      }`,
    fragmentShader
  })
  const surface=new T.Mesh(new T.PlaneGeometry(quay-bank,last-first),mat)
  surface.name='Vltava · currents and reflections'
  surface.rotation.x=-Math.PI/2
  surface.position.set((quay+bank)/2,level,(first+last)/2)
  group.add(surface)
  return (time,ferry)=>{
    uniforms.clock.value=time
    uniforms.boat.value.set(ferry.position.x,ferry.position.z,ferry.rotation.y)
    const c=Math.cos(ferry.rotation.y),s=Math.sin(ferry.rotation.y)
    const m=uniforms.heading.value
    m[0]=m[3]=c
    m[1]=s
    m[2]=-s
  }
}
