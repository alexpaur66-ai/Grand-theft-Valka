import { clamp } from './city.js'

const {PI,sin,cos}=Math
const start=PI*.776,sweep=PI*1.448
const nightLamp='#ffd190'
function trace(c,r,color,width=2,a=0,b=2*PI){
  c.beginPath()
  c.arc(0,0,r,a,b)
  c.strokeStyle=color
  c.lineWidth=width
  c.stroke()
}
function disk(c,r,fill){
  c.beginPath()
  c.arc(0,0,r,0,2*PI)
  c.fillStyle=fill
  c.fill()
}
function swatch(gradient,colors){
  for(const [x,color] of colors.entries())gradient.addColorStop(x/(colors.length-1),color)
  return gradient
}
function label(c,value,x,y,px,ink,weight=600){
  c.fillStyle=ink
  c.font=weight+' '+px+'px "Barlow Condensed",sans-serif'
  c.textAlign='center'
  c.textBaseline='middle'
  c.fillText(value,x,y)
}

// The printed dial is a small texture drawn once per light setting. Speed
// stays digital for legibility. The swept needle is connected to engine rpm.
function dial(night){
  const plate=document.createElement('canvas')
  plate.width=plate.height=448
  const c=plate.getContext('2d')
  c.translate(224,224)
  const ink=night?nightLamp:'#fff7dd'
  disk(c,212,'#0c171a')
  trace(c,207,swatch(c.createLinearGradient(-121,-190,99,194),
    ['#696d68','#d9d2b2','#8a9089','#2b3736','#d8d1b3','#787561']),7)
  const dial=swatch(c.createRadialGradient(-24,-82,28,0,0,201),night?
    ['#251c17','#211c19','#1d1919','#090d10']:['#1f3335','#142729','#112124','#060e0f'])
  disk(c,201,dial)
  trace(c,198,'#6d8584',1.3)
  const end=start+sweep
  trace(c,183,'#4d6265',4,start,end)
  trace(c,183,'#dd5130',9,start+sweep*6/7,end)
  // 200 rpm divisions and a wider marker every thousand.
  for(let i=0;i<=35;i++){
    const a=start+sweep*i/35
    const major=i%5===0
    const color=i>=30?'#ff7850':ink
    c.save()
    c.rotate(a)
    c.fillStyle=major?color:night?'#f4af68':'#dae5d9'
    c.fillRect(major?157:174,major?-3:-1.6,major?32:15,major?6:3.2)
    c.restore()
    if(major)label(c,i/5,132*cos(a),132*sin(a),33,color,700)
  }
  trace(c,109,'#ffffff2e',2,start,end)
  label(c,'×1000',0,-82,23,night?nightLamp:'#b3c5bf')
  label(c,'KM/H',0,55,26,ink)
  const type=night?'#995932':'#5a716c'
  c.fillStyle=type
  c.fillRect(-68,115,136,3)
  c.beginPath()
  c.roundRect(-38,88,76,58,8)
  c.fillStyle='#061012'
  c.fill()
  c.strokeStyle=type
  c.lineWidth=3
  c.stroke()
  label(c,'V L T A V A',0,170,21,night?nightLamp:'#c6d1bc',700)
  return plate
}

export function createGauge(canvas){
  const c=canvas.getContext('2d')
  canvas.width=canvas.height=448
  const plates=new Map()
  let previous=''
  document.fonts?.ready.then(()=>{plates.clear();previous=''})
  return (car,night=false)=>{
    const kmh=Math.round(Math.abs(car.speed)*3.6),rpm=Math.round(car.rpm/10)
    const gear=car.reversing?'R':String(car.gear)
    const id=kmh+':'+gear+':'+rpm+':'+night
    if(id===previous)return
    previous=id
    if(!plates.has(night))plates.set(night,dial(night))
    c.setTransform(1,0,0,1,0,0)
    c.clearRect(0,0,448,448)
    c.drawImage(plates.get(night),0,0)
    c.translate(224,224)
    const a=start+sweep*clamp(rpm/700,0,1)
    const tint=car.reversing||rpm>=610?'#ff845c':night?'#ffa94e':'#ffce5c'
    if(a>start)trace(c,194,tint,6,start,a)
    c.save()
    c.rotate(a)
    c.beginPath()
    c.moveTo(98,0);c.lineTo(112,8);c.lineTo(195,2);c.lineTo(195,-2);c.lineTo(112,-8)
    c.closePath()
    c.strokeStyle='#250a09d2'
    c.lineWidth=4
    c.stroke()
    c.fillStyle='#ff6235'
    c.fill()
    c.fillStyle='#ffd385'
    c.fillRect(110,-1,76,2)
    c.restore()
    label(c,kmh,0,-12,kmh<100?122:102,night?'#ffe9c9':'#fffcf1',700)
    c.beginPath()
    c.roundRect(-30,94,60,46,5)
    c.fillStyle=tint
    c.fill()
    label(c,gear,0,115,40,'#111a1e',700)
  }
}
