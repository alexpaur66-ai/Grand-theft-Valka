import {
  DataTexture, DynamicDrawUsage, Frustum, InstancedMesh, LinearFilter,
  MathUtils, Matrix4, MeshBasicMaterial, PlaneGeometry, Sphere, Vector3
} from 'three'
import { createRig, prop, thumbs } from './rig.js'
import { createBatches } from './batch.js'
import { costume, equipment, umbrella } from './figure.js'

const { PI, min, max, hypot, sqrt }=Math
const { smoothstep, clamp }=MathUtils

// Fade only when the camera would pass through a person or a bystander
// would fill a low orbit shot between the lens and its subject. Seated
// people and an overhead chase camera have different clearance heights.
export function coverage(p,eye,player) {
  const x=p.x-eye.x,z=p.z-eye.z
  const head=(p.action==='sit'?p.seat+.965*p.size:p.y+(p.umbrella?2.135:1.735)*p.size)
  const rise=max(0,eye.y-head)
  const px=player.x-eye.x,pz=player.z-eye.z
  const horizontal=px*px+pz*pz
  const d=hypot(x,z,rise)
  if(horizontal<2.25**2) {
    if(p.handheld)return smoothstep(d,.51,.851)
    if(p.umbrella&&eye.y>p.y+1.725*p.size)return smoothstep(d,.475,.716)
    return smoothstep(d,.31,.521)
  }
  const u=(px*x+pz*z)/horizontal
  if(u<=0||u>=1)return smoothstep(d,.56,.903)
  const clearance=hypot(x-u*px,z-u*pz,max(0,eye.y+u*(1.14-eye.y)-head))
  return min(smoothstep(d,.682,1.193),smoothstep(clearance,.319+.46*u,.655+.59*u))
}

// Preserve a clear look at an active handoff or a newly framed series
// without interrupting the pedestrian simulation behind the camera.
export function sightline(eye,forward,focus) {
  if(!focus)return
  const dx=focus.x-eye.x,dz=focus.z-eye.z
  const d=hypot(dx,dz)
  if(d<.16||d>6.62)return
  const x=dx/d,z=dz/d
  const weight=smoothstep(forward.x*x+forward.z*z,.304,.726)*(1-smoothstep(d,4.708,6.62))
  if(weight<.003)return
  return {x,z,d,weight,radius:focus.radius??.522}
}

export function throughCrowd(p,eye,line) {
  const x=p.x-eye.x,z=p.z-eye.z
  const along=x*line.x+z*line.z
  if(along<0||along>line.d)return 1
  const side=Math.abs(x*line.z-z*line.x)
  const span=.383+line.radius*along/line.d+min(.357,.322*along)
  return 1-line.weight*(1-smoothstep(side,span,span+.277))
}

function contacts(scene,capacity) {
  const pixels=new Uint8Array(32*32*4)
  for(let i=0;i<1024;i++) {
    const d2=((i%32-15.5)**2+(Math.floor(i/32)-15.5)**2)/256
    pixels[i*4+1]=235*max(0,1-d2)**3
  }
  const map=new DataTexture(pixels,32,32)
  map.magFilter=LinearFilter
  map.needsUpdate=true
  const surface=new MeshBasicMaterial({color:0x221814,alphaMap:map,opacity:.59,transparent:true,depthWrite:false})
  const mesh=new InstancedMesh(new PlaneGeometry(1,1),surface,capacity*3)
  mesh.name='Prague · contact shade'
  mesh.frustumCulled=false
  mesh.count=0
  mesh.instanceMatrix.setUsage(DynamicDrawUsage)
  scene.add(mesh)
  const patch=new Matrix4(), scale=new Vector3()
  function ellipse(root,x,z,width,depth,offset) {
    patch.makeRotationX(-PI/2).scale(scale.set(width,depth,1)).setPosition(x,offset,z)
    mesh.setMatrixAt(mesh.count++,patch.premultiply(root))
  }
  function draw(rig,distance,opacity) {
    opacity*=1-smoothstep(distance,22,31)
    if(opacity<.02)return
    ellipse(rig.root,0,0,1.116*opacity,1.413*opacity,.005)
    opacity*=1-smoothstep(distance,11,16)
    if(opacity<.02)return
    for(let i=0;i<2;i++) {
      const foot=rig.feet[i], amount=opacity*clamp(1-(foot.y-.086)*3.99,.23,1)
      ellipse(rig.root,i?.083:-.083,foot.z+.049,.334*amount,.531*amount,.008)
    }
  }
  function end() {
    mesh.visible=mesh.count>0
    if(!mesh.visible)return
    mesh.instanceMatrix.clearUpdateRanges()
    mesh.instanceMatrix.addUpdateRange(0,mesh.count*16)
    mesh.instanceMatrix.needsUpdate=true
  }
  return {begin(){mesh.count=0},draw,end}
}

export function createCast(scene,roster) {
  const rig=createRig()
  const batch=createBatches(scene,roster,costume({},1))
  const shadow=contacts(scene,roster.length)
  const eye=new Vector3(), bounds=new Sphere(new Vector3(),1.24)
  const reach=new Sphere(bounds.center,8)
  const clip=new Matrix4(), frustum=new Frustum(),forward=new Vector3()
  return function render(visible,time,player,camera,quality='high') {
    batch.begin()
    shadow.begin()
    if(camera) {
      camera.updateWorldMatrix(true,false)
      eye.setFromMatrixPosition(camera.matrixWorld)
      frustum.setFromProjectionMatrix(clip.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse))
    } else eye.set(player.x,1.74,player.z)
    let line
    const focus=scene.parent?.userData.encounterFocus
    if(camera&&focus) {
      forward.setFromMatrixColumn(camera.matrixWorld,2).negate()
      line=sightline(eye,forward,focus)
    }
    const sight=quality==='low'?65:quality==='medium'?78:92
    const lens=camera?clamp(60/camera.fov,.76,1.62):1
    const near=quality==='low'?2.35:quality==='medium'?3.19:4.15
    const full=quality==='low'?8.1:quality==='medium'?11.8:14.3
    const shadowLimit=quality==='low'?26:quality==='medium'?34:41
    for(const p of visible) {
      if(p.handheld)p.handheld.visible=false
      if(p.hidden)continue
      bounds.center.set(p.x,p.y+.88,p.z)
      bounds.radius=p.umbrella?1.579:1.24
      const d2=eye.distanceToSquared(bounds.center)
      if(d2>sight*sight)continue
      const inFrame=!camera||frustum.intersectsSphere(bounds)
      // Nearby actors can be seen in shop glass. Outside that area keep
      // just the shadow when a long late-afternoon shadow can enter view.
      const shadeOnly=!inFrame&&d2>22*22
      if(shadeOnly&&(d2>shadowLimit**2||!frustum.intersectsSphere(reach)))continue
      const d=sqrt(d2)
      const clear=line&&p.route&&d<6?throughCrowd(p,eye,line):1
      const opacity=clear*coverage(p,eye,player)*(1-smoothstep(d,sight-9,sight))
      if(opacity<.003)continue
      let lod=!inFrame?1:d<near*lens?3:d<full*lens?2:d<32?1:0
      // Save the close facial rig for reaction shots. From behind the
      // seated audience the same hair and clothing silhouettes suffice.
      if(p.audience&&lod===3) {
        const facing=(eye.x-p.x)*Math.sin(p.heading)+(eye.z-p.z)*Math.cos(p.heading)
        if(facing<-.29*d)lod=2
      }
      if(p.uniform&&lod>=2) {
        // The two scripted workers share the ordinary city outfits from
        // behind the wheel. On foot an intermediate portrait bridges the
        // approach without drawing close fingers or lashes across the road.
        const facing=(eye.x-p.x)*Math.sin(p.heading)+(eye.z-p.z)*Math.cos(p.heading)
        lod=player.active?2:d<min(near,3.81)*lens&&facing>-.183*d?3:
          d<(quality==='low'?5.27:7.26)*lens?2.5:2
      }
      if(p.maxDetail!==undefined)lod=min(lod,p.maxDetail)
      const joints=rig.solve(p,time,lod>2)
      const shade=opacity*(1-smoothstep(d,shadowLimit-11,shadowLimit))
      batch.write(p,joints,opacity,shade)
      if(shadeOnly)continue
      if(p.handheld&&!p.hidePrint&&opacity>.48&&lod>1) {
        p.handheld.visible=true
        p.handheld.userData.setCount(p.printCount===3?3:1)
        p.handheld.matrix.copy(joints[prop])
        if(lod>2)p.handheld.userData.shade?.(joints[thumbs[0]],joints[thumbs[1]])
        p.handheld.matrixWorldNeedsUpdate=true
      }
      batch.draw(costume(p,lod),p,lod>1)
      const extra=equipment(p,lod)
      if(extra)batch.draw(extra,p,lod>1)
      if(p.umbrella)batch.draw(umbrella(lod),p,lod===3)
      shadow.draw(rig,d,opacity)
    }
    batch.end()
    shadow.end()
  }
}
