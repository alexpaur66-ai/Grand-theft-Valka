import * as T from 'three'
import { landscapeTexture, patinaMap, randomLandscape } from '../landscape.js'
import { screen } from './layout.js'

// A printed leader for the walk-up. Once the gate opens the entire image
// is the player's photograph, including on wide and portrait displays.
function titleCard(p) {
  const rand=randomLandscape(567725)
  const ink='#102733',gold='#e6b874',cream='#fff0c8'
  function rect(color,x,y,w,h) {
    p.fillStyle=color
    p.fillRect(x,y,w,h)
  }
  function tower(x,y,r) {
    rect(ink,x-r/2,y,r,369-y)
    p.fillStyle=ink
    p.beginPath()
    p.moveTo(x-r*.68,y)
    p.lineTo(x,y-r*1.91)
    p.lineTo(x+r*.68,y)
    p.fill()
    for(const s of [-1,1]) {
      const px=x+s*r*.433
      rect(ink,px-r*.11,y-r*.238,r*.22,r*.42)
      p.beginPath()
      p.moveTo(px-r*.144,y-r*.201)
      p.lineTo(px,y-r*.873)
      p.lineTo(px+r*.144,y-r*.201)
      p.fill()
      rect(gold,x+s*r*.193-1,y+r*.247,2,r*.46)
    }
    rect(gold,x-.8,y-r*2.091,1.6,r*.212)
  }
  rect(ink,0,0,960,540)
  const twilight=p.createLinearGradient(0,40,0,454)
  twilight.addColorStop(0,'#1c3038')
  twilight.addColorStop(.42,'#477178')
  twilight.addColorStop(.72,'#e1aa78')
  twilight.addColorStop(.84,'#bd794f')
  twilight.addColorStop(1,'#285562')
  rect(twilight,37,35,886,424)
  p.fillStyle='#ffce78'
  p.beginPath()
  p.arc(712,294,66,0,Math.PI*2)
  p.fill()
  for(let x=37;x<902;) {
    const w=10+rand()*12,h=14+rand()*28
    rect('#553f36',x,363-h,w,h)
    rect(ink,x+4,358-h,w-8,5)
    x+=w
  }
  tower(703,264,27)
  tower(749,264,27)
  tower(264,294,21)
  tower(196,309,14)
  rect(ink,37,349,886,22)
  for(let i=0;i<8;i++) {
    const x=89+111*i
    p.beginPath()
    p.ellipse(x,391,51,31,0,Math.PI,2*Math.PI)
    p.lineWidth=11
    p.strokeStyle=ink
    p.stroke()
    rect(ink,x+49,349,13,51)
    rect(ink,x+51,317,5,39)
    rect(cream,x+49,314,9,7)
  }
  for(let i=0;i<636;i++) {
    rect(i%3?'#1f465775':'#ffcd837f',43+rand()*852,393+rand()*61,rand()*19+4,rand()*2.2+.49)
  }
  p.textAlign='center'
  p.fillStyle=cream
  p.font='bold 30px Georgia, serif'
  p.fillText('M A L Á   S T R A N A',480,97)
  p.font='bold 122px Georgia, serif'
  p.fillText('P R A H A',480,227,702)
  p.font='bold 27px Georgia, serif'
  p.fillText('KAMPA    •    VEČER DIAPOZITIVŮ',480,500,656)
  p.strokeStyle=gold
  p.lineWidth=3
  p.strokeRect(27,25,906,490)
  p.strokeRect(37,35,886,424)
}

// The audience sees the average brightness of the current transparency.
// One small CPU read at decode time is enough for the entire screening.
function reflectedLight(image) {
  const panel=document.createElement('canvas')
  panel.width=16
  panel.height=9
  const p=panel.getContext('2d')
  p.drawImage(image,0,0,16,9)
  const data=p.getImageData(0,0,16,9).data
  let sum=0
  for(let i=0;i<data.length;i+=4)sum+=data[i]*.213+data[i+1]*.715+data[i+2]*.072
  return Math.min(1,.22+sum/(16*9*196))
}

function slot(leader) {
  const positive=new T.MeshBasicMaterial({map:leader})
  let source=null,image=null,texture=null,brightness=0
  function select(next) {
    if(source===next)return
    if(image)image.onload=image.onerror=null
    positive.map=leader
    if(texture)texture.dispose()
    image=texture=null
    source=next
    if(!next)return
    const picture=document.createElement('img')
    image=picture
    picture.decoding='async'
    picture.onload=()=>{
      if(image!==picture)return
      const {naturalWidth:w,naturalHeight:h}=picture
      if(w>0&&h>0&&w*h<=4194304) {
        brightness=reflectedLight(picture)
        texture=new T.Texture(picture)
        texture.colorSpace=T.SRGBColorSpace
        texture.anisotropy=4
        texture.needsUpdate=true
        positive.map=texture
      }
      image=null
    }
    picture.onerror=()=>{if(image===picture)image=null}
    picture.src=source
  }
  return {
    positive,
    load(data) {
      // Only accept local JPEGs of the same kind the album can hold.
      const valid=typeof data==='string'&&data.startsWith('data:image/jpeg;base64,')&&data.length<800000
      select(valid?data:null)
    },
    get texture(){return texture},
    get brightness(){return brightness},
    clear(){select(null)}
  }
}

const clothFragment=`
  varying vec2 vUv;
  uniform sampler2D slide,patina;
  uniform float power,night,clock;
  uniform vec2 fit;
  void main() {
    vec2 sampleUv=(vUv-.5)*fit+.5;
    vec2 inside=.5-abs(sampleUv-.5);
    float exposed=smoothstep(-.001,.001,min(inside.x,inside.y));
    vec3 picture=texture2D(slide,clamp(sampleUv,.0,1.)).rgb;
    // The JPEG already passed through the game's film response once.
    // Hold back midtones on the linen so pale façades and clouds keep
    // their separation when this scene passes through it a second time.
    float luma=dot(picture,vec3(.213,.715,.072));
    float density=.898+luma*(1.36*luma-1.08);
    picture=max(vec3(.0),mix(vec3(luma),picture,1.075))*density;
    // Gentle field falloff comes from the lamp. The weave belongs to the
    // linen, so its highlights stay in place when a slide is changed.
    vec3 grain=texture2D(patina,vUv*vec2(4.7,2.7)).rgb-.5;
    vec2 d=vUv-.5;
    float vignette=1.-.292*dot(d,d);
    float flicker=1.+.006*sin(clock*41.)+.003*sin(clock*107.);
    vec3 projection=picture*vec3(1.032,1.007,.979)*vignette*flicker;
    float edge=1.-smoothstep(.451,.5,max(abs(d.x),abs(d.y)));
    vec3 linen=vec3(.015,.014,.011)*(1.-night*.65);
    vec3 spill=vec3(.007,.005,.004)*power*(.35+.65*edge);
    vec3 color=linen+spill+projection*power*exposed;
    color*=1.+dot(grain,vec3(.038,.049,.12));
    gl_FragColor=vec4(color,1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`

export function mountScreen(group) {
  const leader=landscapeTexture(960,540,titleCard)
  const frames=[slot(leader),slot(leader)]
  const bounce={x:screen.x,y:screen.y,z:screen.z,power:0}
  const uniforms={
    slide:{value:leader},patina:{value:patinaMap()},power:{value:0},
    fit:{value:new T.Vector2(1,1)},night:{value:0},clock:{value:0}
  }
  const fabric=new T.ShaderMaterial({
    uniforms,
    vertexShader:`
      varying vec2 vUv;
      void main(){
        vUv=uv;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:clothFragment
  })
  const cloth=new T.Mesh(new T.PlaneGeometry(screen.width,screen.height),fabric)
  cloth.rotation.y=Math.PI/2
  cloth.position.set(screen.x,screen.y,screen.z)
  cloth.name='Kampa · projected transparencies'
  group.add(cloth)
  let previous=-1,changed=-1
  const smooth=T.MathUtils.smoothstep
  function update({time,night,phase,shots,index,elapsed}) {
    for(let i=0;i<2;i++)frames[i].load(shots?.[i])
    const selected=index===1?1:0
    if(selected!==previous) {
      changed=time
      previous=selected
    }
    const show=phase==='show',ready=phase==='ready'
    const title=ready||(show&&elapsed<.411)
    const photo=title?leader:frames[selected].texture??leader
    const imageRatio=photo.image.width/photo.image.height
    const ratio=screen.width/screen.height
    uniforms.fit.value.set(Math.max(1,ratio/imageRatio),Math.max(1,imageRatio/ratio))
    uniforms.slide.value=photo
    uniforms.clock.value=time
    uniforms.night.value=night

    // The magazine crosses the aperture behind the shutter at the start
    // and at the fourteen-second edit. All timings follow the game clock.
    let shutter=1,travel=0
    if(show) {
      const since=elapsed<7?elapsed-.411:elapsed-14
      shutter=smooth(Math.abs(since),.057,.249)
      travel=1-smooth(Math.abs(since),.016,.26)
    } else if(!ready) {
      shutter=smooth(time-changed,.016,.247)
      travel=1-shutter
    }
    uniforms.power.value=(ready?.952:1.043)*shutter
    bounce.power=shutter*(photo===leader?.667:frames[selected].brightness)
    return travel
  }
  function clear() {
    for(const f of frames)f.clear()
    uniforms.slide.value=leader
    previous=-1
    uniforms.power.value=0
    bounce.power=0
  }
  return {uniforms,frames,bounce,update,clear}
}
