import { shutterGLSL, createShutter } from './shutter.js'
import * as T from 'three'
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js'
import { defocusShader, photoGrade } from './optics.js'
import { airLight, streetLight } from './scatter.js'

// One HDR view provides colour and depth. The secondary passes see just that
// image: no second traversal of the city or a replacement set of materials.
const vertexShader=`
  varying vec2 coord;
  void main(){
    coord=uv;
    gl_Position=vec4(position.xy,0.,1.);
  }`
function pass(name,fragmentShader,uniforms,toneMapped=false){
  return new T.ShaderMaterial({
    name,uniforms,vertexShader,fragmentShader:'varying vec2 coord;\n'+fragmentShader,
    depthWrite:false,depthTest:false,toneMapped
  })
}

const readDepth=`
  uniform sampler2D cameraDepth;
  uniform vec2 projection,planes,texel,offsetXY;
  float metres(vec2 uv) {
    float z=texture2D(cameraDepth,uv).x;
    return planes.x*planes.y/(planes.y*(1.-z)+planes.x*z);
  }
  vec3 eye(vec2 uv) {
    return vec3((uv*2.-1.+offsetXY)*projection,-1.)*metres(uv);
  }
  float dither(vec2 p){
    return fract(52.982*.99996*fract(dot(p,vec2(.06711056,.00583715))));
  }`

// Estimate small-scale ambient occlusion in camera space. Reconstruct the
// normal from the smoother side of each depth gradient to avoid black rims
// against the sky. Green stores linear depth for the bilateral resolve.
const contactShader=readDepth+airLight+`
  vec3 difference(vec2 offset,vec3 p){
    vec3 a=p-eye(coord-offset);
    vec3 b=eye(coord+offset)-p;
    return abs(a.z)<abs(b.z)?a:b;
  }
  void main(){
    vec3 p=eye(coord);
    float z=-p.z;
    float light=shaft(p);
    if(z>54.||z<.42){
      gl_FragColor=vec4(0.,z,light,1.);
      return;
    }
    vec3 dx=difference(vec2(texel.x*2.,0.),p);
    vec3 dy=difference(vec2(0.,texel.y*2.),p);
    vec3 normal=normalize(cross(dx,dy));
    float radius=clamp(.19+z*.035,.25,.96);
    float noise=dither(gl_FragCoord.xy);
    float theta=6.2831853*noise;
    vec2 dir=vec2(cos(theta),sin(theta));
    mat2 stepAngle=mat2(-.73737,.67549,-.67549,-.73737);
    vec2 extent=min(vec2(.11),vec2(radius)/(2.*projection*z));
    float sum=0.;
    for(int i=0;i<14;i++){
      float r=(float(i)+.35+.47*noise)/14.;
      vec2 uv=coord+extent*r*dir;
      vec3 delta=eye(uv)-p;
      float sq=max(dot(delta,delta),1e-7);
      float weight=max(0.,1.-sq/(radius*radius));
      float side=dot(delta,normal)*inversesqrt(sq);
      sum+=max(0.,side-.097)*weight*smoothstep(.00002,.00027,sq);
      dir=stepAngle*dir;
    }
    float strength=smoothstep(.4,.96,z)*(1.-smoothstep(27.,54.,z));
    gl_FragColor=vec4(min(.61,sum*.167)*strength,z,light,1.);
  }`

// A decreasing pyramid lets a small lamp have a bright core and a much
// softer halo. Threshold before averaging so the same lamp survives motion.
const glowShader=`
  uniform sampler2D source;
  uniform vec2 pitch;
  uniform float threshold;
  vec3 light(vec2 uv){
    vec3 c=texture2D(source,uv).rgb;
    float peak=max(c.r,max(c.g,c.b));
    float knee=smoothstep(threshold*.36,threshold*1.35,peak);
    return min(c,vec3(16.))*knee;
  }
  void main(){
    vec2 h=pitch*1.16;
    vec3 c=light(coord)*4.;
    c+=light(coord+h);
    c+=light(coord-h);
    c+=light(coord+vec2(h.x,-h.y));
    c+=light(coord+vec2(-h.x,h.y));
    gl_FragColor=vec4(c*.125,1.);
  }`

// Resolve coverage into a single GPU texel. No CPU readback or camera ray
// approximation: a rooftop, tram or tree can actually block the sun.
const meteringShader=`
  uniform sampler2D viewColor,cameraDepth;
  uniform vec3 sourcePosition;
  uniform vec2 projection;
  void main(){
    if(sourcePosition.z<.001){gl_FragColor=vec4(0.);return;}
    float visibility=0.;
    vec2 dir=vec2(1.,0.);
    for(int i=0;i<24;i++){
      float r=sqrt((float(i)+.5)/24.);
      vec2 p=sourcePosition.xy+dir*(.0075*r)/projection;
      float sky=step(.999993,texture2D(cameraDepth,p).r);
      vec3 c=texture2D(viewColor,p).rgb;
      visibility+=sky*smoothstep(1.,5.,max(c.r,c.g));
      dir=mat2(-.73737,.67549,-.67549,-.73737)*dir;
    }
    gl_FragColor=vec4(visibility*sourcePosition.z/24.,0.,0.,1.);
  }`

const compositeShader=readDepth+`
  uniform sampler2D viewColor,shadowField,glow0,glow1,glow2,glow3,sourceCoverage;
  uniform float hasContact,night,frameIndex,edgeAA;
  uniform vec3 sourcePosition;
  vec2 occlusion(float z){
    if(hasContact<.5||z>350.)return vec2(0.);
    vec2 sum=vec2(0.);
    float weight=.0001;
    float falloff=1./(.017+z*.016);
    for(int i=-1;i<=1;i++){
      for(int j=-1;j<=1;j++){
        vec2 delta=vec2(float(i),float(j));
        vec3 value=texture2D(shadowField,coord+texel*2.*delta).rgb;
        float e=(z-value.g)*falloff;
        float w=1./((1.+e*e*2.)*(1.+dot(delta,delta)));
        weight+=w;
        sum+=w*value.rb;
      }
    }
    return sum/weight;
  }
  float luma(vec3 x){return dot(x,vec3(.2126,.7152,.0722));}
  ${streetLight}
  ${photoGrade}
  ${shutterGLSL}
  vec3 image(){
    vec3 v=texture2D(viewColor,coord).rgb;
    if(edgeAA<.5)return v;
    vec2 off=texel*.76;
    vec3 a=texture2D(viewColor,coord+vec2(off.x,0.)).rgb;
    vec3 b=texture2D(viewColor,coord-vec2(off.x,0.)).rgb;
    vec3 c=texture2D(viewColor,coord+vec2(0.,off.y)).rgb;
    vec3 d=texture2D(viewColor,coord-vec2(0.,off.y)).rgb;
    float gradient=abs(luma(a-b))+abs(luma(c-d));
    float average=luma(v);
    float blend=smoothstep(.014+.07*average,.087+.46*average,gradient);
    return mix(v,(a+b+c+d)*.25,.285*blend);
  }
  vec3 bloom(){
    vec3 v=texture2D(glow0,coord).rgb*.15;
    v+=texture2D(glow1,coord).rgb*.24;
    v+=texture2D(glow2,coord).rgb*.30;
    v+=texture2D(glow3,coord).rgb*.31;
    return v;
  }
  vec3 flare(){
    float weight=texture2D(sourceCoverage,vec2(.5)).r;
    vec2 angle=(coord-sourcePosition.xy)*projection*2.;
    float d=length(angle);
    float glint=.045*exp(-abs(angle.y)*340.-abs(angle.x)*4.);
    float haze=.038/(.138+dot(angle,angle)*3.3);
    float scatter=.27*exp(-6.4*d);
    return mix(vec3(1.,.79,.49),vec3(1.,.48,.21),night*1.6)*(glint+haze+scatter)*weight;
  }
  void main(){
    vec3 p=eye(coord);
    vec3 c=street(motion(image(),p),p);
    vec2 field=occlusion(-p.z);
    float contact=field.x*(1.-.49*smoothstep(.46,2.,luma(c)));
    c*=1.-contact*vec3(.94,.92,.89);
    c+=field.y*mix(vec3(1.,.80,.55),vec3(1.,.44,.19),night*1.83);
    c+=bloom()*mix(.087,.245,night)+flare();
    c*=exp2(ev);
    vec2 edge=coord*2.-1.;
    float radius=dot(edge,edge);
    c*=1.-.14*smoothstep(.21,1.76,radius);
    gl_FragColor=vec4(max(c,vec3(0.)),1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    // Grade in display space, after the highlight roll-off. The low end
    // stays a little cooler and the highlights favour warmer skin tones.
    vec3 rgb=gl_FragColor.rgb;
    float l=luma(rgb);
    vec3 shadow=vec3(.004,.012,.020);
    rgb+=shadow*(1.-smoothstep(.0,.44,l));
    rgb+=vec3(.008,.002,-.008)*smoothstep(.65,.94,l);
    rgb=mix(vec3(luma(rgb)),rgb,1.039);
    rgb=(rgb-.41)*1.045+.41;
    float grain=dither(gl_FragCoord.xy+vec2(17.,31.)*frameIndex)-.5;
    rgb+=grain*(.004+.014*l*(1.-l));
    gl_FragColor=vec4(develop(rgb,grain),1.);
  }`

const uniform=value=>({value})
function createFilm(renderer){
  const gl=renderer.getContext()
  // Only request a sample count supported by both attachments. Some mobile
  // implementations can render half floats but cannot multisample them.
  const allowed=format=>gl.getInternalformatParameter(gl.RENDERBUFFER,format,gl.SAMPLES)??[]
  const rgba=allowed(gl.RGBA16F),depth=allowed(gl.DEPTH_COMPONENT24)
  const samples=[4,2].find(x=>rgba.includes(x)&&depth.includes(x))??0
  const screen=new FullScreenQuad()
  const common={
    viewColor:uniform(null), cameraDepth:uniform(null), texel:uniform(new T.Vector2()),
    planes:uniform(new T.Vector2()),offsetXY:uniform(new T.Vector2()), projection:uniform(new T.Vector2()),
    sourcePosition:uniform(new T.Vector3()),night:uniform(0),viewWorld:uniform(null),
    viewToLight:uniform(new T.Matrix4()),lightAxis:uniform(null),sunlight:uniform(null)
  }
  const shutter=createShutter()
  const combine={
    previousCamera:uniform(shutter.toPrevious),shutter:uniform(0),
    ...common,shadowField:uniform(null),glow0:uniform(null),glow1:uniform(null),
    glow2:uniform(null),glow3:uniform(null),sourceCoverage:uniform(null),hasContact:uniform(0),
    frameIndex:uniform(0),edgeAA:uniform(0),emulsion:uniform(0),ev:uniform(0),
    streetLamps:uniform(null),autoPose:uniform(null),tramPose:uniform(null),
    trafficPose:uniform(null),braking:uniform(0),engineOn:uniform(0)
  }
  const down={source:uniform(null),pitch:uniform(new T.Vector2()),threshold:uniform(0)}
  const focus={...common,focal:uniform(new T.Vector3())}
  const bokeh=pass('Photographic depth of field',readDepth+defocusShader,focus)
  const contact=pass('Contact shadows',contactShader,common)
  const glow=pass('Light scatter',glowShader,down)
  const metering=pass('Solar visibility',meteringShader,common)
  const finish=pass('Film response',compositeShader,combine,true)
  const size=new T.Vector2()
  let target,ao,pyramid,visibility,level,blurred
  function release(){
    target?.dispose()
    blurred?.dispose()
    blurred=null
    ao?.dispose()
    pyramid?.forEach(t=>t.dispose())
    visibility?.dispose()
    target=ao=visibility=pyramid=null
    for(const entry of Object.values({...combine,...down})){
      if(entry.value?.isTexture)entry.value=null
    }
    level=null
  }
  function allocate(quality,w,h){
    release()
    const high=quality==='high'
    level=quality
    target=new T.WebGLRenderTarget(w,h,{
      type:T.HalfFloatType,samples:high?samples:0,
      depthTexture:new T.DepthTexture(w,h,T.UnsignedIntType)
    })
    combine.edgeAA.value=+(target.samples===0)
    common.viewColor.value=target.texture
    common.cameraDepth.value=target.depthTexture
    common.texel.value.set(1/w,1/h)
    const blank={depthBuffer:false,type:T.HalfFloatType}
    visibility=new T.WebGLRenderTarget(1,1,{depthBuffer:false})
    combine.sourceCoverage.value=visibility.texture
    pyramid=[]
    for(let i=0;i<4;i++){
      w=Math.max(1,Math.ceil(w/2))
      h=Math.max(1,Math.ceil(h/2))
      if(i===0&&high){
        ao=new T.WebGLRenderTarget(w,h,{...blank,minFilter:T.NearestFilter,magFilter:T.NearestFilter})
        combine.shadowField.value=ao.texture
      }
      const rt=new T.WebGLRenderTarget(w,h,blank)
      combine['glow'+i].value=rt.texture
      pyramid.push(rt)
    }
    combine.hasContact.value=+high
  }
  function render(mat,dest){
    renderer.setRenderTarget(dest)
    screen.material=mat
    screen.render(renderer)
  }
  function draw(scene,camera,quality,night,axis,time,shadow,fields,photo,moving){
    renderer.getDrawingBufferSize(size)
    if(level!==quality||target.width!==size.x||target.height!==size.y)allocate(quality,size.x,size.y)
    common.viewColor.value=target.texture
    common.planes.value.set(camera.near,camera.far)
    combine.emulsion.value=photo?.stock??0
    combine.ev.value=photo?.exposure??0
    const projection=camera.projectionMatrix.elements
    common.projection.value.set(1/projection[0],1/projection[5])
    common.offsetXY.value.set(projection[8],projection[9])
    const uv=common.sourcePosition.value
    camera.updateMatrixWorld()
    combine.shutter.value=shutter.sample(scene,camera,time,fields.speed.value,
      moving&&!photo&&!scene.userData.interior&&fields.engineOn.value>0)
    uv.copy(camera.position).add(axis).project(camera).multiplyScalar(.5).addScalar(.5)
    const border=Math.min(uv.x,1-uv.x,uv.y,1-uv.y)
    uv.z=scene.userData.interior||night===1||uv.z>1?0:T.MathUtils.smoothstep(border,0,.088)
    combine.night.value=night
    for(const key of ['streetLamps','autoPose','tramPose','trafficPose','engineOn','braking']){
      combine[key].value=fields[key].value
    }
    combine.frameIndex.value=Math.floor(time*24)%53
    renderer.setRenderTarget(target)
    renderer.render(scene,camera)
    common.viewWorld.value=camera.matrixWorld
    if(ao){
      common.viewToLight.value.multiplyMatrices(shadow.matrix,camera.matrixWorld)
      common.lightAxis.value=axis
      common.sunlight.value=shadow.map?.texture
      render(contact,ao)
    }
    render(metering,visibility)
    let src=target
    if(photo?.aperture){
      const {x,y,aperture}=photo
      focus.focal.value.set(x,y,aperture===1?.021:.049)
      blurred??=new T.WebGLRenderTarget(size.x,size.y,{depthBuffer:false,type:T.HalfFloatType})
      render(bokeh,blurred)
      src=blurred
      common.viewColor.value=src.texture
    }else if(!photo&&blurred){
      blurred.dispose()
      blurred=null
    }
    for(const next of pyramid){
      down.source.value=src.texture
      down.threshold.value=next===pyramid[0]?1.26-.6*night:.0001
      down.pitch.value.set(1/src.width,1/src.height)
      render(glow,next)
      src=next
    }
    render(finish,null)
  }
  return {draw,release}
}

export function createPost(renderer){
  const supported=renderer.extensions.has('EXT_color_buffer_float')
  const film=supported?createFilm(renderer):null
  let photo=null,moving=false
  function draw(scene,camera,quality,cinematic,night,axis,time,shadow,fields){
    const base=cinematic&&quality!=='low'
    const effect=photo&&(photo.stock||photo.exposure||photo.aperture)
    const active=film&&(base||effect)
    if(active)film.draw(scene,camera,base?quality:'medium',night,axis,time,shadow,fields,photo,moving)
    else{
      const previous=renderer.toneMappingExposure
      renderer.toneMappingExposure=previous*2**(photo?.exposure??0)
      renderer.render(scene,camera)
      renderer.toneMappingExposure=previous
    }
    document.body.classList.toggle('film',!!active)
  }
  return {draw,supported,setShutter:value=>{moving=value},setPhoto:options=>{photo=options},release:()=>film?.release()}
}
