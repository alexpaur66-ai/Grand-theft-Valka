import * as T from 'three'

// One rear-facing camera feeds the centre mirror and the convex driver's
// mirror. Its layer mask excludes the cockpit, so neither surface can feed
// back into the texture. On other graphics settings no pass is required.
export function rearView(mount,glass,quarter){
  const camera=new T.PerspectiveCamera(26,3,.18,81)
  camera.name='Rear-view camera'
  camera.userData.vehicleReflection=true
  camera.rotation.order='YXZ'
  let target,last=-Infinity,lastWeather
  mount.visible=false
  return function renderMirror(renderer,scene,car,time,quality,weather){
    mount.visible=quality==='High'||quality==='high'
    if(!mount.visible){
      quarter.setRearView(null)
      last=-Infinity
      return
    }
    const interval=Math.abs(car.speed)>.37?.098:.17
    if(time>=last&&time-last<interval&&lastWeather===weather&&renderer.properties.has(target))return
    if(!target){
      target=new T.WebGLRenderTarget(384,128,{
        type:renderer.extensions.has('EXT_color_buffer_float')?T.HalfFloatType:T.UnsignedByteType,
        depthBuffer:true,generateMipmaps:false,minFilter:T.LinearFilter
      })
      // A rear-facing view needs a horizontal flip in a physical mirror.
      target.texture.repeat.x=-1
      target.texture.offset.x=1
      glass.map=target.texture
      glass.needsUpdate=true
    }
    const h=car.heading
    camera.position.set(car.x-Math.sin(h)*1.42,1.108,car.z+Math.cos(h)*1.42)
    camera.rotation.set(-.054,Math.PI-h,-Math.max(-.022,Math.min(.022,(car.lateral||0)*.001)),'YXZ')
    const previous=renderer.getRenderTarget()
    const {autoUpdate,needsUpdate}=renderer.shadowMap
    renderer.shadowMap.autoUpdate=renderer.shadowMap.needsUpdate=false
    try{
      renderer.setRenderTarget(target)
      renderer.render(scene,camera)
    }finally{
      renderer.setRenderTarget(previous)
      renderer.shadowMap.autoUpdate=autoUpdate
      renderer.shadowMap.needsUpdate=needsUpdate
    }
    quarter.setRearView(target.texture)
    last=time
    lastWeather=weather
  }
}
