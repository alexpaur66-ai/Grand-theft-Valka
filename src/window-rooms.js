import * as T from 'three'
import { patinaMap } from './facade-wear.js'

export function shopRoom(name){
  if(/KAVÁRNA|PEKAŘ|CUKR|RESTAUR|TRADIČN|ČAJOVNA|KÁVA|U TŘÍ/.test(name))return 7
  if(/KNIH|ANTIK|PAPÍR|NOVINY|GRAFIKA|STAROŽIT/.test(name))return 8
  if(/VIN|RÉVY|LÉK|U ZLATÉHO/.test(name))return 9
  if(/HOTEL|PENZION|KANCELÁŘ|POŠTA/.test(name))return 10
  return 6
}

// Six flats and five types of shop share one atlas, including their side
// walls, curtains, counters, ceiling and floors.
let atlas
export function roomAtlas(){
  if(atlas)return atlas
  const c=document.createElement('canvas')
  c.width=2048
  c.height=1024
  const p=c.getContext('2d')
  let seed=976173
  const rand=()=>(seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296
  const cloth=['#bc966f','#baaa77','#b1afab','#c59881','#d8be9f','#99a591','#826243','#9b7863','#a48568','#ccaf80','#c79e76']
  const wood=['#573528','#543129','#684332','#41271d','#a97541','#503626','#634031','#4e3022','#442a21','#60432d','#573524']
  const trim='#d8be98'
  function rect(color,x,y,w,h){
    p.fillStyle=color
    p.fillRect(x,y,w,h)
  }
  function gradient(a,b,x,y,w,h,across=false){
    const g=p.createLinearGradient(x,y,x+(across?w:0),y+(across?0:h))
    g.addColorStop(0,a)
    g.addColorStop(1,b)
    rect(g,x,y,w,h)
  }
  function ellipse(color,x,y,rx,ry){
    p.beginPath()
    p.ellipse(x,y,rx,ry,0,0,Math.PI*2)
    p.fillStyle=color
    p.fill()
  }
  function tile(index,row,fn){
    p.save()
    p.translate(index*256,row*256)
    p.beginPath()
    p.rect(0,0,256,256)
    p.clip()
    fn()
    p.restore()
  }
  function picture(x,y,w,h){
    rect('#351d1860',x-3,y+1,w+5,h+4)
    rect('#44271e',x,y,w,h)
    rect('#dda652',x+2,y+2,w-4,h-4)
    rect('#5c3a24',x+4,y+4,w-8,h-8)
    gradient('#839295','#ffe3aa',x+5,y+5,w-10,h-10)
    for(let i=0;i<16;i++){
      const n=h*(.12+rand()*.32)
      rect(i%3?'#44392e':'#625043',x+5+(w-10)*i/16,y+h-n-6,(w-10)/14,n)
    }
  }
  function shelf(x,y,w,rows,stock=false){
    const h=rows*31
    rect('#26150e75',x-5,y-8,w+10,h+14)
    rect('#704526',x-3,y-3,w+6,h+6)
    rect('#251912',x,y,w,h)
    for(let j=1;j<=rows;j++){
      const py=y+j*31
      if(stock){
        for(let px=x+2;px<x+w-13;px+=13){
          const n=9+rand()*12
          rect(['#a56f3c','#705033','#d0b694','#b07358'][j%4],px,py-n,11,n)
          rect('#f1ce84',px+2,py-n+4,7,5)
          rect('#4b3822',px+3,py-n+5,5,2)
        }
      }else{
        let px=x+2
        while(px<x+w-6){
          const size=2+5*rand(),n=14+rand()*16
          rect(['#724937','#ad7232','#603c23','#304c47','#c5a073','#81453a'][Math.floor(rand()*6)],px,py-n,size,n)
          rect('#eab55c',px,py-n+4,size,1.4)
          px+=size+.75
        }
      }
      rect('#7e5534',x,py-4,w,4)
      rect('#cca968',x,py-4,w,1.3)
      gradient('#1a0c075f','#190e0b00',x,py,w,8)
    }
  }
  function bottles(x,y,w){
    rect('#2b1a13',x,y,w,137)
    for(let j=0;j<4;j++){
      const py=y+34*j+30
      for(let xx=x+8;xx<x+w-5;xx+=13){
        const body=['#575c26','#5c281c','#3e4b2d','#693e28'][Math.floor(rand()*4)]
        rect(body,xx-5,py-19,10,19)
        rect(body,xx-2,py-27,4,10)
        rect('#d59e5f',xx-2,py-27,4,3)
        rect('#ecbf87',xx-4,py-15,8,7)
        rect('#ce593d',xx-2,py-13,4,1)
        rect('#fff3af',xx-4,py-19,1,6)
      }
      rect('#7e5534',x,py,w,4)
      rect('#cca968',x,py,w,1.5)
    }
  }
  function cafeWall(side){
    if(side){
      for(const x of [18,96,174])picture(x,53,64,76)
      for(let x=14;x<250;x+=36){
        gradient('#935645','#53261f',x,152,34,72,true)
        ellipse('#d1945e',x+17,185,2,2)
      }
      rect('#573021',5,202,246,39)
      return
    }
    rect('#69402b',67,51,122,105)
    rect('#dfae5a',70,54,116,99)
    rect('#283a32',73,57,110,93)
    p.font='bold 17px Georgia, serif'
    p.textAlign='center'
    p.fillStyle='#ffeed6'
    p.fillText('KÁVA',128,80)
    for(let i=0;i<4;i++){
      rect('#f1e4b6',82,91+14*i,35+rand()*19,2)
      rect('#f1e4b6',156,91+14*i,14,2)
    }
    for(const x of [15,195])for(let i=0;i<4;i++){
      rect('#6b3020',x,81+22*i,46,5)
      for(const dx of [0,14,28]){
        const py=72+i*22
        rect('#ece1c7',x+dx+2,py,11,9)
        ellipse('#f7dea4',x+dx+13,py+4,3,3)
      }
    }
  }
  function reception(){
    rect('#69452b',17,79,222,81)
    for(let i=0;i<9;i++)for(let j=0;j<3;j++){
      const x=22+24*i,y=83+j*25
      rect('#2f1e19',x,y,21,21)
      if(rand()>.36){
        rect('#f6cb94',x+2,y+7,17,14)
        rect('#b87f48',x+2,y+8,17,1)
      }
      ellipse('#c39356',x+11,y+2,2,2)
    }
    ellipse('#433322',128,49,26,26)
    ellipse('#ecd5a2',128,49,23,23)
    rect('#69452b',128,48,13,2)
    rect('#69452b',127,33,2,16)
  }
  // Another transparent layer inside the shop moves against its back
  // wall as you pass the shop's paired door leaves.
  function counter(cafe){
    gradient('#5e3522','#261811',14,127,228,129)
    for(let x=22;x<238;x+=54){
      rect('#c68f52',x,151,47,94)
      rect('#3a231b',x+1,153,45,91)
      gradient('#74482f','#492416',x+4,156,39,85,true)
      ellipse('#d99851',x+23,166,3,3)
    }
    rect('#bb7c4c',10,122,236,14)
    rect('#dfac68',11,124,234,3)
    if(cafe){
      gradient('#9a6836','#d7bb85',51,47,46,74,true)
      ellipse('#cd9c51',74,47,23,11)
      rect('#53291b',50,48,48,4)
      rect('#482915',72,29,4,10)
      rect('#ce8f55',97,73,23,6)
      rect('#d4b668',111,76,6,12)
      for(const x of [108,134,160,186]){
        rect('#ebdfc8',x,104,17,17)
        ellipse('#eeddbb',x+19,110,4,5)
        rect('#68402b',x+1,104,15,3)
      }
    }else{
      gradient('#564539','#26221e',51,87,56,35)
      rect('#4a3426',58,65,41,20)
      rect('#d9aa6a',58,66,41,4)
      rect('#f8dfab',63,72,31,9)
      rect('#d5b474',51,118,56,4)
      for(let k=0;k<6;k++)for(let j=0;j<3;j++)ellipse('#c4a878',60+k*8,93+7*j,2.1,2.7)
      for(let k=0;k<4;k++){
        rect(k%2?'#b55135':'#c7944e',144+15*k,103,14,19)
        rect('#f8dc85',145+15*k,107,12,4)
      }
    }
  }
  function wall(i,side){
    const shop=i>=6,timber=wood[i]
    rect(cloth[i],0,0,256,256)
    if(i%2!==0){
      for(let x=0;x<256;x+=12){
        rect('#50241022',x,18,3,200)
        for(let y=22;y<216;y+=21)ellipse('#58261132',x+8,y,1.8,4)
      }
    }
    const skirting=shop?92:69
    gradient(timber,'#2f1e1a',0,256-skirting,256,skirting)
    for(let x=0;x<256;x+=31){
      rect('#0003',x,256-skirting,1.5,skirting)
      rect('#ffd9ac29',x+1.5,256-skirting,1.5,skirting)
    }
    rect('#382519',0,254-skirting,256,5)
    rect('#efcca3',0,254-skirting,256,1)
    rect(trim,0,0,256,14)
    rect('#835d39',0,9,256,2)
    rect('#835d39',0,16,256,2)
    if(side){
      if(i===7)cafeWall(true)
      else if(i===9)bottles(10,65,236)
      else if(i===10)picture(49,62,151,88)
      else if(shop)shelf(7,51,242,5,i===6)
      else{
        const x=i%2?109:50
        rect('#3a271b72',x-2,52,84,206)
        rect(trim,x,52,78,204)
        rect(timber,x+6,58,66,198)
        for(let r=0;r<3;r++) {
          rect('#20141084',x+12,69+r*56,54,49)
          rect(timber,x+16,73+r*56,46,41)
        }
        ellipse('#f0b05d',x+63,168,4,4)
        picture(x>70?26:157,83,56,74)
      }
    }else if(shop){
      if(i===7)cafeWall(false)
      else if(i===9)bottles(12,61,232)
      else if(i===10)reception()
      else{
        shelf(5,63,76,5,i===6)
        shelf(175,63,76,5,i===6)
        picture(90,67,76,80)
      }
      rect(timber,21,188,214,11)
      rect('#e8b365',21,189,214,2)
    }else if(i%3===0){
      shelf(28,66,102,6)
      picture(145,76,86,67)
      rect(timber,147,178,86,79)
      for(let j=0;j<3;j++){
        rect('#ab7040',150,184+j*23,80,19)
        ellipse('#edce7f',192,193+j*23,2,2)
      }
    }else{
      picture(65,49,126,76)
      rect(timber,12,168,231,55)
      for(let x=30;x<233;x+=65){
        ellipse('#713025',x+24,174,34,29)
        rect('#713025',x-10,174,68,31)
        rect('#ac7656',x+1,158,46,32)
      }
      rect('#462418',73,203,111,10)
      rect('#583821',120,213,13,39)
    }
    gradient('#1a0f0b93','#1a0f0b00',0,0,256,53)
    gradient('#1a1110aa','#1a111000',0,0,44,256,true)
    gradient('#1a111000','#1a1110aa',212,0,44,256,true)
  }
  function curtain(style){
    if(style===4||style>5)return
    if(style===5){
      const h=112
      rect('#d9ae73',0,0,256,h)
      for(let i=0;i<h;i+=12){
        gradient('#fff4d752','#39241e81',0,i,256,11)
        rect('#3b2822',0,i+10,256,2)
      }
      rect('#3e2c29',0,h,256,5)
      rect('#a58254',212,0,2,151)
      ellipse('#c8a576',213,154,4,5)
      return
    }
    const veil=['#fbead7ce','#d7ba8de7','#f7efdfbe','#d5d9d4c9'][style]
    const fraction=[.34,.42,.48,.28][style]
    for(const dir of [-1,1]){
      p.save()
      p.translate(dir<0?256:0,0)
      p.scale(dir,1)
      const reach=256*fraction+(dir<0?14:0)
      const tie=style===2?reach:reach*.315
      for(let i=0;i<11;i++){
        const a=i/11,b=(i+1)/11
        p.beginPath()
        p.moveTo(reach*a,0)
        p.lineTo(reach*b,0)
        p.bezierCurveTo(reach*b,120,tie*b,141,(tie+21)*b,254)
        p.lineTo((tie+21)*a,254)
        p.bezierCurveTo(tie*a,141,reach*a,120,reach*a,0)
        p.closePath()
        p.fillStyle=i%2?veil:'#948077c0'
        p.fill()
        p.lineWidth=1.25
        p.strokeStyle='#fff9eb77'
        p.stroke()
      }
      if(style!==2){
        rect('#876845',0,171,tie+3,6)
        rect('#d7ba7b',0,172,tie+3,1)
      }
      p.restore()
    }
    rect(veil,0,0,256,21)
    for(let x=4;x<256;x+=9)ellipse(veil,x,21,5,6)
  }
  for(let i=0;i<8;i++){
    tile(i,0,()=>wall(i,false))
    tile(i,1,()=>wall(i,true))
    tile(i,2,()=>curtain(i))
  }
  for(let i=8;i<11;i++)for(const side of [0,1]){
    tile(2+(i-8)*2+side,3,()=>wall(i,side))
  }
  tile(6,2,()=>counter(false))
  tile(7,2,()=>counter(true))
  tile(0,3,()=>{
    rect('#d4be9e',0,0,256,256)
    for(const d of [6,14]){
      p.strokeStyle='#947458'
      p.lineWidth=d===6?4:2
      p.strokeRect(d,d,256-2*d,256-2*d)
    }
    for(const r of [43,38,33,21,14,9,6]){
      ellipse(r%2?'#b68c67':'#e5d6bd',128,128,r,r)
    }
    gradient('#36231197','#36231100',0,0,256,40)
    gradient('#36231100','#36231197',0,216,256,40)
  })
  tile(1,3,()=>{
    rect('#684229',0,0,256,256)
    for(let x=0;x<256;x+=18){
      for(let y=0;y<256;y+=48){
        rect(rand()>.5?'#533627':'#825437',x,y,17,47)
      }
    }
  })
  const map=new T.CanvasTexture(c)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  atlas=map
  return map
}

// A shared lookup keeps the shop numbers, counter position and atlas
// layout identical in the close tram-street and outer district shaders.
export const roomProjection=`
  uniform sampler2D roomSet;
  vec4 roomTile(float index,float row,vec2 coords){
    if(index>7.5){
      index=2.+2.*(index-8.)+row;
      row=3.;
    }
    vec2 inset=clamp(coords,.0,1.)*.978+.011;
    return texture2D(roomSet,(vec2(index,3.-row)+inset)*vec2(.125,.25));
  }
  vec2 roomExit(vec2 local,vec2 slope,vec2 extent){
    vec2 dir=mix(min(slope,vec2(-.0001)),max(slope,vec2(.0001)),step(vec2(0.),slope));
    return (sign(dir)*extent-local)/dir;
  }
  vec4 counterAt(float id,vec2 local,vec2 slope){
    vec2 shelf=.5+(local+slope*2.42+vec2(0.,.92))/vec2(2.963,1.943);
    vec4 desk=roomTile(id==7.?7.:6.,2.,shelf);
    desk.a*=step(max(abs(shelf.x-.5),abs(shelf.y-.5)),.5);
    return desk;
  }
`

// Each window is one quad. Trace a ray through the depth of the plaster,
// a separate curtain plane, and a box representing the room behind it.
// Directions use metres in the local coordinates of the window opening.
function roomMaterial(night,opposite){
  return new T.ShaderMaterial({
    fog:true,
    uniforms:{
      ...T.UniformsUtils.clone(T.UniformsLib.fog),night,opposite,
      roomSet:{value:roomAtlas()},grain:{value:patinaMap()}
    },
    vertexShader:`
      attribute vec4 room;
      varying vec4 style;
      varying vec3 point;
      varying vec2 st;
      #include <fog_pars_vertex>
      void main(){
        st=uv;
        point=position;
        style=room;
        vec4 mvPosition=modelViewMatrix*vec4(position,1.);
        gl_Position=projectionMatrix*mvPosition;
        #include <fog_vertex>
      }`,
    fragmentShader:`
      uniform sampler2D opposite,grain;
      uniform float night;
      varying vec3 point;
      varying vec4 style;
      varying vec2 st;
      #include <fog_pars_fragment>
      ${roomProjection}
      void main(){
        vec3 ray=normalize(point-cameraPosition);
        float side=sign(point.x);
        float face=max(.012,side*ray.x);
        vec2 slope=ray.zy*vec2(side,1.)/face;
        vec2 extent=style.xy*.5;
        float id=floor(style.z);
        float shop=step(5.5,id);
        float seed=mix(fract(style.z),.5,shop);
        float glow=style.w;
        vec2 p=(st-.5)*style.xy;
        // The shop's two door leaves look into the same room.
        float depth=mix(3.88+seed,4.7,shop);
        vec2 halfRoom=vec2(mix(1.68+.46*seed,2.54,shop),1.58+.33*shop);
        vec2 local=p+vec2(shop*(fract(style.z)-.5)*1.62,halfRoom.y-.42-.24*shop-extent.y);
        vec2 exitDistance=roomExit(local,slope,halfRoom);
        float hit=min(depth,min(exitDistance.x,exitDistance.y));
        vec2 wall=local+hit*slope;
        vec2 ip=wall/halfRoom*.5+.5;
        vec3 paint;
        if(hit==depth)paint=roomTile(id,0.,ip).rgb;
        else if(hit==exitDistance.x)paint=roomTile(id,1.,vec2(hit/depth,ip.y)).rgb;
        else paint=roomTile(step(slope.y,0.),3.,vec2(ip.x,hit/depth)).rgb;
        float lit=smoothstep(.03,.94,glow)*(.11+.86*night);
        float litRoom=lit+.182*shop;
        vec3 base=mix(vec3(.16,.18,.208),vec3(.023,.037,.06),night);
        vec3 color=paint*(base+vec3(2.13,1.34,.72)*litRoom);
        // Warm pendant under a dark shade in occupied rooms.
        vec2 bulb=local+depth*.46*slope-vec2(seed-.5,halfRoom.y-1.024);
        float r=length(bulb);
        float front=step(depth*.46,hit);
        color+=vec3(1.,.55,.18)*litRoom*front*exp(-r*3.23);
        if(front>.5){
          if(abs(bulb.x)<.016 && bulb.y>.0)color=vec3(.021);
          if(r<.113)color=vec3(.11)+litRoom*vec3(3.6,2.8,1.6);
          if(bulb.y>0. && bulb.y<.193 && abs(bulb.x)<.317-.92*bulb.y){
            color=vec3(.11,.076,.056)+litRoom*vec3(.46,.22,.06);
          }
        }
        if(shop>.5 && hit>2.42){
          vec4 desk=counterAt(id,local,slope);
          vec3 lacquer=desk.rgb*(base+litRoom*vec3(2.11,1.39,.76));
          color=mix(color,lacquer,desk.a);
        }
        if(shop<.5){
          vec2 clothUV=.5+(p+.268*slope)/style.xy;
          vec4 curtain=roomTile(id,2.,clothUV);
          vec3 cloth=curtain.rgb*(base*.79+litRoom*vec3(1.08,.64,.29));
          color=mix(color,cloth,curtain.a);
        }
        vec2 reveal=extent-abs(p+slope*mix(.127,.045,shop));
        float edge=min(reveal.x,reveal.y);
        vec3 recess=mix(vec3(.09,.065,.044),vec3(.025,.018,.016),night);
        color=mix(recess,color,smoothstep(-.012,.052,edge));
        if(shop<.5){
          vec2 across=point.zy+ray.zy*(16.8/face);
          vec2 uv=vec2(fract((across.x+65.)/130.),step(0.,point.x)*.5+clamp(across.y/40.,.004,.496));
          vec3 reflection=texture2D(opposite,uv).rgb;
          reflection=mix(reflection,vec3(.55,.729,.88),smoothstep(14.,21.,across.y));
          reflection=mix(vec3(.043,.046,.054),reflection,smoothstep(.17,.61,across.y));
          reflection*=mix(vec3(.46,.59,.78),vec3(.091,.146,.204),night*night);
          float angle=1.-face;
          float film=.123+.372*angle*angle*angle;
          vec2 patina=texture2D(grain,point.zy*.53).br;
          color=mix(color,reflection,film);
          color+=vec3(.011,.013,.017)*patina.x*(.72+patina.y);
        }
        gl_FragColor=vec4(color,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        #include <fog_fragment>
      }`
  })
}

export function windowRooms(group,night,opposite){
  const sections=new Map()
  function pane(matrix,x,y,w,h,sample,light,shop){
    const p=new T.Vector3(x,y,0).applyMatrix4(matrix)
    const id=(p.x<0?'W':'E')+Math.floor((p.z+65)/44)
    if(!sections.has(id))sections.set(id,{pos:[],uv:[],room:[],index:[]})
    const {pos,uv,room,index}=sections.get(id)
    const n=pos.length/3
    const style=shop?shopRoom(shop):Math.floor(sample*271)%6
    const variant=style+(shop?(x+w*.5<0 ? .25 : .75):sample*.97)
    const lit=shop ? .82 : light ? .48+sample*.45 : sample<.21 ? .39+sample*2.35 : 0
    for(const [u,v] of [[0,0],[1,0],[1,1],[0,1]]){
      p.set(x+w*u,y+h*v,.006).applyMatrix4(matrix).toArray(pos,pos.length)
      uv.push(u,v)
      room.push(w,h,variant,lit)
    }
    index.push(n,n+1,n+2,n,n+2,n+3)
  }
  function finish(){
    const material=roomMaterial(night,opposite)
    for(const [section,{pos,uv,room,index}] of sections){
      const g=new T.BufferGeometry()
      g.setAttribute('position',new T.Float32BufferAttribute(pos,3))
      g.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
      g.setAttribute('room',new T.Float32BufferAttribute(room,4))
      g.setIndex(index)
      const mesh=new T.Mesh(g,material)
      mesh.name='Karmelitská · inhabited windows '+section
      group.add(mesh)
    }
    sections.clear()
  }
  return {pane,finish}
}
