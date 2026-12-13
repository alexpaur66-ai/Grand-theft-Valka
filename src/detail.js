import { Box3, Vector3, Matrix4, Frustum, DynamicDrawUsage } from 'three'

// A whole street of ironwork, shop trim or flowers is one draw. Its overall
// bounding sphere can survive even when the camera faces an empty pavement.
// Keep the original transforms and tints, and compact the visible subset in
// place before each independent lens (including glass and road reflections).
// This is for fixed, explicitly tagged batches only. Moving citizens, the
// tram, parked cars, lamps that animate, and collision boxes are independent.
function spatialBatch(mesh){
  const n=mesh.count
  const transform=new Matrix4()
  const origin=new Vector3()
  const half=new Vector3()
  const bounds=new Box3()
  const entry=new Float32Array(n*7)
  const list=new Uint32Array(n)
  const tint=mesh.instanceColor
  const positions=mesh.instanceMatrix
  const original=positions.array.slice()
  const colors=tint?.array.slice()
  positions.setUsage(DynamicDrawUsage)
  tint?.setUsage(DynamicDrawUsage)
  mesh.computeBoundingSphere()
  if(!mesh.geometry.boundingBox)mesh.geometry.computeBoundingBox()
  for(let i=0;i<n;i++){
    list[i]=i
    mesh.getMatrixAt(i,transform)
    transform.premultiply(mesh.matrixWorld)
    bounds.copy(mesh.geometry.boundingBox).applyMatrix4(transform)
    bounds.getCenter(origin).toArray(entry,i*7)
    bounds.getSize(half).multiplyScalar(.5).addScalar(.012).toArray(entry,i*7+3)
    entry[i*7+6]=half.length()
  }
  function within(planes,offset){
    const x=entry[offset],y=entry[offset+1],z=entry[offset+2]
    const dx=entry[offset+3],dy=entry[offset+4],dz=entry[offset+5]
    for(let i=0;i<6;i++){
      const p=planes[i],v=p.normal
      if(v.x*x+v.y*y+v.z*z+p.constant+Math.abs(v.x)*dx+Math.abs(v.y)*dy+Math.abs(v.z)*dz<0)return false
    }
    return true
  }
  function upload(attr,first,count){
    // Three can skip a whole off-screen batch without consuming its upload.
    // In that case carry its dirty interval into the next visible draw.
    if(attr.updateRanges.length){
      first=0
      count=attr.count
      attr.clearUpdateRanges()
    }
    attr.addUpdateRange(first*attr.itemSize,(count-first)*attr.itemSize)
    attr.needsUpdate=true
  }
  return (planes,view,cutoff,shadow)=>{
    const cast=shadow&&mesh.castShadow
    let used=0,first=n
    for(let i=0,j=0;i<n;i++,j+=7){
      const depth=-entry[j]*view[2]-entry[j+1]*view[6]-entry[j+2]*view[10]-view[14]
      const radius=entry[j+6]
      const seen=depth+radius>=0&&radius>=depth*cutoff&&within(planes,j)
      if(!seen&&!(cast&&radius>.032&&within(shadow,j)))continue
      if(list[used]!==i){
        first=Math.min(first,used)
        list[used]=i
        for(let k=0;k<16;k++)positions.array[used*16+k]=original[i*16+k]
        if(colors)for(let k=0;k<3;k++)tint.array[used*3+k]=colors[i*3+k]
      }
      used++
    }
    mesh.count=used
    if(first<used){
      upload(positions,first,used)
      if(tint)upload(tint,first,used)
    }
  }
}

export function clipDetail(scene,main,sun,quality){
  const groups=new Map()
  scene.updateMatrixWorld()
  scene.traverse(mesh=>{
    if(!mesh.userData.streetDetail||!mesh.isInstancedMesh||mesh.count<3)return
    if(!groups.has(mesh.parent))groups.set(mesh.parent,[])
    groups.get(mesh.parent).push(spatialBatch(mesh))
  })
  const frustum=new Frustum()
  const vp=new Matrix4()
  const original=scene.onBeforeRender
  scene.onBeforeRender=function(renderer,scene,camera,target){
    original.call(this,renderer,scene,camera,target)
    const aux=camera!==main
    const renderShadow=!aux&&sun.castShadow&&sun.shadow.needsUpdate
    if(renderShadow)sun.shadow.updateMatrices(sun)
    const shadow=renderShadow?sun.shadow.getFrustum().planes:null
    const view=camera.matrixWorldInverse
    frustum.setFromProjectionMatrix(vp.multiplyMatrices(camera.projectionMatrix,view))
    const height=target?.height??renderer.domElement.height
    const ratio=quality()==='high'?.42:quality()==='medium'?.76:1.04
    const threshold=(aux?1.85:ratio)/Math.max(1,height*.5*camera.projectionMatrix.elements[5])
    for(const [container,culls] of groups){
      if(!container.visible)continue
      for(const select of culls)select(frustum.planes,view.elements,threshold,shadow)
    }
  }
}
