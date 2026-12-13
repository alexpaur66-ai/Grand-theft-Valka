import {
  BackSide, CanvasTexture, Float32BufferAttribute, Group, ImageLoader, MathUtils,
  Matrix4, Mesh, MeshStandardMaterial, PlaneGeometry, SRGBColorSpace, Vector3
} from 'three'

// A hand-held print of the same photograph as the café exhibit. Bake its
// small crop and the caption on a single piece of slightly curled stock.
const sheets=new Map()

// The rig samples the same curve to orient the two palms. Stock is
// measured in metres around the centre of the first photograph.
export function stockDepth(x,y,slot=0) {
  return -.31*(x+.046)**2-.134*(y+.057)**2-.00145*slot
}

function paper(url,index) {
  if(typeof document==='undefined')return null
  let sheet=sheets.get(url)
  if(!sheet) {
    const source=url?new ImageLoader().loadAsync(url).catch(()=>null):null
    sheet={source,images:[]}
    sheets.set(url,sheet)
  }
  if(sheet.images[index])return sheet.images[index]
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
  if(url)sheet.source.then(image=>{
    if(!image)return
    const w=image.width/3,h=image.height/2
    c.drawImage(image,index%3*w,index<3?0:h,w,h,18,19,348,348)
    const glaze=c.createLinearGradient(0,419,199,0)
    glaze.addColorStop(0,'#40271c0f')
    glaze.addColorStop(.69,'#efd7b400')
    glaze.addColorStop(1,'#ffeecc19')
    c.fillStyle=glaze
    c.fillRect(0,0,384,480)
    map.needsUpdate=true
  })
  sheet.images[index]=map
  return map
}

function shadeStock(stock,slot,left,right) {
  const {position,color}=stock.attributes
  const prev=slot-1,a=Math.sin(.14*prev),b=Math.cos(.14*prev)
  for(let i=0;i<position.count;i++) {
    const x=position.getX(i),y=position.getY(i),z=position.getZ(i)
    let shade=1
    if(slot>0) {
      const u=x-.023*prev,v=y-.006*prev
      const edge=Math.max(Math.abs(u*b-v*a)-.075,Math.abs(u*a+v*b)-.09375)
      shade=.68+.32*MathUtils.smoothstep(edge,-.005,.013)
    }
    for(const thumb of [left,right]) {
      if(Math.abs(thumb.x-x)>.039||Math.abs(thumb.y-y)>.055)continue
      const d=((x-thumb.x)/.012)**2+((y-thumb.y)/.018)**2+((z-thumb.z)/.027)**2
      shade*=1-.532*Math.exp(-d)
    }
    color.setXYZ(i,shade,shade,shade)
  }
  color.needsUpdate=true
}

export function instantPhoto(scene,{printUrl,printIndex=1,uniform}) {
  const prop=new Group()
  prop.name='Fotografie · hand print'
  prop.matrixAutoUpdate=false
  prop.visible=false
  const back=new MeshStandardMaterial({color:0xfff9eb,roughness:.81,side:BackSide})
  function addPrint(slot) {
    const stock=uniform?new PlaneGeometry(.15,.1875,14,11):new PlaneGeometry(.15,.1875,12,6)
    // Fan the extra exposures to one side. All surfaces follow the same
    // curve in hand space, so paper edges cannot cut through one another.
    stock.rotateZ(-.14*slot)
    stock.translate(.023*slot,.006*slot,0)
    const pos=stock.attributes.position
    for(let i=0;i<pos.count;i++) {
      const x=pos.getX(i), y=pos.getY(i)
      pos.setZ(i,stockDepth(x,y,slot))
    }
    stock.computeVertexNormals()
    if(uniform)stock.setAttribute('color',new Float32BufferAttribute(new Float32Array(pos.count*3).fill(1),3))
    const map=paper(printUrl,[printIndex,4,2][slot])
    const front=new MeshStandardMaterial({map,roughness:.53,emissive:0x404040,emissiveMap:map,vertexColors:!!uniform})
    const card=new Group()
    card.name='Exposure '+(slot+1)
    card.add(new Mesh(stock,front),new Mesh(stock,back))
    prop.add(card)
  }
  // Project the two thumb pads onto the real paper. In a steady grip
  // they stay in local coordinates and the colour data is reused.
  if(uniform) {
    const inv=new Matrix4(),a=new Vector3(),b=new Vector3()
    const priorA=new Vector3(),priorB=new Vector3()
    let previousCount=0
    prop.userData.shade=(right,left)=>{
      inv.copy(prop.matrix).invert()
      a.set(.031,-.052,.008).applyMatrix4(right).applyMatrix4(inv)
      b.set(-.031,-.052,.008).applyMatrix4(left).applyMatrix4(inv)
      if(b.z<-.048||b.z>.068||b.y<-.156||b.x>.184)b.set(1,0,0)
      if(previousCount===prop.userData.count&&a.distanceToSquared(priorA)<1e-6&&b.distanceToSquared(priorB)<1e-6)return
      priorA.copy(a)
      priorB.copy(b)
      previousCount=prop.userData.count
      for(let i=0;i<previousCount;i++)shadeStock(prop.children[i].children[0].geometry,i,b,a)
    }
  }
  prop.userData.setCount=count=>{
    if(count===prop.userData.count)return
    while(prop.children.length<count)addPrint(prop.children.length)
    prop.children.forEach((card,i)=>{card.visible=i<count})
    prop.userData.count=count
  }
  prop.userData.setCount(1)
  scene.add(prop)
  return prop
}
