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
    vec4 farBank=texture2D(skyline,uv);
    float cover=smoothstep(.04,.21,farBank.a)*smoothstep(0.,.03,min(uv.x,1.-uv.x));
    float interior=max(0.,(farBank.a-.247)*1.333);
    vec3 surface=farBank.rgb*light+vec3(1.,.51,.19)*glow*interior;
    vec3 reflected=mix(sky,surface,cover);
    float wall=(east-p.x)/x;
    float column=abs(mod(p.y+wall*view.z-start+7.5,15.)-7.5);
    float high=wall*view.y-8.51;
    float streak=exp(-column*column*.73-high*high*.028);
    float pin=exp(-column*column*2.35-high*high*.26);
    reflected+=vec3(1.,.52,.184)*(streak*.32+pin*1.47)*glow;

    // Beyond a bend, the reflected skyline becomes the far wooded hill.
    float turn=((view.z<0.?north:south)-p.y)/max(abs(view.z),.001)*sign(view.z);
    if(turn>0. && turn<wall) {
      float u=(p.x+view.x*turn-(${ridgeBounds.left.toFixed(2)}))/${(ridgeBounds.right-ridgeBounds.left).toFixed(2)};
      float v=.001+.32*clamp((turn*view.y+${(level-ridgeBounds.base).toFixed(3)})/${(ridgeBounds.top-ridgeBounds.base).toFixed(2)},0.,1.);
      vec4 ridge=texture2D(hills,view.z<0.?vec2(u,v+.666667):vec2(1.-u,v));
      float lamp=smoothstep(.011,.62,ridge.b-ridge.g*1.15);
      vec3 hill=mix(vec3(ridge.r,ridge.g,min(ridge.g,ridge.b))*light,sky,.22);
      hill+=glow*vec3(1.,.57,.246)*lamp;
      reflected=mix(sky,hill,smoothstep(.26,.65,ridge.a));
    }

    float bridge=view.z<0.?-107.9:250.;
    float along=(bridge-p.y)/(abs(view.z)>.0001?view.z:.0001);
    if(along>=0. && along<wall) {
      float span=abs(mod(p.x+view.x*along-west,19.)-9.5)/8.3;
      float radius=bridge<0.?4.05:4.35;
      float rise=along*view.y;
      float arch=radius*sqrt(max(0.,1.-span*span));
      if(rise>arch && rise<radius+3.26) {
        float facing=smoothstep(0.,2.8,rise);
        reflected=mix(vec3(.05,.037,.023),vec3(.31,.25,.19),facing)*light;
        reflected+=glow*vec3(.202,.111,.047)*(1.-smoothstep(.0,.8,abs(rise-arch)));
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
    vec4 swell=texture2D(waves,flow*vec2(.031,.021),-1.47);
    vec4 ripple=texture2D(waves,(p.yx-vec2(-.171,.143)*clock)*vec2(.049,.114),-.93);
    vec4 chop=texture2D(waves,flow*vec2(.173,.259)-vec2(.014,.028)*clock);
    vec2 slope=(swell.rg-.5)*vec2(.133,.084)
        +(ripple.gr-.5)*vec2(.107,.047)+(chop.rg-.5)*(.052+.066*rain);

    // Diverging bow waves and the strip of aerated water from the propeller
    // use boat-local coordinates so the wake follows both heading and sway.
    float c=cos(boat.z),s=sin(boat.z);
    mat2 local=mat2(c,s,-s,c);
    vec2 wake=local*(p-boat.xy);
    float lateral=abs(wake.x);
    float back=6.01-wake.y;
    float edge=lateral-1.42-.259*back;
    float foam=0.;
    float ridge=0.;
    float hull=1.;
    if(back>-.6 && back<54. && lateral<17.) {
      float taper=smoothstep(-.6,3.,back)*(1.-smoothstep(15.,54.,back));
      float side=edge+.51*(swell.b-.5)+.73*(ripple.b-.5);
      float crest=exp(-abs(side)*1.69)*taper;
      slope+=vec2(sign(wake.x),-.23)*cos(side*6.43)*crest*.15;
      ridge=crest*(.5+.5*cos(side*6.43));
      float width=1.03+.086*back;
      float stern=smoothstep(11.,13.,back)*(1.-smoothstep(18.,51.,back));
      float wash=(1.-smoothstep(.2,width,lateral+chop.r-.61))*stern;
      slope+=(chop.rg-.5)*.177*wash;
      foam=(.89*ridge+.73*wash)*smoothstep(.24,.76,.63*ripple.b+.37*chop.a);
      hull=.31+.69*smoothstep(.13,2.77,length(max(vec2(lateral-1.68,abs(wake.y)-5.29),0.)));
    }
    vec3 normal=normalize(vec3(slope.x,1.,slope.y));
    vec3 view=reflect(ray,normal);
    view.y=max(0.,view.y);

    vec3 daySky=mix(vec3(.98,.836,.637),vec3(.102,.336,.68),smoothstep(.015,.496,view.y));
    vec3 duskSky=mix(vec3(1.11,.495,.212),vec3(.137,.186,.281),smoothstep(.0,.39,view.y));
    vec3 nightSky=mix(vec3(.117,.126,.177),vec3(.026,.046,.078),smoothstep(.0,.41,view.y));
    vec3 sky=mix(mix(daySky,duskSky,late),nightSky,rain);
    vec3 light=mix(mix(vec3(.774,.772,.717),vec3(.704,.497,.373),late),vec3(.096,.124,.193),rain);
    vec3 reflected=town(p,view,sky,light,glow);

    vec2 course=local*view.xz;
    float crossAt=(-1.76-wake.x)/max(.001,course.x);
    float wobble=smoothstep(.0,2.1,crossAt);
    float height=view.y*crossAt+(.62*(swell.b-.5)+.28*(chop.g-.5))*wobble;
    float along=wake.y+course.y*crossAt+(3.17*(ripple.r-.5)+1.63*(chop.b-.5))*wobble;
    if(crossAt>0. && abs(along)<6.31 && height<2.66 && (along<3.96||height<1.04)) {
      vec3 paint=height<.602 ? vec3(.009,.036,.058) : vec3(.806,.733,.588);
      if(height>1.17 && height<2.3) paint=vec3(.05,.074,.11)*(.76+.57*step(.16,fract(along*.844)));
      if(height>2.31) paint=vec3(.54,.054,.021);
      vec3 side=paint*light;
      if(height>1.33 && height<2.229 && abs(along+1.)<3.86) {
        side+=vec3(.811,.442,.17)*glow*step(.17,fract((along+4.51)/1.18));
      }
      reflected=mix(reflected,side,.88);
    }

    float incidence=clamp(-dot(ray,normal),0.,1.);
    float fresnel=.057+.862*pow(1.-incidence,4.47);
    vec3 body=mix(vec3(.011,.067,.088),vec3(.048,.146,.171),swell.b);
    body*=mix(vec3(1.),vec3(.184,.254,.315),night);
    vec3 color=mix(body,reflected*vec3(.819,.944,1.),fresnel);
    color*=mix(.49,1.,smoothstep(.0,4.7,min(p.x-west,east-p.x)));
    color*=mix(.44,1.,smoothstep(2.4,9.,min(abs(p.y+112.),abs(p.y-255.))));
    color*=hull;

    vec3 axis=normalize(mix(mix(vec3(-.31,.55,-1.),vec3(-.32,.21,-1.),late),vec3(-.48,.65,-1.),rain));
    float align=max(0.,dot(view,axis));
    float flash=pow(align,48.)*(.172+chop.g*.68)+pow(align,370.)*4.74;
    float glint=smoothstep(.741,.894,ripple.r)*smoothstep(.471,.758,chop.g);
    color+=mix(vec3(1.6,1.22,.84),vec3(.29,.437,.791),rain)*(flash+glint*.34);
    color+=vec3(.63,.704,.726)*(.68*foam+.204*ridge)*(.31+.69*sun);
    vec3 haze=mix(mix(vec3(1.,.783,.558),vec3(.951,.532,.283),late),vec3(.083,.153,.232),rain);
    color=mix(color,haze,1.-exp(-distanceToEye*distanceToEye*(.000021+night*.000019)));
    gl_FragColor=vec4(color,1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`

export function buildVltavaWater(group,panorama,horizon,twilight) {
  const uniforms={
    night:twilight, waves:{value:currentMap()}, skyline:{value:panorama}, hills:{value:horizon},
    boat:{value:new T.Vector3()}, clock:{value:0}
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
  }
}
