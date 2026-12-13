import { randomLandscape } from './landscape.js'

// The empty band above each façade in the riverfront atlas also holds the
// crests of stepped gables, canvas awnings, and the vaulted bridge passage.
// Artwork coordinates are metres, rising from the pavement.
function canvasTools(p) {
  function rect(color,x,y,w,h) {
    p.fillStyle=color
    p.fillRect(x,y,w,h)
  }
  function disc(color,x,y,r,h=r) {
    p.fillStyle=color
    p.beginPath()
    p.ellipse(x,y,r,h,0,0,Math.PI*2)
    p.fill()
  }
  function stroke(color,width,profile) {
    p.strokeStyle=color
    p.lineWidth=width
    p.beginPath()
    p.moveTo(...profile[0])
    for(let i=1;i<profile.length;i++)p.lineTo(...profile[i])
    p.stroke()
  }
  return {rect,disc,stroke}
}

function carvedGable(p,facade,house,{u,v,x}) {
  const {index,w,z,h,color}=house
  const center=z+.5*w
  const r=Math.min(4.04,w*.254)
  const rise=house.floors===3?5.42:4.44
  const warm=index%2
  const trim=warm?'#ffdfae':'#f2d8b2',shadow='#7e4630',pediment='#be9063'
  const {rect,stroke,disc}=canvasTools(p)
  const curve=warm
    ? [[0,1],[.47,.78],[.52,.69],[.57,.42],[.72,.29],[.96,.256],[1,.131]]
    : [[0,1],[.391,.92],[.391,.69],[.674,.69],[.674,.451],[1,.344]]
  const points=curve.slice(1).reverse().map(([t,s])=>[-t,s]).concat(curve)
  const outline=points.map(([t,s])=>[center+t*r,h+s*rise])
  rect(color,center-r,h+.021,2*r,rise+.06)
  rect(shadow,center-r,h+.073,2*r,.21)
  rect(trim,center-r,h+.32,2*r,.29)
  stroke(shadow,.516,outline.map(([z,y])=>[z,y-.191]))
  stroke(trim,.25,outline.map(([z,y])=>[z,y-.08]))
  const y=h+rise*.51
  for(const s of [-1,1]) {
    const t=center+s*r*.433
    rect(pediment,t-.23,h+.4,.46,rise*.586)
    rect(trim,t-.185,h+.415,.223,rise*.56)
    rect(shadow,t-.34,h+.581,.68,.216)
    rect(trim,t-.34,h+.723,.68,.183)
    disc('#93462d',center+s*r*.73,h+.927,.437)
    disc(trim,center+s*r*.73,h+.927,.28)
  }
  if(warm) {
    const radius=Math.min(r*.253,.948)
    disc(shadow,center,y,radius*1.3)
    disc(trim,center,y+.088,radius*1.21)
    disc('#493a32',center,y+.085,radius*.881)
    for(let i=0;i<8;i++){
      const t=i*Math.PI/4
      disc('#c89243',center+radius*.579*Math.cos(t),y+.085+radius*.579*Math.sin(t),.157)
      stroke('#e8bc75',.071,[[center,y+.085],[center+radius*.74*Math.cos(t),y+.085+radius*.74*Math.sin(t)]])
    }
    disc(trim,center,y+.085,radius*.213)
  } else {
    for(const s of [-1,1]) {
      rect(trim,center+s*r*.154-.512,h+1.019,1.024,2.03)
      rect('#49372f',center+s*r*.154-.36,h+1.124,.72,1.73)
    }
  }
  const face=x-.452
  for(let i=1;i<outline.length;i++) {
    const [a,A]=outline[i-1],[b,B]=outline[i]
    if(a===b)continue
    facade.quad([face,h,a],[face,h,b],[face,B,b],[face,A,a],u(a),u(b),v(h),v(A),v(h),v(B))
  }
  const glow=p.createRadialGradient(center,h+.85,.42,center,h+1.49,rise)
  glow.addColorStop(0,'#00000034')
  glow.addColorStop(1,'#00000009')
  p.globalCompositeOperation='destination-out'
  rect(glow,center-r,h+.01,2*r,rise+.06)
  p.globalCompositeOperation='source-over'
  return r
}

function awning(p,facade,house,{u,v,x}) {
  const {z,w,index}=house
  const a=z+w*.11,b=z+w*.89
  const {rect}=canvasTools(p)
  const primary=['#37544b','#872c24','#235149','#9a5937','#4c4f53'][index%5]
  const y=20.18
  rect(primary,a,y,b-a,.89)
  if(index%3===1) {
    for(let t=a+.29;t<b-.41;t+=.731)rect('#d8b883',t,y,.245,.882)
  }
  rect('#ebc99a',a,y+.11,b-a,.09)
  rect('#120b0a74',a,y+.8,b-a,.08)
  const edge=x-1.516, tip=x-.092, base=2.71
  facade.quad([edge,base,a],[edge,base,b],[edge,3.04,b],[edge,3.04,a],
    u(a),u(b),v(y+.016),v(y+.36))
  facade.quad([edge,3.04,a],[edge,3.04,b],[tip,3.59,b],[tip,3.59,a],
    u(a),u(b),v(y+.36),v(y+.854))
}

// Receding stone voussoirs, daylight at the far portal and people beyond
// the arch. Reuse the window emissive channel for the two wall lanterns.
function underpass(p,facade,house,{u,v},gate) {
  const x=gate.x-.467*gate.w-.927,z=gate.z
  const a=house.z+.391,base=house.h+.42,width=6.4,high=7.6
  const {rect,disc,stroke}=canvasTools(p)
  p.save()
  p.translate(a+width*.5,base)
  p.scale(1,high/11)
  function arch(fill,r,y) {
    rect(fill,-r,0,r*2,y)
    disc(fill,0,y,r)
  }
  rect('#91816b',-3.2,0,6.4,11)
  arch('#443c32',3.146,7.632)
  arch('#c7ab86',3.04,7.567)
  for(let i=0;i<=15;i++) {
    const angle=i*Math.PI/15
    const ray=r=>[r*Math.cos(angle),7.567+r*Math.sin(angle)]
    stroke('#79523a',.071,[ray(2.48),ray(3.02)])
  }
  arch('#241d18',2.619,7.399)
  arch('#584231',2.16,6.572)
  arch('#32261c',2.03,6.472)
  arch('#1c1715',1.721,5.762)
  arch('#b57844',1.173,3.912)
  arch('#ffd79b',.975,3.754)
  for(const s of [-1,1]) {
    rect('#39291a',s*2.934-.244,0,.486,7.645)
    rect('#c8a078',s*2.971-.133,0,.266,7.625)
    rect('#be9c72',s*2.82-.34,7.23,.68,.39)
    disc('#281811',s*.517,2.621,.161,.212)
    disc('#281811',s*.517,2.064,.282,.43)
    rect('#37261d',s*.517-.204,.912,.408,1.151)
    rect('#171a12',s*1.917-.279,4.051,.558,1.11)
    const glow=p.createRadialGradient(s*1.917,4.567,.19,s*1.917,4.567,1.248)
    glow.addColorStop(0,'#00000059')
    glow.addColorStop(1,'#00000000')
    p.globalCompositeOperation='destination-out'
    rect(glow,s*1.917-1.25,3.257,2.5,2.5)
    rect('#000c',s*1.917-.193,4.204,.386,.732)
    p.globalCompositeOperation='source-over'
  }
  p.restore()
  facade.quad([x,2.42,z-3.2],[x,2.42,z+3.2],[x,13.42,z+3.2],[x,13.42,z-3.2],
    u(a),u(a+width),v(base),v(base+high))
}

export function frontageDetails(p,facade,house,placement,gate) {
  p.save()
  p.scale(1,-1)
  const {index,floors}=house
  const carved=floors<5&&(index%3===0||index===13||index===11||index===20)
  const r=carved?carvedGable(p,facade,house,placement):0
  if(index%3)awning(p,facade,house,placement)
  const reserve=gate&&!carved&&floors===3
  if(reserve)underpass(p,facade,house,placement,gate)
  p.restore()
  return {gable:r,hasGate:!!reserve}
}

export function finishElevation(p,house) {
  const {index,z,w,h}=house
  const rand=randomLandscape(68135+index)
  const {rect,disc}=canvasTools(p)
  p.save()
  // Source-atop preserves the light level already packed into the alpha.
  p.globalCompositeOperation='source-atop'
  const side=p.createLinearGradient(z,-h,z+w,-h)
  side.addColorStop(0,'#2e1b19ab')
  side.addColorStop(.044,'#462d2046')
  side.addColorStop(.165,'#38231c00')
  side.addColorStop(.881,'#4f321900')
  side.addColorStop(1,'#371d1154')
  rect(side,z,-h,w,h)
  const upper=p.createLinearGradient(z,-h,z+.044,-h+1.47)
  upper.addColorStop(0,'#1f110bb7')
  upper.addColorStop(.43,'#3519142c')
  upper.addColorStop(1,'#36211800')
  rect(upper,z,-h,w,2.741)
  const window=p.createLinearGradient(z,-3.63,z,-.013)
  window.addColorStop(0,index%3?'#1b120ebe':'#201a164c')
  window.addColorStop(.37,'#1f151126')
  window.addColorStop(.69,'#24181317')
  window.addColorStop(1,'#26191688')
  rect(window,z,-3.63,w,3.63)
  for(let i=0;i<49;i++) {
    const u=z+rand()*(w-.26)
    const drip=i%4?-h+rand()*.99:-3.426+rand()*.679
    rect(i%3?'#381b1814':'#fff2c615',u,drip,.048+rand()*.188,rand()*(.4-drip))
  }
  for(let i=0;i<110;i++) {
    const u=z+.29+rand()*(w-.58),v=-.36-rand()*(h-.75)
    disc(i%2?'#2817162b':'#f1e4cd27',u,v,.025+rand()*.146,.042+rand()*.13)
  }
  // Drainpipes sit on the building seams and cast a short offset shadow.
  rect('#41210f83',z+w-.233,-h,.19,h)
  rect('#4a4439',z+w-.369,-h,.156,h)
  rect('#a69977',z+w-.365,-h,.049,h)
  for(let y=.37;y<h;y+=2.44)rect('#674d31',z+w-.44,-y,.287,.114)
  p.globalCompositeOperation='destination-out'
  const street=p.createLinearGradient(0,-.386,0,-6.646)
  street.addColorStop(0,'#0000000a')
  street.addColorStop(.33,'#0000001b')
  street.addColorStop(1,'#00000000')
  rect(street,z,-6.646,w,6.646)
  p.restore()
}
