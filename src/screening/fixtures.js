import * as T from 'three'
import { Batch, landscapeTexture, patinaMap } from '../landscape.js'
import { chairs, floor, projector, screen } from './layout.js'
import { mountProjector } from './projector.js'

const { PI,cos,sin }=Math
const black=0x1e2526,steel=0x566363,brass=0xc99c54,oak=0x8d5734
const bead=new T.IcosahedronGeometry(1)
const plane=new T.PlaneGeometry()

function furnitureFinish({clock,night,power}) {
  const mat=new T.MeshLambertMaterial({vertexColors:true})
  mat.onBeforeCompile=shader=>{
    shader.uniforms.uPatina={value:patinaMap()}
    shader.uniforms.uClock=clock
    shader.uniforms.uNight=night
    shader.uniforms.uPower=power
    shader.vertexShader='varying vec3 fixture; varying vec2 grainUv;\n'+shader.vertexShader
      .replace('#include <begin_vertex>',`
        #include <begin_vertex>
        fixture=position;
        grainUv=vec2(dot(position.xz,vec2(.78,1.)),abs(normal.y)>.68?position.x:position.y);
      `)
    shader.fragmentShader=`
      varying vec3 fixture;
      varying vec2 grainUv;
      uniform sampler2D uPatina;
      uniform float uNight,uPower,uClock;
    `+shader.fragmentShader.replace('#include <opaque_fragment>',`
      vec3 c=diffuseColor.rgb;
      if(c.r>2.9) {
        // The lens front fades to blue coated glass behind a closed shutter.
        outgoingLight=vec3(.044,.109,.137)+c*uPower*(1.71+.017*sin(uClock*41.));
      } else if(c.r>1.31) {
        outgoingLight=c*(.48+.65*uPower);
      } else {
        vec3 wear=texture2D(uPatina,grainUv*2.7).rgb-.5;
        float timber=step(c.g*2.05,c.r);
        float grain=.08*sin(grainUv.y*412.+wear.g*3.48);
        float sky=pow(1.-abs(dot(normal,normalize(vViewPosition))),2.);
        float gleam=pow(abs(dot(normal,normalize(vec3(.263,.46,1.)))),27.);
        float amber=exp(-.12*abs(fixture.y-2.7));
        float spill=1.-smoothstep(2.,6.61,fixture.x-${screen.x.toFixed(3)});
        outgoingLight+=uNight*vec3(.773,.387,.154)*c*amber;
        outgoingLight+=vec3(.31,.387,.472)*uPower*c*(.14+.66*spill);
        outgoingLight+=vec3(.755,.727,.546)*(sky*.081+.197*gleam)*(1.-.76*timber);
        outgoingLight*=.95+dot(wear,vec3(.186,.193,.094))+grain*timber;
      }
      #include <opaque_fragment>`)
  }
  return mat
}

function contacts(group,shadows) {
  const map=landscapeTexture(128,128,p=>{
    const radial=p.createRadialGradient(64,64,3,64,64,63)
    radial.addColorStop(0,'#1d0d06b6')
    radial.addColorStop(.63,'#1f120951')
    radial.addColorStop(1,'#29170b00')
    p.fillStyle=radial
    p.fillRect(0,0,128,128)
  })
  const mat=new T.MeshBasicMaterial({map,transparent:true,opacity:.81,depthWrite:false})
  shadows.build(group,'Kampa · screening contact shadows',mat,false)
}

function portableScreen(frame,shadow) {
  const {x,y,z,width,height}=screen
  const bottom=y-height/2,top=y+height/2
  // The face of the linen is mounted just in front of the dark backing.
  frame.box(0x282728,x-.026,y,z,.044,height+.116,width+.117)
  for(const s of [-1,1]) {
    const rail=y+s*(height*.5+.108)
    const edge=z+s*(width*.5-.082)
    frame.rod([x-.054,rail,z-width*.5-.108],[x-.054,rail,z+width*.5+.108],.057,
      s===1?0xaaa18b:steel,1,16)
    frame.add(bead,black,x-.054,rail,z-width*.5-.107,.067,.067,.042)
    frame.add(bead,black,x-.054,rail,z+width*.5+.107,.067,.067,.042)
    frame.box(0x171f20,x-.018,y,z+s*(width*.5+.033),.057,height+.1,.061)
    frame.rod([x-.099,floor+.038,edge],[x-.099,top+.077,edge],.032,steel,1,9)
    frame.rod([x-.099,floor+.073,edge],[x-.099,bottom-.2,edge],.047,black,1,9)
    frame.rod([x-.099,bottom-.263,edge],[x-.099,bottom-.187,edge],.059,brass,1,8)
    frame.box(steel,x-.064,floor+.058,edge,.671,.047,.098)
    for(const dir of [-1,1]) {
      const px=x-.064+dir*.311
      frame.box(black,px,floor+.037,edge,.114,.074,.108)
      frame.rod([px,floor+.062,edge],[x-.099,floor+.452,edge],.014,steel,1,6)
    }
    shadow(x-.064,edge,.95,.37)
  }
  frame.box(0xdfceaa,x+.003,top+.108,z,.028,.056,.568)
  frame.box(black,x+.021,top+.108,z,.014,.028,.38)
  shadow(x-.054,z,.817,5.51)
}

function foldingChair(frame,shadow,chair,index) {
  const {x,z,heading:a}=chair
  const wood=[0x865032,0x966041,0x794329,0xa2663e][index%4]
  const at=(u,y,v)=>[x+u*cos(a)+v*sin(a),floor+y,z-u*sin(a)+v*cos(a)]
  for(const s of [-1,1]) {
    const side=s*.212
    frame.rod(at(side,.023,.24),at(side,.871,-.267),.015,black,1,6)
    frame.rod(at(side,.023,-.219),at(side,.449,.19),.017,steel,1,6)
    frame.rod(at(side,.441,-.201),at(side,.441,.204),.019,black,1,6)
    frame.add(bead,brass,...at(s*.229,.303,.058),.019,.021,.021,a)
    for(const v of [-.219,.24]) {
      frame.box(black,...at(side,.02,v),.044,.041,.045,a)
      const [u,,w]=at(side,.019,v)
      shadow(u,w,.249,.229)
    }
    frame.rod(at(-.211,.148,s*.17),at(.211,.148,s*.17),.014,steel,1,6)
  }
  for(let i=0;i<5;i++) {
    frame.box(i%2?wood:oak,...at(0,.462,-.171+i*.086),.469,.032,.081,a)
  }
  for(let i=0;i<2;i++) {
    const y=.714+.094*i,v=-.179-.053*i
    frame.box(wood,...at(0,y,v),.485,.09,.028,a,-.499)
    for(const s of [-1,1])frame.add(bead,brass,...at(s*.214,y,v+.018),.012,.013,.008,a)
  }
  shadow(x,z,1.064,.987)
}

function projectionStand(frame,shadow) {
  const {x,z,top,width,depth}=projector
  for(const s of [-1,1]) {
    const p=z+.282*s
    for(const dir of [-1,1]) {
      const foot=x+dir*.294
      frame.rod([foot,floor+.031,p],[x-dir*.308,top-.039,p],.021,steel,1,7)
      frame.box(black,foot,floor+.031,p,.078,.062,.071)
      frame.rod([foot,floor+.087,p],[x+dir*.197,floor+.25,p],.017,black,1,6)
      shadow(foot,p,.359,.295)
    }
    frame.add(bead,brass,x,floor+.676,p,.042,.044,.042)
    frame.rod([x-.329,top-.05,p],[x+.329,top-.05,p],.029,black,1,8)
    frame.rod([x+.251*s,floor+.132,z-.282],[x+.251*s,floor+.132,z+.282],.018,steel,1,7)
  }
  frame.box(oak,x,top-.026,z,width,.052,depth)
  frame.box(0xab7448,x,top-.006,z,width-.004,.012,depth-.004)
  frame.box(brass,x,top-.043,z,width+.003,.009,depth+.003)
  shadow(x,z,1.38,1.14)
}

export function buildFixtures(group,projection) {
  const frame=new Batch(),shadows=new Batch()
  const finish=furnitureFinish(projection.uniforms)
  function shadow(x,z,w,d) {
    shadows.add(plane,0xffffff,x,floor+.006,z,w,d,1,0,-PI/2)
  }
  portableScreen(frame,shadow)
  for(const [index,chair] of chairs.entries())foldingChair(frame,shadow,chair,index)
  projectionStand(frame,shadow)
  const slides=mountProjector(group,frame,finish,projection)
  const mesh=frame.build(group,'Kampa · slide projector and folding chairs',finish)
  contacts(group,shadows)
  return (state,travel)=>{
    mesh.castShadow=state.quality!=='low'
    slides(state,travel)
  }
}
