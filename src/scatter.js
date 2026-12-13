// Both shaders operate on the original camera depth. That keeps the cost of
// street lights independent of how many materials or buildings are in view.

export const airLight=`
  #include <packing>
  uniform sampler2D sunlight;
  uniform mat4 viewToLight,viewWorld;
  uniform vec3 lightAxis;
  uniform float night;

  // Integrate light through the air between the eye and the first surface.
  // The orthographic shadow projection makes each ray a straight segment
  // in light space. The building geometry supplies all the occluders.
  float shaft(vec3 p){
    if(night>.9 || -p.z<.96 || -p.z>350.) return 0.;
    vec3 dir=normalize(p);
    vec3 worldDir=mat3(viewWorld)*dir;
    float toward=max(.0,dot(worldDir,lightAxis));
    float strength=.00034+.0026*pow(toward,10.);
    float dist=min(56.,length(p));
    vec3 start=viewToLight[3].xyz;
    vec3 stepRay=mat3(viewToLight)*dir*(dist/16.);
    vec3 sampleAt=start+stepRay*dither(gl_FragCoord.yx);
    float lit=0.;
    for(int i=0;i<16;++i){
      vec2 margin=min(sampleAt.xy,1.-sampleAt.xy);
      float edge=smoothstep(.0,.11,min(margin.x,margin.y));
      float depth=unpackRGBAToDepth(texture2D(sunlight,sampleAt.xy));
      lit+=step(sampleAt.z,depth)*edge;
      sampleAt+=stepRay;
    }
    return strength*dist*lit/16.;
  }
`

export const streetLight=`
  uniform mat4 viewWorld;
  uniform sampler2D streetLamps;
  uniform vec4 autoPose,tramPose,trafficPose[3];
  uniform float engineOn,braking;

  // Two overlapping headlamp beams. A low upper cutoff keeps the bright
  // part at waist height while turning past a storefront or platform.
  vec3 headlights(vec3 p,vec4 lamp,float nose,float height,float stopLight){
    vec2 delta=p.xz-lamp.xy;
    if(dot(delta,delta)>910.) return vec3(0.);
    float z=dot(delta,lamp.zw);
    float x=abs(dot(delta,vec2(-lamp.w,lamp.z)));
    float ahead=z-nose;
    float width=.5+.3*max(ahead,0.);
    vec2 point=vec2((x-.61)/width,(p.y-height)/(.36+width*.59));
    float beam=(1.-smoothstep(.028,1.3,dot(point,point)))*
      (1.-smoothstep(.21,.57+.046*max(0.,ahead),p.y-height))*smoothstep(.0,1.06,ahead);
    float power=beam*(1.-smoothstep(3.,21.,ahead));
    float behind=-z-nose;
    float rear=smoothstep(.0,.53,behind)*(1.-smoothstep(.42,3.8,behind))*
      (1.-smoothstep(.12,1.,distance(vec2(x,p.y),vec2(.55,.65))));
    return vec3(1.,.79,.49)*power*2.35+vec3(1.,.033,.01)*rear*(.28+stopLight);
  }
  vec3 street(vec3 c,vec3 p){
    if(night<.01 || -p.z>67.) return c;
    vec3 w=(viewWorld*vec4(p,1.)).xyz;
    if(w.y<.14||w.y>10.)return c;
    vec2 atlas=(w.xz+vec2(19.,91.))/vec2(256.,320.);
    vec3 lamps=textureLod(streetLamps,atlas,0.).rgb;
    float radius=1.-smoothstep(3.4,8.65,w.y);
    vec3 energy=lamps*(.74+.23*min(1.,w.y*.42))*radius;
    if(w.y<3.6){
      energy+=headlights(w,autoPose,2.1,.64,braking)*engineOn;
      energy+=headlights(w,tramPose,7.,.94,.035)*.85;
      for(int i=0;i<3;i++)energy+=headlights(w,trafficPose[i],2.08,.64,0.)*.64;
    }
    float fade=smoothstep(.14,.41,w.y)*(1.-smoothstep(38.,67.,-p.z));
    // Approximate reflectance from linear colour. Black paint still reads
    // as black, and a bright pane of glass picks up little extra light.
    float amount=night*night*fade*(1.-smoothstep(.36,1.43,luma(c)));
    vec3 surface=.009+.38*sqrt(max(c,vec3(0.)));
    return c+surface*energy*amount;
  }
`
