// Offline stills use the same road, cockpit, race and slide projector as the
// game. Average subpixel 3D camera samples in linear light at a frozen instant.
// This tooling exists only in the camera build and is never shipped in play.
window.plate=options=>{
  const {width:w,height:h,samples=1,shiftX=0,shiftY=0,glass=false}=options
  const offsets=samples===4?
    [[-.125,-.375],[.375,-.125],[-.375,.125],[.125,.375]]:[[0,0]]
  world.renderer.setDrawingBufferSize(w,h,1)
  world.post.setShutter(false)
  if(options.photo)world.post.setPhoto({stock:0,aperture:0,x:.5,y:.5,exposure:0,...options.photo})
  const outside=world.draw,inside=world.interior
  let result
  function capture(view,draw){
    const out=document.createElement('canvas')
    out.width=w
    out.height=h
    const ctx=out.getContext('2d',{willReadFrequently:true,alpha:false})
    const sum=offsets.length>1?new Float32Array(w*h*3):null
    const linear=Array.from({length:256},(_,i)=>{
      const x=i/255
      return (x<=.04045?x/12.92:((x+.055)/1.055)**2.4)/offsets.length
    })
    const encoded=Array.from({length:65536},(_,i)=>{
      const x=i/65535
      return Math.round(255*(x<=.0031308?12.92*x:1.055*x**(1/2.4)-.055))
    })
    try{
      for(const [x,y] of offsets){
        view.setViewOffset(w,h,shiftX*w+x,shiftY*h+y,w,h)
        view.updateMatrixWorld()
        draw()
        ctx.drawImage(canvas,0,0)
        if(!sum)continue
        const image=ctx.getImageData(0,0,w,h)
        for(let i=0,j=0;i<image.data.length;i+=4){
          for(let k=0;k<3;k++)sum[j++]+=linear[image.data[i+k]]
        }
      }
      if(sum){
        const image=ctx.createImageData(w,h)
        for(let i=0,j=0;i<image.data.length;i+=4){
          for(let k=0;k<3;k++)image.data[i+k]=encoded[Math.round(sum[j++]*65535)]
          image.data[i+3]=255
        }
        ctx.putImageData(image,0,0)
      }
      result=out.toDataURL('image/jpeg',.963).split(',')[1]
    }finally{view.clearViewOffset()}
  }
  world.draw=(time,player)=>capture(camera,()=>outside(time,player,glass?settings.weather:null))
  world.interior=(room,lens,time)=>capture(lens,()=>inside(room,lens,time))
  try{
    window.reel.shoot({draw:true,t:0,u:.5,...options})
    if(!result)throw Error('No scene rendered')
    return result
  }finally{
    world.draw=outside
    world.interior=inside
    world.post.setPhoto(null)
  }
}
