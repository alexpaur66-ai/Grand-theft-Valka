import { Vector2 } from 'three'

// Keep the photograph's framing. A large print is another GPU render, with
// a four megapixel ceiling for the HDR, bloom, depth and reflection buffers.
export function printDimensions(width,height,maxEdge=2560){
  const factor=Math.min(maxEdge/Math.max(width,height),Math.sqrt(4_000_000/(width*height)))
  if(factor<=1)return {width,height}
  return {width:Math.max(1,Math.round(width*factor)),height:Math.max(1,Math.round(height*factor))}
}

export function createPrintCamera(renderer){
  const canvas=renderer.domElement
  const gl=renderer.getContext()
  const maxEdge=Math.min(2560,renderer.capabilities.maxTextureSize,gl.getParameter(gl.MAX_RENDERBUFFER_SIZE))
  function size(large){
    const {width,height}=canvas
    return large?printDimensions(width,height,maxEdge):{width,height}
  }
  function capture(large,draw,copy){
    const {width,height}=size(large)
    const resize=width!==canvas.width||height!==canvas.height
    const logical=renderer.getSize(new Vector2())
    const density=renderer.getPixelRatio()
    try{
      if(resize)renderer.setDrawingBufferSize(width,height,1)
      draw()
      return copy(canvas)
    }finally{
      if(resize){
        // Changing the drawing buffer clears it. Repaint immediately even
        // though the simulation is stopped and no frame may be scheduled.
        renderer.setDrawingBufferSize(logical.x,logical.y,density)
        draw()
      }
    }
  }
  return {capture,size}
}
