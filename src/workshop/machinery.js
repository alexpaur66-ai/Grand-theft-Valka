const pine=0x42655b, sage=0x637c6c, dark=0x242c2a, base=0x464d43
const gold=0xb38932, steel=0x9b9e8e, brass=0xb19556, red=0x9b3820

function handwheel(w,x,y,z,r) {
  w.tube(dark,[x,y,z-.128],[x,y,z+.016],r*.236)
  w.loop(steel,x,y,z,r,.016,13)
  for(let i=0;i<3;i++) {
    const a=2*Math.PI*i/3+.315
    w.tube(steel,[x,y,z],[x+r*Math.cos(a),y+r*Math.sin(a),z],.015)
  }
  w.tube(dark,[x+r*.951,y+r*.3,z],[x+r*.951,y+r*.3,z+.094],.017,.026)
}

function lathe(w) {
  w.shade(0,.744,4.811,2.316)
  w.box(dark,0,.153,.618,3.634,.193,1.116,'solid',.46)
  w.box(pine,0,.949,.61,3.698,.217,1.157,'cast')
  for(const side of [-1,1]) {
    const x=side*1.262
    w.box(pine,x,.546,.615,.891,.737,1.072,'cast',.67)
    w.box(base,x,.521,1.155,.733,.569,.081)
    for(let i=0;i<4;i++) w.box(dark,x,.41+i*.071,1.202,.434,.023,.02)
  }
  w.box(steel,0,1.111,.657,3.231,.123,.23,'metal')
  w.tube(steel,[-1.533,.916,1.224],[1.624,.916,1.224],.064,.064,12)
  w.tube(base,[-1.533,.769,1.178],[1.624,.769,1.178],.039)
  w.box(sage,-1.34,1.475,.677,.865,.868,.927,'cast')
  w.box(pine,-1.34,1.914,.677,.862,.095,.929)
  w.box(dark,-1.34,1.554,1.168,.713,.318,.074)
  w.dial('meter',-1.459,1.549,1.214,.121,.81)
  for(let i=0;i<3;i++) {
    const x=-1.259+i*.101
    w.tube(i===2?red:brass,[x,1.536,1.188],[x,1.536,1.248],.038)
  }
  w.tube(dark,[-.91,1.554,.644],[-.784,1.554,.644],.29,.29,14)
  w.tube(steel,[-.781,1.554,.644],[-.601,1.554,.644],.246,.246,14)
  w.tube(steel,[-.603,1.554,.644],[1.083,1.554,.644],.046)
  w.box(pine,1.326,1.331,.642,.546,.465,.551)
  w.tube(sage,[.979,1.554,.644],[1.651,1.554,.644],.149,.173,10)
  w.tube(dark,[1.6,1.554,.644],[1.718,1.554,.644],.22)
  w.tube(brass,[.784,1.554,.644],[1.081,1.554,.644],.061,.121)
  w.box(sage,.156,1.016,1.225,.804,.443,.346,'cast')
  w.box(base,.146,1.272,.911,.603,.11,.853)
  w.box(pine,.146,1.408,.874,.423,.177,.33)
  w.tube(dark,[.184,1.464,.877],[.373,1.791,.885],.026)
  w.tube(red,[.37,1.763,.885],[.407,1.832,.887],.043)
  handwheel(w,.035,.94,1.512,.198)
  handwheel(w,.437,1.054,1.512,.105)
  handwheel(w,-1.361,1.242,1.248,.135)
  w.print('manual',0,2.963,.067,2.534,1.216,0xfffdf1,.74)
  w.box(base,0,3.652,.427,2.774,.13,.244)
  w.box(0xf4eece,0,3.568,.423,2.646,.066,.136,'lamp')
  for(const side of [-1,1]) w.box(steel,side*1.1,3.661,.213,.093,.132,.426,'metal')
}

function drill(w) {
  w.shade(0,0,1.544,1.21)
  w.box(base,0,.122,0,.723,.214,.726,'cast')
  w.tube(pine,[0,.183,0],[0,.542,0],.238,.143,10,'solid')
  w.tube(steel,[0,.52,0],[0,2.07,0],.107,.107,12)
  w.box(base,0,1.067,.277,.553,.081,.873,'metal')
  w.box(sage,0,1.971,.115,.513,.404,1.069,'cast')
  w.box(pine,0,2.244,.098,.597,.146,1.158,'solid')
  w.tube(steel,[0,1.784,.403],[0,1.499,.403],.077,.057,10)
  w.tube(dark,[0,1.494,.403],[0,1.234,.403],.021)
  w.tube(gold,[.272,1.903,.156],[.397,2.044,.378],.038)
  w.tube(dark,[.398,2.045,.381],[.441,2.106,.478],.061)
  w.print('tab5',0,2.006,.655,.269,.111)
}

function winch(w,z) {
  w.box(gold,0,5.213,z,.888,.512,.521,'cast')
  w.box(dark,0,5.087,z,.914,.118,.569,'metal')
  for(let j=0;j<5;j++) {
    const x=-.296+.139*j
    w.beam(dark,[x,5.108,z+.273],[x+.123,5.426,z+.273],.041,.029)
  }
  for(const sign of [-1,1]) w.tube(dark,[.107*sign,5.038,z],[.089*sign,3.591,z],.018)
  w.tube(gold,[0,3.418,z-.081],[0,3.418,z+.081],.189,.189,9)
  w.tube(base,[0,3.418,z+.081],[0,3.418,z+.12],.073)
  w.pipe(dark,[[0,3.254,z],[0,3.096,z],[-.076,3.029,z],[-.096,2.94,z],
    [0,2.886,z],[.102,2.941,z],[.112,3.038,z]],.031)
}

function electrical(w,x) {
  w.box(base,x,1.868,.442,.708,.987,.392,'metal')
  w.box(0x78817c,x,1.852,.658,.623,.911,.054)
  w.print('tab5',x,2.054,.696,.356,.166)
  w.box(dark,x+.15,1.645,.713,.079,.208,.056,'metal')
  for(let i=0;i<3;i++) {
    const d=x+i*.119-.121
    w.pipe(0x524c41,[[d,2.318,.461],[d,3.145,.461],[d+.116,3.29,.438],[d+.362,3.447,.421],[d+.362,5.881,.421]],.027)
  }
  for(let j=0;j<3;j++) w.box(0x463c2d,x+.352,3.911+j*.611,.417,.412,.064,.089)
}

export function machines(world,{north,south,east,west}) {
  lathe(east.at(2.396,0,.461))
  drill(east.at(4.723,0,1.283,-.324))
  drill(north.at(-4.482,0,1.781,.833))
  electrical(south,-4.641)
  electrical(north,-7.232)
  for(const sign of [-1,1]) {
    const x=sign*9.273
    world.box(base,x,5.763,0,.15,.457,23.09,'cast')
    world.box(0x765627,x,5.537,0,.45,.101,23.09,'metal')
    for(const z of [-11.1,-6,0,6,11.1]) world.box(base,x,6.181,z,.191,.818,.148)
  }
  winch(world.at(9.273,0,0,-Math.PI/2),0)
  winch(world.at(-9.273,0,-5.471,Math.PI/2),0)
  // High service mains, with several drops to the benches.
  for(const room of [west,east,north,south]) {
    room.tube(0x88422b,[-11.46,6.411,.518],[11.463,6.411,.518],.069,.069,8)
    for(const x of [-11.18,-5.67,5.67,11.18]) {
      room.tube(0x3e3224,[x-.057,6.411,.518],[x+.057,6.411,.518],.098)
    }
  }
}
