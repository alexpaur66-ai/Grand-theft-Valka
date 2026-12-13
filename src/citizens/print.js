import {
  BackSide, CanvasTexture, Group, ImageLoader, Mesh, MeshStandardMaterial,
  PlaneGeometry, SRGBColorSpace
} from 'three'

// A hand-held print of the same photograph as the café exhibit. Bake its
// small crop and the caption on a single piece of slightly curled stock.
function paper(url,index) {
  if(typeof document==='undefined')return null
  const negative=document.createElement('canvas')
  negative.width=384
  negative.height=480
  const c=negative.getContext('2d')
  const map=new CanvasTexture(negative)
  map.colorSpace=SRGBColorSpace
  map.anisotropy=4
  c.fillStyle='#fffae9'
  c.fillRect(0,0,384,480)
  c.fillStyle='#46362e'
  c.font='bold 23px serif'
  c.textAlign='center'
  c.fillText(({1:'KARMELITSKÁ',4:'VLTAVA',2:'MALÁ STRANA'})[index]??'PRAHA',192,417)
  c.font='italic 16px serif'
  c.fillText('Fotografie · Praha',192,444)

  // A small illustrated plate can stand on its own if the calling scene
  // has no print sheet, and remains visible until image decoding finishes.
  const evening=c.createLinearGradient(0,19,0,367)
  evening.addColorStop(0,'#67737d')
  evening.addColorStop(.58,'#edc399')
  evening.addColorStop(1,'#754638')
  c.fillStyle=evening
  c.fillRect(18,19,348,348)
  c.fillStyle='#f9dfa4'
  c.beginPath()
  c.arc(231,156,46,0,Math.PI*2)
  c.fill()
  c.fillStyle='#392c32'
  for(let i=0;i<15;i++) {
    const x=18+23.2*i, y=242-37*Math.sin(i*i)*Math.cos(i)
    c.fillRect(x,y,23.2,294-y)
    c.beginPath()
    c.moveTo(x,y)
    c.lineTo(x+11.6,[3,4,12].includes(i)?91:y-11)
    c.lineTo(x+23.2,y)
    c.fill()
  }
  if(url)new ImageLoader().load(url,image=>{
    const w=image.width/3,h=image.height/2
    c.drawImage(image,index%3*w,index<3?0:h,w,h,18,19,348,348)
    map.needsUpdate=true
  })
  return map
}

export function instantPhoto(scene,{printUrl,printIndex=1}) {
  const prop=new Group()
  prop.name='Fotografie · hand print'
  prop.matrixAutoUpdate=false
  prop.visible=false
  const stock=new PlaneGeometry(.15,.1875,12,6)
  const pos=stock.attributes.position
  for(let i=0;i<pos.count;i++) {
    const x=pos.getX(i), y=pos.getY(i)
    pos.setZ(i,-.31*(x+.046)**2-.134*(y+.057)**2)
  }
  stock.computeVertexNormals()
  const map=paper(printUrl,printIndex)
  const front=new MeshStandardMaterial({map,roughness:.66,emissive:0x404040,emissiveMap:map})
  const back=new MeshStandardMaterial({color:0xfff9eb,roughness:.81,side:BackSide})
  prop.add(new Mesh(stock,front),new Mesh(stock,back))
  scene.add(prop)
  return prop
}
