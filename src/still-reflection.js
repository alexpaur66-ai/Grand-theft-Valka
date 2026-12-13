import { CubeCamera, WebGLCubeRenderTarget, LinearMipmapLinearFilter, HalfFloatType } from 'three'

// The scene is stopped while the player composes a photograph. A single
// local probe can serve the entire orbit, including the high-resolution
// print. Return to the lightweight moving reflection before driving away.
export function createStillReflection(scene,renderer,coupe){
  let cube,probe,previous=null
  function clear(){
    if(previous===null)return
    coupe.setStudio(null)
    previous=null
  }
  function sample(variant){
    if(variant===null)return clear()
    if(variant===previous)return
    if(!probe){
      cube=new WebGLCubeRenderTarget(256,{
        type:HalfFloatType,generateMipmaps:true,minFilter:LinearMipmapLinearFilter
      })
      probe=new CubeCamera(.16,430,cube)
      for(const part of probe.children)part.userData.vehicleReflection=true
    }
    const car=coupe.root
    const visible=car.visible
    const {autoUpdate,needsUpdate}=renderer.shadowMap
    probe.position.copy(car.position)
    probe.position.y+=1.16
    try{
      renderer.shadowMap.autoUpdate=renderer.shadowMap.needsUpdate=false
      car.visible=false
      probe.update(renderer,scene)
    }finally{
      renderer.shadowMap.autoUpdate=autoUpdate
      renderer.shadowMap.needsUpdate=needsUpdate
      car.visible=visible
    }
    cube.texture.userData.streetCentre=probe.position
    coupe.setStudio(cube.texture)
    previous=variant
  }
  return {sample,clear}
}
