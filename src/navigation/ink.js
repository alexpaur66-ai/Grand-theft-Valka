export const ink='#183438',paper='#faedce',red='#a53626',gold='#ffd04f',teal='#1c665f'
export const condensed='"Barlow Condensed","Arial Narrow",sans-serif'

export function box(c,x,y,width,height,fill){
  c.fillStyle=fill
  c.fillRect(x,y,width,height)
}
export function rule(c,x1,y1,x2,y2,width,color){
  c.beginPath()
  c.moveTo(x1,y1)
  c.lineTo(x2,y2)
  stroke(c,width,color)
}
export function stroke(c,width,color){
  c.lineWidth=width
  c.strokeStyle=color
  c.stroke()
}
export function fill(c,color){
  c.fillStyle=color
  c.fill()
}
export function disc(c,x,y,r,color){
  c.beginPath()
  c.arc(x,y,r,0,Math.PI*2)
  fill(c,color)
}
export function polygon(c,color,...points){
  c.beginPath()
  c.moveTo(points[0],points[1])
  for(let i=2;i<points.length;i+=2)c.lineTo(points[i],points[i+1])
  c.closePath()
  fill(c,color)
}
export function rounded(c,x,y,width,height,r,color){
  c.beginPath()
  c.roundRect(x,y,width,height,r)
  fill(c,color)
}
export function text(c,word,x,y,size,color,options={}){
  const {font=condensed,weight=700,align='center',angle=0,outline,halo=4,max=1e4}=options
  c.save()
  c.translate(x,y)
  c.rotate(angle)
  c.font=weight+' '+size+'px '+font
  c.textAlign=align
  c.textBaseline='middle'
  if(outline){
    c.strokeStyle=outline
    c.lineWidth=halo
    c.lineJoin='round'
    c.strokeText(word,0,0,max)
  }
  c.fillStyle=color
  c.fillText(word,0,0,max)
  c.restore()
}

export function seed(initial){
  return ()=>(initial=Math.imul(initial,1664525)+1013904223>>>0)/4294967296
}

export function surface(w,h){
  const canvas=document.createElement('canvas')
  canvas.width=w
  canvas.height=h
  return canvas.getContext('2d')
}
