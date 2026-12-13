import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { indexed } from './vehicle-geometry.js'

// A driving glove curls around the rim, with its back towards the driver.
// Distances here are millimetres and the origin is the centre of the grip.
// Both hands share one mesh and material, mirrored across the steering column.
const { PI,cos,sin }=Math
const TAU=PI*2
const leather=0x85482a,edge=0xac7145,shadow=0x271417,lace=0xc69257
function makeGlove(){
  const parts=[]
  function part(geometry,color,at=[0,0,0],angle=0){
    const g=indexed(geometry).rotateZ(angle).translate(...at)
    g.deleteAttribute('uv')
    const tint=new T.Color(color)
    const rgb=new Float32Array(g.attributes.position.count*3)
    const pos=g.attributes.position
    for(let i=0;i<pos.count;i++){
      const z=pos.getZ(i),x=pos.getX(i),y=pos.getY(i)
      // Occlusion inside the grip and a little variation along the seams.
      const shade=T.MathUtils.clamp(.56+.0093*z-.0028*Math.max(0,x-29)+.046*sin(x*1.03+y*2.7),.38,1.15)
      rgb[3*i]=tint.r*shade
      rgb[3*i+1]=tint.g*shade
      rgb[3*i+2]=tint.b*shade
    }
    g.setAttribute('color',new T.BufferAttribute(rgb,3))
    parts.push(g)
  }
  function oval(color,x,y,z,w,h,d,angle=0,n=10){
    part(new T.SphereGeometry(1,n,Math.ceil(n*.54)).scale(w,h,d),color,[x,y,z],angle)
  }
  function piping(color,points,gauge,n,radial=5){
    const curve=new T.CatmullRomCurve3(points.map(v=>new T.Vector3(...v)))
    part(new T.TubeGeometry(curve,n,gauge,radial),color)
  }
  function loft(color,rings,n=16){
    const v=[],idx=[]
    for(const [j,[y,x,z,w,d]] of rings.entries())for(let i=0;i<n;i++){
      const a=i*TAU/n
      const k=i+j*n,l=(i+1)%n+j*n
      v.push(x+w*cos(a),y,z+d*sin(a))
      if(j)idx.push(k-n,k,l,l,l-n,k-n)
    }
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(v,3))
    g.setIndex(idx)
    g.computeVertexNormals()
    part(g,color)
  }
  loft(0x29323a,[
    [-263,137,123,71,70],[-179,85,101,63,52],[-146,62,90,54,49],
    [-133,58,87,56,47],[-121,55,80,48,41],[-117,51,78,54,47],
    [-99,44,74,45,38],[-91,42,71,41,31],[-91,42,71,1,1]
  ])
  loft(0x9d8b72,[[-102,44,76,43,33],[-88,41,69,38,31],[-82,39,66,34,29]])
  const palm=[
    [-99,44,71,35,27],[-86,41,67,37,29],[-78,40,64,36,29],[-68,37,58,34,27],
    [-53,33,49,35,27],[-40,29,44,39,26],[-25,23,37,39,24],[-3,18,31,37,23],
    [17,15,28,34,22],[29,14,24,31,20],[39,17,20,25,18],[45,22,17,11,12],[47,23,16,1,1]
  ]
  loft(leather,palm,24)
  // Leather strap and its brass press stud just above the shirt cuff.
  loft(0x45231a,[[-88,41,67,38,30],[-85,41,67,40,31],[-71,37,60,37,30],[-69,37,60,34,28]])
  oval(0x39211c,45,-78,91,9,10,5)
  oval(0xc5a576,45,-79,95,6,6,3)
  oval(0x6f4a2d,45,-79,97,3.8,3.8,1.3)
  // Project stitching and ventilation onto the arched back of the hand.
  // This keeps the punched edges flush even as the grip tilts in a bend.
  function skin(x,y,lift=0){
    const j=palm.findIndex(row=>row[0]>=y)
    const a=palm[j-1],b=palm[j],t=(y-a[0])/(b[0]-a[0])
    const r=k=>a[k]+(b[k]-a[k])*t
    return [x,y,r(2)+r(4)*Math.sqrt(Math.max(0,1-((x-r(1))/r(3))**2))+lift]
  }
  function seam(points,color=edge,r=.65){
    piping(color,points.map(([x,y])=>skin(x,y,.55)),r,points.length+3,4)
  }
  function vent(x,y,w,h,opening=false){
    const n=opening?20:12,inner=opening?.80:.76
    const rings=[[0,1.7],[inner,1.7],[inner+.03,2.1],[1,.54],[1.12,.44]]
    const colours=[opening?0x83462a:0x301818,opening?0x76402c:0x361a14,shadow,0xd18d59,0x6a371c]
    const v=[],idx=[],rgb=[]
    for(const [j,[radius,lift]] of rings.entries())for(let i=0;i<n;i++){
      const a=i*TAU/n,k=i+j*n,l=(i+1)%n+j*n
      const u=x+w*radius*cos(a),t=y+h*radius*sin(a)
      v.push(...skin(u,t,lift))
      const c=new T.Color(colours[j]).multiplyScalar(.78+.18*sin(a)-.11*cos(a))
      rgb.push(c.r,c.g,c.b)
      if(j)idx.push(k-n,k,l,l,l-n,k-n)
    }
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(v,3))
    g.setAttribute('color',new T.Float32BufferAttribute(rgb,3))
    g.setIndex(idx)
    g.computeVertexNormals()
    parts.push(g)
  }
  for(const [j,y] of [31,13,-6,-24].entries()){
    const n=j===3?8.3:9.6
    const p=[[31,y-1,31],[42,y,14],[39,y+1,-2],[28,y+1,-16],[11,y,-23],[-4,y-2,-17]]
    piping(0x653323,p,n,10,7)
    oval(0x653323,-4,y-2,-17,n,n*.92,n*.91)
    const x=[12.3,15.4,18,22.4][j]
    vent(x,y,6.6,5.1)
    for(const k of [0,1])vent(x+9.3+k*4.8,y,1.6,1.55)
    if(j){
      const h=y+9
      seam([[x+2,h],[x+10,h+.5],[x+17,h-.5],[x+22,h-2]],0x582919,.92)
      seam([[x+4,h-1.6],[x+10,h-1],[x+17,h-2],[x+20,h-3]])
    }
  }
  // Opposable thumb rests on the rib inside the wooden rim.
  piping(leather,[[15,-27,46],[-6,-15,43],[-17,2,37],[-20,20,23],[-18,34,17]],12,12,9)
  oval(leather,-18,34,17,11.8,13,11.3,-.17)
  piping(edge,[[-17,-10,47],[-26,0,39],[-31,18,25],[-29,36,18]],.88,8)
  piping(0x4b2217,[[-29,19,29],[-25,19,34],[-17,19,36],[-11,18,33]],.77,6)
  seam([[22,-65],[11,-42],[0,-31],[-6,-21],[-9,-5],[-10,9]],0x46231b,1.19)
  seam([[19,-65],[8,-42],[-3,-31],[-9,-21],[-12,-5],[-13,9]])
  vent(30,-49,14,12,true)
  seam([[46,-64],[48,-48],[46,-28],[42,-12],[39,13]])
  for(let i=0;i<6;i++)oval(lace,...skin(51-i,-61+i*7,1),.87,2.1,.94,-.08,6)
  return mergeGeometries(parts).scale(.001,.001,.001)
}

export function driverHands(column){
  const skin=makeGlove()
  const finish=new T.MeshStandardMaterial({vertexColors:true,roughness:.52,metalness:.035})
  // The bulbs light the leather but leave its cut-outs and the jacket dark.
  finish.onBeforeCompile=shader=>{
    shader.vertexShader='varying vec3 gripPt;\n'+shader.vertexShader.replace(
      '#include <begin_vertex>', '#include <begin_vertex>\n gripPt=position;')
    shader.fragmentShader='varying vec3 gripPt;\n'+shader.fragmentShader.replace('#include <emissivemap_fragment>',`
      float dash=.96-5.7*abs(gripPt.x-.005)+2.*gripPt.y;
      float grain=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
      totalEmissiveRadiance*=vColor.rgb*(max(.19,dash)+.14*(grain-.5));
      diffuseColor.rgb*=.91+.18*grain;
    `)
  }
  const pivots=[]
  for(const side of [-1,1]){
    const pivot=new T.Group()
    const hand=new T.Mesh(skin,finish)
    hand.name=side<0?'Left driving glove':'Right driving glove'
    hand.position.x=side*.183
    hand.scale.x=side
    pivot.add(hand)
    column.add(pivot)
    pivots.push(pivot)
  }
  return (car,weather,warm)=>{
    // The palms slide on the thin rim near full lock. Limiting their travel
    // also keeps both arms below eye level on a tight assisted turn.
    const steer=car.steer||0
    const angle=-Math.tanh(steer*6.3)*.69
    for(const [i,pivot] of pivots.entries()){
      const side=i*2-1
      pivot.rotation.z=angle+side*.048
      pivot.rotation.x=-.023*side*angle
    }
    const amber=[.25,.285,.28][weather]+warm*.23
    finish.emissive.setRGB(amber,amber*.77,amber*.61)
  }
}
