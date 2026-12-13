import * as T from 'three'
import { enamel } from './vehicle-finish.js'

const { sin,cos,PI,abs }=Math
const { lerp }=T.MathUtils
const sides=[-1,1]
const black=0x171b1f,metal=0xc9c9bf,cream=0xf5ebca
const axle=1.362,tire=.308

// Each proxy has one index buffer, including its windows, wheels and lamps.
// Codes are constant across a face. The remaining two channels store the
// coordinates of a window, a hubcap or a patch of the car's existing artwork.
const panel=0,glass=1,screen=2,wheel=3,grille=4,tail=5,sign=6,bumper=7
function coachwork(){
  const xyz=[],colors=[],details=[],indices=[]
  const rgb=new T.Color()
  function vertex(color,p,code,u,v){
    xyz.push(...p)
    rgb.set(color)
    colors.push(rgb.r,rgb.g,rgb.b)
    details.push(code,u,v)
  }
  function strip(color,rows,code=panel,split){
    const n=rows[0].length
    for(let r=0;r<rows.length;r++)for(let i=0;i<n;i++){
      const j=xyz.length/3
      vertex(Array.isArray(color)?color[r]:color,rows[r][i],code,i/(n-1),r/(rows.length-1))
      if(r&&i&&!split?.(i))indices.push(j-n-1,j-n,j,j-n-1,j,j-1)
    }
  }
  function cap(color,points){
    const start=xyz.length/3
    for(const point of points)vertex(color,point,panel,0,0)
    for(let i=2;i<points.length;i++)indices.push(start,start+i-1,start+i)
  }
  function quad(color,a,b,c,d,code){
    strip(color,[[a,b],[d,c]],code)
  }
  function face(color,x,y,z,w,h,code){
    const a=w/2,b=h/2
    quad(color,[x-a,y-b,z],[x+a,y-b,z],[x+a,y+b,z],[x-a,y+b,z],code)
  }
  function flank(color,x,y,z,length,height){
    const a=length/2,b=height/2
    quad(color,[x,y-b,z-a],[x,y-b,z+a],[x,y+b,z+a],[x,y+b,z-a])
  }
  function box(color,x,y,z,w,h,d){
    const l=x-w/2,r=x+w/2,a=z-d/2,b=z+d/2,u=y+h/2
    face(color,x,y,a,w,h)
    face(color,x,y,b,w,h)
    for(const k of [l,r])flank(color,k,y,z,d,h)
    quad(color,[l,u,b],[r,u,b],[r,u,a],[l,u,a])
  }
  function tyre(side,z){
    const centre=xyz.length/3,n=12
    vertex(black,[side*.905,tire,z],wheel,0,0)
    for(let i=0;i<n;i++){
      const a=i*2*PI/n,y=cos(a),u=sin(a)
      const at=x=>[side*x,tire*(1+y),z+tire*u]
      const p=centre+1+i*3,q=centre+1+((i+1)%n)*3
      vertex(black,at(.891),wheel,u,y)
      vertex(black,at(.891),panel,0,0)
      vertex(black,at(.699),panel,0,0)
      indices.push(centre,p,q,p+1,p+2,q+2,p+1,q+2,q+1)
    }
  }
  function finish(art){
    const {position,uv}=art.attributes,base=xyz.length/3
    for(let i=0;i<position.count;i++){
      vertex(cream,[position.getX(i),position.getY(i),position.getZ(i)],sign,uv.getX(i),uv.getY(i))
    }
    for(const index of art.index.array)indices.push(base+index)
    const geometry=new T.BufferGeometry()
    geometry.setAttribute('position',new T.Float32BufferAttribute(xyz,3))
    geometry.setAttribute('color',new T.Float32BufferAttribute(colors,3))
    geometry.setAttribute('detail',new T.Float32BufferAttribute(details,3))
    geometry.setIndex(indices)
    geometry.computeVertexNormals()
    return geometry
  }
  return {strip,cap,quad,face,flank,box,tyre,finish}
}

function shell(body,paint,van,hatch){
  const {strip,quad,face,flank,tyre}=body
  const end=hatch?2.092:2.147,span=van?.902:.889,deck=van?.936:.798
  const width=z=>span-.096*Math.max(0,1-(end-abs(z))/.18)
  const drop=z=>.012*(z/end)**6
  const lip=deck-.079
  const sill=.172
  const edges=[[-end,sill],[-end+.18,sill]]
  for(const s of sides){
    const z=s*axle
    edges.push([z-.37,sill])
    for(let j=0;j<=6;j++)edges.push([z-.37*cos(j*PI/6),tire+.37*sin(j*PI/6)])
    edges.push([z+.37,sill])
  }
  edges.push([end-.18,sill],[end,sill])
  const steps=[-end,-end+.18,0,end-.18,end]
  for(const s of sides){
    // Keep the arch cut-outs, convex shoulders and bright waist moulding
    // readable down to a few pixels of wheel diameter.
    strip(paint,[edges.map(([z,y])=>[s*width(z),y,z]),edges.map(([z])=>[s*width(z),lip-drop(z),z])],
      panel,i=>edges[i][0]===edges[i-1][0])
    const bevel=(f,y)=>steps.map(z=>[s*width(z)*f,y-drop(z),z])
    strip(paint,[bevel(1,lip),bevel(.991,deck-.027),bevel(.958,deck)])
    flank(metal,s*(span+.005),lip,0,3.74,.02)
    flank(metal,s*(span+.004),.232,0,1.96,.02)
    for(const a of sides){
      const z=a*axle
      flank(black,s*.727,(sill+.7)/2,z,.764,.7-sill)
      tyre(s,z)
    }
    const f=s*end
    face(paint,0,(lip-drop(f)+sill)/2,f,2*width(f),lip-drop(f)-sill)
    const line=(r,h)=>sides.map(k=>[k*width(f)*r,h-drop(f),f])
    strip(paint,[line(1,lip),line(.991,deck-.027),line(.958,deck)])
    face(black,0,.308,f+s*.071,1.708,.108,bumper)
    quad(black,[-.854,.362,f+s*.071],[.854,.362,f+s*.071],[.854,.362,f-s*.055],[-.854,.362,f-s*.055])
    for(const x of [-.854,.854]){
      quad(black,[x,.254,f+s*.071],[x,.254,f-s*.055],[x,.362,f-s*.055],[x,.362,f+s*.071])
    }
  }
  quad(black,[-.722,.15,-end],[.722,.15,-end],[.722,.15,end],[-.722,.15,end])
  const crown=z=>[-1,-.59,0,.59,1].map(u=>[
    u*.958*width(z),deck+.021*(1-u*u)-drop(z),z
  ])
  strip(paint,steps.map(crown))
  for(const s of sides)body.cap(paint,crown(s*end))
  const front=van?.636:.571
  face(black,0,front,end+.027,1.506,.245,grille)
  for(const s of sides){
    face(black,(van?.693:.547)*s,van?.658:hatch?.604:.574,-end-.036,van?.167:.389,van?.373:.189,tail)
  }
}

function cabin(body,style,paint,parked){
  const {strip,quad,box,face,flank}=body
  const van=style==='van',hatch=style==='hatch',estate=style==='estate'
  const cap=hatch||van?cream:paint
  const rear=van?-2.127:hatch||estate?-1.939:-1.548
  const roofRear=van?-2.127:estate?-1.704:hatch?-1.422:-.928
  const top=van?2.034:estate?1.538:hatch?1.496:1.415
  const nose=van?2.077:hatch?1.424:1.265,roofNose=van?1.663:.426
  const sill=van?.947:.798
  const w=van?.864:.817,r=van?.804:.666
  const tint=[0x12212b,van?0x7394a6:0x344653]
  const at=(s,t,z)=>[s*lerp(w,r,t),lerp(sill,top-(van?.14:.073),t),z]
  // A bowed screen rolls the skyline across the glass as the camera moves.
  for(const s of sides){
    if(s<0&&van)continue
    const base=s<0?rear:nose,peak=s<0?roofRear:roofNose
    const point=(x,t,shift=0)=>at(x,t,lerp(base,peak,t)+s*((1-x*x)*.047+shift))
    const row=t=>[-1,-.5,0,.5,1].map(x=>point(x,t))
    if(s>0)strip([0x162632,0x1b2b35,van?0x90a7bc:0x415462],[row(0),row(.56),row(1)],screen)
    else strip([0x162632,0x415462],[row(0),row(1)],glass)
    for(const x of sides){
      const width=s<0?.086:.051
      quad(van?cream:paint,point(x,0,.026),point(x*(1-width),0,.026),
        point(x*(1-width),1,.026),point(x,1,.026))
    }
    if(s>0)for(const x of [-.52,.38]){
      quad(black,point(x-.29,.062,.021),point(x+.27,.119,.021),
        point(x+.27,.152,.021),point(x-.29,.095,.021))
      quad(black,point(x+.16,.014,.023),point(x+.19,.014,.023),
        point(x+.012,.102,.023),point(x-.019,.102,.023))
    }
  }
  for(const s of sides){
    const start=van?.451:rear,upper=van?.451:roofRear
    const pane=(a,b,c,d,color,part=panel,offset=0)=>{
      const p=(z,t)=>at(s*(1+offset),t,z)
      quad(color,p(a,0),p(b,0),p(c,1),p(d,1),part)
    }
    pane(start,nose,roofNose,upper,tint,glass)
    const post=(z,a,size,color)=>pane(z-size,z+size,a+size,a-size,color,panel,.011)
    post(start,upper,.064,van?cream:paint)
    post(nose,roofNose,.042,van?cream:paint)
    if(van){
      pane(rear,start,upper,rear,cream)
      post(1.511,1.511,.024,black)
      box(black,s*.994,1.265,1.575,.136,.235,.088)
      quad(black,[s*.86,1.096,1.68],[s*.994,1.241,1.588],[s*.994,1.277,1.588],[s*.86,1.132,1.68])
      flank(black,s*.906,.625,.451,.012,.619)
      flank(metal,s*.921,.798,.644,.195,.038)
      for(const y of [.799,.851])flank(cream,s*.908,y,-.81,2.18,.024)
      face(black,s*.412,1.481,-2.144,.673,.514)
      face(0x334651,s*.412,1.481,-2.155,.624,.457)
      face(metal,s*.746,1.038,-2.156,.104,.06)
    }else{
      for(const z of estate?[-1.11,-.272]:[-.256]){
        post(z,z-.075,.049,black)
        pane(z-.01,z+.01,z-.065,z-.085,metal,panel,.028)
      }
      post(.75,.408,.014,black)
      box(paint,s*.933,.931,.907,.142,.091,.119)
      face(0x78919c,s*.933,.931,.845,.115,.07)
      quad(black,[s*.8,.831,1.06],[s*.939,.914,.883],[s*.939,.948,.883],[s*.8,.865,1.06])
      for(const z of [-1.004,-.234,.958])flank(black,s*.891,.523,z,.014,.39)
      for(const z of [-.918,-.117])flank(metal,s*.902,.65,z,.16,.026)
    }
    flank(metal,s*(w+.009),sill,(rear+nose)/2,nose-rear,.027)
  }
  if(van){
    face(cream,0,1.419,-2.127,1.708,.961)
    face(black,0,1.294,-2.152,.018,1.105)
    face(black,.145,.827,-2.159,.184,.038)
    for(const z of [-1.633,.686]){
      box(metal,0,2.099,z,1.579,.046,.049)
      for(const s of sides)box(black,s*.637,2.052,z,.113,.09,.092)
    }
  }
  const rim=(width,y,over)=>[[-width,y,roofRear-over],[width,y,roofRear-over],
    [width,y,roofNose+over],[-width,y,roofNose+over]]
  const bottom=rim(r,top-(van?.158:.099),.039)
  const shoulder=rim(r+.02,top-.061,.042)
  const crown=rim(r-.039,top,.003)
  for(let i=0;i<4;i++){
    const n=(i+1)%4
    strip(cap,[bottom,shoulder,crown].map(row=>[row[i],row[n]]))
  }
  quad(cap,...crown)
  if(hatch)box(cream,0,top-.052,roofRear-.112,1.442,.063,.22)
  if(style==='taxi'){
    box(black,0,top+.018,-.22,.641,.051,.254)
    box(0xffcc34,0,top+.11,-.22,.553,.17,.205)
  }
  if(estate){
    for(const s of sides)box(metal,s*.536,top+.055,-.676,.044,.044,1.84)
    for(const z of [-1.33,-.172])box(black,0,top+.037,z,1.171,.078,.05)
    if(!parked){
      box(0x71412a,0,top+.208,-.751,.907,.251,1.289)
      for(const s of sides)box(0x39271f,s*.253,top+.218,-.751,.048,.252,1.31)
    }
  }
  return new T.Vector4((rear+roofRear)*.5,(nose+roofNose)*.5,top,Number(estate))
}

// Extend the same street reflection used by the near model. Fine relief
// (hubcap rings, grille slats, separate lenses) goes in the shaded surface
// instead of adding hundreds of triangles to every parked car.
function finish(art,lamps,turnSide,style,room,roll){
  const mat=enamel('paint',{roughness:.36,metalness:.116})
  const base=mat.onBeforeCompile
  const vehicle=new T.Vector3(turnSide,Number(style==='van'||style==='taxi'),Number(style==='van'))
  mat.customProgramCacheKey=()=> 'distant-fleet'
  mat.onBeforeCompile=shader=>{
    base(shader)
    Object.assign(shader.uniforms,{
      fleetInk:{value:art.material.map},inkTint:{value:art.material.color},
      fleetLights:{value:lamps},fleetType:{value:vehicle},cabinLimits:{value:room},fleetRoll:{value:roll}
    })
    shader.vertexShader=`
      attribute vec3 detail;
      uniform vec2 fleetRoll;
      varying vec3 fitting,eyeLine;
    `+shader.vertexShader.replace('#include <project_vertex>',`
      #include <project_vertex>
      fitting=detail;
      if(detail.x==${wheel}.){
        fitting.yz=mat2(fleetRoll,vec2(-fleetRoll.y,fleetRoll.x))*detail.yz;
      }
      eyeLine=position-(vec4(cameraPosition-modelMatrix[3].xyz,0.)*modelMatrix).xyz;
    `)
    shader.fragmentShader=`
      uniform sampler2D fleetInk;
      uniform vec3 inkTint,fleetType;
      uniform vec4 fleetLights,cabinLimits;
      varying vec3 fitting,eyeLine;
    `+shader.fragmentShader.replace('#include <common>',`
      #include <common>
      // The single mesh has the same two reflection filters as the near car.
      const float paintBlur=VEHICLE_BLUR;
      #undef VEHICLE_BLUR
      #define VEHICLE_BLUR (abs(fitting.x-1.5)<1. ? .72 : paintBlur)
    `).replace('#include <opaque_fragment>',`
      int part=int(fitting.x+.5);
      vec2 at=fitting.yz;
      vec3 rim=vec3(.30,.318,.34)*(1.-night*.49)+sheen*.35;
      if(part==${sign}){
        outgoingLight=texture2D(fleetInk,at).rgb*inkTint;
      }else if(part==${glass}||part==${screen}){
        // Trace the view to the opposite pane and the front seat backs.
        // This gives the opaque proxy parallax without drawing two sets of
        // windows, seats and passengers in the wet road reflection.
        vec3 view=normalize(eyeLine);
        float van=fleetType.z;
        vec2 axis=step(vec2(0.),view.xz);
        vec2 limit=mix(vec2(-.758,cabinLimits.x),vec2(.758,cabinLimits.y),axis);
        vec2 hit=(limit-modelPoint.xz)*(axis*2.-1.)/max(vec2(.0001),abs(view.xz));
        float travel=max(0.,min(hit.x,hit.y));
        vec3 farPane=modelPoint+view*travel;
        float above=farPane.y-.804-.15*van;
        float clearPane=smoothstep(.03,.11,above)*(1.-smoothstep(.0,.055,farPane.y-cabinLimits.z+.15));
        if(hit.x<hit.y){
          float post=abs(farPane.z+.294);
          post=mix(post,min(post,abs(farPane.z+1.144)),cabinLimits.w);
          clearPane*=smoothstep(.02,.065,post)*step(-2.+2.45*van,farPane.z);
        }
        vec3 interior=vec3(.042,.026,.022)*(1.-.77*night);
        if(clearPane>.001){
          vec3 through=mix(vec3(.126,.109,.099),vec3(.021,.025,.041),night);
          if(vehicleLight.z>.5&&incident.y>-.073)through=surroundings(carPoint,incident,1.11);
          interior=mix(interior,through*.33+vec3(.046,.045,.043)*(1.-.87*night),clearPane);
        }
        if(van<.5&&abs(view.z)>.01){
          float rearAt=(-1.18-modelPoint.z)/view.z;
          vec3 back=modelPoint+view*rearAt;
          float bench=step(.0,rearAt)*step(rearAt,travel)*(1.-smoothstep(.973,1.008,back.y));
          interior=mix(interior,vec3(.035,.018,.011)*(1.-.84*night),bench);
        }
        for(int i=0;i<2;i++){
          vec3 seat=vec3(i==0?-.366:.366,1.11+.18*van,mix(-.33,.75,van));
          vec3 d=seat-modelPoint;
          vec3 p=d-view*clamp(dot(view,d),0.,travel);
          float rest=1.-smoothstep(.06,.08,length(p*vec3(.51,1.,1.26)));
          d.y-=.204;
          p=d-view*clamp(dot(view,d),0.,travel);
          float chair=1.-smoothstep(.148,.182,length(p*vec3(.78,1.,2.3)));
          interior=mix(interior,vec3(.064,.032,.021)*(1.-.85*night),max(rest,chair));
        }
        vec3 head=vec3(.36,mix(1.14,1.47,van),mix(-.07,1.01,van))-modelPoint;
        head-=view*clamp(dot(view,head),0.,travel);
        float driver=1.-smoothstep(.079,.10,length(head*vec3(1.,.77,.9)));
        vec3 skin=mix(vec3(.23,.11,.064),vec3(.024),smoothstep(.017,.059,-head.y));
        interior=mix(interior,skin*(1.-.83*night),driver*fleetLights.y);
        if(part==${screen}){
          float z=mix(.214,1.291,van);
          float reach=(modelPoint.z-z)/max(.012,-view.z);
          vec2 aim=(modelPoint+view*reach).xy-vec2(.36,mix(.983,1.315,van));
          float radius=length(aim*vec2(1.,1.11));
          float ring=1.-smoothstep(.007,.023,abs(radius-.145));
          float spoke=1.-smoothstep(.008,.019,abs(aim.y));
          float centre=1.-smoothstep(.033,.049,radius);
          interior*=1.-.61*max(ring,max(centre,step(radius,.145)*spoke));
          interior*=.17+.83*smoothstep(.14,.21,at.y);
        }else interior*=.17+.83*smoothstep(.07,.14,at.y);
        vec3 reflection=outgoingLight*.24+sheen*(.31+.22*grazing)*vec3(1.,.95,.9);
        outgoingLight=mix(interior,reflection,.55+.36*grazing);
        vec2 edge=min(at,1.-at);
        float seal=smoothstep(.022,.054,min(edge.x*1.91,edge.y));
        outgoingLight*=.09+.91*seal*(1.-.35*smoothstep(.86,.95,at.y));
      }else if(part==${wheel}){
        float r=length(at);
        float lip=1.-smoothstep(.014,.051,abs(r-.567));
        float cap=1.-smoothstep(.219,.283,r);
        float disk=1.-smoothstep(.553,.633,r);
        float x=at.x/max(.01,r);
        float spokes=abs(x*(4.*x*x-3.));
        vec3 steel=rim*(.032+lip*.59+cap*.35+.19*spokes+.052*at.y);
        steel*=.23+.77*smoothstep(.026,.062,abs(r-.179));
        outgoingLight=mix(outgoingLight*.52+vec3(.006),steel,disk);
      }else if(part==${bumper}){
        float bright=1.-smoothstep(.10,.24,abs(at.y-.66));
        bright*=smoothstep(.015,.035,abs(abs(modelPoint.x)-.412));
        outgoingLight=mix(outgoingLight,rim,bright);
      }else if(part==${grille}||part==${tail}){
        float power=fleetLights.y;
        float blink=step(.001,modelPoint.x*fleetType.x)*fleetLights.w;
        vec3 amber=vec3(1.,.27,.012)*(.35+2.35*blink);
        if(part==${grille}){
          vec2 p=vec2(abs(modelPoint.x),.245*(at.y-.5));
          float slat=.11+.10*cos(p.y*101.34)*(1.-smoothstep(.022,.048,fwidth(p.y)));
          slat+=.06*cos(p.y*202.68)*(1.-smoothstep(.006,.021,fwidth(p.y)));
          outgoingLight+=rim*slat*(1.-smoothstep(.36,.38,p.x));
          float badge=1.-smoothstep(-.005,.01,max(p.x-.059,abs(p.y)-.037));
          badge*=smoothstep(.016,.035,length(p));
          outgoingLight=mix(outgoingLight,rim,badge*.72);
          vec2 q=abs(p-vec2(.557,0.));
          float lens=mix(max(q.x-.143,q.y-.078),length(q)-.091,fleetType.y);
          vec3 lamp=mix(vec3(.39,.363,.313),vec3(1.11,.947,.686)*(1.+2.8*fleetLights.x),power);
          outgoingLight=mix(outgoingLight,rim,1.-smoothstep(.012,.03,lens));
          lamp*=.973+p.y*1.16;
          lamp*=.84+.16*smoothstep(.004,.018,q.x);
          outgoingLight=mix(outgoingLight,lamp,1.-smoothstep(-.009,.009,lens));
          float signal=max(abs(p.x-.723)-.029,abs(p.y)-.082);
          outgoingLight=mix(outgoingLight,amber,1.-smoothstep(-.006,.006,signal));
        }else{
          vec3 red=vec3(1.,.017,.002)*(.29+power*(1.79*fleetLights.z+.59*fleetLights.x));
          float border=max(abs(at.x-.5),abs(at.y-.5));
          float reverse=1.-smoothstep(.028,.045,abs(abs(modelPoint.x)-.419));
          vec3 light=mix(red,rim,reverse);
          light=mix(light,amber,smoothstep(.69,.76,at.y));
          outgoingLight=mix(light,outgoingLight,smoothstep(.414,.491,border));
        }
      }
      #include <opaque_fragment>
    `)
  }
  return mat
}

export function fleetDistance(style,paint,turnSide,lamps,art){
  const body=coachwork()
  const roll=new T.Vector2(1,0)
  shell(body,paint,style==='van',style==='hatch')
  const room=cabin(body,style,paint,turnSide===0)
  const mesh=new T.Mesh(body.finish(art.geometry),finish(art,lamps,turnSide,style,room,roll))
  mesh.name='Distant '+style
  mesh.castShadow=mesh.receiveShadow=true
  // Rotate the hubcaps in place without resubmitting wheel geometry.
  return {mesh,spin:angle=>roll.set(cos(angle),sin(angle))}
}
