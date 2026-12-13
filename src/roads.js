import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { blocks, segments } from './city.js'
import { stoneMaterial } from './paving.js'

function asphalt(random) {
  const size=1024
  const c=document.createElement('canvas')
  c.width=c.height=size
  const g=c.getContext('2d')
  const im=g.createImageData(size,size)
  const data=im.data
  for(let i=0;i<data.length;i+=4){
    const v=87+42*(random()+random()-1)
    data[i]=v
    data[i+1]=v-1
    data[i+2]=v-1
    data[i+3]=255
  }
  g.putImageData(im,0,0)
  for(let i=0;i<190;i++){
    const x=random()*size,y=random()*size,r=5+random()*150
    const grad=g.createRadialGradient(x,y,0,x,y,r)
    grad.addColorStop(0,random()<.5?'#b8b2a01f':'#100f1122')
    grad.addColorStop(1,'#59524400')
    g.fillStyle=grad
    g.fillRect(x-r,y-r,r*2,r*2)
  }
  for(let i=0;i<12;i++){
    let x=random()*size,y=random()*size
    const a=random()*6.283
    g.lineWidth=.4+random()*1.6
    g.strokeStyle='#1917125b'
    g.beginPath()
    g.moveTo(x,y)
    for(let n=0;n<10;n++){
      x+=Math.sin(a)*8+random()*13-6
      y+=Math.cos(a)*8+random()*13-6
      g.lineTo(x,y)
    }
    g.stroke()
  }
  const map=new T.CanvasTexture(c)
  map.wrapS=map.wrapT=T.RepeatWrapping
  map.anisotropy=8
  map.colorSpace=T.SRGBColorSpace
  map.repeat.set(25,33)
  return new T.MeshStandardMaterial({map,roughness:.69})
}

function plane(x,z,w,d,y){
  return new T.PlaneGeometry(w,d).rotateX(-Math.PI/2).translate(x,y,z)
}

export function buildRoads(scene,solids){
  let seed=866
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
  function mesh(geo,material,cast=false){
    const obj=new T.Mesh(geo,material)
    obj.receiveShadow=true
    obj.castShadow=cast
    scene.add(obj)
    return obj
  }
  // The old stone tram alignment overlays the asphalt between the end caps.
  const road=mesh(plane(86,65,268,366,-.014),asphalt(random))
  road.material.userData.wetSurface='asphalt'
  const sidewalk=stoneMaterial('mosaic',40,40,14,14,random)
  sidewalk.userData.wetSurface='walk'
  const tiles=[],paint=[],kerbs=[],markings=[],band=[]
  const paving=(x0,z0,x1,z1)=>{
    if(x1<=x0||z1<=z0)return
    const g=plane((x0+x1)/2,(z0+z1)/2,x1-x0,z1-z0,.148)
    const p=g.attributes.position
    for(let i=0;i<p.count;i++)g.attributes.uv.setXY(i,p.getX(i)/3.34,-p.getZ(i)/3.34)
    g.setAttribute('color',new T.Float32BufferAttribute(Array(4).fill([.76,.75,.73]).flat(),3))
    tiles.push(g)
  }
  const curb=(x,z,w,d)=>{
    kerbs.push(new T.BoxGeometry(w,.175,d).translate(x,.066,z))
  }
  function block(x0,z0,x1,z1){
    paving(x0,z0,x1,z1)
    for(const [x,edge] of [[x0+.145,x0],[x1-.145,x1]]){
      // The narrow cobbled block has its own raised granite curb.
      if(Math.abs(edge)===6&&z0<-65&&z1>65){
        curb(x,(z0-65)/2,.29,-65-z0)
        curb(x,(65+z1)/2,.29,z1-65)
      }else curb(x,(z0+z1)/2,.29,z1-z0)
    }
    curb((x0+x1)/2,z0+.145,x1-x0-.58,.29)
    curb((x0+x1)/2,z1-.145,x1-x0-.58,.29)
  }
  for(const b of blocks)block(b.x0+6,b.z0+6,b.x1-6,b.z1-6)
  block(-23,-84,-6,220)
  block(218,-148,220.47,295)
  // Portal openings maintain a visible continuation for the tram.
  for(const [a,b] of [[-118,-84],[220,246]]){
    block(-25,a,-2.5,b)
    block(2.5,a,218,b)
  }
  // Buildings obscure most of the paving. Gaps at the back of the sets
  // still need a solid horizon below the skyline on wide camera turns.
  mesh(plane(36,68,368,590,-.18),new T.MeshLambertMaterial({color:0x736859}))
  mesh(mergeGeometries(tiles),sidewalk)
  mesh(mergeGeometries(kerbs),new T.MeshStandardMaterial({color:'#aaa094',roughness:.9}))

  const patch=(list,x,z,w,d,level)=>list.push(plane(x,z,w,d,level))
  for(const {a,b,length,v} of segments){
    const rails=v&&a.x===0
    const original=rails&&a.z<0
    const at=(list,t,s,width,len,level=-.006)=>{
      patch(list,a.x+(v?s:t),a.z+(v?t:s),v?width:len,v?len:width,level)
    }
    if(!original){
      for(const s of [-1,1]){
        at(band,length/2,s*5.77,.46,length-12,-.011)
        at(paint,length/2,s*5.47,.112,length-22)
        for(const lane of [2.05,3.8])at(markings,length/2,s*lane,.54,length-23,-.01)
      }
      if(!rails)for(let t=16;t<length-14;t+=6)at(paint,t,0,.135,2.95)
    }
    for(const dir of [1,-1]){
      const along=dir===1?8.7:length-8.7
      for(let i=0;i<12;i++){
        const s=(i-5.5)*.91
        if(rails&&Math.abs(s)<.8)continue
        at(paint,along,s,.46,2.75,.004)
      }
      at(paint,along+dir*2.15,dir*-3.2,4.35,.27,.005)
    }
  }
  const worn=new T.MeshStandardMaterial({color:'#ddd5bd',roughness:.9,transparent:true,opacity:.75,depthWrite:false})
  mesh(mergeGeometries(paint),worn)
  mesh(mergeGeometries(band),new T.MeshLambertMaterial({color:'#494440'}))
  mesh(mergeGeometries(markings),new T.MeshBasicMaterial({color:0x332732,transparent:true,opacity:.065,depthWrite:false}))

  const cube=new T.BoxGeometry()
  const pole=new T.CylinderGeometry(1,1,1,10)
  const ball=new T.SphereGeometry(1,8,6)
  const instances=new Map()
  const obj=new T.Object3D()
  function place(shape,color,x,y,z,w,h,d,ry=0,rz=0){
    obj.position.set(x,y,z)
    obj.scale.set(w,h,d)
    obj.rotation.set(0,ry,rz)
    obj.updateMatrix()
    if(!instances.has(shape))instances.set(shape,[])
    instances.get(shape).push([obj.matrix.clone(),new T.Color(color)])
  }
  const stone=0xb9a892, iron=0x293030
  // Painted ochre portals at the two rail entrances.
  for(const sign of [-1,1]){
    const z=sign<0?-92:221.3
    for(const side of [-1,1]){
      place(cube,stone,side*4.52,4,z+sign*2,4,8,4)
      place(cube,0x423e36,side*2.46,3.2,z+sign*1.6,.15,6.4,3.23)
      place(cube,0x2d2726,side*2.54,.48,z+sign*.2,.36,.95,.5)
    }
    place(cube,0x282522,0,6.21,z+sign*1.6,5,.3,3.25)
    place(cube,stone,0,7.17,z+sign*1.94,5.4,1.86,3.85)
    place(cube,0xdac6a0,0,8.07,z+sign*2,13.4,.46,4.49)
    place(cube,0x675c51,0,6.35,z,6,.22,.21)
    place(cube,0x141619,0,3.02,z+sign*2.03,5.4,6.25,.25)
    for(const side of [-1,1])for(let n=0;n<3;n++)place(cube,0xecc995,side*2.65,5.17+n*.47,z,.23+n*.23,.49,.21)
    for(const side of [-1,1])for(const x of [2.66,3.6]){
      const px=side*x,pz=sign<0?-84.45:220.45
      place(pole,iron,px,.52,pz,.085,.93,.085)
      place(pole,0xe9c968,px,.81,pz,.093,.13,.093)
      solids.push({x:px,z:pz,hx:.12,hz:.12})
    }
  }
  const trees=[]
  for(const {a,v,length} of segments){
    if(v && a.x===0 && a.z<0)continue
    for(const side of [-1,1]){
      if(v&&side===1&&a.x===212)continue
      const count=Math.floor(length/24)
      for(let i=0;i<count;i++){
        const t=15+(length-30)*i/(count-1), offset=side*6.86
        const x=a.x+(v?offset:t),z=a.z+(v?t:offset)
        if(z>84 && z<209 && x>112 && x<206)continue
        if(Math.abs(x-159)<5&&Math.abs(z-78)<10)continue
        if(i%2===1){
          trees.push({x,z})
          place(cube,0x554039,x,.156,z,1.28,.025,1.28)
          solids.push({x,z,hx:.22,hz:.22})
        }else{
          place(pole,iron,x,2.34,z,.062,4.52,.062)
          place(pole,iron,x,.47,z,.145,.66,.145)
          place(pole,iron,x,4.33,z,.185,.16,.185)
          place(ball,0xffe6a1,x,4.66,z,.255,.41,.255)
          place(pole,iron,x,5,z,.284,.094,.284)
          place(ball,iron,x,5.11,z,.108,.16,.108)
          solids.push({x,z,hx:.14,hz:.14,lamp:4.66})
        }
      }
    }
  }
  for(const [geom,rows] of instances){
    const batch=new T.InstancedMesh(geom,new T.MeshStandardMaterial({roughness:.69}),rows.length)
    rows.forEach(([matrix,col],i)=>{
      batch.setMatrixAt(i,matrix)
      batch.setColorAt(i,col)
    })
    batch.castShadow=batch.receiveShadow=true
    scene.add(batch)
  }
  return trees
}
