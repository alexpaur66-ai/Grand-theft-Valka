import * as T from 'three'

// Static carved stone, joinery and merchandise. Store only visible faces,
// per-vertex contact tones and a light level for pieces under shop lamps.
// A section of the street draws in one call, independent of its stock.
export function facadeRelief(group,night){
  const sections=new Map(),colors=new Map()
  function material(){
    const m=new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide})
    m.customProgramCacheKey=()=>'townhouse-relief'
    m.onBeforeCompile=shader=>{
      shader.uniforms.streetNight=night
      shader.vertexShader=`
        attribute float lamp;
        varying float shopLight;
      `+shader.vertexShader.replace('#include <begin_vertex>',`
        #include <begin_vertex>
        shopLight=lamp;
      `)
      shader.fragmentShader=`
        uniform float streetNight;
        varying float shopLight;
      `+shader.fragmentShader.replace('#include <emissivemap_fragment>',`
        #include <emissivemap_fragment>
        vec3 amber=vec3(1.,.73,.46);
        totalEmissiveRadiance+=diffuseColor.rgb*amber*(.34+.91*streetNight)*shopLight;
      `)
    }
    return m
  }
  function house(side,mid){
    const id=(side>0?'E':'W')+Math.floor((mid+65)/44)
    if(!sections.has(id))sections.set(id,{pos:[],rgb:[],lamp:[],indices:[]})
    const {pos,rgb,lamp,indices}=sections.get(id)
    let glow=0
    function vertex(color,[x,y,z],value){
      pos.push(side*(8.4-z),y,mid+side*x)
      rgb.push(color.r*value,color.g*value,color.b*value)
      lamp.push(glow)
    }
    function quad(ink,a,b,c,d,low=1,high=low){
      if(!colors.has(ink))colors.set(ink,new T.Color(ink))
      const color=colors.get(ink)
      const n=pos.length/3
      vertex(color,a,low)
      vertex(color,b,low)
      vertex(color,c,high)
      indices.push(n,n+1,n+2)
      if(d){
        vertex(color,d,high)
        indices.push(n,n+2,n+3)
      }
    }
    function box(ink,x,y,z,w,h,d){
      const a=x-w/2,b=x+w/2,i=y-h/2,j=y+h/2,f=z+d/2,k=z-d/2
      quad(ink,[a,i,f],[b,i,f],[b,j,f],[a,j,f],.79,1.05)
      if(!d)return
      quad(ink,[a,j,f],[b,j,f],[b,j,k],[a,j,k],1.28,.75)
      quad(ink,[a,i,k],[b,i,k],[b,i,f],[a,i,f],.44,.68)
      quad(ink,[a,i,k],[a,i,f],[a,j,f],[a,j,k],.63,.88)
      quad(ink,[b,i,f],[b,i,k],[b,j,k],[b,j,f],.68,.87)
    }
    // Turn the visible arc of a profile around Y. Two-thirds are enough to
    // wrap around the sides of stock seen through the front of a cabinet.
    function vessel(ink,x,y,z,profile,steps=6,ratio=1){
      let prev
      for(let i=0;i<=steps;i++){
        const a=(i/steps-.5)*Math.PI*1.35
        const sn=Math.sin(a),cs=Math.cos(a)*ratio
        const next=profile.map(([h,r])=>[x+sn*r,y+h,z+cs*r])
        if(prev)for(let k=1;k<next.length;k++){
          const [,,color=ink]=profile[k]
          const tint=.96+.14*Math.sin(a+.5)
          if(profile[k][1]===0){
            quad(color,prev[k-1],next[k-1],next[k],null,tint,1.24)
          }else quad(color,prev[k-1],next[k-1],next[k],prev[k],tint*.78,tint*1.09)
        }
        prev=next
      }
    }
    function strip(ink,x0,y0,x1,y1,z,width){
      const dx=x1-x0,dy=y1-y0
      const k=width/(2*Math.hypot(dx,dy))
      quad(ink,[x0+k*dy,y0-k*dx,z],[x1+k*dy,y1-k*dx,z],
        [x1-k*dy,y1+k*dx,z],[x0-k*dy,y0+k*dx,z])
    }
    return {box,vessel,quad,strip,light:value=>{glow=value}}
  }
  function finish(){
    const paint=material()
    for(const [section,{pos,rgb,lamp,indices}] of sections){
      if(!indices.length)continue
      const g=new T.BufferGeometry()
      g.setAttribute('position',new T.Float32BufferAttribute(pos,3))
      g.setAttribute('color',new T.Float32BufferAttribute(rgb,3))
      g.setAttribute('lamp',new T.Float32BufferAttribute(lamp,1))
      g.setIndex(indices)
      g.computeVertexNormals()
      const mesh=new T.Mesh(g,paint)
      mesh.name='Karmelitská · relief and shop interiors '+section
      mesh.receiveShadow=true
      group.add(mesh)
    }
    sections.clear()
    colors.clear()
  }
  return {house,finish}
}
