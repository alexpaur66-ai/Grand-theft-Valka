import * as T from 'three'
import { clamp, distance } from './city.js'

// Two fixed-size circular buffers. The spray starts at the back edge of each
// tyre and retains some of the car's world velocity. Skid marks stay on the
// ground and disappear slowly, wet tracks fill back in much sooner.
export function createTyreEffects(scene){
  const marks=260, drops=224
  const road=new T.BufferGeometry(), mist=new T.BufferGeometry()
  const label=new T.Group()
  label.name='Tyre contact effects'
  scene.add(label)
  function attribute(geometry,name,n,size){
    const attr=new T.BufferAttribute(new Float32Array(n*size),size)
    attr.setUsage(T.DynamicDrawUsage)
    geometry.setAttribute(name,attr)
    return attr
  }
  const lines=attribute(road,'position',marks*4,3)
  const ages=attribute(road,'birth',marks*4,3)
  const indices=[]
  for(let i=0;i<marks*4;i+=4)indices.push(i,i+1,i+2,i+1,i+3,i+2)
  road.setIndex(indices)
  const seconds={value:0}
  const strip=new T.Mesh(road,new T.ShaderMaterial({
    transparent:true,side:T.DoubleSide,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1,
    uniforms:{seconds},
    vertexShader:`
      attribute vec3 birth;
      uniform float seconds;
      varying float strength,across;
      void main(){
        float remaining=clamp(1.-(seconds-birth.x)*birth.y,0.,1.);
        strength=remaining*birth.z;
        across=mod(float(gl_VertexID),2.);
        gl_Position=projectionMatrix*viewMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      varying float strength,across;
      void main(){
        float face=smoothstep(.0,.11,min(across,1.-across));
        float tread=.76+.24*smoothstep(.08,.22,abs(fract(across*4.)-.5));
        gl_FragColor=vec4(.051,.042,.049,strength*face*tread);
      }`
  }))
  strip.material.forceSinglePass=true
  strip.frustumCulled=false
  const origin=attribute(mist,'position',drops,3)
  const velocity=attribute(mist,'velocity',drops,3)
  const birth=attribute(mist,'birth',drops,3)
  const spray=new T.Points(mist,new T.ShaderMaterial({
    uniforms:{seconds},transparent:true,depthWrite:false,
    vertexShader:`
      attribute vec3 velocity,birth;
      uniform float seconds;
      varying float strength;
      void main(){
        float age=clamp(seconds-birth.x,0.,1.4);
        float life=clamp(age*birth.y,0.,1.);
        vec3 p=position+velocity*age;
        p.y-=.64*age*age;
        vec4 v=viewMatrix*vec4(p,1.);
        strength=birth.z*(1.-life)*(1.-life)*smoothstep(.0,.15,p.y);
        gl_PointSize=clamp((1.+7.*life)*48./max(1.,-v.z),1.,102.);
        gl_Position=projectionMatrix*v;
      }`,
    fragmentShader:`
      varying float strength;
      void main(){
        vec2 st=gl_PointCoord*2.-1.;
        float weight=max(0.,1.-dot(st,st));
        gl_FragColor=vec4(.80,.81,.82,strength*weight*weight);
      }`
  }))
  spray.frustumCulled=false
  label.add(strip,spray)
  let last=[null,null],markIndex=0,dropIndex=0,until=0,sprayUntil=0,seed=9723
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
  function reset(){
    last=[null,null]
    ages.array.fill(0)
    birth.array.fill(0)
    ages.needsUpdate=birth.needsUpdate=true
    spray.visible=strip.visible=false
    until=sprayUntil=0
  }
  reset()
  function frame(time,dt,car,wet){
    seconds.value=time
    strip.visible=until>time
    spray.visible=sprayUntil>time
    if(!car?.active||!dt){
      last=[null,null]
      return
    }
    const speed=Math.abs(car.speed),slip=clamp((car.slip-.135)*1.28,0,1)
    const s=Math.sin(car.heading),c=Math.cos(car.heading)
    const walking=clamp((speed-1)/5,0,1)
    const density=Math.max(slip*.61,wet?walking*.13:0)
    const sprayAmount=Math.max(slip*.28,wet?clamp((speed-4)/21,0,1)*.19:0)
    if(density<.012&&sprayAmount<.01){
      last=[null,null]
      return
    }
    for(let i=0;i<2;i++){
      const side=i*2-1
      const x=car.x+c*.766*side-s*1.24,z=car.z+s*.766*side+c*1.24
      const tire={x,z,c,s},previous=last[i]
      const dist=previous?distance(tire,previous):Infinity
      if(dist>.08)last[i]=tire
      if(dist>.08&&dist<4.8&&density>.012){
        const index=markIndex*4
        for(let vertex=0;vertex<4;vertex++){
          const p=vertex<2?previous:tire,w=vertex%2?.103:-.103
          lines.setXYZ(index+vertex,p.x+p.c*w,.011,p.z+p.s*w)
          ages.setXYZ(index+vertex,time,wet?.34:.045,density)
        }
        strip.visible=true
        until=time+(wet?3:23)
        markIndex=(markIndex+1)%marks
        lines.needsUpdate=ages.needsUpdate=true
      }
      if(sprayAmount>.012){
        const count=Math.ceil(Math.min(dt,.1)*55)
        for(let j=0;j<count;j++){
          const out=side*(.4+random()*.91)
          const back=car.speed*(.061+.193*random())
          const age=dt*j/count
          origin.setXYZ(dropIndex,x-.14*s,.14,z+.14*c)
          velocity.setXYZ(dropIndex,c*out+s*back,random()*.72+.46,s*out-c*back)
          birth.setXYZ(dropIndex,time-age,wet?2.45:.92,sprayAmount)
          dropIndex=(dropIndex+1)%drops
        }
        spray.visible=true
        sprayUntil=time+1.1
        origin.needsUpdate=velocity.needsUpdate=birth.needsUpdate=true
      }
    }
  }
  return {frame,reset}
}
