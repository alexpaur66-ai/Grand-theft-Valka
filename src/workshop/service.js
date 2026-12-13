const iron=0x323838, dark=0x171b1b, red=0x9a321e
const zinc=0x918d7a, nickel=0xbcb8a7

// The low trolley jack is parked just under the tools on the northern wall.
function jack(w) {
  w.shade(0,0,1.94,.907)
  for(const s of [-1,1]) {
    const z=s*.194
    w.beam(red,[-.622,.114,z],[.586,.194,z],.086,.164,'metal')
    for(const x of [-.536,.484]) {
      w.tube(iron,[x,.096,z],[x,.096,z+.085*s],.096,.096,9)
      w.tube(zinc,[x,.096,z+.086*s],[x,.096,z+.091*s],.05,.05,7)
    }
  }
  w.box(iron,.374,.121,0,.357,.14,.311)
  w.beam(red,[.257,.118,0],[-.424,.292,0],.227,.114,'metal')
  w.tube(iron,[-.448,.314,0],[-.448,.364,0],.159,.169,9)
  w.tube(red,[.518,.219,0],[.872,1.196,0],.032)
  w.tube(dark,[.872,1.196,0],[.955,1.418,0],.041)
}

function wheel(w) {
  w.shade(0,0,1.081,.691)
  const y=.359
  w.tube(dark,[0,y,-.106],[0,y,.102],y,y,18,'solid')
  w.tube(0x232524,[0,y,.101],[0,y,.147],y,.317,18,'solid')
  w.tube(0x353432,[0,y,.147],[0,y,.153],.246,.231,18,'solid')
  w.tube(nickel,[0,y,.156],[0,y,.162],.223,.213,18)
  w.tube(zinc,[0,y,.165],[0,y,.18],.186,.145,18)
  w.tube(iron,[0,y,.181],[0,y,.196],.072,.061,12)
  for(let i=0;i<8;i++) {
    const a=2*Math.PI*i/8
    const x=Math.sin(a)*.128, h=y+Math.cos(a)*.128
    w.tube(dark,[x,h,.178],[x,h,.185],.032,.032,7)
  }
}

function extractor(w) {
  w.box(iron,0,0,.156,1.258,1.258,.349,'cast')
  w.box(0x65685b,0,0,.363,1.168,1.168,.069,'metal')
  w.tube(0x373c39,[0,0,.398],[0,0,.482],.521,.512,18)
  w.dial('fan',0,0,.492,.482)
  for(const x of [-.47,.47]) for(const y of [-.47,.47]) {
    w.box(zinc,x,y,.431,.071,.071,.085,'metal')
  }
}

function sawhorse(w) {
  w.shade(0,0,2.38,1.221)
  w.box(0x8e6e42,0,.864,0,1.98,.158,.15)
  for(const s of [-1,1]) {
    for(const d of [-1,1]) {
      w.beam(0xb18a54,[.782*s,.031,.348*d],[.682*s,.85,.047*d],.087,.097)
    }
    w.box(0x594731,0,.303,.252*s,1.551,.063,.071)
    w.box(iron,s*.661,.876,0,.116,.159,.169,'metal')
  }
}

export function serviceDetails({north,south,east,west}) {
  jack(north.at(6.519,0,2.273,-.266))
  extractor(north.at(-9.388,4.24,.043))
  extractor(south.at(-9.648,4.254,.064))
  wheel(east.at(-3.941,0,1.761,.372))
  wheel(east.at(-3.179,0,1.902,-.087))
  wheel(west.at(-7.117,0,1.812,-.376))
  sawhorse(west.at(-1.631,0,1.611,-.041))
  sawhorse(south.at(10.811,0,1.927,1.218))
  west.print('tab5',-6.615,.984,.01,.244,.134)
  // Brushed copper and steel stock in the space below the west windows.
  for(let i=0;i<4;i++) {
    const y=.983+(i%2)*.064, z=1.621+Math.floor(i/2)*.062
    west.tube(i<2?0xa35f34:zinc,[-2.88,y,z],[-.439+i*.17,y,z],.032,.032,8)
  }
}
