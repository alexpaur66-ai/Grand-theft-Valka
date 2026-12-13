const walnut=0x8f6138, splitCane=0xbe935b, iron=0x2e3433, cord=0x8c785d
const quarter=Math.PI*.5

function pennant(section,x,z,h,key) {
  const w=section.at(x,z,h)
  w.rod([0,3.952,0],[-1.054,3.952,0],.025,splitCane)
  w.rod([0,3.806,0],[0,4.022,0],.071,iron,6)
  w.rod([0,3.808,0],[-.637,3.952,0],.016,iron)
  w.ribbon(key,-.931,-.087,3.924,0,1.355,.018,.045,10)
}

// On the two river corners the outer verge and the parapet are different
// heights. Use the actual anchor height rather than planting legs in mid-air.
function direction(section,x,z,h,width,top,bottom) {
  const w=section.at(x,z,h)
  const height=width*.462
  w.board('turn',0,top-height*.5,0,width,height)
  for(const s of [-1,1]){
    const u=s*width*.297
    w.board(null,u,(top+bottom)*.5-.032,-.066,.084,top-bottom-.064,.077,walnut)
    if(bottom<.2){
      w.board(null,u,.184,-.171,.111,.071,.396,walnut)
      w.rod([u,.2,-.31],[u,top-.356,-.06],.027,walnut)
    }else if(bottom<.7){
      // Clamp the board to the ironwork on top of the river parapet.
      w.rod([u,1.057,-.058],[u,1.057,-.238],.026,iron)
      w.rod([u,.698,-.058],[u,1.043,-.238],.017,iron)
    }
  }
}
function marker(section,x,z,h,key,size,base=.149) {
  const w=section.at(x,z,h)
  const y=key==='warning'?1.419:1.128
  w.board(null,0,(y+base)*.5,-.058,.067,y-base,.07,walnut)
  w.board(key,0,y,0,size,size*1.2)
  if(base<.2)w.board(null,0,.198,-.058,.316,.095,.24,iron)
}

export function oldTown(section) {
  // Bolt these two to the portal bollards, well outside the tram gauge.
  for(const s of [-1,1])direction(section,3.13*s,-84.357,0,1.58,1.668,.72)
  marker(section,5.276,-32.942,.15,'warning',.46,.71)
  pennant(section,15,-71.14,quarter,'red')
}

export function riverEntry(section) {
  pennant(section,121,-71.14,quarter,'navy')
  marker(section,172,-71.625,quarter+.088,'warning',.729)
  for(const z of [-80.08,-75.889])direction(section,220.318,z,quarter,2.026,1.908,.67)
}

export function parkCorner(section) {
  marker(section,205.632,174,Math.PI+.092,'warning',.729)
  for(const x of [210.38,214.64])direction(section,x,220.362,Math.PI,2.004,1.537,.147)
  pennant(section,171.6667,220.86,-quarter,'navy')
}

export function westCorner(section) {
  marker(section,39.147,207.615,-quarter+.073,'warning',.729)
  for(const z of [211.328,215.44])direction(section,-6.362,z,-quarter,1.968,1.525,.147)
}

export function homeStraight(section) {
  marker(section,6.45,146.33,.12,'hundred',.714)
  marker(section,6.45,96.33,.12,'fifty',.714)
}

export function quay(section,cloth) {
  // The stone piers occur every nine metres. Leave the taller twin lamp
  // posts and the promenade clear. These fasten to the caps of plain piers.
  for(const [i,key] of [
    [8,'czech'],[10,'clubFlag'],[22,'clubFlag'],[23,'czech'],
    [29,'czech'],[31,'clubFlag'],[37,'clubFlag'],[38,'czech']
  ]) {
    const z=-155+9*i
    const f=section.at(220.647,z)
    f.rod([0,1.218,0],[0,4.265,0],.037,splitCane,6)
    for(const y of [1.304,4.192])f.rod([0,y-.074,0],[0,y+.074,0],.052,iron,6)
    cloth.flag(key,f.pt(-.038,4.121),Math.PI-.232,1.523,.989)
  }
  for(const [z,key] of [[-62.75,'river'],[45.25,'club'],[108.25,'welcome'],[180.25,'fans']]){
    const w=section.at(220.339,z,quarter)
    w.ribbon(key,-2.047,2.047,1.074,0,.604,.053,.021)
    for(const s of [-1,1])for(const y of [.487,1.044]){
      w.rod([s*2.01,y,0],[s*2.25,y,-.219],.014,cord,3)
    }
  }
}

// The club hires two upstairs windows across Mostecká for a high cotton
// banner. Leave the tram street completely free of overhead fixtures.
export function overhead(section) {
  const w=section.at(68.12,-78,quarter)
  const span=9.57, half=4.72, y=7.72, sag=.616
  const edge=y-sag*(1-(half/span)**2)
  w.cord(-span,span,y,0,sag,.02,cord,18)
  w.ribbon('race',-half,half,edge-.023,0,1.471,sag*(half/span)**2,.059,26)
  for(const s of [-1,1]){
    w.rod([s*half,edge-1.433,0],[s*span,y-1.47,0],.012,cord,4)
    w.rod([s*half,edge-.054,0],[s*half,edge+.033,0],.028,iron)
  }
}

export function bunting(section) {
  // A single sweep of tricolour cloth above the approach to the final turn.
  const w=section.at(65.6667,214,-quarter)
  const span=9.56,y=7.92,sag=1.347
  const point=x=>y-sag*(1-(x/span)**2)
  w.cord(-span,span,y,0,sag,.018,cord,20)
  const colors=[0xc52c1f,0xffedcc,0x214663]
  for(let i=-10;i<=10;i++){
    const x=.767*i,l=x-.274,r=x+.274
    const a=w.pt(l,point(l),0),b=w.pt(r,point(r),0)
    const c=w.pt(x+.052,point(x)-.68-.066*Math.sin(i),.115*Math.sin(i*1.7))
    for(const [p,q] of [[a,b],[b,a]]){
      const k=section.point(p,'plain',0,0,colors[(i+11)%3])
      section.point(q,'plain',0,0,colors[(i+11)%3])
      section.point(c,'plain',0,0,colors[(i+11)%3],.83)
      section.indices.push(k,k+1,k+2)
    }
  }
}
