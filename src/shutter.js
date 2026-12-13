import { Matrix4, Vector3, Quaternion, MathUtils } from 'three'

// Estimate the screen velocity of the static surroundings from the depth
// image. The projection is from this camera into the preceding camera.
// There is no history of colours, so a teleport or cut cannot leave a ghost.
export function createShutter(){
  const oldProjection=new Matrix4(),toPrevious=new Matrix4()
  const oldPosition=new Vector3(),oldRotation=new Quaternion()
  let stamp=-Infinity,lastScene
  function sample(scene,camera,time,speed,enabled){
    const dt=time-stamp
    const allowed=enabled&&scene===lastScene&&dt>.0025&&dt<.125&&
      oldPosition.distanceToSquared(camera.position)<(1.25+dt*35)**2&&
      Math.abs(oldRotation.dot(camera.quaternion))>.993
    toPrevious.multiplyMatrices(oldProjection,camera.matrixWorld)
    oldProjection.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
    oldPosition.copy(camera.position)
    oldRotation.copy(camera.quaternion)
    lastScene=enabled?scene:null
    stamp=time
    return allowed?Math.min(1,.0125/dt)*MathUtils.smoothstep(Math.abs(speed),4,17):0
  }
  return {sample,toPrevious}
}

export const shutterGLSL=`
  uniform mat4 previousCamera;
  uniform float shutter;
  // The GT moves with the dolly. Reprojecting it as part of the road
  // would streak its plate and lights, so preserve the body and cockpit.
  float bodyMask(vec3 pt,vec4 pose){
    vec2 q=pt.xz-pose.xy;
    float axial=abs(dot(q,pose.zw));
    float side=abs(q.x*pose.w-q.y*pose.z);
    return (1.-smoothstep(2.16,2.38,axial))*(1.-smoothstep(1.04,1.23,side));
  }
  vec3 motion(vec3 base,vec3 p) {
    if(shutter<=0.||p.z>-.92)return base;
    vec4 old=previousCamera*vec4(p,1.);
    if(old.w<.1)return base;
    vec2 motionUV=(coord-(old.xy/old.w*.5+.5))*shutter;
    vec2 px=motionUV/texel;
    float travel=length(px);
    if(travel<.45)return base;
    vec3 world=(viewWorld*vec4(p,1.)).xyz;
    float cap=clamp(.013/texel.y,6.,16.);
    motionUV*=min(1.,cap/max(travel,.5));
    if(world.y<1.8&&world.y>.025) {
      float preserve=bodyMask(world,autoPose);
      if(length(world.xz-trafficPose[0].xy)<3.)preserve=max(preserve,bodyMask(world,trafficPose[0]));
      if(preserve>.99)return base;
      motionUV*=1.-preserve;
    }
    vec3 sum=base*1.35;
    float weight=1.35;
    for(int i=-3;i<=3;i++){
      if(i==0)continue;
      vec2 q=clamp(coord+motionUV*float(i)*.154,texel,vec2(1.)-texel);
      float dz=abs(metres(q)+p.z);
      float w=(1.-.09*abs(float(i)))*(1.-smoothstep(.25-.048*p.z,.7-.12*p.z,dz));
      sum+=w*texture2D(viewColor,q).rgb;
      weight+=w;
    }
    return mix(base,sum/weight,smoothstep(.45,1.65,travel));
  }`
