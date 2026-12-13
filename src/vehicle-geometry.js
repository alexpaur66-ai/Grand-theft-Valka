import * as T from 'three'

// Keep the index buffers on curved surfaces and tubes. Only flat-shaded
// primitives that came without indices need a sequential one for merging.
export function indexed(geometry){
  if(!geometry.index){
    const count=geometry.attributes.position.count
    const order=count>65535?new Uint32Array(count):new Uint16Array(count)
    for(let i=0;i<count;i++)order[i]=i
    geometry.setIndex(new T.BufferAttribute(order,1))
  }
  return geometry
}

// The road reflection is deliberately soft. Do not spend a second full
// vehicle draw there or submit its unseen dashboard and passengers.
export function vehicleLevels(full,simple,distance){
  const lod=new T.LOD()
  lod.addLevel(full,0)
  lod.addLevel(simple,distance,.075)
  simple.visible=false
  simple.traverse(mesh=>{mesh.userData.cosmetic=true})
  let near=true
  lod.update=function(camera){
    // A mirror pass must not change the main view's hysteresis. A zoomed
    // photo, conversely, needs more detail at the same physical distance.
    const reflected=camera.position.y<-.01||camera.userData.vehicleReflection
    const band=this.levels[1],distance=band.distance
    full.visible=near
    simple.visible=!near
    if(reflected)band.distance=0
    else if(this.userData.studio)band.distance=Infinity
    else if(camera.fov<45)band.distance*=Math.min(1.84,45/camera.fov)
    T.LOD.prototype.update.call(this,camera)
    if(!reflected)near=full.visible
    band.distance=distance
  }
  return lod
}

// Low-detail geometry built around each car's own dimensions. Everything
// from shell to tyres and light clusters goes to the GPU in one draw.
export function distantCar(paint,style,parked=false){
  const hero=style==='gt',van=style==='van',estate=style==='estate',hatch=style==='hatch'
  const span=hero?.858:.889
  const end=hero?2.055:hatch?2.092:2.147
  const height=hero?.794:van?.936:.798
  const top=hero?1.32:van?2.034:estate?1.538:hatch?1.496:1.415
  const nose=hero?1.02:van?2.077:hatch?1.424:1.265
  const rear=hero?-1.54:van?-2.127:estate||hatch?-1.939:-1.548
  const roofNose=hero?.352:van?1.663:.426
  const roofRear=hero?-.627:van?-2.127:estate?-1.704:hatch?-1.422:-.928
  const points=[],colors=[],panels=[],tails=[],headlamps=[]
  const black=0x1b1e20,metal=0xa9aea9,cabin=0x213342,glare=0x798a9d,cream=0xeee7d7
  const body=Symbol(),red=Symbol(),white=Symbol()
  const rgb=new T.Color()
  function vertex(point,tint){
    const index=points.length/3
    if(tint===body){panels.push(index);tint=paint}
    if(tint===red){tails.push(index);tint=0x960911}
    if(tint===white){headlamps.push(index);tint=0xe6e1d7}
    rgb.set(tint)
    points.push(...point)
    colors.push(rgb.r,rgb.g,rgb.b)
  }
  function quad(tint,a,b,c,d,cap=tint){
    vertex(a,tint);vertex(b,tint);vertex(c,cap)
    vertex(a,tint);vertex(c,cap);vertex(d,cap)
  }
  function belt(w,h,a,b,r=.086){
    return [[-w+r,h,a],[w-r,h,a],[w,h,a+r],[w,h,b-r],[w-r,h,b],[-w+r,h,b],[-w,h,b-r],[-w,h,a+r]]
  }
  function sides(tint,a,b,cap=tint){
    for(let i=0;i<8;i++){
      const n=(i+1)%8
      quad(tint,a[i],a[n],b[n],b[i],cap)
    }
  }
  function cuboid(tint,x,y,z,w,h,d){
    const a=w/2,b=h/2,c=d/2
    const row=(v)=>[[-a,-c],[a,-c],[a,c],[-a,c]].map(([u,k])=>[x+u,y+v,z+k])
    const lower=row(-b),upper=row(b)
    for(let i=0;i<4;i++){
      const j=(i+1)%4
      quad(tint,lower[i],lower[j],upper[j],upper[i])
    }
    quad(tint,...upper)
    quad(tint,...lower)
  }
  const sill=belt(span,.34,-end,end,.139)
  const shoulder=belt(span-.019,height-.096,-end+.025,end-.025,.115)
  const deck=belt(span-.09,height,-end+.085,end-.085)
  sides(black,belt(span-.048,.165,-end+.046,end-.046),sill,body)
  sides(body,sill,shoulder)
  sides(body,shoulder,deck)
  quad(body,deck[0],deck[1],deck[4],deck[5])
  quad(body,deck[1],deck[2],deck[3],deck[4])
  quad(body,deck[5],deck[6],deck[7],deck[0])
  const cap=van?.821:hero?.623:.681
  const roof=van||hatch?cream:body
  const ledge=belt(span-.065,height,rear,nose)
  const upper=belt(cap,top-.063,roofRear,roofNose)
  sides(cabin,ledge,upper,glare)
  sides(roof,upper,belt(cap-.043,top,roofRear+.045,roofNose-.045))
  cuboid(roof,0,top-.027,(roofRear+roofNose)/2,cap*2-.083,.056,roofNose-roofRear-.09)
  for(const s of [-1,1]){
    const x=s*span
    const pillar=(z,up,width,tint)=>quad(tint,
      [x*.931,height,z],[x*.931,height,z+width],[s*(cap+.003),top-.061,up+width],[s*(cap+.003),top-.061,up])
    pillar(rear,roofRear,hero?.168:.11,roof)
    pillar(nose-.078,roofNose-.078,.078,body)
    if(van){
      pillar(rear,roofRear,2.565,cream)
      quad(body,[s*.83,1.116,-1.741],[s*.83,1.116,.038],[s*.827,1.738,.038],[s*.827,1.738,-1.741])
    }else{
      pillar(-.36,-.31,.074,black)
      if(estate)pillar(-1.164,-1.209,.067,black)
    }
    const edge=s*(span+.004)
    quad(metal,[edge,height-.102,-1.87],[edge,height-.102,1.87],[edge,height-.077,1.87],[edge,height-.077,-1.87])
    if(style==='taxi'){
      for(let j=0;j<20;j++){
        const a=-1.816+j*.183
        quad(j%2?black:cream,[edge,.673,a],[edge,.673,a+.183],[edge,.729,a+.183],[edge,.729,a])
      }
    }
    // The projected wheel is only a few pixels wide at this distance.
    for(const z of [-1,1]){
      const axle=z*(hero?1.24:1.362)
      const point=(step,r,w)=>{
        const angle=Math.PI*step/7
        return [s*(span+w),.309+r*Math.cos(angle),axle+r*Math.sin(angle)]
      }
      for(let j=0;j<14;j++){
        quad(black,point(j,.308,-.185),point(j+1,.308,-.185),point(j+1,.308,.011),point(j,.308,.011))
        quad(black,point(j,.308,.011),point(j+1,.308,.011),point(j+1,.162,.012),point(j,.162,.012))
        vertex(point(j,.162,.012),metal);vertex(point(j+1,.162,.012),metal);vertex(point(j,0,.027),metal)
      }
    }
    if(hero){
      for(const u of [.431,.635]){
        for(let j=0;j<10;j++){
          const point=i=>[s*u+.083*Math.cos(i*.2*Math.PI),.558+.083*Math.sin(i*.2*Math.PI),-end-.042]
          vertex([s*u,.558,-end-.042],red);vertex(point(j),red);vertex(point(j+1),red)
        }
      }
    }else cuboid(red,s*(van?.695:.557),.579,-end-.038,van?.116:.302,van?.304:.137,.043)
    cuboid(white,s*.55,.563,end+.038,.274,.14,.037)
    cuboid(black,0,.336,end*s,1.653,.107,.099)
    cuboid(metal,0,.331,(end+.053)*s,1.593,.032,.016)
    cuboid(cream,0,.442,(end+.058)*s,.472,.097,.012)
    cuboid(black,0,.56,(end+.004)*s,1.514,.226,.047)
  }
  if(style==='taxi')cuboid(0xfcd245,0,top+.085,-.224,.515,.166,.233)
  if(estate&&!parked)cuboid(0x71412a,0,top+.201,-.752,.903,.23,1.281)
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(points,3))
  const color=new T.Float32BufferAttribute(colors,3)
  g.setAttribute('color',color)
  g.computeVertexNormals()
  const mesh=new T.Mesh(g,new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide}))
  // High vertex values mark lit lamps even on the simplified silhouette.
  mesh.material.onBeforeCompile=shader=>{
    shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
      if(vColor.r>1.3)outgoingLight=max(outgoingLight,vColor.rgb*.61);
      #include <opaque_fragment>
    `)
  }
  if(hero)mesh.rotation.y=Math.PI
  mesh.castShadow=mesh.receiveShadow=true
  function tint(vertices,c,light=1){
    rgb.set(c).multiplyScalar(light)
    for(const v of vertices)color.setXYZ(v,rgb.r,rgb.g,rgb.b)
    color.needsUpdate=true
  }
  let previous
  function lights(active,brake,night){
    const state=active?Number(!!brake)*2+Number(!!night):-1
    if(previous===state)return
    previous=state
    tint(tails,0xdb1110,active?brake?4:night?2:.71:.49)
    tint(headlamps,0xffe6c1,active?night?6:1.71:.42)
  }
  return {mesh,lights,setColor:hex=>tint(panels,hex)}
}

// Soft ground contact catches the weight of a vehicle on a cloudy day,
// when the directional shadow may be too faint to meet the tyres.
const contacts=new Map()
export function contactTexture(style='car'){
  if(contacts.has(style))return contacts.get(style)
  const tram=style==='tram'
  const w=tram?64:96,h=tram?256:192
  const pixels=new Uint8Array(w*h*4)
  for(let i=0;i<w*h;i++){
    const x=Math.abs((i%w+.5)/w-.5)*2
    const z=Math.abs((Math.floor(i/w)+.5)/h-.5)*2
    const d=Math.hypot(Math.max(0,x-(tram?.58:.52)),Math.max(0,z-(tram?.84:.742))*2.2)
    const core=.66*Math.exp(-((d/.272)**2))
    const axle=tram?.47:.56
    const tyre=.71*Math.exp(-(((x-.61)/.135)**2+((z-axle)/.088)**2))
    pixels[i*4+3]=255*Math.min(.956,core+tyre)
  }
  const map=new T.DataTexture(pixels,w,h)
  map.minFilter=map.magFilter=T.LinearFilter
  map.needsUpdate=true
  contacts.set(style,map)
  return map
}
