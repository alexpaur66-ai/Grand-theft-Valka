import * as T from 'three'
import { distance, headingTo, nearestRoad, clamp } from './city.js'
import { bendDirection } from './assist.js'
import printUrl from './assets/prague.webp'

const gold=0xffbf32
const unlit=(color,opacity=1)=>new T.MeshBasicMaterial({color,transparent:true,opacity,depthWrite:false,toneMapped:false,side:T.DoubleSide})
function mesh(parent,geometry,mat,x=0,y=0,z=0){
  const child=new T.Mesh(geometry,mat)
  child.position.set(x,y,z)
  parent.add(child)
  return child
}
function band(parent,material,r,w){
  const ring=mesh(parent,new T.RingGeometry(r-w,r,72),material,0,.065)
  ring.rotation.x=-Math.PI/2
  return ring
}
function makeBeam(){
  const c=document.createElement('canvas')
  c.width=8
  c.height=128
  const p=c.getContext('2d')
  const g=p.createLinearGradient(0,0,0,128)
  g.addColorStop(0,'#fff0')
  g.addColorStop(.75,'#ffffff25')
  g.addColorStop(1,'#ffffffff')
  p.fillStyle=g
  p.fillRect(0,0,8,128)
  const m=unlit(gold,.57)
  m.map=new T.CanvasTexture(c)
  return m
}

function exhibition(scene){
  // The chosen negatives become a physical café-window exhibit after
  // delivery. Keep its three mounting boards clear of the doorway.
  const group=new T.Group()
  group.name='Kavárna · family exhibition'
  scene.add(group)
  const paper=unlit(0xffefcf)
  const frame=new T.MeshStandardMaterial({color:0x493227,roughness:.48})
  const brass=new T.MeshStandardMaterial({color:0xd9a754,metalness:.48,roughness:.31})
  const rail=mesh(group,new T.BoxGeometry(.061,.056,1),brass,7.955,2.573,-33.8)
  const base=new T.TextureLoader().load(printUrl)
  base.colorSpace=T.SRGBColorSpace
  const prints=[]
  for(const [i,index] of [1,4,2].entries()){
    const source=base.clone()
    source.repeat.set(1/3,1/2)
    source.offset.set(index%3/3,index<3?.5:0)
    const panel=new T.Group()
    group.add(panel)
    panel.position.set(7.958,1.77,-33.8+i*.724)
    panel.rotation.y=-Math.PI/2
    mesh(panel,new T.BoxGeometry(.688,.855,.043),frame)
    for(const side of [-1,1]){
      const x=side*.226
      mesh(panel,new T.BoxGeometry(.009,.384,.009),brass,x,.617,-.007)
      mesh(panel,new T.BoxGeometry(.06,.069,.28),brass,x,.802,-.102)
      mesh(panel,new T.SphereGeometry(.021,8,6),brass,x,.427,.003)
    }
    mesh(panel,new T.PlaneGeometry(.65,.817),paper,0,0,.023)
    const picture=new T.MeshBasicMaterial({map:source,toneMapped:false})
    mesh(panel,new T.PlaneGeometry(.599,.599),picture,0,.065,.028)
    const tag=document.createElement('canvas')
    tag.width=512
    tag.height=104
    const p=tag.getContext('2d')
    p.fillStyle='#efe5ce'
    p.fillRect(0,0,512,104)
    p.fillStyle='#4b2c19'
    p.font='bold 38px serif'
    p.textAlign='center'
    p.fillText(['KARMELITSKÁ','VLTAVA','MALÁ STRANA'][i],256,45)
    p.fillStyle='#7d5530'
    p.font='22px sans-serif'
    p.fillText('P R A H A    /    0'+(i+1),256,86)
    const caption=new T.CanvasTexture(tag)
    caption.colorSpace=T.SRGBColorSpace
    caption.anisotropy=4
    mesh(panel,new T.PlaneGeometry(.531,.108),new T.MeshBasicMaterial({map:caption,toneMapped:false}),0,-.311,.028)
    prints.push(panel)
  }
  group.visible=false
  return count=>{
    group.visible=count>0
    rail.scale.z=count*.724+.052
    rail.position.z=-33.8+(count-1)*.362
    prints.forEach((p,i)=>{p.visible=i<count})
  }
}

export function createMarkers(scene,coupe){
  const group=new T.Group()
  group.name='Navigation'
  scene.add(group)
  const exhibitionSize=exhibition(scene)
  const zone=new T.Group(),gate=new T.Group(),turn=new T.Group()
  group.add(zone,gate,turn)
  const bright=unlit(gold,.95),glow=makeBeam()
  band(zone,bright,5.25,.18)
  band(zone,unlit(0xffebad,.65),5.03,.047)
  const wall=mesh(zone,new T.CylinderGeometry(5.25,5.25,1.5,72,1,true),glow,0,.78,0)
  mesh(gate,new T.BoxGeometry(11,.013,.48),bright,0,.071)
  const pale=unlit(0xfff7cb)
  for(const s of [-1,1]){
    mesh(gate,new T.BoxGeometry(.09,3,.09),bright,s*5.45,1.52)
    mesh(gate,new T.PlaneGeometry(1.05,4),glow,5*s,2)
    for(let i=0;i<5;i++){
      const mat=i%2?pale:bright
      const p=mesh(gate,new T.BoxGeometry(.55,.35,.035),mat,5.12*s,2.7-i*.35)
      p.rotation.z=-s*.12
    }
  }
  // Three clean chevrons painted onto the lane before the upcoming turn.
  const arrows=[]
  const shape=new T.Shape()
  shape.moveTo(-1.04,.47)
  shape.lineTo(0,-.07)
  shape.lineTo(1.04,.47)
  shape.lineTo(1.04,-.07)
  shape.lineTo(0,-.62)
  shape.lineTo(-1.04,-.07)
  shape.closePath()
  const chevron=new T.ShapeGeometry(shape)
  chevron.rotateX(-Math.PI/2)
  chevron.rotateY(Math.PI)
  for(let i=0;i<3;i++){
    const arrow=mesh(turn,chevron,unlit(gold,.94),0,.085,0)
    arrows.push(arrow)
  }

  // Reuse the GT's existing geometry for the personal record. Only copy
  // transforms, so a ghost never allocates a second set of car meshes on
  // the GPU or casts a shadow. The bright contour identifies a replay.
  const shadow=new T.Group()
  const ghostPaint=new T.ShaderMaterial({
    transparent:true,depthWrite:false,side:T.FrontSide,
    vertexShader:`
      varying float edge;
      void main(){
        vec4 p=modelViewMatrix*vec4(position,1.);
        vec3 n=normalize(normalMatrix*normal);
        float f=1.-abs(dot(n,normalize(p.xyz)));
        edge=.09+.46*f*f;
        gl_Position=projectionMatrix*p;
      }`,
    fragmentShader:`
      varying float edge;
      void main(){gl_FragColor=vec4(.51,.91,1.,edge);}
    `
  })
  let built=false
  function buildGhost(){
    coupe.root.updateMatrixWorld(true)
    const inverse=coupe.root.matrixWorld.clone().invert()
    coupe.root.traverse(child=>{
      if(!child.isMesh||child.userData.cosmetic||child.name==='Pilot'||child.name==='Head'||child.name==='')return
      const replay=new T.Mesh(child.geometry,ghostPaint)
      replay.matrix.multiplyMatrices(inverse,child.matrixWorld)
      replay.matrixAutoUpdate=false
      shadow.add(replay)
    })
    built=true
  }
  group.add(shadow)
  function update({time,journey,player,car,nav,ghost},hide=false){
    group.visible=!hide
    if(hide)return
    const {goal,points}=nav
    const d=goal?distance(player,goal):Infinity
    zone.visible=car.active&&!journey.race&&d<80&&!!goal
    if(zone.visible){
      zone.position.set(goal.x,0,goal.z)
      wall.scale.y=.74+.22*Math.sin(time*2.7)
      wall.position.y=.75*wall.scale.y+.035
    }
    gate.visible=journey.race&&d<130
    if(gate.visible){
      gate.position.set(goal.x,0,goal.z)
      gate.rotation.y=nearestRoad(goal).road.v?0:Math.PI/2
    }
    const dir=bendDirection(nav.turn?.type)
    turn.visible=car.active&&!!dir&&nav.turn.distance<74&&nav.turn.distance>3.5&&points.length>=3
    if(turn.visible){
      const h=headingTo(points[0],points[1])
      const corner=points[1]
      turn.position.set(corner.x,0,corner.z)
      turn.rotation.y=-h
      for(let i=0;i<3;i++){
        const arrow=arrows[i]
        arrow.position.set(3.05+dir*i*i*.245,.072,12.5-i*2.8)
        arrow.rotation.y=-dir*(.12+i*.37)
        arrow.material.opacity=clamp((74-nav.turn.distance)*.14,0,.9)*(.84+.16*Math.sin(time*6-i*1.6))
      }
    }
    shadow.visible=!!ghost&&distance(car,ghost)>3.8&&distance(car,ghost)<90
    if(shadow.visible){
      if(!built)buildGhost()
      shadow.position.set(ghost.x,0,ghost.z)
      shadow.rotation.y=-ghost.heading
    }
  }
  return {update,exhibitionSize}
}
