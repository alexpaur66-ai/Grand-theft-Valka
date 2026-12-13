import * as T from 'three'
import { pavingRandom } from '../paving-materials.js'

export function paper(width,height=width) {
  const page=document.createElement('canvas')
  page.width=width
  page.height=height
  return page.getContext('2d',{willReadFrequently:true})
}

export function printMap(p, repeat=false) {
  const tex=new T.CanvasTexture(p.canvas)
  tex.colorSpace=T.SRGBColorSpace
  tex.anisotropy=8
  if(repeat) tex.wrapS=tex.wrapT=T.RepeatWrapping
  return tex
}

export function gradient(p,x0,y0,x1,y1,stops) {
  const g=p.createLinearGradient(x0,y0,x1,y1)
  stops.forEach(([u,tint])=>g.addColorStop(u,tint))
  return g
}

// Canvas coordinates are local to the painted tile, so these can also serve
// as highlights on fittings or as soft contact shadows around objects.
export function pool(p,x,y,w,h,tint,angle=0) {
  p.save()
  p.translate(x,y)
  p.rotate(angle)
  p.scale(w,h)
  const g=p.createRadialGradient(0,0,.03,0,0,1)
  g.addColorStop(0,tint)
  g.addColorStop(1,'rgba(0,0,0,0)')
  p.fillStyle=g
  p.fillRect(-1,-1,2,2)
  p.restore()
}

export function line(p,tint,weight,points) {
  p.beginPath()
  p.moveTo(...points[0])
  for(const a of points.slice(1)) p.lineTo(...a)
  p.lineWidth=weight
  p.strokeStyle=tint
  p.stroke()
}

export function type(p,text,x,y,size,color,width,font='bold sans-serif') {
  p.textAlign='center'
  p.textBaseline='middle'
  p.font=font.replace(' ', ' '+size+'px ')
  p.fillStyle=color
  p.fillText(text,x,y,width)
}

// Crop the same sheet at different scales. This avoids allocating and
// uploading a new grain field for every little label and every paint layer.
let pigment
function grainSheet() {
  const size=736, noise=paper(size)
  const rand=pavingRandom(19217)
  const image=noise.createImageData(size,size)
  const rgb=image.data
  for(let i=0;i<rgb.length;i+=4) {
    rgb[i]=rgb[i+1]=rgb[i+2]=rand()*255
    rgb[i+3]=255
  }
  noise.putImageData(image,0,0)
  return noise.canvas
}

export function patina(p,w,h,seed,layers) {
  const rand=pavingRandom(seed)
  pigment??=grainSheet()
  p.save()
  p.globalCompositeOperation='overlay'
  for(const [density,opacity] of layers) {
    const n=Math.max(2,Math.round(density*h/w))
    const x=Math.floor(rand()*(pigment.width-density)), y=Math.floor(rand()*(pigment.height-n))
    p.globalAlpha=opacity
    p.drawImage(pigment,x,y,density,n,0,0,w,h)
  }
  p.restore()
}

export function finishPainting() {
  pigment=null
}
