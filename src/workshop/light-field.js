import * as T from 'three'

// Record the spill from the static fixtures in an 80 × 28 × 80 irradiance
// volume. The machines, painted walls and concrete share a single lookup
// instead of evaluating a separate point light for each lamp in every pixel.
export function lightField() {
  const size=80, height=28
  const pixels=new Uint8ClampedArray(size*size*height*4)
  const scale=size/25, vertical=height/9
  function spot(x,y,z,w,h,d,r,g,b) {
    const cx=(x+12.5)*scale-.5, cy=(y+.2)*vertical-.5, cz=(z+12.5)*scale-.5
    const a=scale*w, m=h*vertical, n=d*scale
    const x0=Math.max(0,Math.floor(cx-a)), x1=Math.min(size,Math.ceil(cx+a))
    const y0=Math.max(0,Math.floor(cy-m)), y1=Math.min(height,Math.ceil(cy+m))
    const z0=Math.max(0,Math.floor(cz-n)), z1=Math.min(size,Math.ceil(cz+n))
    for(let k=z0;k<z1;k++) for(let j=y0;j<y1;j++) {
      const row=(k*height+j)*size
      const outer=1-((j-cy)/m)**2-((k-cz)/n)**2
      if(outer<=0)continue
      for(let i=x0;i<x1;i++) {
        const f=outer-((i-cx)/a)**2
        if(f<=0)continue
        const s=(row+i)*4, v=255*f*f
        pixels[s]+=v*r
        pixels[s+1]+=v*g
        pixels[s+2]+=v*b
      }
    }
  }
  for(const s of [-1,1]) {
    // Amber pendants along the long benches, cooler overhead inspection bars.
    for(const x of [-9,-3,3,9]) {
      spot(x,2.1,s*10.36,3.54,4.03,4.24,.43,.28,.14)
      spot(x,3.58,s*11.41,1.839,1.653,2.234,.43,.255,.112)
      spot(x,.054,s*9.39,3.38,1.817,3.71,.314,.173,.066)
    }
    for(const z of [-7.34,-2.46,2.46,7.34]) {
      spot(s*3.12,2.43,z,4.18,5.28,5.12,.071,.11,.14)
    }
    for(const z of [-9,-3,3,9]) {
      spot(11.426*s,2.09,z,4.15,3.43,3.81,.153,.204,.28)
    }
  }
  // Task light and reflected colour under each shelf, at the lathe and in
  // front of the reception counter.
  for(const [x,z] of [[6.768,-10.947],[-2.075,10.891],[2.374,10.891]]) {
    spot(x,1.82,z,2.516,1.091,1.823,.67,.514,.264)
  }
  spot(11.292,2.17,2.396,2.673,2.363,2.73,.416,.664,.688)
  spot(11.037,1.27,-3.3,2.892,2.733,3.14,.28,.257,.152)
  spot(9.116,1.651,-9.438,2.865,2.313,2.924,.641,.369,.136)
  spot(.22,2.192,-11.684,5.447,3.773,2.123,.191,.26,.286)

  const volume=new T.Data3DTexture(new Uint8Array(pixels.buffer),size,height,size)
  volume.format=T.RGBAFormat
  volume.minFilter=volume.magFilter=T.LinearFilter
  volume.needsUpdate=true
  return volume
}

export function lightSurfaces(group,volume) {
  group.traverse(mesh=>{
    const mat=mesh.material
    if(!mat?.isMeshStandardMaterial || mat.transparent) return
    const previous=mat.onBeforeCompile
    const program=mat.customProgramCacheKey()
    mat.customProgramCacheKey=()=> 'workshop-light-'+program
    mat.onBeforeCompile=(shader,renderer)=>{
      previous.call(mat,shader,renderer)
      shader.uniforms.workshopLight={value:volume}
      shader.vertexShader='varying vec3 lightCell;\n'+shader.vertexShader.replace(
        '#include <project_vertex>',`
          #include <project_vertex>
          lightCell=(position+vec3(12.5,.2,12.5))/vec3(25.,9.,25.);
        `)
      shader.fragmentShader='varying vec3 lightCell; uniform highp sampler3D workshopLight;\n'+
        shader.fragmentShader.replace('#include <opaque_fragment>',`
          vec3 spill=texture(workshopLight,lightCell).rgb;
          float upward=inverseTransformDirection(normal,viewMatrix).y;
          outgoingLight+=diffuseColor.rgb*spill*(.73+.24*upward);
          #include <opaque_fragment>
        `)
    }
  })
}
