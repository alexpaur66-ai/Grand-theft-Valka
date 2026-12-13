import {
  DataTexture, DynamicDrawUsage, FloatType, InstancedBufferAttribute,
  InstancedBufferGeometry, Mesh, MeshDepthMaterial, MeshLambertMaterial,
  MeshStandardMaterial, RGBAFormat, RGBADepthPacking
} from 'three'
import { bind } from './rig.js'
import { swatches } from './tailor.js'

// One row per person. Each joint occupies three RGBA texels, followed by
// that person's colour palette. A costume is drawn once for all wearers,
// with the same skinning in the colour, reflection and shadow passes.
const palette=bind.length*3, width=palette+10
const skinning=`
  uniform highp sampler2D castPose;
  attribute float castRow;
  attribute vec4 cut;
  varying float viewCoverage;
  varying vec2 castSurface;
  mat4 fetchJoint(float index){
    ivec2 p=ivec2(int(index)*3,int(castRow));
    vec4 a=texelFetch(castPose,p,0);
    vec4 b=texelFetch(castPose,p+ivec2(1,0),0);
    vec4 c=texelFetch(castPose,p+ivec2(2,0),0);
    return mat4(vec4(a.xyz,0.),vec4(b.xyz,0.),vec4(c.xyz,0.),vec4(a.w,b.w,c.w,1.));
  }
`
function rigMaterial(mat,texture) {
  mat.onBeforeCompile=shader=>{
    shader.uniforms.castPose={value:texture}
    shader.vertexShader=shader.vertexShader
      .replace('#include <common>','#include <common>\n'+skinning)
      .replace('void main() {',`void main() {
        mat4 pose=fetchJoint(cut.x);
        if(cut.z>0.)pose=pose*(1.-cut.z)+fetchJoint(cut.y)*cut.z;
      `)
      .replace('#include <beginnormal_vertex>',`
        #include <beginnormal_vertex>
        objectNormal=mat3(pose)*objectNormal;`)
      .replace('#include <begin_vertex>', 'vec3 transformed=(pose*vec4(position,1.)).xyz;')
    if(mat.isMeshDepthMaterial) {
      shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>',`
        #include <project_vertex>
        viewCoverage=texelFetch(castPose,ivec2(${width-1},int(castRow)),0).a;`)
    } else {
      shader.vertexShader=shader.vertexShader.replace('#include <color_vertex>',`
        #include <color_vertex>
        vec4 dye=texelFetch(castPose,ivec2(${palette}+int(cut.w),int(castRow)),0);
        vColor.rgb*=dye.rgb;
        viewCoverage=dye.a;`)
      shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>',`
        #include <project_vertex>
        vec3 windowRay=texelFetch(castPose,ivec2(${width-1},int(castRow)),0).xyz;
        vec3 facing=mat3(pose)*normal;
        float diffuse=dot(facing,windowRay)*inversesqrt(max(.0001,dot(facing,facing)));
        float bounce=length(windowRay)*.175;
        castSurface.x=(max(0.,diffuse+bounce)+bounce*.26)*(.369+.631*smoothstep(.04,1.21,transformed.y));
        castSurface.y=cut.w==6.? .439 : cut.w==3.? .642 : cut.w==4.? .512 : cut.w==7.? .469 : .836;
      `)
      shader.fragmentShader=shader.fragmentShader
        .replace('#include <opaque_fragment>',`
          outgoingLight+=(diffuseColor.rgb+.007)*vec3(1.,.559,.249)*castSurface.x;
          #include <opaque_fragment>`)
        .replace('#include <roughnessmap_fragment>',`
          #include <roughnessmap_fragment>
          roughnessFactor=castSurface.y;`)
    }
    // Only the narrow fade zones use screen-door coverage.
    // Avoid translucent crowd sorting and keep opaque bodies depth tested.
    shader.fragmentShader=shader.fragmentShader
      .replace('#include <common>',`
        #include <common>
        varying float viewCoverage;
        varying vec2 castSurface;`)
      .replace('#include <map_fragment>',`
        #include <map_fragment>
        if(viewCoverage<1.) {
          float h=fract(52.982*fract(dot(floor(gl_FragCoord.xy),vec2(.06711,.005837))));
          if(h>=viewCoverage)discard;
        }`)
  }
  mat.customProgramCacheKey=()=> 'PragueCrowdV1'
  return mat
}

// The old street has large lit shop windows on either side of nine doors.
// Evaluate their direction and falloff once per person, including in the
// reflected camera. The last three components in each pose hold this ray.
const doors=[[-45.5,-20.5,16,29],[-36,-10,17.5,30.5,58.5]]
function windowLight(p,values,index) {
  let x=0,y=0,z=0
  if(p.audience&&p.projection?.power>0) {
    // Sample the projected slide at the seated viewer's eye line.
    // All guests can share one source whose power tracks the projector.
    const film=p.projection
    const dx=film.x-p.x,dy=film.y-p.seat-.696*p.size,dz=film.z-p.z
    const squared=dx*dx+dy*dy+dz*dz
    const power=.676*film.power/(1+.063*squared)/Math.sqrt(Math.max(.01,squared))
    x=dx*power
    y=dy*power
    z=dz*power
  } else if(Math.abs(p.x)<8.7&&Math.abs(p.z)<65) {
    const dx=Math.sign(p.x)*8.19-p.x
    const light=.114+.748*(p.night??0)**2
    for(const door of doors[p.x>0?1:0]) {
      const along=door-p.z
      if(Math.abs(along)>8.41)continue
      for(let side=-1;side<=1;side+=2) {
        const dz=along+side*2.83
        const squared=dx*dx+dz*dz+.44
        const power=light*Math.max(0,1-squared*.042)**2/(.75+.431*squared)/Math.sqrt(squared)
        x+=dx*power
        y+=.49*power
        z+=dz*power
      }
    }
  }
  values[index]=x
  values[index+1]=y
  values[index+2]=z
}

export function createBatches(scene,roster,silhouette) {
  const values=new Float32Array(width*roster.length*4)
  const texture=new DataTexture(values,width,roster.length,RGBAFormat,FloatType)
  texture.needsUpdate=true
  const depth=rigMaterial(new MeshDepthMaterial({depthPacking:RGBADepthPacking}),texture)
  const distant=rigMaterial(new MeshLambertMaterial({vertexColors:true}),texture)
  const close=rigMaterial(new MeshStandardMaterial({vertexColors:true,map:swatches(),roughness:.79}),texture)
  const batches=new Map()
  roster.forEach((p,row)=>{
    p.row=row
    p.colors.forEach((c,j)=>{
      const start=4*(width*row+palette+j)
      c.toArray(values,start)
      values[start+3]=1
    })
  })

  // The shadow pass always sees the same continuous moving silhouette.
  // It can remain just outside the image and costs no face, hair or prop
  // triangles. The colour and reflection passes see zero proxy instances.
  const caster=makeBatch(silhouette,distant)
  let casters=0
  caster.name='Prague · pedestrian shadows'
  caster.customDepthMaterial=depth
  caster.castShadow=true
  caster.onBeforeShadow=()=>{caster.geometry.instanceCount=casters}
  caster.onAfterShadow=()=>{caster.geometry.instanceCount=0}

  function write(p,joints,coverage,shadow) {
    // M * inverse(bind), stored as three basis vectors with translation
    // in the otherwise unused last component of each RGBA texel.
    let i=p.row*width*4
    for(let j=0;j<joints.length;j++,i+=12) {
      const m=joints[j].elements,b=bind[j]
      for(let k=0;k<3;k++) {
        values[i+k]=m[k]
        values[i+4+k]=m[4+k]
        values[i+8+k]=m[8+k]
        values[i+4*k+3]=m[12+k]-m[k]*b[0]-m[4+k]*b[1]-m[8+k]*b[2]
      }
    }
    for(let j=0;j<p.colors.length;j++)values[i+j*4+3]=coverage
    const light=4*((p.row+1)*width-1)
    windowLight(p,values,light)
    if(shadow>0) {
      values[light+3]=shadow
      caster.geometry.attributes.castRow.setX(casters++,p.row)
    }
  }

  function makeBatch(asset,material) {
    const geometry=new InstancedBufferGeometry()
    geometry.setIndex(asset.index)
    for(const [key,attr] of Object.entries(asset.attributes))geometry.setAttribute(key,attr)
    const rows=new InstancedBufferAttribute(new Float32Array(roster.length),1)
    rows.setUsage(DynamicDrawUsage)
    geometry.setAttribute('castRow',rows)
    geometry.instanceCount=0
    const mesh=new Mesh(geometry,material)
    mesh.name='Prague · '+asset.name
    mesh.frustumCulled=false
    mesh.receiveShadow=true
    mesh.matrixAutoUpdate=false
    scene.add(mesh)
    return mesh
  }
  function draw(asset,p,detail) {
    let mesh=batches.get(asset)
    if(!mesh) {
      mesh=makeBatch(asset,detail?close:distant)
      batches.set(asset,mesh)
    }
    const geo=mesh.geometry
    geo.attributes.castRow.setX(geo.instanceCount++,p.row)
  }
  function begin() {
    casters=0
    for(const mesh of batches.values())mesh.geometry.instanceCount=0
  }
  function end() {
    caster.visible=casters>0
    if(caster.visible)caster.geometry.attributes.castRow.needsUpdate=true
    for(const mesh of batches.values()) {
      mesh.visible=mesh.geometry.instanceCount>0
      if(mesh.visible)mesh.geometry.attributes.castRow.needsUpdate=true
    }
    texture.needsUpdate=true
  }
  return {write,draw,begin,end}
}
