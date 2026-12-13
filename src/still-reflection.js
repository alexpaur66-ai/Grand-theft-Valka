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
    const xr=renderer.xr.enabled
    const target=renderer.getRenderTarget()
    const face=renderer.getActiveCubeFace()
    const level=renderer.getActiveMipmapLevel()
    probe.position.copy(car.position)
    probe.position.y+=1.16
    try{
      renderer.shadowMap.autoUpdate=renderer.shadowMap.needsUpdate=false
      car.visible=false
      probe.update(renderer,scene)
    }catch(error){
      // CubeCamera normally does this itself, unless a render hook throws.
      renderer.setRenderTarget(target,face,level)
      renderer.xr.enabled=xr
      cube.texture.generateMipmaps=true
      clear()
      throw error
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
