import * as T from 'three'
import { addLimewash } from './facade-wear.js'

// Place tall rectangles first. Share a scanline when their heights are
// close. The gutter gets edge colours so mips do not bleed between shops.
const margin=4
function arrange(panels,width){
  const sheets=[]
  panels.sort((a,b)=>b.h-a.h||b.w-a.w)
  for(const image of panels){
    const w=image.w+margin*2,h=image.h+margin*2
    let row
    for(const sheet of sheets){
      for(const r of sheet.rows){
        if(r.x+w<=width && (!row||r.h<row.h||(r.h===row.h&&r.x>row.x)))row=r
      }
    }
    if(!row){
      let sheet=sheets.find(s=>s.height+h<=width)
      if(!sheet){
        sheet={width:0,height:0,images:[],rows:[]}
        sheets.push(sheet)
      }
      row={x:0,y:sheet.height,h,sheet}
      sheet.height+=h
      sheet.rows.push(row)
    }
    image.x=row.x+margin
    image.y=row.y+margin
    row.x+=w
    row.sheet.width=Math.max(row.x,row.sheet.width)
    row.sheet.images.push(image)
  }
  return sheets
}

function atlas(sheet){
  const surface=document.createElement('canvas')
  surface.width=sheet.width
  surface.height=sheet.height
  const p=surface.getContext('2d')
  for(const {canvas,source,x,y,w,h} of sheet.images){
    const [sx,sy,sw,sh]=source
    p.drawImage(canvas,...source,x,y,w,h)
    for(const j of [0,1]){
      const u=x+j*w,v=y+j*h
      p.drawImage(canvas,sx,sy+j*(sh-1),sw,1,x,v-(1-j)*margin,w,margin)
      p.drawImage(canvas,sx+j*(sw-1),sy,1,sh,u-(1-j)*margin,y,margin,h)
    }
  }
  const map=new T.CanvasTexture(surface)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=8
  return map
}

// The atlas's alpha channel doubles as a warm light mask on façade murals.
// Isolated placards and cutouts have their own light levels in the mesh.
function paintMaterial(sheet,night){
  const mat=new T.MeshLambertMaterial({map:atlas(sheet),alphaTest:.47})
  mat.customProgramCacheKey=()=>'townhouse-panels'
  mat.onBeforeCompile=shader=>{
    shader.uniforms.streetNight=night
    shader.vertexShader=`
      attribute float display;
      varying float vDisplay;
    `+shader.vertexShader.replace('#include <uv_vertex>',`
      #include <uv_vertex>
      vDisplay=display;
    `)
    shader.fragmentShader=`
      uniform float streetNight;
      varying float vDisplay;
    `+shader.fragmentShader.replace('#include <emissivemap_fragment>',`
      #include <emissivemap_fragment>
      if(streetNight>0.){
        float pane=clamp(2.16*(1.-diffuseColor.a),0.,1.)*(1.-step(.001,abs(vDisplay)));
        float light=dot(diffuseColor.rgb,vec3(.62,.32,.06));
        vec3 amber=vec3(1.,.51,.207)*(.099+1.91*light);
        vec3 shelf=diffuseColor.rgb*vec3(1.47,1.12,.8);
        totalEmissiveRadiance+=streetNight*(pane*(amber+shelf*.76)+max(0.,vDisplay)*shelf);
      }
    `)
    addLimewash(shader,'1.-step(.001,abs(vDisplay))')
  }
  return mat
}

const unitQuad=[[-.5,-.5,0],[.5,-.5,0],[.5,.5,0],[-.5,.5,0]]
export function facadePanels(group,night){
  const images=[],copies=new Map()
  // Keep the density of small printed labels and use fewer texels on
  // plaster high above the player. A reused hanging sign is stored once.
  function panel(ctx,matrix,display=.56,region=null){
    const canvas=ctx.canvas
    let image=region?null:copies.get(canvas)
    if(!image){
      const {width:w,height:h}=canvas
      image={canvas,w,h,source:[0,0,w,h],quads:[],...region}
      images.push(image)
      if(!region)copies.set(canvas,image)
    }
    const points=unitQuad.map(p=>new T.Vector3(...p).applyMatrix4(matrix))
    image.quads.push({points,display})
  }
  function finish(){
    for(const sheet of arrange(images,3072)){
      const material=paintMaterial(sheet,night)
      const sections=new Map()
      for(const {x,y,w,h,quads} of sheet.images)for(const {points,display} of quads){
        const id=(points[0].x>0?'E':'W')+Math.floor((points[0].z+65)/44)
        if(!sections.has(id))sections.set(id,{pos:[],uv:[],light:[],index:[]})
        const {pos,uv,light,index}=sections.get(id)
        const n=pos.length/3
        points.forEach((v,i)=>{
          v.toArray(pos,pos.length)
          uv.push((x+(i===1||i===2?w:0))/sheet.width,1-(y+(i<2?h:0))/sheet.height)
          light.push(display)
        })
        index.push(n,n+1,n+2,n,n+2,n+3)
      }
      for(const [id,{pos,uv,light,index}] of sections){
        const g=new T.BufferGeometry()
        g.setAttribute('position',new T.Float32BufferAttribute(pos,3))
        g.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
        g.setAttribute('display',new T.Float32BufferAttribute(light,1))
        g.setIndex(index)
        g.computeVertexNormals()
        const mesh=new T.Mesh(g,material)
        mesh.name='Karmelitská · walls and signage '+id
        mesh.receiveShadow=true
        group.add(mesh)
      }
    }
    // Atlas canvases own the pixels now. Release the large original
    // elevations and their full-resolution scratch surfaces.
    for(const source of new Set(images.map(image=>image.canvas)))source.width=1
    copies.clear()
    images.length=0
  }
  return {panel,finish}
}
