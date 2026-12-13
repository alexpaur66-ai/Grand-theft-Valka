// At river distance the crest of the hill occupies less than a few hundred
// pixels. The cathedral, flying buttresses and palace terraces share the
// atlas used by the hills and their reflection. Its blue excess encodes the
// strength of the floodlights independently of the warm stone seen by day.
export function hilltop(p,{box,round,polygon,roof}) {
  const shadow='#584339',tile='#863e23',slate='#353937',lead='#232a26'
  const light='#c692eb',stone='#966dce',glow='#a56ac6',flame='#9247f9'
  const corner='#e1c0a1',mid='#a78161',glass='#352f2a'
  function wash(y0,y1,bright,dark) {
    const g=p.createLinearGradient(0,y0,0,y1)
    g.addColorStop(0,bright)
    g.addColorStop(1,dark)
    return g
  }
  function shaft(x,y,w,h,color) {
    const stonework=color===stone?wash(y+h*.22,y+h,'#a16eff','#8059a1'):color
    box(stonework,x-w*.5,y,w,h)
    box(shadow,x+w*.24,y,w*.26,h)
    box(light,x-w*.5,y,w*.087,h)
  }
  function finial(x,y,h) {
    box('#885078',x-.139,y,.278,h)
    box('#a96d32',x-h*.244,y+h*.681,h*.489,.249)
    round(flame,x,y+h*.21,.298,.36)
  }
  function ridge(x,y,r,h) {
    polygon(lead,[[x-r,y],[x,y+h],[x+r,y]])
    polygon(wash(y,y+h,'#515abc','#3c434c'),[[x-r,y],[x,y+h],[x-r*.14,y]])
    box(lead,x-r-.11,y,2*r+.22,.31)
  }
  function arch(x,y,r,h,lamp=false) {
    const a=y+h-r*1.16
    polygon(glow,[[x-r-.29,y],[x-r-.29,a],[x,a+r*1.24+.37],[x+r+.29,a],[x+r+.29,y]])
    polygon(glass,[[x-r,y],[x-r,a],[x,y+h],[x+r,a],[x+r,y]])
    box('#392272',x-r*.89,y+.12,r*.54,a-y-.26)
    if(lamp) {
      box(glow,x-.58*r,y+.18,1.16*r,a-y-.34)
      round(flame,x,a,r*.52,r*.54)
    }
    box(glow,x-.109,y,.218,a-y)
    box(light,x-r-.19,y-.29,2*r+.38,.31)
  }

  // Nave and chevet. The warmer facets face the first band of uplights
  // while the unlit roof breaks into a cool plane against the sky.
  box(stone,-33,-11,61,21.47)
  roof(slate,-34,10.27,63,9.54,6.1)
  roof(wash(10.54,19.5,'#535ec4','#494a48'),-33.4,10.54,59.6,8.98,6.43)
  for(let i=0;i<20;i++)box('#252b365e',-26.7+i*2.29,10.62,.26,9.04)
  polygon(lead,[[17,19.51],[27.19,10.25],[20.18,10.25]])
  box(lead,-28.23,19.56,48.69,.69)
  for(let i=0;i<=22;i++)box('#725343',-27.6+i*2.12,19.93,.29,.882)
  for(let i=0;i<15;i++){
    const x=-31.6+i*3.73
    if(i%2===1) {
      box(shadow,x+.15,11.66,1.48,1.51)
      box('#8d704e',x+.46,11.81,.469,1.08)
      ridge(x+.91,13.01,1.14,1.7)
    }
    arch(x+1.89,1.36,1.085,7.88,i%4===2)
    shaft(x,.15,1.084,10.72,light)
    ridge(x,10.65,.824,3.16)
    box(stone,x-1.11,-4.19,2.33,4.78)
    polygon(light,[[x-1.19,-1.57],[x-.169,5.47],[x+.31,5.47],[x+.949,-1.57]])
  }
  box(corner,-33,.843,58,.58)
  box(shadow,-33,.59,58,.31)
  for(let i=0;i<9;i++) {
    const x=-32+i*5.94
    shaft(x,-6.4,2.11,9.74,stone)
    ridge(x,2.91,1.42,4.46)
    finial(x,7.22,1.43)
    roof(tile,x+1.21,-2.06,3.58,3.33,1.77)
  }
  shaft(2.7,19.56,1.98,3.62,mid)
  ridge(2.7,22.59,1.48,6.42)
  finial(2.7,28.69,1.8)

  // Narrow western towers, paired with the higher copper clock tower.
  for(const x of [16.12,25.49]) {
    shaft(x,-5.61,8.164,22.89,stone)
    for(const y of [-.27,9.16,16.84])box(light,x-4.26,y,8.52,.61)
    for(const s of [-1,1]) {
      arch(x+s*1.519,.52,1.03,7.38,true)
      arch(x+s*1.519,10.39,1.072,5.62)
      shaft(x+s*3.58,-2.69,.72,21.86,light)
      ridge(x+s*3.58,18.77,.83,4.64)
      finial(x+s*3.58,23.12,.99)
    }
    ridge(x,17.41,4.09,15.39)
    box('#967650',x-.59,28.34,1.18,.28)
    finial(x,32.56,2.43)
  }
  p.save()
  p.translate(-15,0)
  shaft(0,-7.42,11.51,28.3,stone)
  shaft(4.39,-7.42,2.68,27.56,shadow)
  for(const y of [4.23,12.89,19.24]) {
    box(shadow,-5.99,y-.41,11.98,.47)
    box(light,-6.14,y,12.28,.739)
  }
  for(const s of [-1,1]){
    shaft(s*5.12,-2.51,.939,23.47,light)
    ridge(s*5.12,20.69,1.05,4.74)
    arch(s*2.23,5.61,1.336,6.29)
  }
  round(lead,-.9,16.16,2.5,2.74)
  round(flame,-.9,16.16,2.05,2.21)
  round('#4e3f2b',-.9,16.16,1.59,1.76)
  box(flame,-1.02,16.01,.274,1.68)
  box(flame,-1.98,16.01,1.13,.28)
  roof(slate,-5.843,20.16,11.68,2.67,1.29)
  const copper=p.createLinearGradient(-4.2,0,4.3,0)
  copper.addColorStop(0,'#344360')
  copper.addColorStop(.29,'#7083db')
  copper.addColorStop(.63,'#4153a8')
  copper.addColorStop(1,'#252f28')
  p.fillStyle=copper
  p.beginPath()
  p.moveTo(-4.32,22.49)
  p.bezierCurveTo(-4.7,26.1,-1.12,26.4,-1.24,29.16)
  p.lineTo(1.24,29.16)
  p.bezierCurveTo(1.12,26.4,4.7,26.1,4.32,22.49)
  p.fill()
  shaft(0,29.03,2.42,3.31,glow)
  box(lead,-1.46,28.48,2.92,.63)
  round(copper,0,32.31,1.86,1.68)
  ridge(0,33.13,1.26,3.129)
  finial(0,36.15,2.87)
  p.restore()

  // Palace wings step down either side of the cathedral. Keep the rows of
  // warm windows uneven to suggest occupied rooms amongst the dark offices.
  for(const [x,y,w] of [[-61,-6,26],[-36,-2.75,24],[-13,-5.44,33],[19,-4.18,20],[38,-7.24,20]]) {
    box(wash(y-.37,y-9.56,'#b398dc','#a0877c'),x,y-13.26,w,13.55)
    box('#74523c',x+w-2.472,y-13.26,2.471,13.62)
    box('#b38cc5',x-.094,y-.6,w+.18,.73)
    roof(wash(y,y+3.54,'#8b4d86',tile),x-.36,y+.11,w+.72,3.54,3.12)
    for(let j=1;j<w-1;j+=2.17) {
      box(shadow,x+j,y+.19,.47,1.11)
      if(j%7<1.86)box(light,x+j-.76,y-9.48,.487,8.91)
      for(let k=0;k<3;k++) {
        const lit=Math.sin(j*1.88+x+k*3.91)
        box(lit>.79?flame:lit>.43?glow:shadow,x+j,y-3-k*2.94,.918,1.93)
      }
    }
  }
}
