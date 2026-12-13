import * as THREE from 'three'
import { pavingRandom } from './paving-materials.js'

function enamel(width) {
  const panel = document.createElement('canvas')
  panel.width = width
  panel.height = 256
  const p = panel.getContext('2d')
  function gradient(top, middle, bottom) {
    const field = p.createLinearGradient(0,0,9,256)
    field.addColorStop(0,top)
    field.addColorStop(.33,middle)
    field.addColorStop(1,bottom)
    p.fillStyle = field
  }
  function stud(x,y,r) {
    for(const [dy,col] of [[2,'#382b20'],[0,'#e1d3ac'],[-1,'#93866c']]) {
      p.fillStyle=col
      p.beginPath()
      p.arc(x,y+dy,dy===-1?r*.79:r,0,Math.PI*2)
      p.fill()
    }
    p.fillStyle='#534b3a'
    p.fillRect(x-r*.57,y-1,r*1.14,2)
  }
  function finish() {
    const random=pavingRandom(183)
    for(let i=0;i<width*6;i++) {
      const x=random()*width, y=random()*256
      p.fillStyle=i%2?'rgba(26,19,17,.24)':'rgba(255,244,218,.25)'
      const size=random()*(y<8 || y>247 ? 6 : 1.8)
      p.fillRect(x,y,size,size*.71)
    }
    const map = new THREE.CanvasTexture(panel)
    map.colorSpace = THREE.SRGBColorSpace
    map.anisotropy = 8
    return map
  }
  return {p, gradient, stud, finish}
}

export function streetSign() {
  const {p, gradient, stud, finish} = enamel(768)
  gradient('#53191b','#83262a','#541313')
  p.fillRect(0,0,768,256)
  gradient('#ad3d35','#a33132','#762024')
  p.fillRect(8,8,752,240)
  p.strokeStyle = '#fff2d6'
  p.lineWidth = 6
  p.strokeRect(14,14,740,228)
  p.lineWidth = 2
  p.strokeRect(24,24,720,208)
  p.textAlign = 'center'
  p.fillStyle = '#f9e3b8'
  p.font = 'bold 36px serif'
  p.fillText('PRAHA 1',384,65)
  p.fillText('MALÁ STRANA',384,220)
  p.font = 'bold 94px serif'
  p.fillStyle = '#6f1c1d'
  p.fillText('KARMELITSKÁ',385,165,674)
  p.fillStyle = '#fff6db'
  p.fillText('KARMELITSKÁ',384,162,674)
  for(const x of [44,724]) for(const y of [42,212]) stud(x,y,7)
  return finish()
}

// Hand-painted walking figure on the blue enamel crossing plate. The second
// half of the same map holds the galvanised back, straps and fasteners.
export function crossingSign() {
  const {p, gradient, stud, finish} = enamel(512)
  p.fillStyle='#dad9cc'
  p.fillRect(0,0,256,256)
  gradient('#174468','#144b83','#11345b')
  p.fillRect(6,6,244,244)
  p.fillStyle='#fff9e6'
  p.beginPath()
  p.moveTo(128,25)
  p.lineTo(240,226)
  p.lineTo(16,226)
  p.fill()
  p.fillStyle = p.strokeStyle = '#151619'
  for(let i=0;i<7;i++) p.fillRect(44+i*25,197,17,13)
  p.beginPath()
  p.arc(142,87,12,0,Math.PI*2)
  p.fill()
  p.lineCap='round'
  p.lineJoin='round'
  function line(weight,points) {
    p.lineWidth=weight
    p.beginPath()
    p.moveTo(...points[0])
    for(const v of points.slice(1)) p.lineTo(...v)
    p.stroke()
  }
  line(20,[[135,112],[122,144]])
  line(11,[[97,143],[108,118],[132,109],[151,136],[171,146]])
  line(13,[[89,188],[113,166],[122,145],[152,159],[160,189]])
  for(const x of [17,239]) for(const y of [18,237]) stud(x,y,4)
  gradient('#9e9888','#79796e','#5c584c')
  p.fillRect(256,0,256,256)
  p.strokeStyle='#4b4c42'
  p.lineWidth=5
  p.strokeRect(259,3,250,250)
  for(const y of [57,199]) {
    p.fillStyle='#484a40'
    p.fillRect(299,y-8,170,20)
    p.fillStyle='#939385'
    p.fillRect(301,y-8,166,15)
    for(const x of [310,354,414,458]) stud(x,y,5)
  }
  return finish()
}
