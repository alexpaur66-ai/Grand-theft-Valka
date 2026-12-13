import * as T from 'three'
import { rainBeads } from './vehicle-finish.js'

// The mechanical arms and the water on the glass use the same sweep.
export const bladePivots=[.209,.937]
const period=2.25,stroke=1/.64,limit=1.32
export function bladeAngle(time){
  const f=Math.min(1,(time%period)/stroke)
  return -.5*limit*(1-Math.cos(f*Math.PI*2))
}

// Water is attached to the raked windscreen, outside the gauges, vents and
// trim. The analytical last pass of either blade gives every drop an age.
// A frozen simulation therefore freezes both the rain and the swept area.
export function windscreenRain(plane){
  const uniforms={
    seconds:{value:0},speed:{value:0},warm:{value:0},storm:{value:0},drops:{value:rainBeads()},
    sweep:{value:new T.Vector3(period,stroke,limit)},
    pivots:{value:new T.Vector2(...bladePivots)}
  }
  const material=new T.ShaderMaterial({
    uniforms,depthWrite:false,transparent:true,
    vertexShader:`
      varying vec2 glass;
      void main(){
        glass=position.xy;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      varying vec2 glass;
      uniform sampler2D drops;
      uniform vec3 sweep;
      uniform vec2 pivots;
      uniform float seconds,speed,warm,storm;
      float clearance(vec2 p){
        vec2 d=vec2(-p.x,p.y);
        float r=length(d);
        float inPath=smoothstep(.162,.183,r)*(1.-smoothstep(.597,.618,r));
        float a=atan(d.y,d.x)-asin(clamp(.031/max(.01,r),0.,1.));
        inPath*=smoothstep(-.012,.013,a)*(1.-smoothstep(sweep.z-.016,sweep.z+.016,a));
        float outward=sweep.y*acos(clamp(1.-2.*a/sweep.z,-1.,1.))*.15915494;
        float returnTime=sweep.y-outward;
        float age=min(mod(seconds-outward,sweep.x),mod(seconds-returnTime,sweep.x));
        return inPath*exp(-age*1.32);
      }
      void main(){
        float fresh=max(clearance(glass-vec2(pivots.x,0.)),clearance(glass-vec2(pivots.y,0.)));
        float wind=smoothstep(.0,24.,speed);
        vec2 uv=glass*vec2(1.63,1.21);
        vec4 small=texture2D(drops,uv);
        vec2 trail=glass*vec2(.73,.456)+vec2(.453,seconds*.083);
        trail.x+=.004*sin(39.*trail.y)+wind*.057*(glass.x-.29)*glass.y;
        trail.y-=wind*.061*glass.y*glass.y;
        vec4 big=texture2D(drops,trail);
        // Keep the wiped glass mostly clear. Larger rivulets survive
        // beyond the tips of the blades, especially at the passenger edge.
        float fine=smoothstep(.095,.72,small.b)*(.94-.93*fresh);
        float bead=smoothstep(.14,.66,big.b)*(1.-smoothstep(.05,.46,fresh));
        // The break after a shower leaves a few beads beyond the swept glass.
        float rim=smoothstep(.18,.57,length((glass-vec2(.105,.27))*vec2(.82,1.2)));
        float strength=mix(fine*.50*rim,max(fine,bead),storm);
        vec2 slope=(mix(small.rg,big.rg,step(fine,bead))-.502)*2.;
        float glint=max(0.,dot(slope,vec2(.37,-.93)));
        glint=glint*glint*.81+pow(max(0.,dot(slope,vec2(-.37,.93))),6.)*.51;
        vec3 colour=mix(vec3(.48,.74,1.26),vec3(2.24,1.1,.33),warm);
        vec3 light=mix(vec3(.002,.006,.014),colour,glint);
        float edge=1.-smoothstep(.32,.54,-glass.x);
        float base=smoothstep(-.045,.04,glass.y);
        float fade=smoothstep(.02,.16,length(glass-vec2(.13,.28)));
        float alpha=(.25+.21*glint)*strength*edge*base*(.74+.26*fade);
        gl_FragColor=vec4(light,alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  const g=new T.PlaneGeometry(2.15,.85).translate(.537,.308,.023)
  const pane=new T.Mesh(g,material)
  pane.name='Rain on the windscreen'
  pane.renderOrder=12
  plane.add(pane)
  return (weather,time,car,warm)=>{
    pane.visible=weather>0
    uniforms.storm.value=weather===2?1:0
    uniforms.seconds.value=weather===2?time:1.55
    uniforms.speed.value=Math.abs(car.speed||0)
    uniforms.warm.value=warm
  }
}

// The exterior blade wraps over the GT's crowned glass as the arm turns.
// One dynamic strip mesh follows the same clock as the cockpit mechanism.
export function exteriorWipers(body,finish,screen){
  const vertices=[],indices=[],rgb=[],normals=[]
  function strip(at,colour,steps,x0,y0,x1,y1,w,depth,bow=0){
    const c=new T.Color(colour)
    for(let i=0;i<=steps;i++){
      const u=i/steps,k=vertices.length
      if(i)indices.push(k-2,k-1,k,k,k-1,k+1)
      for(const s of [-1,1]){
        vertices.push([at,T.MathUtils.lerp(x0,x1,u),T.MathUtils.lerp(y0,y1,u)+s*w,
          depth+bow*Math.sin(Math.PI*u)])
        rgb.push(c.r,c.g,c.b)
        normals.push(0,.8,-.6)
      }
    }
  }
  for(const x of bladePivots){
    const pivot=x-.34
    strip(pivot,0x141518,12,-.604,.031,-.171,.031,.0075,.009)
    strip(pivot,0x78797a,8,-.558,.034,-.226,.034,.0023,.011,.006)
    strip(pivot,0x222326,6,-.004,0,-.389,.031,.007,.016,.006)
    strip(pivot,0xa9a89f,5,-.043,.005,-.366,.031,.0019,.019,.006)
    strip(pivot,0x0e1013,2,-.016,0,.014,0,.013,.024)
  }
  const geo=new T.BufferGeometry()
  const position=new T.BufferAttribute(new Float32Array(vertices.length*3),3)
  position.setUsage(T.DynamicDrawUsage)
  geo.setAttribute('position',position)
  geo.setAttribute('normal',new T.Float32BufferAttribute(normals,3))
  geo.setAttribute('color',new T.Float32BufferAttribute(rgb,3))
  geo.setIndex(indices)
  geo.boundingSphere=new T.Sphere(new T.Vector3(0,1,-.72),1)
  const mesh=new T.Mesh(geo,finish)
  mesh.name='Windscreen blades'
  mesh.receiveShadow=true
  mesh.userData.cosmetic=true
  body.add(mesh)
  const point=[]
  let previous
  function move(angle){
    if(previous===angle)return
    previous=angle
    const c=Math.cos(angle),s=Math.sin(angle)
    for(let i=0;i<vertices.length;i++){
      const [x,dx,dy,height]=vertices[i]
      const t=.056+(dx*s+dy*c)*1.13
      const u=(x+.932*(dx*c-dy*s))/(.778-.16*t)
      screen(u,t,height,point)
      position.setXYZ(i,...point)
    }
    position.needsUpdate=true
  }
  move(0)
  return move
}
