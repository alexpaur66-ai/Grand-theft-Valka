import * as T from 'three'
import { Batch, patinaMap } from './landscape.js'

const { PI, sin, cos } = Math
const tau=2*PI
const cream=0xf2e5cf, plaster=0xcdb492, stone=0x9c826a, shade=0x68584b
const lead=0x242f30, gilt=0xe7b34d, verdigris=0x50897e, rib=0x2a5a51

// The clock, rose, louvres and leaded lancets share one small sheet. Its
// quadrants have room for the wide borders to minify cleanly at street level.
let traceryMap
function tracery() {
  if(traceryMap)return traceryMap
  const c=document.createElement('canvas')
  c.width=c.height=768
  const p=c.getContext('2d')
  p.scale(.75,.75)
  const circle=(r,color,x=0,y=0)=>{
    p.fillStyle=color
    p.beginPath()
    p.arc(x,y,r,0,tau)
    p.fill()
  }
  const radial=(inner,outer)=>{
    const g=p.createRadialGradient(0,0,1,0,0,248)
    g.addColorStop(0,inner)
    g.addColorStop(1,outer)
    return g
  }
  const spokes=(count,draw)=>{
    p.save()
    for(let i=0;i<count;i++) {
      draw(i)
      p.rotate(tau/count)
    }
    p.restore()
  }

  p.save()
  p.translate(256,256)
  circle(245,'#553e29')
  circle(234,'#e1aa48')
  circle(228,radial('#324b53','#121519'))
  circle(218,'#edd793')
  circle(214,radial('#3d515c','#111d25'))
  circle(146,'#d4913e')
  circle(142,radial('#223b48','#131a22'))
  p.fillStyle='#ffdc8c'
  spokes(60,i=>p.fillRect(-2,-212,4,i%5 ? 7 : 12))
  p.font='bold 44px serif'
  p.textBaseline='middle'
  p.textAlign='center'
  const numerals=['XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI']
  spokes(12,i=>p.fillText(numerals[i],0,-169,67))
  spokes(24,i=>{
    p.strokeStyle='#9b6c35'
    p.lineWidth=2
    p.beginPath()
    p.moveTo(0,-29)
    p.quadraticCurveTo(i%2?-26:26,-91,0,-133)
    p.stroke()
  })
  for(const [angle,r] of [[-PI/3,119],[PI/3,196]]) {
    p.save()
    p.rotate(angle)
    p.shadowColor='#080a09'
    p.shadowBlur=9
    p.fillStyle='#ffdc75'
    p.fillRect(-7,-r+18,14,r+47)
    p.beginPath()
    p.moveTo(0,-r)
    p.lineTo(-16,-r+36)
    p.lineTo(16,-r+36)
    p.fill()
    circle(16,'#f8c23e',0,57)
    circle(9,'#292925',0,57)
    p.restore()
  }
  circle(24,'#f2c168')
  circle(12,'#745028')
  p.restore()

  p.save()
  p.translate(256,768)
  circle(243,'#6d5943')
  circle(234,'#f1deb5')
  circle(222,'#392c2b')
  circle(208,'#99754a')
  circle(201,radial('#3a5b74','#18292d'))
  spokes(12,i=>{
    const tint=i%2?'#9c674b':'#536b74'
    circle(42,'#c8af7c',0,-158)
    circle(34,'#242f39',0,-158)
    circle(27,tint,0,-158)
    circle(18,'#d6a858',0,-158)
    p.fillStyle='#dfc898'
    p.fillRect(-5,-123,10,89)
    p.rotate(PI/12)
    circle(18,'#edcd90',0,-97)
    circle(11,'#664c46',0,-97)
    p.rotate(-PI/12)
  })
  circle(53,'#cdb486')
  circle(35,'#253336')
  circle(22,'#bb895c')
  p.restore()

  // Tall masonry surround and tapered stone voussoirs, the bell openings
  // have shutters. The drum's lancets use small diamond panes.
  for(let i=0;i<2;i++) {
    p.save()
    p.translate(512,i*512)
    const arch=(w,y,color)=>{
      p.fillStyle=color
      p.beginPath()
      p.moveTo(256-w,501)
      p.lineTo(256-w,108)
      p.ellipse(256,108,w,y,0,PI,tau)
      p.lineTo(256+w,501)
      p.fill()
    }
    arch(244,99,'#846949')
    arch(236,96,'#eedfc4')
    arch(216,86,'#ab8c69')
    arch(207,83,'#d3b792')
    arch(192,77,'#443933')
    arch(176,70,'#181e22')
    p.clip()
    if(i===0) {
      for(let j=0;j<20;j++) {
        const y=49+j*23
        p.fillStyle='#312b29'
        p.fillRect(73,y,365,19)
        p.fillStyle='#55453a'
        p.fillRect(73,y+1,365,5)
        p.fillStyle='#15191b'
        p.fillRect(73,y+18,365,5)
      }
      p.fillStyle='#66513c'
      p.fillRect(244,30,24,487)
    } else {
      const g=p.createLinearGradient(0,35,0,502)
      g.addColorStop(0,'#1c2929')
      g.addColorStop(.52,'#506066')
      g.addColorStop(1,'#293336')
      p.fillStyle=g
      p.fillRect(60,40,384,461)
      p.lineWidth=6
      p.strokeStyle='#20272a'
      p.beginPath()
      for(let j=-4;j<19;j++) {
        p.moveTo(60,j*36)
        p.lineTo(452,j*36-132)
        p.moveTo(60,j*36)
        p.lineTo(452,j*36+132)
      }
      p.stroke()
      p.fillStyle='#211f20'
      p.fillRect(244,30,24,487)
      for(let j=0;j<4;j++)p.fillRect(70,110+j*108,366,9)
    }
    p.restore()
  }
  const tex=new T.CanvasTexture(c)
  tex.colorSpace=T.SRGBColorSpace
  tex.anisotropy=4
  traceryMap=tex
  return tex
}

// Both sides of the river use the same local stonework. The atlas and
// shader program are shared while each skyline keeps its own culling bounds.
export function churchPanels(group,name,twilight) {
  const fine=new Batch()
  function panel(tile,u,y,v,w,h,yaw=0) {
    const geo=tile<2 ? new T.CircleGeometry(.5,32) : new T.PlaneGeometry()
    const uv=geo.attributes.uv
    for(let i=0;i<uv.count;i++){
      uv.setXY(i,(uv.getX(i)+(tile>=2?1:0))*.5,(uv.getY(i)+(tile%2?0:1))*.5)
    }
    fine.add(geo,0xffffff,u,y,v,w,h,1,yaw)
  }
  const trim=new T.MeshLambertMaterial({
    map:tracery(),alphaTest:.41,alphaToCoverage:true,
    polygonOffset:true,polygonOffsetFactor:-.6,polygonOffsetUnits:-2
  })
  trim.onBeforeCompile=shader=>{
    shader.uniforms.twilight=twilight
    shader.fragmentShader='uniform float twilight;\n'+shader.fragmentShader.replace(
      '#include <emissivemap_fragment>',`
        float lamp=step(vMapUv.x,.5)*step(.5,vMapUv.y);
        float glass=step(.5,vMapUv.x)*step(vMapUv.y,.5);
        totalEmissiveRadiance=diffuseColor.rgb*(vec3(.173,.15,.13)+
          twilight*vec3(1.08,.507,.212)*(1.+2.73*lamp+2.4*glass));
      `)
  }
  function build() {
    return fine.build(group,name,trim,false)
  }
  return {panel,build}
}

function churchFinish(twilight) {
  const mat=new T.MeshLambertMaterial({vertexColors:true})
  mat.onBeforeCompile=shader=>{
    shader.uniforms.patina={value:patinaMap()}
    shader.uniforms.twilight=twilight
    shader.vertexShader='varying vec3 churchPosition; varying vec3 fix;\n'+shader.vertexShader.replace(
      '#include <begin_vertex>', `#include <begin_vertex>
      churchPosition=position;
      fix=vec3(dot(position.xz,vec2(1.,.79)),abs(normal.y)>.9?position.z:position.y, abs(normal.y));`)
    shader.fragmentShader='varying vec3 churchPosition; varying vec3 fix; uniform float twilight; uniform sampler2D patina;\n'+shader.fragmentShader.replace(
      '#include <opaque_fragment>',`
        vec3 weather=texture2D(patina,fix.xy*.131).rgb-.5;
        float age=dot(weather,vec3(.39,.26,.17));
        float y=churchPosition.y;
        float dx=churchPosition.x+1.;
        float flood=smoothstep(7.,20.,y)*(1.-smoothstep(36.,49.,y));
        float wash=.49+.51*pow(abs(sin(.44*dx+.15)),3.);
        vec3 c=diffuseColor.rgb;
        if(c.g>c.r*1.35) {
          // Lapped copper sheets carry both darker runs and blue-green bloom.
          float joint=abs(fract(y*1.86)-.5);
          float seam=smoothstep(.011,.026+fwidth(y),joint);
          outgoingLight*=.77+.23*seam;
          outgoingLight+=vec3(.007,.032,.029)*(.83+weather.r)*(1.-twilight*.46);
          age*=1.24;
        } else if(c.r>.62 && c.b<.19) {
          outgoingLight+=vec3(.32,.147,.025)*(.7+.6*twilight);
        } else if(fix.z<.26) {
          float lintel=20.;
          if(abs(dx)<4.4) {
            lintel=y<15.9?15.9:y<26.9?26.9:y<36.93?36.93:41.35;
          } else if(y>=17.8)lintel=y<20.?20.:30.23;
          outgoingLight*=.65+.35*smoothstep(-.1,1.28,abs(lintel-y));
        }
        outgoingLight+=twilight*c*flood*wash*vec3(1.05,.605,.281);
        outgoingLight*=.97+age;
        #include <opaque_fragment>`)
  }
  return mat
}

// The tram street looks north at an ochre Baroque belfry and green copper
// drum. Keep the centre of the gilded dial aligned with the album target.
export function buildSkyline(scene) {
  const body=new Batch()
  const group=new T.Group()
  group.name='Prague skyline'
  scene.add(group)
  const twilight={value:0}
  const {panel,build}=churchPanels(group,'Belfry · clock and glazing',twilight)
  const x=-1,z=-112,cx=8.1,cz=-124
  const lathe=(tint,u,v,profile,segments=32,from=0,arc=tau)=>{
    const curve=profile.map(([r,y])=>new T.Vector2(r,y))
    body.add(new T.LatheGeometry(curve,segments,from,arc),tint,u,0,v)
  }
  const cube=(...a)=>body.box(...a)
  const bead=new T.IcosahedronGeometry(1)
  const globe=(tint,u,y,v,r,h=r)=>body.add(bead,tint,u,y,v,r,h,r)
  const column=(tint,u,y,v,r,h,taper=1,n=8)=>body.rod([u,y-h/2,v],[u,y+h/2,v],r,tint,taper,n)
  const casing=new T.CylinderGeometry(1,1,1,24)
  const soffit=new T.CircleGeometry(1,32)
  function underside(u,v,h,r,c) {
    body.add(soffit,c,u,h,v,r,r,1,0,PI/2)
  }
  function medallion(tile,height,radius,depth,yaw=0) {
    body.add(casing,stone,x+sin(yaw)*depth,height,z+cos(yaw)*depth,
      radius,.275,radius,yaw,PI/2)
    panel(tile,x+sin(yaw)*(depth+.232),height,z+cos(yaw)*(depth+.232),
      radius*2.08,radius*2.08,yaw)
  }
  function finial(u,y,v,scale=1) {
    column(gilt,u,y+1.54*scale,v,.087*scale,3.38*scale,.72,6)
    globe(gilt,u,y+.407*scale,v,.416*scale,.521*scale)
    cube(gilt,u,y+2.17*scale,v,1.42*scale,.178*scale,.131*scale)
  }

  // Set-back belfry. The portal hides the lower eight metres from street level.
  for (const [a,b,w] of [[0,27,8.6],[27,37,6.35]]) {
    cube(plaster,x,(a+b)/2,z,w,b-a,w)
    const ground=a || 16
    for(const yaw of [0,PI/2,-PI/2]){
      const face=(u,v=w*.5)=>[x+cos(yaw)*u+sin(yaw)*v,z-sin(yaw)*u+cos(yaw)*v]
      const [wx,wz]=face(0,w*.5+.121)
      panel(2,wx,(ground+b)*.5,wz,w*.464,b-ground-2.67,yaw)
      for(const s of [-1,1]){
        for(const offset of [.409,1.115]){
          const [u,v]=face(s*(w*.5-offset))
          cube(cream,u,(ground+b)*.5,v,.462,b-ground,.55,yaw)
          for(const [y,c,h] of [[ground+.87,stone,.372],[b-1.11,stone,.19],[b-.821,cream,.397]]){
            cube(c,u,y,v,.686,h,.897,yaw)
          }
        }
      }
      cube(cream,wx,ground+1.44,wz,w*.52,.31,.567,yaw)
      cube(cream,wx,b-1.42,wz,.39,.598,.553,yaw)
    }
    for (const [dy,extra,c] of [[-.67,.33,shade],[-.44,.7,cream],[-.19,.96,stone],[.064,1.22,cream],[.37,.43,plaster],[.781,.65,cream]])
      cube(c,x,b+dy,z,w+extra,.266,w+extra)
  }
  const face=z+4.3
  for(const side of [-1,1]) {
    for(const offset of [2.91,3.97]) {
      const u=x+side*offset
      cube(cream,u,10.72,face,.463,10.54,.56)
      for(let j=0;j<10;j++)cube(stone,u,7.44+j*.84,face+.246,.512,.073,.174)
      cube(stone,u,15.31,face+.14,.77,.71,.64)
      cube(cream,u,15.81,face+.22,.89,.26,.92)
    }
  }
  for(const [y,w,h,col] of [[8.9,8.95,.31,stone],[9.24,9.33,.27,cream],
    [15.79,9.05,.48,stone],[16.16,9.65,.32,cream],[16.48,9.13,.18,stone]]) {
    cube(col,x,y,face,w,h,.86)
  }
  medallion(1,12.5,2.38,4.441)
  // A projecting cornice with dentils. A narrow, dark recess behind it
  // gives the balcony a readable edge even outside the shadow map.
  for(const height of [16.619,26.045,36.025]){
    const radius=height>30?3.194:4.346
    for(const a of [0,PI/2,-PI/2]){
      const u=x+radius*sin(a),v=z+radius*cos(a)
      cube(shade,u,height,v,2*radius,.226,.237,a)
      for(let j=-8;j<=8;j++){
        const d=j*radius*.114
        cube(cream,u+d*cos(a),height,v-d*sin(a),.199,.226,.392,a)
      }
    }
  }
  for(const side of [-1,1])for(const axis of [0,1]) {
    const u=axis?4.557*side:0, v=axis?0:4.557*side
    for(let j=-8;j<=8;j++) {
      const xx=x+u+(axis?0:j*.538), zz=z+v+(axis?j*.538:0)
      cube(stone,xx,27.56,zz,.215,.96,.214)
    }
    cube(cream,x+u,28.17,z+v,9.45,.249,.46,axis*PI/2)
    if(axis) for(const q of [-1,1])globe(stone,x+4.528*side,28.626,z+q*4.528,.29,.409)
  }

  cube(plaster,x,39.12,z,5.85,4.41,5.85)
  for(const yaw of [0,PI/2,-PI/2]){
    medallion(0,39.317,1.775,3.063,yaw)
    for(const s of [-1,1]){
      const u=x+2.659*s*cos(yaw)+sin(yaw)*2.886
      const v=z+2.886*cos(yaw)-sin(yaw)*2.659*s
      cube(cream,u,39.2,v,.458,3.616,.436,yaw)
      globe(gilt,u,41.594,v,.27,.374)
    }
  }
  cube(cream,x,41.029,z,6.43,.25,6.43)
  cube(rib,x,41.257,z,6.93,.26,6.93)
  const crown=[[3.48,41.36],[3.17,41.97],[2.637,43.159],[2.43,43.961],[2.56,44.536],
    [2.227,45.297],[1.389,45.982],[.794,46.733],[.687,47.908],[.249,48.387],[0,48.68]]
  lathe(verdigris,x,z,crown,24)
  for(let i=0;i<8;i++){
    const a=PI/8+i*PI/4
    lathe(rib,x,z,crown.map(([r,h])=>[r+.041,h+.045]),1,a-.028,.056)
  }
  underside(x,z,41.357,3.478,rib)
  // Scrolled copper hoods and gilded clock finials follow the roof profile.
  for(const a of [0,PI/2,-PI/2]) {
    const u=x+2.776*sin(a),v=z+2.776*cos(a)
    body.add(casing,rib,u,43.04,v,.663,.947,.663,a,PI/2)
    body.add(casing,lead,u+.518*sin(a),43.04,v+.518*cos(a),.475,.115,.475,a,PI/2)
    globe(gilt,u+.26*sin(a),43.775,v+.26*cos(a),.144,.202)
  }
  column(gilt,x,46.94,z,.819,.146)
  column(lead,x,47.291,z,.727,.652)
  column(verdigris,x,47.75,z,1.076,.466,.42)
  finial(x,48.295,z,.872)

  // A low transept closes the space behind the gallery. The ribs on the drum
  // and the paired lancets follow the real radial normals around the building.
  cube(plaster,cx,9.73,cz,17.18,19.46,22.706)
  for(let j=0;j<4;j++){
    panel(3,cx-6.3+4.2*j,13.16,cz+11.483,2.733,8.31)
    cube(cream,cx-8.28+4.2*j,13,cz+11.386,.52,10.9,.414)
  }
  for(const [y,h,r,c] of [[17.669,.37,9.417,stone],[17.998,.33,9.81,cream],[18.315,.266,9.71,shade]])
    cube(c,cx,y,cz,r*2,h,22.977)
  column(plaster,cx,15,cz,8.67,30,1,32)
  for(let i=0;i<16;i++){
    const a=i*PI/8, b=a+PI/16
    const u=cx+sin(a)*8.588,v=cz+cos(a)*8.588
    column(cream,u,24.31,v,.352,10.53,1,6)
    column(stone,u,28.966,v,.532,.546,1.12,6)
    column(cream,u,20.003,v,.491,.384,1,6)
    panel(3,cx+sin(b)*8.814,24.531,cz+cos(b)*8.814,2.415,8.126,b)
  }
  for(const [y,r,h,c] of [[18.612,9.247,.323,rib],[19.027,9.178,.611,cream],[19.459,8.935,.25,stone],
    [29.393,8.85,.339,cream],[29.823,9.08,.528,stone],[30.193,9.276,.274,cream],[30.588,9.502,.431,rib]]) {
    column(c,cx,y,cz,r,h,1,32)
  }
  const dome=[[9.597,30.71],[8.712,31.272],[8.35,32.459],[7.54,34.121],[6.276,35.988],
    [4.703,37.14],[2.807,37.988],[1.955,38.191],[0,38.24]]
  underside(cx,cz,29.223,8.85,shade)
  underside(cx,cz,29.565,9.08,stone)
  underside(cx,cz,30.058,9.276,shade)
  underside(cx,cz,30.361,9.502,rib)
  underside(cx,cz,30.723,9.594,rib)
  lathe(verdigris,cx,cz,dome)
  for(let i=0;i<16;i++){
    const a=i*PI/8
    lathe(rib,cx,cz,dome.map(([r,h])=>[r+.087,h+.056]),1,a-.016,.032)
  }
  for(const [y,r,h,c] of [[38.279,2.26,.264,rib],[38.567,2.086,.309,cream],
    [39.78,1.76,2.294,plaster],[40.926,2.078,.269,cream],[41.18,2.198,.221,rib]]){
    column(c,cx,y,cz,r,h,1,16)
  }
  for(let i=0;i<8;i++) {
    const a=i*PI/4
    panel(2,cx+1.872*sin(a),39.825,cz+1.872*cos(a),.89,2.042,a)
  }
  underside(cx,cz,38.159,2.214,rib)
  underside(cx,cz,40.804,2.078,stone)
  underside(cx,cz,41.079,2.201,rib)
  lathe(verdigris,cx,cz,[[2.259,41.26],[1.79,41.732],[1.454,42.376],[.612,42.967],[0,43.956]],16)
  finial(cx,43.403,cz,.895)

  body.build(group,'Belfry · stone and copper',churchFinish(twilight),false)
  build()
  return strength=>{
    twilight.value=strength
  }
}
