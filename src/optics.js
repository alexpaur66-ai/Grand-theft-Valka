// Circle-of-confusion radius is proportional to the difference between
// subject and focus dioptres. Read the chosen distance on the GPU so a
// screen-space focus pull never stalls for a depth readback.
export const defocusShader=`
  uniform sampler2D viewColor;
  uniform vec3 focal;
  float dioptres(vec2 uv) { return 1./max(.17,metres(uv)); }
  void main() {
    vec3 pixel=texture2D(viewColor,coord).rgb;
    float chosen=dioptres(focal.xy);
    float z=dioptres(coord);
    float scale=focal.z/((.18+projection.y*projection.y)*texel.y);
    float blur=min(.015/texel.y,abs(z-chosen)*scale);
    if(blur<.5) { gl_FragColor=vec4(pixel,1.); return; }
    float weight=1.;
    vec3 color=pixel;
    float phase=dither(gl_FragCoord.xy)*.77;
    vec2 dir=vec2(cos(phase),sin(phase));
    // Vogel spiral over the aperture. Limit light bleeding from foreground
    // silhouettes and slightly favour bright point sources in a defocused disc.
    for(int i=0;i<36;i++){
      float r=sqrt((float(i)+.5)/36.)*blur;
      vec2 uv=coord+texel*dir*r;
      vec3 other=texture2D(viewColor,uv).rgb;
      float depth=dioptres(uv);
      float side=abs(depth-chosen)*scale;
      float front=smoothstep(.005,.03,depth-z);
      float spread=mix(max(blur,side),side,front);
      float unblocked=smoothstep(r-.73,r+.73,spread);
      float intensity=dot(other,vec3(.2126,.7152,.0722));
      float w=unblocked*(1.+min(2.35,intensity*.86));
      color+=other*w;
      weight+=w;
      dir=mat2(-.73737,.67549,-.67549,-.73737)*dir;
    }
    gl_FragColor=vec4(mix(pixel,color/weight,smoothstep(.48,1.48,blur)),1.);
  }`

export const photoGrade=`
  uniform float emulsion,ev;
  vec3 develop(vec3 rgb,float grain){
    float l=luma(rgb);
    if(emulsion<.5)return rgb;
    if(emulsion<1.5){
      // Colour reversal film holds deep blue shadows and dense reds.
      vec3 chrome=mix(vec3(l),rgb,1.138);
      chrome+=mix(vec3(-.018,.012,.024),vec3(.026,.01,-.014),l);
      return (chrome-.46)*1.088+.46+grain*.011;
    }
    if(emulsion<2.5){
      float y=dot(rgb,vec3(.332,.572,.096));
      float silver=mix(y,smoothstep(.033,.966,y),.51);
      return vec3(.026,.031,.040)+vec3(.987,.969,.932)*silver+grain*.042;
    }
    // Warm paper base and gently raised blacks.
    vec3 print=mix(vec3(l),rgb,.795);
    print=print*vec3(.915,.85,.82)+vec3(.116,.095,.086);
    return print+vec3(.013,.025,.004)*sin(l*3.14)+grain*.031;
  }`
