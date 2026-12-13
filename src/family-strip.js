import { CanvasTexture, Mesh, MeshBasicMaterial, PlaneGeometry, SRGBColorSpace } from 'three'

// A strip of contact prints tucked above the dash. Do not allocate a texture
// or add a draw call until a portrait has actually been chosen.
export function familyStrip(root){
  let card
  function release(){
    if(!card)return
    root.remove(card)
    card.material.map.dispose()
    card.material.dispose()
    card.geometry.dispose()
    card=null
  }
  function update(pictures){
    const set=pictures.filter(Boolean)
    release()
    if(!set.length)return
    const canvas=document.createElement('canvas')
    canvas.width=316*set.length+24
    canvas.height=352
    const ctx=canvas.getContext('2d')
    ctx.fillStyle='#f8ebcb'
    ctx.fillRect(0,0,canvas.width,canvas.height)
    const shade=ctx.createLinearGradient(0,0,0,352)
    shade.addColorStop(0,'#f7da8870')
    shade.addColorStop(.31,'#c57b1a04')
    shade.addColorStop(.85,'#8f43101c')
    shade.addColorStop(1,'#1d15096d')
    for(const [i,img] of set.entries()){
      const x=316*i+26
      ctx.fillStyle='#331e0b'
      ctx.fillRect(x-3,21,294,294)
      ctx.drawImage(img,x,24,288,288)
    }
    ctx.fillStyle=shade
    ctx.fillRect(0,0,canvas.width,canvas.height)
    ctx.fillStyle='#b08342'
    for(let x=12;x<canvas.width-16;x+=17)ctx.fillRect(x,334,8,3)
    const map=new CanvasTexture(canvas)
    map.colorSpace=SRGBColorSpace
    map.anisotropy=4
    const height=.068
    card=new Mesh(new PlaneGeometry(height*canvas.width/canvas.height,height),new MeshBasicMaterial({map}))
    card.position.set(.403,-.14,-.663)
    card.rotation.set(-.25,-.46,-.03)
    card.name='Family contact sheet'
    card.layers.set(2)
    root.add(card)
  }
  function light(weather){
    if(card)card.material.color.setHex([0xfffcf7,0xeee6d8,0xb8977c][weather])
  }
  return {update,light}
}
