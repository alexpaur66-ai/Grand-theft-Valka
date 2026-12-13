import * as T from 'three'
import { addLimewash } from './facade-wear.js'
import { windowWall } from './district-reveal.js'
import { roomAtlas, roomProjection } from './window-rooms.js'

// From south-facing wall to north-facing wall at each crossing, then
// west to east. The opposing elevation of each pair has the adjacent ID.
const streets=[-87.5,-68.5,68.5,87.5,204.5,223.5]
const avenues=[-9.5,9.5,96.5,115.5,202.5,221.5]
const rowHeight=96
const span=336,offset=96
const width=1680,scale=width/span

// Paint a low-resolution elevation of each side of the district into an
// atlas while building it. The textured windows and signs can then reflect
// the actual shop across the street at any angle without another camera.
export function districtReflections(walls,bounds){
  const scene=document.createElement('canvas')
  scene.width=width
  scene.height=12*rowHeight
  const p=scene.getContext('2d')
  const sources=walls.image
  const map=new T.CanvasTexture(scene)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  let seed=3617
  function rand(){
    seed=Math.imul(seed,1664525)+1013904223>>>0
    return seed/4294967296
  }
  for(let row=0;row<12;row++){
    const y=rowHeight*(row+1)
    const sky=p.createLinearGradient(0,y-rowHeight,0,y)
    sky.addColorStop(0,'#83adc5')
    sky.addColorStop(.82,'#e1d5bf')
    sky.addColorStop(1,'#938478')
    p.fillStyle=sky
    p.fillRect(0,y-rowHeight,width,rowHeight)
    p.fillStyle='#86786b'
    p.fillRect(0,y-3,width,3)
    for(let i=0;i<132;i++){
      const left=width*i/132,h=5+rand()*12
      p.fillStyle=rand()<.5?'#aea593':'#8c8282'
      p.fillRect(left,y-2-h,13,h)
      p.fillStyle='#8c5a45'
      p.fillRect(left,y-2-h,13,3)
    }
    // Kampa and the water occupy the few blocks without an opposite row.
    if(row===3||row===5||row===9||row===11){
      for(let i=0;i<49;i++){
        const xx=(offset+rand()*126+(row===11?-104:91))*scale
        const base=y-2,r=4+rand()*13
        p.fillStyle='#6b5c45'
        p.fillRect(xx-1,base-r*2,2,r*2)
        p.fillStyle=rand()<.5?'#575e42':'#8b7b44'
        p.beginPath()
        p.arc(xx,base-r*1.83,r,0,Math.PI*2)
        p.fill()
      }
    }
    if(row===11){
      p.fillStyle='#6a8583'
      p.fillRect(0,y-7,width,6)
    }
  }

  function projection(originX,originZ,dx,dz){
    const horizontal=dx!==0
    const origins=horizontal?streets:avenues
    const value=horizontal?originZ:originX
    const index=origins.findIndex(coord=>Math.abs(value-coord)<4)
    if(index<0)return null
    const row=index+(horizontal?0:6)
    const y0=rowHeight*(row+1)
    function stamp(x,y,z,w,h,color,id){
      if(z<-.94||h<.1||w<.26||y+h>23)return
      const center=horizontal?originX+dx*x:originZ+dz*x
      const left=(center+offset-w*.5)*scale
      const top=y0-(y+h)*4
      if(id!==windowWall&&(id<96||id>107)){
        const [u,v,sw,sh]=bounds[id]
        p.drawImage(sources,u*sources.width,(1-v-sh)*sources.height,
          sw*sources.width,sh*sources.height,left,top,w*scale,h*4)
      }else{
        p.fillStyle=color
        p.fillRect(left,top,w*scale+.32,h*4+.24)
      }
    }
    return {stamp,other:row^1}
  }
  return {map,projection}
}

// A window's light, sign exposure, opposing elevation and room ID fit into
// four bytes. Alpha already describes the glass without cutting through
// the frame. The same shader shades the trim and the masonry around it.
export function districtLight(material,reflection,columns,rows){
  const night={value:0}
  material.customProgramCacheKey=()=>'district-light'
  material.onBeforeCompile=shader=>{
    shader.uniforms.streetNight=night
    shader.uniforms.roomSet={value:roomAtlas()}
    shader.uniforms.opposingWall={value:reflection}
    shader.vertexShader=`
      attribute vec4 interior;
      varying vec4 vInterior;
      varying vec3 vStreet;
    `+shader.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      vInterior=interior;
      vStreet=position;
    `)
    shader.fragmentShader=`
      uniform float streetNight;
      uniform sampler2D opposingWall;
      varying vec4 vInterior;
      varying vec3 vStreet;

      ${roomProjection}

      // Project through the pane onto the first room wall in view, with
      // the curtain just behind the glass. The position is in metres.
      vec3 flatColor(vec2 uv,vec2 slope,float id,float lit){
        vec2 local=(uv-.5)*vec2(1.86,2.4);
        vec2 depth=roomExit(local,slope,vec2(1.91,1.58));
        float hit=min(3.92,min(depth.x,depth.y));
        vec2 ip=(local+hit*slope)/vec2(3.82,3.16)+.5;
        vec3 room;
        if(hit==depth.x)room=roomTile(id,1.,vec2(hit*.255,ip.y)).rgb;
        else if(hit==depth.y)room=roomTile(step(slope.y,0.),3.,vec2(ip.x,hit*.255)).rgb;
        else room=roomTile(id,0.,ip).rgb;
        vec3 light=vec3(1.,.51,.21)*lit;
        vec2 dBulb=local+2.*slope-vec2(.11,.49);
        float lamp=step(2.,hit)*exp(-length(dBulb)*4.3);
        room=room*(vec3(.245,.288,.31)+light*1.65)+light*lamp*1.98;
        if(id>5.5){
          if(hit>2.42){
            vec4 desk=counterAt(id,local,slope);
            room=mix(room,desk.rgb*(.33+light*1.58),desk.a);
          }
          return room;
        }
        vec4 lace=roomTile(id,2.,uv+.128*slope);
        return mix(room,lace.rgb*(vec3(.21,.22,.24)+light*.75),lace.a);
      }

      // Tall halls have a continuous upper gallery. Look past the rail
      // into an actual room-sized volume. The pendant and side curtains
      // sit at different depths from the painted ceiling and back wall.
      vec3 gallery(vec2 uv,vec2 slope,float height,float lit){
        vec2 local=(uv-.5)*vec2(height>9.5?4.31:3.45,height);
        vec2 extent=vec2(3.95,height*.585);
        vec2 span=roomExit(local,slope,extent);
        float hit=min(7.6,min(span.x,span.y));
        vec2 wall=.5+(local+hit*slope)/(2.*extent);
        vec3 room;
        if(hit==span.x)room=roomTile(10.,1.,vec2(hit/7.6,wall.y)).rgb;
        else if(hit==span.y)room=roomTile(step(slope.y,0.),3.,vec2(wall.x,hit/7.6)).rgb;
        else room=roomTile(10.,1.,wall).rgb;
        vec3 warm=vec3(1.,.545,.215);
        room*=vec3(.21,.205,.195)+warm*(.27+lit*.79);
        if(height>9.5&&hit==7.6){
          float fold=sin(123.*wall.x);
          room=vec3(.41,.064,.025)*(.8+.28*fold)*(.45+lit);
          if(abs(wall.y-.711)<.012)room=vec3(.75,.43,.16)*(.46+lit);
        }
        if(hit>2.73){
          vec2 p=local+2.73*slope-vec2(0.,height*.132);
          float radius=length(p);
          if(p.y>0.&&abs(p.x)<.025)room=vec3(.19,.09,.031);
          float globes=1.-smoothstep(.169,.216,length(vec2(abs(p.x)-.43,p.y-.084)));
          globes+=1.-smoothstep(.218,.262,length(p+vec2(0.,.154)));
          float arm=1.-smoothstep(.018,.048,abs(p.y+.135-.35*abs(p.x)));
          if(abs(p.x)<.42)room=mix(room,vec3(.4,.21,.069),arm);
          room+=warm*(globes*2.6+exp(-radius*1.41))*(.46+lit*1.52);
        }
        float edge=abs(local.x+slope.x*.436);
        float fabric=smoothstep(1.04,1.46,edge+.37*uv.y*uv.y);
        return mix(room,vec3(.257,.042,.018)*(.68+.22*sin(edge*43.))*(.4+lit),fabric);
      }
    `+shader.fragmentShader.replace('#include <emissivemap_fragment>',`
      #include <emissivemap_fragment>
      float glass=clamp((1.-diffuseColor.a)*14.,0.,1.);
      float type=floor(vInterior.w*255.+.5);
      float pane=(1.-diffuseColor.a)*2.16*vInterior.x;
      float signLight=type>15.5?.43+.2*vInterior.x:type==15.?0.:vInterior.y;
      float reflected=0.;
      if(type>.5 && glass>.015){
        vec3 ray=normalize(vStreet-cameraPosition);
        vec3 front=inverseTransformDirection(normal,viewMatrix);
        float angle=max(.03,abs(dot(ray,front)));
        vec2 slope=vec2(dot(ray,cross(vec3(0.,1.,0.),front)),ray.y)/angle;
        vec2 uv=fract(vec2(vMapUv.x,1.-vMapUv.y)*vec2(${columns.toFixed(1)},${rows.toFixed(1)}));
        uv.y=1.-uv.y;
        float elevation=floor(vInterior.z*255.+.5);
        if(type>15.5){
          // Every merchant keeps a separate stock image in the main
          // texture. Look behind the projecting mullions toward its rear
          // wall. A ray exiting the case early hits the timber lining.
          vec2 dimensions=vec2(max(.6,(type-16.)*.0278),1.966);
          vec2 aperture=vec2(.887,.709);
          vec2 local=(uv-vec2(.5,.603))*dimensions/aperture;
          vec2 dist=roomExit(local,slope,dimensions*.5);
          float hit=max(0.,min(.48,min(dist.x,dist.y)));
          vec2 projected=(local+hit*slope)/dimensions;
          vec2 behind=vec2(.5,.603)+clamp(projected,-.484,.484)*aperture;
          float stock=floor(vInterior.y*255.+.5);
          if(stock>63.5){
            stock-=64.;
            behind.x=1.-behind.x;
          }
          vec2 grid=vec2(${columns.toFixed(1)},${rows.toFixed(1)});
          vec2 cell=vec2(mod(stock,grid.x),grid.y-1.-floor(stock/grid.x));
          vec2 stockUV=(cell+behind)/grid;
          vec3 wares=texture2D(map,stockUV).rgb;
          float edging=smoothstep(.467,.488,hit);
          vec3 lining=vec3(.11,.048,.024)*(.29+.94*hit);
          vec3 display=mix(lining,wares*1.14,edging);
          diffuseColor.rgb=mix(diffuseColor.rgb,display,glass);
          totalEmissiveRadiance+=display*.26*glass;
          pane*=.73;
        }else if(type==15.){
          float height=vInterior.y*15.9375;
          vec3 hall=gallery(uv,slope,height,vInterior.x*(.13+.82*streetNight));
          diffuseColor.rgb=mix(diffuseColor.rgb,hall,glass);
          totalEmissiveRadiance+=hall*glass*(.28+.73*streetNight);
          pane*=.151;
        }else if(type>12.5){
          vec3 lobby=flatColor(uv,slope,10.,.233+.291*streetNight);
          if(type<13.5){
            float side=abs(uv.x+.142*slope.x-.5);
            float velvet=smoothstep(.18,.4,side+.2*uv.y);
            lobby=mix(lobby,vec3(.349,.039,.018)*(.74+.25*sin(128.*side)),velvet);
          }
          diffuseColor.rgb=mix(diffuseColor.rgb,lobby,glass);
          totalEmissiveRadiance+=lobby*glass*(.254+.524*streetNight);
          pane*=.179;
        }else if(type>7.5){
          vec3 shop=flatColor(uv,slope,type-2.,.28+.47*streetNight);
          diffuseColor.rgb=mix(diffuseColor.rgb,shop,glass);
          totalEmissiveRadiance+=shop*glass*(.25+.51*streetNight);
          pane*=.59;
        }else if(type<6.5){
          float lit=vInterior.x*(.13+.92*streetNight);
          vec3 room=flatColor(uv,slope,type-1.,lit);
          // Venetian blinds are behind the glass but in front of the
          // curtains. Filter their slats as the car recedes from the house.
          if(elevation>15.5){
            float roll=floor(elevation*.0625);
            float y=uv.y+slope.y*.059;
            float stop=.926-.163*roll;
            float visibility=1.-smoothstep(.007,.017,fwidth(y));
            float broad=.76+.15*sin(267.*y)*visibility;
            float closed=smoothstep(stop-.017,stop,y);
            vec3 shade=roll>2.?vec3(.39,.309,.211):vec3(.31,.278,.219);
            room=mix(room,shade*broad*(vec3(.43,.44,.47)+lit*vec3(.76,.57,.34)),closed);
            pane*=1.-closed*.61;
          }
          diffuseColor.rgb=mix(diffuseColor.rgb,room*.81,glass*.84);
          totalEmissiveRadiance+=streetNight*room*glass*(.11+lit*.92);
          pane*=.43;
        }
        // Light reflected from the other side of the street, buildings at
        // knee height through the top floor, then the open evening sky.
        float row=mod(elevation,16.);
        vec3 dst=vStreet+reflect(ray,front)*(19./angle);
        float axis=row<5.5?dst.x:dst.z;
        float u=clamp((axis+${offset.toFixed(1)})/${span.toFixed(1)},.002,.998);
        float v=1.-(row+1.-clamp(dst.y/24.,.019,.981))/12.;
        vec3 across=texture2D(opposingWall,vec2(u,v)).rgb;
        across=mix(vec3(.073,.066,.059),across,smoothstep(.04,.77,dst.y));
        across*=mix(vec3(.562,.669,.76),vec3(.058,.093,.147),streetNight);
        float edge=1.-angle;
        reflected=glass*((type>6.5 ? .089 : .122)+edge*edge*edge*.572);
        diffuseColor.rgb*=1.-reflected;
        totalEmissiveRadiance+=across*reflected;
      }
      if(streetNight>0.){
        float light=dot(diffuseColor.rgb,vec3(.62,.32,.06));
        vec3 amber=vec3(1.,.51,.207)*(.103+1.91*light);
        vec3 shell=diffuseColor.rgb*vec3(1.47,1.12,.8);
        totalEmissiveRadiance+=streetNight*(pane*(amber+shell*.76)+shell*signLight);
      }
    `)
    addLimewash(shader,'.73')
  }
  return function setNight(strength){night.value=strength}
}
