import * as T from 'three'
import stratus from './assets/stratus.webp'

// The sky, the directional light, and the lens all use the same direction.
// Angular coordinates are measured from north, along the tram tracks.
const suns=[
  new T.Vector3(-.31,.55,-1).normalize(),
  new T.Vector3(-.32,.21,-1).normalize(),
  new T.Vector3(-.48,.65,-1).normalize()
]

export function createSky(scene){
  // Pre-integrated optical depth and two lighting directions from clouds.cpp.
  // This is data, not a photograph, so the sampler is deliberately linear.
  const clouds=new T.TextureLoader().load(stratus)
  clouds.wrapS=T.RepeatWrapping
  clouds.anisotropy=4
  const uniforms={
    skyMap:{value:clouds},sunAxis:{value:suns[0].clone()},
    weatherIndex:{value:0},elapsed:{value:0}
  }
  const material=new T.ShaderMaterial({
    side:T.BackSide,depthWrite:false,uniforms,
    vertexShader:`
      varying vec3 direction;
      void main(){
        direction=(modelMatrix*vec4(position,1.)).xyz-cameraPosition;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
        gl_Position.z=gl_Position.w;
      }`,
    fragmentShader:`
      varying vec3 direction;
      uniform sampler2D skyMap;
      uniform vec3 sunAxis;
      uniform float elapsed, weatherIndex;
      const float PI=3.14159265359;
      vec3 field(vec2 uv) {
        // Ignore the wrap from 1 to 0 at the back of the panorama when
        // choosing mip levels. Otherwise that meridian will look like a seam.
        vec2 dx=dFdx(uv),dy=dFdy(uv);
        dx.x-=floor(dx.x+.5);
        dy.x-=floor(dy.x+.5);
        return textureGrad(skyMap,uv,dx,dy).rgb;
      }
      void main(){
        vec3 n=normalize(direction);
        float y=max(n.y,0.);
        float elevation=asin(min(y,.999999));
        float afterRain=step(.5,weatherIndex);
        float night=step(1.5,weatherIndex);
        float t=elapsed*.00024;
        float azimuth=atan(n.x,-n.z);
        vec2 uv=vec2(azimuth/(2.*PI)+.5,elevation*2./PI);
        vec3 clouds=field(uv+vec2(t+.27*night,0.));
        vec3 veil=field(uv*vec2(1.,.49)+vec2(.13+t*.37,.045));
        float mu=clamp(dot(n,sunAxis),0.,1.);
        float toward=pow(mu,4.);
        float haze=exp(-y*7.8);
        float low=exp(-y*2.7);
        float clearance=1.-.91*clouds.r;
        float day=1.-afterRain;
        vec3 zenith=mix(vec3(.073,.251,.59),vec3(.053,.102,.26),afterRain);
        vec3 middle=mix(vec3(.32,.68,1.10),vec3(.43,.285,.37),afterRain);
        vec3 horizon=mix(vec3(1.61,1.43,1.16),vec3(1.66,.59,.19),afterRain);
        vec3 zen=mix(zenith, middle, min(1.,1.43*low));
        vec3 sky=mix(zen, horizon, haze);
        sky+=mix(vec3(.56,.45,.34),vec3(.74,.31,.16),afterRain)*toward*(.35+low);
        vec3 moonlight=vec3(.018,.034,.081)+low*vec3(.033,.045,.080)+haze*vec3(.112,.075,.057);
        sky=mix(sky,moonlight,night);

        float opacity=clouds.r*smoothstep(.03,.16, elevation);
        float light=mix(clouds.g,clouds.b,afterRain)/max(.09,clouds.r);
        light=clamp((light-.025)*1.24,0.,1.);
        vec3 base=mix(vec3(.40,.47,.59),vec3(.163,.151,.22),afterRain);
        vec3 edge=mix(vec3(2.42,2.13,1.83),vec3(2.44,1.04,.46),afterRain);
        vec3 cumulus=mix(base,edge,light);
        cumulus+=toward*light*light*vec3(1.8,1.29,.83);
        cumulus=mix(cumulus,mix(vec3(.022,.035,.057),vec3(.148,.185,.27),light),night);
        cumulus=mix(cumulus,sky,.81*exp(-y*6.8));
        float wisps=veil.r*(.057+.09*veil.g)*smoothstep(.0,.13,elevation);
        sky=mix(sky,mix(edge,vec3(.15,.16,.22),night),wisps);
        sky=mix(sky,cumulus,opacity);
        // Angular extent of the sun and its forward-scattering halo.
        float d=length(n-sunAxis);
        float disk=1.-smoothstep(.005,.0078,d);
        vec3 color=mix(vec3(1.,.78,.50),vec3(1.,.47,.17),afterRain);
        color=mix(color,vec3(.58,.78,1.),night);
        float rim=.22*exp(-d*3.1)+.57*exp(-d*12.)+3.1*exp(-d*39.);
        sky+=color*clearance*(rim+disk*22.)*mix(1.,.095,night);
        gl_FragColor=vec4(sky,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  const mesh=new T.Mesh(new T.SphereGeometry(380,32,20),material)
  mesh.name='Hemispherical sky'
  // Render after the opaque city, before glass and particles. Depth testing
  // then eliminates most of the sky pixels when inside a narrow street.
  mesh.frustumCulled=false
  mesh.renderOrder=120
  scene.add(mesh)
  return {
    direction:uniforms.sunAxis.value,
    setWeather(i){
      uniforms.weatherIndex.value=i
      uniforms.sunAxis.value.copy(suns[i])
    },
    advance(camera,time){
      mesh.position.copy(camera.position)
      uniforms.elapsed.value=time
    }
  }
}
