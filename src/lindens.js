import * as T from 'three'
import { Batch, landscapeIndexStream, landscapeTexture as texture, randomLandscape as random } from './landscape.js'
import { lawn, parkLamps } from './park-walk.js'

const { PI,cos,sin }=Math
const tau=2*PI
const quad=new T.PlaneGeometry()

function paintedBark(p) {
  const rand=random(356)
  p.fillStyle='#aa957d'
  p.fillRect(0,0,384,512)
  for(let i=0;i<6200;i++) {
    const x=rand()*384,y=rand()*650,length=14+rand()*133
    const width=rand()**3*8+.47, bend=rand()*12-6
    p.lineWidth=width
    p.strokeStyle=rand()<.52?'#efddba37':'#1e180f55'
    p.beginPath()
    p.moveTo(x,y)
    p.quadraticCurveTo(x+bend,y-length*.53,x+rand()*9-4,y-length)
    p.stroke()
    if(i>2400)continue
    p.lineWidth=1.13
    p.strokeStyle='#ffdeae7a'
    p.beginPath()
    p.moveTo(x-width*.5,y)
    p.lineTo(x-width*.5+bend*.5,y-length*.42)
    p.stroke()
  }
  for(let i=0;i<170;i++) {
    const x=rand()*384,y=rand()*512
    for(let j=0;j<20;j++) {
      p.fillStyle=rand()<.6?'#91905148':'#dfd99c67'
      p.fillRect(x+rand()*13,y+rand()*21,rand()*3,rand()*4)
    }
  }
}

// A bough has three orders of forks and a cluster of leaves at each tip.
// The two sides of the atlas alternate broad linden and pointed maple leaves.
// The texture carries light intensity. The warm or cool hue belongs to the tree.
function paintedSpray(p) {
  const rand=random(4567)
  function leafPath(maple) {
    const path=new Path2D()
    path.moveTo(0,0)
    if(maple) {
      path.lineTo(5,-3)
      path.lineTo(12,-2)
      path.lineTo(10,-6)
      path.lineTo(15,-13)
      path.lineTo(6,-11)
      path.lineTo(7,-20)
      path.lineTo(3,-17)
      path.lineTo(0,-26)
    } else {
      path.bezierCurveTo(10,4,14,-5,9,-14)
      path.bezierCurveTo(6,-21,1,-22,0,-28)
    }
    return path
  }
  for(let variant=0;variant<2;variant++) {
    const leaf=leafPath(variant)
    p.save()
    p.translate(256+variant*512,266)
    const leaves=[]
    function twig(x,y,angle,length,level,light) {
      const dx=x+length*sin(angle), dy=y-length*cos(angle)
      p.strokeStyle=level>1?'#594a3d':'#827257'
      p.lineWidth=.92+level*1.28
      p.beginPath()
      p.moveTo(x,y)
      p.quadraticCurveTo((x+dx)*.5+cos(angle)*4.1,(y+dy)*.5+sin(angle)*3.1,dx,dy)
      p.stroke()
      if(level>0) {
        for(let i=-1;i<=1;i++) {
          const a=angle+i*(.62+rand()*.45)+rand()*.48-.24
          twig(dx,dy,a,length*(.53+rand()*.19),level-1,light*1.067)
        }
      } else {
        for(let i=0;i<11;i++) {
          const a=rand()*tau,r=Math.sqrt(rand())*32
          const u=dx+r*sin(a),v=dy-r*cos(a)
          if(Math.abs(u)>219||v < -226||v>186)continue
          const brightness=Math.min(246,(69+rand()*159)*light)
          leaves.push([u,v,a+rand()-.5,.308+rand()*.451,brightness])
        }
      }
    }
    for(const angle of [-2.49,-1.62,1.66,2.38,-.88,.8,-.27,.23]) {
      twig(0,29,angle,67+rand()*9.6,3,.971-.136*Math.abs(angle))
    }
    for(const [x,y,a,size,light] of leaves) {
      const warmth=rand()-.531
      p.save()
      p.translate(x,y)
      p.rotate(a)
      p.scale(size,size)
      for(const shade of [1,.75]) {
        const c=light*shade
        p.fillStyle='rgb('+(c+warmth*54)+' '+c+' '+(c-warmth*36)+')'
        p.fill(leaf)
        p.scale(-1,1)
      }
      p.fillStyle='#f9ecc6bb'
      p.fillRect(-.46,-18,.92,18)
      p.restore()
    }
    p.restore()
  }
}

function paintedShade(p) {
  const g=p.createRadialGradient(64,64,0,64,64,64)
  g.addColorStop(0,'#1c130bdf')
  g.addColorStop(.26,'#1c130baa')
  g.addColorStop(.62,'#19170c79')
  g.addColorStop(1,'#15100600')
  p.fillStyle=g
  p.fillRect(0,0,128,128)
}

const breeze={value:new T.Vector2()}
let barkMaterial,crownMaterial,shadeMaterial

function crowns() {
  const map=texture(1024,512,paintedSpray)
  map.colorSpace=T.NoColorSpace
  // Premultiplied intensity makes the far mips preserve the tips' colour.
  map.premultiplyAlpha=true
  const material=new T.MeshBasicMaterial({
    map,vertexColors:true,side:T.DoubleSide,alphaTest:.397,alphaToCoverage:true
  })
  material.onBeforeCompile=shader=>{
    shader.uniforms.uBreeze=breeze
    shader.vertexShader=`
      attribute float lantern;
      uniform vec2 uBreeze;
      varying vec2 leafLight;
    `+shader.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      float wind=uBreeze.x;
      float gust=.56+.44*sin(position.x*.132+position.z*.092+wind*.81);
      float sway=sin(wind*1.62+position.z*.31+position.x*.27);
      float flutter=sin(wind*3.85+position.y*1.32+position.x*.74);
      float rim=uv.y*.76+.24;
      float drift=gust*rim*(.12+uBreeze.y*.086);
      transformed.x+=drift*(sway+.21*flutter);
      transformed.z+=drift*(.46*sway-.17*flutter);
      transformed.y+=drift*.184*flutter;
      float range=length(cameraPosition-position);
      leafLight=vec2(lantern,smoothstep(22.,115.,range));
    `)
    shader.fragmentShader='uniform vec2 uBreeze; varying vec2 leafLight;\n'+shader.fragmentShader
      .replace('#include <map_fragment>',`
        vec4 leaf=texture2D(map,vMapUv);
        vec3 pigment=leaf.rgb/max(.23,leaf.a);
        float night=uBreeze.y;
        vec3 lighting=mix(vec3(1.09,1.,.844),vec3(.119,.169,.241),night);
        lighting+=vec3(.34,.061,.0)*night*(1.-night);
        lighting+=leafLight.x*vec3(.914,.42,.118)*night;
        diffuseColor.rgb*=pigment*lighting;
        diffuseColor.a*=min(1.,leaf.a*(1.+.74*leafLight.y));
      `)
  }
  return material
}

const cards=[0,1].map(side=>{
  const card=new T.PlaneGeometry()
  const uv=card.attributes.uv
  for(let i=0;i<uv.count;i++)uv.setX(i,(uv.getX(i)+side)*.5)
  return card
})

function flutedBase() {
  const geo=new T.CylinderGeometry(.56,1,1,12,4,true)
  const {position:p}=geo.attributes
  for(let i=0;i<p.count;i++) {
    const angle=Math.atan2(p.getX(i),p.getZ(i)),height=.5-p.getY(i)
    const rib=1+height*height*(.26+.214*cos(5*angle))
    p.setX(i,p.getX(i)*rib)
    p.setZ(i,p.getZ(i)*rib)
  }
  geo.computeVertexNormals()
  return geo
}
const baseShape=flutedBase()

export function arboretum(scene,locations,park=false) {
  if(!locations.length)return
  const rand=random(park?3214:8175)
  const trunks=new Batch(), leaves=new Batch(), shadows=new Batch()
  const stems=[], sprays=[], lamps=[]
  const colors=[0xa1ad5f,0x829453,0x658153,0x86994b,0x7d9446,0xc0ad56,0xe3aa45,0xce7f41,0x759960,0xb36a43]
  const floor=park?lawn:.15
  for(const {x,z} of locations) {
    const wood=[trunks.faces.length],crown=[leaves.faces.length]
    const base=park?2.36+rand()*1.23:4.25+rand()*.51
    const breadth=(park?1.13:.986)*(.835+rand()*.454)
    const length=.98+.263*sin(x/2.5+z*.91)
    const height=base+3.72*breadth*length
    const autumn=rand()*colors.length|0
    const tone=new T.Color(colors[autumn])
    const heart=[x+rand()*.47-.235,height,z+rand()*.51-.255]
    const first=[heart[0],base,heart[2]]
    const brown=rand()<.52?0xd4cbb9:0xc2b39e
    let lamp=0
    if(park) {
      for(const point of parkLamps) {
        const dist=(x-point.x)**2+(z-point.z)**2
        lamp=Math.max(lamp,Math.exp(-dist/51))
      }
    }
    trunks.add(baseShape,brown,x,floor+.318,z,.339*breadth,.636,.339*breadth)
    trunks.rod([x,floor+.44,z],[heart[0],base+.16,heart[2]],.217*breadth,brown,.815,9)
    trunks.rod(first,heart,.183*breadth,brown,.51,7)
    const twigs=[]
    const yaw=rand()*tau
    for(let i=0;i<9;i++) {
      const a=i*2.39+rand()*.371+yaw
      const f=i/9
      const radius=breadth*(2.58-1.6*f+rand()*.811)
      const point=(rad,y)=>[heart[0]+sin(a)*rad,y,heart[2]+cos(a)*rad]
      const fork=point(radius*.47,base+(.71+f*3.12)*breadth*length)
      fork[2]+=.34*cos(i*3.9)
      const tip=point(radius,base+(2.18+f*3.62+rand()*.888)*breadth*length)
      trunks.rod(point(0,base+2.6*f*breadth*length),fork,.111*breadth,brown,.67,5)
      const start=fork.map((v,j)=>v+.035*(v-tip[j]))
      const spur=point(radius*1.087,tip[1]-.412*breadth)
      spur[0]+=.775*cos(a)
      spur[2]-=.775*sin(a)
      twigs.push({a,f,start,tip,spur})
    }
    wood.push(trunks.faces.length)
    for(const {start,tip} of twigs) trunks.rod(start,tip,.074*breadth,brown,.19,5)
    wood.push(trunks.faces.length)
    for(const {start,spur} of twigs) trunks.rod(start,spur,.055*breadth,brown,.12,4)
    for(let i=0;i<5;i++) {
      const a=1.257*i+yaw
      trunks.rod([x+.068*sin(a),floor+.408,z+.068*cos(a)],
        [x+.624*breadth*sin(a),floor-.012,z+.624*breadth*cos(a)],.116*breadth,brown,.17,4)
    }
    wood.push(trunks.faces.length)
    stems.push(wood)
    for(let k=0;k<4;k++) {
      for(const {a,f,tip} of twigs) {
        const direction=a+k*1.71+rand()*.44
        const reach=(k===0?0:rand()*1.01)*breadth
        const cx=tip[0]+reach*cos(direction),cz=tip[2]+reach*sin(direction)
        const layer=rand()-.45
        const size=(3.24+rand()*1.79)*breadth
        const pitch=k===2?.971+rand()*.25:rand()*1.145-.571
        const roll=rand()*1.72-.86
        const extent=.427*size*cos(pitch)*(cos(roll)+Math.abs(sin(roll)))
        const cy=Math.max(tip[1]+layer*breadth,(park?2.18:4.24)+extent)
        const bough=rand()*.232-.097
        const card=cards[autumn>4&&autumn!==8?1:0]
        const start=leaves.points.length
        leaves.add(card,tone,cx,cy,cz,size,size,1,direction,pitch,roll)
        // The entire canopy has one continuous light field. Facing the sun
        // is warmer, the underside cooler, and the inner crown in shade.
        for(let j=start;j<leaves.points.length;j+=3) {
          const dx=(leaves.points[j]-heart[0])/breadth
          const dz=(leaves.points[j+2]-heart[2])/breadth
          const dy=(leaves.points[j+1]-heart[1])/(breadth*length)
          const light=Math.max(.194,.641+.102*dy-.046*dx-.103*dz+.144*f+bough)
          leaves.colors[j]*=light
          leaves.colors[j+1]*=light
          leaves.colors[j+2]*=light+.053
          lamps.push(Math.min(255,255*lamp*Math.max(0,.63-.136*dy)))
        }
      }
      if(k>0)crown.push(leaves.faces.length)
    }
    sprays.push(crown)
    shadows.add(quad,0xffffff,x,floor+(park?.007:.022),z,2.17,2.21,1,0,-PI/2)
  }
  barkMaterial??=new T.MeshLambertMaterial({map:texture(384,512,paintedBark),vertexColors:true})
  crownMaterial??=crowns()
  shadeMaterial??=new T.MeshBasicMaterial({
    map:texture(128,128,paintedShade),vertexColors:true,transparent:true,opacity:.76,depthWrite:false
  })
  const stemsMesh=trunks.build(scene,'Lindens · trunks',barkMaterial)
  const crownMesh=leaves.build(scene,'Lindens · canopy',crownMaterial)
  crownMesh.geometry.setAttribute('lantern',new T.Uint8BufferAttribute(lamps,1,true))
  crownMesh.receiveShadow=false
  shadows.build(scene,'Lindens · contact',shadeMaterial,false)
  const streamWood=landscapeIndexStream(stemsMesh,stems)
  const streamLeaves=landscapeIndexStream(crownMesh,sprays)
  const levels=new Uint8Array(locations.length)
  levels.fill(3)
  const direction=new T.Vector3()
  return (time,night=0,camera,quality)=>{
    breeze.value.set(time,night)
    if(!camera?.position)return
    if(camera.getWorldDirection)camera.getWorldDirection(direction)
    const near=quality==='low'?22:quality==='medium'?33:46
    const middle=near*2.23
    const {x,z}=camera.position
    let changed=false
    for(let i=0;i<levels.length;i++) {
      const dx=locations[i].x-x,dz=locations[i].z-z
      const d=Math.sqrt(dx*dx+dz*dz)
      // Keep every tree in the reach of the sun shadow map, including the
      // ones behind the camera. The wet road reflects the same horizontal arc.
      const hidden=d>78&&dx*direction.x+dz*direction.z<-.24*d
      const level=hidden?0:d>middle?1:d>near?2:3
      if(levels[i]!==level) {
        changed=true
        levels[i]=level
      }
    }
    if(!changed)return
    streamWood(levels)
    streamLeaves(levels)
  }
}
