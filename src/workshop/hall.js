const iron=0x343936, trim=0x666652, flange=0x37484a, pale=0xada18d
const ochre=0xb88e3e

// The apertures on the western wall are real openings in the shadow caster.
// Only the heavier steel mullions interrupt the low afternoon sun.
function glazing(w,x,bottom,top,width,warm) {
  const h=top-bottom, y=(bottom+top)/2
  const sill=warm?.19:.116
  w.section(warm?'sun':'sky',(x+9)/6,4,x,y,-.09,width,h,warm?1.93:1.14)
  for(const s of [-1,1]) {
    w.box(iron,x+s*(width*.5-.043),y,.017,.106,h,.215,'cast')
    w.box(trim,x,y+s*(h*.5-.045),.024,width,.105,.212,'cast')
  }
  for(let i=1;i<8;i++) {
    const strong=i===4 && !(warm && x===3)
    w.box(iron,x+width*(i/8-.5),y,.028,strong?.102:.034,h,
      strong?.157:.046,strong?'cast':'solid')
  }
  for(let i=1;i<6;i++) {
    const strong=i===3
    w.box(iron,x,bottom+h*i/6,.036,width,strong?.087:.029,strong?.166:.074,strong?'cast':'solid')
  }
  w.box(pale,x,bottom-sill/2,.132,width+.25,sill,.39,'cast')
  w.box(0x675e51,x,bottom-sill-.026,.087,width+.15,.048,.216)
}

function wall(w, side) {
  const west=side==='west'
  const openings=west||side==='east'
  function masonry(x1,y1,x2,y2,shade=1) {
    w.face(0xfffaf0,(x1+x2)/2,(y1+y2)/2,0,x2-x1,y2-y1,'wall',
      [x1/6,y1/7.2,x2/6,y2/7.2],.87*shade,shade)
  }
  for(let j=0;j<4;j++) {
    const x=(j-1.5)*6
    if(openings) {
      const bottom=west?1.69:4.19
      const top=west?6.33:6.25
      masonry(x-3,0,x+3,bottom)
      masonry(x-3,top,x+3,7.2,.92)
      for(const s of [-1,1]) masonry(x+s*2.83-.17,bottom,x+s*2.83+.17,top)
      glazing(w,x,bottom,top,5.32,west)
    } else masonry(x-3,0,x+3,7.2)
  }
  for(let j=0;j<=4;j++) {
    const x=6*j-12
    w.box(0x817766,x,3.55,.09,.394,7.1,.24,'cast',.65)
    w.box(flange,x,3.34,.213,.137,6.68,.22,'cast')
    w.box(0x4c5754,x,3.34,.341,.31,6.68,.049,'cast')
    w.box(0x273333,x,.19,.278,.456,.38,.28,'metal')
    for(const y of [.42,3.31,6.17]) {
      w.box(iron,x,y,.382,.364,.24,.051,'metal')
      for(const d of [-1,1]) w.tube(0x787263,[x+d*.126,y,.4],[x+d*.126,y,.425],.032,.032,5)
    }
    w.box(iron,x,6.57,.289,.471,.231,.536,'cast')
  }
  w.box(0x333830,0,.109,.04,24,.218,.088)
  // Two long runs of galvanised conduit with locking clips.
  const y=west?1.29:5.86
  if(side!=='east') {
    for(const offset of [0,.148]) w.tube(0x786852,[-11.87,y+offset,.422],[11.87,y+offset,.422],.035)
    for(let i=-11;i<12;i+=2) w.box(iron,i,y+.074,.429,.084,.257,.122,'metal')
  }
}

function shutters(north) {
  const w=north.at(0,0,.54)
  w.box(0x1c2526,0,2.4,-.115,8.52,4.8,.15)
  for(const x of [-4.16,4.16]) {
    w.box(0x56554b,x,2.41,.006,.173,4.82,.38,'cast')
    for(let i=0;i<6;i++) {
      const y=.18+.24*i
      w.box(i%2?ochre:iron,x,y,.211,.176,.24,.027)
    }
  }
  for(let j=0;j<4;j++) {
    const x=2.022*(j-1.5)
    w.section('door',j,4,x,2.31,.02,2.019,4.57)
    w.section('sky',j,4,x,3.47,.038,1.888,.974,.769)
    for(const s of [-1,1]) {
      w.box(0x364844,x+s*.982,2.31,.063,.078,4.56,.083,'metal')
      w.box(0x303936,x,3.47+s*.49,.067,1.91,.083,.107,'metal')
      w.box(iron,x+s*.326,3.47,.087,.042,.97,.074,'metal')
    }
    w.box(flange,x,.11,.08,1.96,.21,.115,'metal')
    w.box(iron,x,3.47,.094,1.926,.053,.077,'metal')
    for(const y of [.425,2.44]) {
      w.box(0x282f2a,x-.895,y,.158,.318,.074,.059,'metal')
      w.box(0x737464,x-.834,y,.191,.051,.172,.051,'metal')
    }
    const a=j%2===0?.91:-.91
    w.beam(0x526159,[x-a,.252,.117],[x+a,2.91,.117],.139,.091,'metal')
    w.box(0x897758,x,4.71,.085,.38,.256,.19,'metal')
  }
  w.box(iron,0,4.72,.089,10.48,.152,.213,'cast')
  w.box(0x77807a,0,4.819,.155,10.65,.048,.262,'metal')
  for(const side of [-1,1]) {
    w.pipe(0xa89977,[[side*.19,1.12,.08],[side*.19,1.12,.215],
      [side*.19,1.56,.215],[side*.19,1.56,.08]],.029)
  }
  w.print('bay',0,4.301,.144,1.94,.571,0xffefda,.853)
}

function roof(w) {
  for(const side of [-1,1]) {
    const x=side*12
    const points=[[0,9.12,-12],[x,7.15,-12],[x,7.15,12],[0,9.12,12]]
    w.quad(0x5d5547,side===1?points:points.reverse(),'cast')
    for(let i=1;i<13;i++) {
      w.box(i%3===0?iron:0x493f33,i*side,9.01-.164*i,0,i%3===0?.128:.093,.168,24,'cast')
    }
  }
  // Triangular steel roof trusses and diagonal web members.
  for(const z of [-11.74,-6,0,6,11.74]) {
    w.box(flange,0,6.77,z,23.89,.179,.168,'cast')
    w.box(0x272d2c,0,6.652,z,23.83,.061,.291,'cast')
    for(const side of [-1,1]) {
      w.beam(flange,[0,8.95,z],[side*11.86,7.01,z],.234,.163,'cast')
      for(let j=0;j<6;j++) {
        const a=side*2*j, b=side*(2*j+1)
        w.beam(iron,[a,6.78,z],[b,8.92-Math.abs(b)*.165,z],.102,.095,'cast')
        w.beam(iron,[b,8.92-Math.abs(b)*.165,z],[side*(2*j+2),6.78,z],.102,.095,'cast')
        w.box(0x505242,b,8.86-Math.abs(b)*.165,z,.248,.18,.19,'metal')
      }
    }
    w.box(iron,0,7.9,z,.129,2.21,.135,'metal')
  }
  for(const side of [-1,1]) {
    const g=w.at(0,0,-12*side,side===1?0:Math.PI)
    g.quad(0x857a66,[[-12,7.19,0],[12,7.19,0],[.01,9.12,0],[-.01,9.12,0]],'cast')
  }
}

function overhead(w) {
  // Twin fluorescent tubes over the inspection bay are reflected in the
  // paint as broad cool highlights. Shorter pendants serve the benches.
  for(const side of [-1,1]) {
    const x=3.12*side
    w.box(0x564f42,x,6.37,0,.125,.11,23.84,'metal')
    for(const z of [-7.34,-2.46,2.46,7.34]) {
      for(const d of [-1,1]) w.tube(iron,[x,6.4,z+d*1.12],[x,5.44,z+d*1.12],.013)
      w.box(0x968e78,x,5.43,z,.413,.163,3.27,'solid')
      for(const d of [-1,1]) {
        w.tube(0xd9f4f3,[x+.101*d,5.314,z-1.55],[x+.101*d,5.314,z+1.55],.045,.045,6,'lamp')
      }
    }
  }
  for(const side of [-1,1]) for(const x of [-9,-3,3,9]) {
    const z=side*9.39, y=4.886
    w.tube(0x2d2723,[x,y,z],[x,7.46,z],.017)
    w.tube(iron,[x,y-.17,z],[x,y+.12,z],.112,.094,9)
    w.tube(0x29443f,[x,y-.417,z],[x,y-.16,z],.416,.128,14,'solid')
    w.tube(0xffcd85,[x,y-.426,z],[x,y-.42,z],.383,.383,14,'lamp')
    w.tube(0xffe5b3,[x,y-.49,z],[x,y-.424,z],.096,.125,8,'lamp')
  }
}

function signage(south) {
  south.box(0x28251e,0,4.21,.532,5.72,1.27,.172,'metal')
  south.print('service',0,4.21,.628,5.63,1.184,0xffffff,.82)
  const clock=south.at(4.87,3.98,.29)
  clock.tube(0x2f3936,[0,0,-.213],[0,0,.092],.526,.497,24)
  clock.dial('clock',0,0,.096,.461,.64,28)
  clock.loop(0x514839,0,0,.123,.458,.043,28)
}

export function buildHall(w) {
  const north=w.at(0,0,-12)
  const south=w.at(0,0,12,Math.PI)
  const west=w.at(-12,0,0,Math.PI/2)
  const east=w.at(12,0,0,-Math.PI/2)
  wall(north,'north')
  wall(south,'south')
  wall(west,'west')
  wall(east,'east')
  shutters(north)
  signage(south)
  roof(w)
  overhead(w)
  return {north,south,east,west}
}
