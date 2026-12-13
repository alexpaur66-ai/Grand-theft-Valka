import * as T from 'three'
import { landscapeTexture, randomLandscape } from '../landscape.js'
import { aperture, screen } from './layout.js'

const origin=new T.Vector3(...aperture)
const end=new T.Vector3(screen.x,screen.y,screen.z)
const axis=end.clone().sub(origin)
const apertureHalf=.029

// A truncated pyramid connects the actual lens and the four cloth corners.
// Drawing the exit faces lets a viewer step inside the shaft without a pop.
function beamGeometry() {
  const box=new T.BoxGeometry(1,1,1)
  const p=box.attributes.position
  for(let i=0;i<p.count;i++) {
    const t=.002+(.5-p.getX(i))*.993
    const width=T.MathUtils.lerp(2*apertureHalf,screen.width,t)
    const height=T.MathUtils.lerp(2*apertureHalf,screen.height,t)
    p.setXYZ(i,
      origin.x+axis.x*t,
      origin.y+axis.y*t+height*p.getY(i),
      origin.z+axis.z*t+width*p.getZ(i))
  }
  return box
}

const shaft=`
  varying vec3 exitPoint;
  uniform vec3 lamp,axis;
  uniform vec2 span,fit;
  uniform sampler2D slide;
  uniform float power,night,steps;
  const vec2 start=vec2(${apertureHalf.toFixed(3)});

  vec4 margins(vec3 pos,float t) {
    vec2 delta=pos.zy-lamp.zy-t*axis.zy;
    vec2 halfSize=mix(start,span,t);
    return vec4(halfSize-delta,halfSize+delta);
  }
  void main() {
    // All six clipping planes are linear. Intersect the ray analytically,
    // then integrate only the visible section, including from inside.
    float p=(cameraPosition.x-lamp.x)/axis.x;
    float q=(exitPoint.x-lamp.x)/axis.x;
    vec4 a=margins(cameraPosition,p),b=margins(exitPoint,q);
    vec4 entry=-a/max(vec4(.00001),b-a);
    float t=max(max(entry.x,entry.y),max(entry.z,entry.w));
    if(p<0.)t=max(t,-p/max(.00001,q-p));
    if(p>1.)t=max(t,(p-1.)/max(.00001,p-q));
    vec3 incoming=mix(cameraPosition,exitPoint,clamp(t,0.,1.));
    float path=length(exitPoint-incoming);
    vec3 ray=normalize(exitPoint-cameraPosition);
    float facing=dot(ray,normalize(axis));
    float scatter=.061+1.113*(1.-abs(facing))+.97*max(0.,-facing);
    // Head-on, most of the flare belongs to the lit fabric. Keep the
    // projection legible while the side view retains a visible light shaft.
    float falloff=1.-.962*smoothstep(.779,.994,q);
    float veil=smoothstep(.523,.907,facing)*(1.-smoothstep(.064,.418,p));
    float strength=min(.44,path*scatter*power*(.174+.091*night))*falloff*(1.-.912*veil);
    if(strength<.001)discard;

    vec3 sum=vec3(0.);
    for(int i=0;i<6;i++) {
      if(float(i)>=steps)break;
      vec3 pos=mix(incoming,exitPoint,(float(i)+.5)/steps);
      float depth=clamp((pos.x-lamp.x)/axis.x,0.,1.);
      vec2 offset=pos.zy-lamp.zy-depth*axis.zy;
      vec2 uv=offset*vec2(-.5,.5)/mix(start,span,depth)*fit;
      float radius=max(abs(uv.x),abs(uv.y));
      float shape=1.-smoothstep(.41,.5,radius);
      vec3 beamColor=textureLod(slide,clamp(uv+.5,0.,1.),4.73).rgb;
      float glow=.34+1.86*pow(1.-depth,2.);
      sum+=(vec3(.32,.213,.09)+beamColor*1.15)*shape*glow;
    }
    gl_FragColor=vec4(sum/steps,strength);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`

function motes(uniforms) {
  const rand=randomLandscape(35793)
  const points=[]
  for(let i=0;i<128;i++) {
    const t=rand()*.84+.106
    points.push(origin.x+t*axis.x,origin.y+t*axis.y+(rand()-.5)*t*screen.height*.872,
      origin.z+t*axis.z+(rand()-.5)*t*screen.width*.9)
  }
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute(points,3))
  const mat=new T.ShaderMaterial({
    uniforms,transparent:true,depthWrite:false,blending:T.AdditiveBlending,
    vertexShader:`
      uniform float clock,power;
      varying float flash;
      void main() {
        vec3 p=position;
        float phase=position.x*27.+position.z*13.;
        p.y+=.057*sin(clock*.584+phase)+.013*sin(clock*1.76+phase);
        p.z+=.084*cos(clock*.437+phase);
        p.x+=.12*sin(clock*.36+phase);
        vec4 eye=modelViewMatrix*vec4(p,1.);
        gl_Position=projectionMatrix*eye;
        gl_PointSize=clamp(4.41/max(.51,-eye.z),1.,3.1);
        flash=power*(.12+.31*pow(.5+.5*sin(clock*1.19+phase),2.));
      }`,
    fragmentShader:`
      varying float flash;
      void main(){
        gl_FragColor=vec4(1.,.876,.63,flash*(1.-smoothstep(.013,.5,length(gl_PointCoord-.5))));
        #include <colorspace_fragment>
      }`
  })
  const dust=new T.Points(geo,mat)
  dust.name='Kampa · motes caught in the light'
  dust.renderOrder=5
  return dust
}

function lampGlow() {
  const map=landscapeTexture(128,128,p=>{
    const halo=p.createRadialGradient(64,64,0,64,64,64)
    halo.addColorStop(0,'#ffffeeff')
    halo.addColorStop(.123,'#ffe9bca1')
    halo.addColorStop(.32,'#ffb05b41')
    halo.addColorStop(.68,'#e78e580c')
    halo.addColorStop(1,'#d0783300')
    p.fillStyle=halo
    p.fillRect(0,0,128,128)
  })
  const material=new T.SpriteMaterial({
    map,transparent:true,blending:T.AdditiveBlending,depthWrite:false
  })
  const halo=new T.Sprite(material)
  halo.name='Kampa · lens bloom'
  halo.position.copy(origin).addScaledVector(axis,.009)
  halo.renderOrder=6
  return halo
}

export function buildBeam(group,projection) {
  const uniforms={
    ...projection.uniforms,lamp:{value:origin},axis:{value:axis},
    span:{value:new T.Vector2(screen.width*.5,screen.height*.5)},
    steps:{value:6}
  }
  const material=new T.ShaderMaterial({
    uniforms,side:T.BackSide,transparent:true,depthWrite:false,blending:T.AdditiveBlending,
    vertexShader:`
      varying vec3 exitPoint;
      void main(){
        exitPoint=position;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:shaft
  })
  const light=new T.Mesh(beamGeometry(),material)
  light.name='Kampa · projected light'
  light.renderOrder=4
  const dust=motes(uniforms),halo=lampGlow()
  const direction=axis.clone().normalize(),eye=new T.Vector3()
  group.add(light,dust,halo)
  return ({quality,camera})=>{
    const low=quality==='low',high=quality==='high'
    uniforms.steps.value=low?3:high?6:4
    light.visible=uniforms.power.value>.012
    dust.visible=!low&&light.visible&&(!camera||camera.position.distanceToSquared(origin)<26*26)
    dust.geometry.setDrawRange(0,high?128:72)
    const facing=camera?eye.subVectors(camera.position,origin).normalize().dot(direction):0
    const amount=T.MathUtils.smoothstep(facing,.17,.97)
    halo.visible=amount>0&&light.visible
    halo.scale.setScalar(.241+.44*amount)
    halo.material.opacity=uniforms.power.value*amount*.91
  }
}
