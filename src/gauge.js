import { clamp } from './city.js'
const gold='#ffd05a',ink='#10191d'
const rect=(c,x,y,w,h,fill)=>{
  c.fillStyle=fill
  c.fillRect(x,y,w,h)
}
function circle(c,x,y,r,color){
  c.beginPath()
  c.arc(x,y,r,0,Math.PI*2)
  c.fillStyle=color
  c.fill()
}
function label(c,text,x,y,size,color,rotation=0){
  c.save()
  c.translate(x,y)
  c.rotate(rotation)
  c.fillStyle=color
  c.font='600 '+size+'px Barlow, sans-serif'
  c.textAlign='center'
  c.textBaseline='middle'
  c.fillText(text,0,0)
  c.restore()
}

export function createGauge(canvas){
  const c=canvas.getContext('2d')
  const start=Math.PI*.77, sweep=Math.PI*1.46
  const base=document.createElement('canvas')
  base.width=base.height=420
  const bg=base.getContext('2d')
  bg.translate(210,210)
  const shade=bg.createRadialGradient(0,0,2,0,0,202)
  shade.addColorStop(0,'#091117ea')
  shade.addColorStop(.8,'#0c161cd9')
  shade.addColorStop(1,'#13212788')
  circle(bg,0,0,200,shade)
  const arc=(c,r,from,to,w,color)=>{
    c.beginPath()
    c.arc(0,0,r,from,to)
    c.lineWidth=w
    c.strokeStyle=color
    c.stroke()
  }
  arc(bg,199,0,Math.PI*2,2,'#ffffff8a')
  arc(bg,182,start,start+sweep,5,'#fbfff93d')
  for(let i=0;i<=50;i++){
    bg.save()
    bg.rotate(start+sweep*i/50)
    const w=i%5?2.2:3.8,len=i%5?10:21
    rect(bg,172-len,-w/2,len,w,i>=43?'#fa7f60':i%5?'#ffffff8a':'#fff')
    bg.restore()
    if(i%10===0){
      const a=start+sweep*i/50
      label(bg,String(i*2),Math.cos(a)*131,Math.sin(a)*131,21,'#e1e6e5')
    }
  }
  return car=>{
    c.setTransform(1,0,0,1,0,0)
    c.clearRect(0,0,420,420)
    c.drawImage(base,0,0)
    c.translate(210,210)
    const kmh=Math.round(Math.abs(car.speed)*3.6)
    const a=start+sweep*clamp(kmh/100,0,1)
    if(a>start)arc(c,183,start,a,8,gold)
    c.save()
    c.rotate(a)
    rect(c,138,-3.8,54,7.6,gold)
    c.restore()
    arc(c,96,start,start+sweep,3,'#ffffff2e')
    arc(c,96,start,start+sweep*clamp(car.rpm/6000,0,1),3,'#fffdf7')
    c.fillStyle='#fff'
    c.textAlign='center'
    c.font='700 111px "Barlow Condensed", sans-serif'
    c.fillText(String(kmh),0,26)
    c.font='600 25px "Barlow Condensed", sans-serif'
    c.fillText('KM/H',0,64)
    c.beginPath()
    c.roundRect(-29,90,58,51,9)
    c.fillStyle=car.reversing?'#ff8b67':gold
    c.fill()
    c.fillStyle=ink
    c.font='700 37px "Barlow Condensed", sans-serif'
    c.fillText(car.reversing?'R':String(car.gear),0,128)
    c.fillStyle='#f6f7f5bf'
    c.font='600 18px Barlow, sans-serif'
    c.fillText('VLTAVA  GT',0,169)
  }
}
