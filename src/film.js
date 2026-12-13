import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'

// Brass-edged enamel collection lockers tie both drive-up stops to the lab.
// Each slot holds a numbered paper sleeve until that roll has been taken.
const sites=[
  {id:'river',place:'NÁBŘEŽÍ',x:220.03,z:-32.7,h:-Math.PI/2},
  {id:'park',place:'KAMPA',x:153.4,z:204.55,h:0}
]
function label(site,index){
  const c=document.createElement('canvas')
  c.width=448
  c.height=850
  const p=c.getContext('2d')
  const red=p.createLinearGradient(0,0,448,850)
  red.addColorStop(0,'#a43a26')
  red.addColorStop(.4,'#962f24')
  red.addColorStop(1,'#651d16')
  p.fillStyle=red
  p.fillRect(0,0,448,850)
  p.strokeStyle=p.fillStyle='#ffe2a3'
  p.lineWidth=6
  p.strokeRect(12,12,424,826)
  p.lineWidth=2
  p.strokeRect(21,21,406,808)
  p.textAlign='center'
  function title(text,size,y,type='sans-serif'){
    p.font='bold '+size+'px '+type
    p.fillText(text,224,y,376)
  }
  title('F O T O',103,135,'serif')
  title('MALÁ STRANA',31,184)
  p.fillRect(58,209,332,3)
  p.strokeStyle='#ffdda0'
  p.lineWidth=9
  for(const x of [165,283]){
    p.beginPath()
    p.arc(x,304,58,0,Math.PI*2)
    p.stroke()
    for(let i=0;i<5;i++){
      const a=i/5*Math.PI*2
      p.beginPath()
      p.arc(x+Math.sin(a)*31,304+Math.cos(a)*31,9,0,Math.PI*2)
      p.fill()
    }
  }
  p.fillRect(77,358,288,7)
  p.fillStyle='#321916'
  p.fillRect(51,421,346,97)
  p.fillStyle='#ffe2a3'
  title('VÝDEJ FILMŮ',38,587)
  title(site.place,36,666,'serif')
  title('0'+(index+1),82,781)
  const map=new T.CanvasTexture(c)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  return map
}
export function buildFilmBoxes(scene,solids){
  const sleeves=[]
  const iron=new T.MeshStandardMaterial({roughness:.6,vertexColors:true,metalness:.18})
  const base=new RoundedBoxGeometry(1,1,1,1,.047)
  const pose=new T.Object3D()
  for(const [i,site] of sites.entries()){
    const root=new T.Group()
    root.name='Foto · '+site.place
    root.position.set(site.x,.15,site.z)
    root.rotation.y=site.h
    scene.add(root)
    const shapes=[
      [0x312c29,0,.079,0,.76,.158,.48],[0x3c453e,0,.45,0,.34,.81,.21],
      [0xb7803e,0,.64,0,.57,.07,.29],[0x721f14,0,1.39,0,.85,1.52,.38],
      [0xc59655,0,.654,0,.88,.08,.42],[0x7f271e,0,2.139,0,.96,.115,.52],
      [0xd4ac62,0,2.133,.263,.93,.023,.013],[0x422718,0,1.313,.192,.63,.159,.048],
      [0xc5934a,0,1.401,.228,.662,.044,.121],[0x4a2d18,0,1.22,.216,.658,.028,.101]
    ]
    const boxes=new T.InstancedMesh(base,iron,shapes.length)
    for(const [k,[color,x,y,z,w,h,d]] of shapes.entries()){
      pose.position.set(x,y,z)
      pose.scale.set(w,h,d)
      pose.updateMatrix()
      boxes.setMatrixAt(k,pose.matrix)
      boxes.setColorAt(k,new T.Color(color))
    }
    boxes.receiveShadow=boxes.castShadow=true
    root.add(boxes)
    const map=label(site,i)
    const sign=new T.Mesh(new T.PlaneGeometry(.751,1.411),new T.MeshStandardMaterial({
      map,emissiveMap:map,emissive:0x806444,roughness:.42
    }))
    sign.position.set(0,1.392,.193)
    root.add(sign)
    const sleeve=new T.Mesh(base,new T.MeshStandardMaterial({color:0xffe6bc,emissive:0x6d4e23}))
    sleeve.position.set(-.018,1.293,.226)
    sleeve.scale.set(.445,.119,.052)
    sleeve.rotation.z=-.064
    root.add(sleeve)
    sleeves.push({root,sleeve,site})
    solids.push({x:site.x,z:site.z,hx:i?.47:.25,hz:i?.25:.47})
  }
  return (journey,player)=>{
    for(const {root,sleeve,site} of sleeves){
      root.visible=Math.hypot(site.x-player.x,site.z-player.z)<88
      sleeve.visible=journey.mode!=='story'||(site.id==='river'?journey.stage==='river':!journey.secondRoll)
    }
  }
}
