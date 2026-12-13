import { pavingRandom } from '../paving-materials.js'

const iron=0x323834, steel=0x777e70, bright=0xbab9a4, black=0x1c201f
const wood=0x967144, oak=0xb99365, green=0x3f615a, sage=0x788375
const clay=0x92432c, fire=0xa02f21, yellow=0xc39335, blue=0x345768

function cupboard(w,x,y,z,width,height,depth,paint,rows) {
  w.box(iron,x,y+height/2,z,width,height,depth,'solid',.55)
  const front=z+depth/2
  for(let i=0;i<rows;i++) {
    const cy=y+(i+.5)*height/rows
    w.box(paint,x,cy,front,width-.039,height/rows-.021,.058,'solid',.91)
    const py=cy+height*.31/rows
    w.box(steel,x,py,front+.05,width*.77,.034,.05,'metal')
    w.box(bright,x,py+.016,front+.064,width*.77,.012,.029,'metal')
    if(i===rows-1) w.box(0xd1c59c,x+width*.29,cy,front+.035,width*.14,.043,.012)
  }
}

function cans(w,x,y,z,count,seed) {
  const rand=pavingRandom(seed)
  const palette=[clay,green,0xb4a681,0x676455,blue,yellow,0x644539]
  for(let i=0;i<count;i++) {
    const height=.18+rand()*.21, center=x+i*.231, r=.082+rand()*.025
    const tint=palette[Math.floor(rand()*palette.length)]
    w.tube(tint,[center,y,z],[center,y+height,z],r,r,8,'solid')
    w.tube(steel,[center,y+height,z],[center,y+height+.018,z],r+.008,r+.008,8)
    if(i%3!==0) w.print(i%2?'tab0':'tab2',center,y+height*.54,z+r+.002,r*1.52,height*.336)
  }
}

function vice(w,x,y,z) {
  w.tube(iron,[x,y,z],[x,y+.073,z],.163,.111,10)
  w.box(blue,x,y+.139,z,.342,.161,.207,'metal')
  for(const s of [-1,1]) {
    w.box(blue,x+s*.121,y+.243,z,.076,.094,.227,'metal')
    w.box(steel,x+s*.115,y+.292,z,.079,.029,.234,'metal')
  }
  w.tube(steel,[x-.214,y+.173,z],[x+.242,y+.173,z],.029)
  w.tube(bright,[x+.221,y-.031,z-.05],[x+.221,y+.245,z+.025],.013)
}

function workbench(w,paint,variation=0) {
  const tool=variation===1?'manual':'tools'
  w.shade(0,.61,4.9,2.1)
  w.face(0x151b18,0,1.4,.011,4.67,3.66,'shade')
  w.box(iron,0,.857,.618,3.71,.075,1.07,'cast')
  w.box(wood,0,.941,.618,3.8,.112,1.12,'cast')
  w.box(oak,0,.976,1.175,3.808,.039,.037)
  for(const s of [-1,1]) {
    const x=s*1.749
    for(const z of [.163,1.074]) w.box(iron,x,.424,z,.099,.847,.105,'metal',.56)
    w.box(iron,x,.16,.617,.085,.09,.897,'metal')
    w.box(paint,x,1.69,.184,.076,1.761,.094,'metal')
  }
  cupboard(w,-1.23,.093,.706,.814,.715,.788,paint,variation===1?3:5)
  cupboard(w,1.213,.093,.706,.852,.715,.788,paint,4)
  w.box(0x504839,0,.179,.618,1.642,.066,.769)
  w.box(0x49443a,.121,.351,.612,.713,.303,.497)
  w.print('tab3',.122,.348,.868,.253,.099)
  w.box(iron,0,1.866,.104,3.307,1.244,.113)
  w.print(tool,0,1.866,.168,3.218,1.151,0xfffcf4,variation===1?.585:.897)
  w.box(0x81725b,0,2.541,.325,3.746,.079,.609)
  w.box(0x302d28,0,2.477,.527,3.425,.059,.128)
  w.box(0xffe6ae,0,2.443,.527,3.33,.038,.086,'lamp')
  for(const s of [-1,1]) {
    w.box(paint,s*1.434,2.862,.291,.736,.575,.523)
    w.box(steel,s*1.434,2.689,.579,.352,.029,.059,'metal')
  }
  if(variation===0) cans(w,-.817,2.582,.414,8,145)
  else {
    w.box(0xa1865b,-.593,2.765,.351,.61,.364,.416)
    w.print('tab2',-.611,2.764,.566,.291,.131)
    cans(w,.145,2.582,.417,4,914)
  }
  vice(w,variation===0?1.314:-1.295,1,1.024)
  cans(w,variation===0?-1.553:.74,1,.434,4,160+variation)
  w.box(fire,.089,1.125,.681,.666,.235,.327,'metal')
  w.box(iron,.089,1.253,.681,.681,.043,.342)
  w.pipe(black,[[-.033,1.269,.69],[-.033,1.357,.69],[.211,1.357,.69],[.211,1.269,.69]],.021)
  for(const x of [-.114,.308]) w.box(bright,x,1.19,.86,.047,.085,.027,'metal')
}

function trolley(w,paint) {
  w.shade(0,0,1.745,1.33)
  for(const x of [-.377,.377]) for(const z of [-.246,.246]) {
    w.tube(black,[x-.047,.09,z],[x+.047,.09,z],.088,.088,8,'solid')
  }
  cupboard(w,0,.146,0,.986,.838,.682,paint,6)
  w.box(iron,0,1.012,0,1.067,.064,.751)
  w.box(0x4c4940,0,1.044,0,1,.027,.69,'metal')
  w.pipe(steel,[[.492,.923,-.29],[.65,.923,-.29],[.65,.923,.29],[.492,.923,.29]],.025)
  for(let i=0;i<3;i++) {
    const z=(i-1)*.151
    w.tube(bright,[-.34,1.065,z],[.072,1.065,z+.065],.015,.024,5)
  }
}

function stool(w) {
  w.shade(0,0,.944,.942)
  for(const i of [-1,1]) for(const j of [-1,1]) {
    w.tube(steel,[i*.225,.012,j*.225],[i*.168,.694,j*.168],.019)
  }
  for(const side of [-1,1]) {
    w.tube(iron,[side*.199,.293,-.203],[side*.199,.293,.203],.017)
    w.tube(iron,[-.203,.293,side*.199],[.203,.293,side*.199],.017)
  }
  w.tube(wood,[0,.675,0],[0,.746,0],.283,.279,12,'solid')
  w.tube(0x754134,[0,.746,0],[0,.811,0],.271,.261,12,'solid')
}

function drum(w,paint) {
  w.shade(0,0,1.16,1.12)
  w.tube(paint,[0,.009,0],[0,.915,0],.325,.325,16,'solid')
  for(const y of [.029,.297,.644,.914]) {
    const tint=y>.9?steel:paint
    w.tube(tint,[0,y-.026,0],[0,y+.004,0],.341,.34,16,'metal',y>.9)
  }
  w.tube(iron,[.168,.923,.124],[.168,.958,.124],.048)
  w.tube(0xb3a081,[0,.326,0],[0,.587,0],.328,.328,16,'solid',false)
  w.print('tab0',0,.457,.334,.298,.137)
}

function hose(w,x,y,z,col) {
  for(let j=0;j<3;j++) {
    w.loop(col,x,y-.317,z+.048*j,.343-j*.021,.022,18,'solid')
  }
  w.box(steel,x,y,z-.076,.123,.123,.361,'metal')
  w.pipe(col,[[x+.281,y-.451,z],[x+.152,y-.891,z],[x+.145,y-1.189,z],
    [x+.21,y-1.343,z]],.022,5,'solid')
  w.tube(bright,[x+.21,y-1.343,z],[x+.24,y-1.423,z],.047,.031,6)
}

function compressor(w) {
  w.shade(0,0,2.81,1.6)
  for(const side of [-1,1]) {
    w.box(iron,side*.563,.208,0,.131,.264,.316,'metal')
    w.tube(black,[side*.586,.142,.16],[side*.586,.142,.31],.136,.135,11,'solid')
    w.tube(steel,[side*.586,.142,.31],[side*.586,.142,.333],.063)
  }
  w.tube(fire,[-.771,.559,0],[.771,.559,0],.366,.366,16,'solid')
  for(const s of [-1,1]) {
    w.tube(fire,[s*.77,.559,0],[s*.928,.559,0],.366,.225,16,'solid')
    w.tube(clay,[s*.675,.559,0],[s*.723,.559,0],.384,.384,16,'metal',false)
  }
  w.print('tab1',0,.571,.375,.63,.183)
  w.box(iron,0,.934,0,1.32,.081,.517)
  w.tube(blue,[-.596,1.176,0],[-.052,1.176,0],.219,.214,10)
  for(let j=0;j<5;j++) w.box(steel,.286,1+j*.077,.037,.339,.049,.356,'metal')
  w.box(black,.056,1.206,-.199,1.122,.431,.078)
  w.tube(iron,[.638,.932,0],[.638,1.365,0],.042)
  w.tube(black,[.638,1.39,-.07],[.638,1.39,.057],.142,.142,12)
  w.dial('meter',.638,1.39,.064,.127,.81,16)
  w.pipe(iron,[[.63,1.314,0],[.815,1.19,0],[.96,1.02,0],[1,.54,.08],[1.12,.048,.22],
    [1.32,.023,.55],[1.21,.02,.812],[.646,.02,.92],[.248,.021,.84]],.026)
}

function locker(w,x,paint,number) {
  w.shade(x,.47,1.2,1.49)
  w.box(iron,x,1.187,.427,.72,2.316,.782,'solid',.48)
  w.box(paint,x,1.182,.813,.679,2.264,.078,'solid',.58)
  for(const y of [.292,1.832]) for(let i=0;i<4;i++) {
    w.box(0x222e2e,x,y+i*.052,.858,.427,.025,.023,'metal')
  }
  w.box(steel,x+.226,1.18,.881,.049,.173,.059,'metal')
  w.box(0xa99f8d,x,2.138,.867,.275,.093,.017,'metal')
  w.print('tab'+number,x,2.138,.879,.232,.078)
  w.box(0x434d45,x,2.368,.457,.745,.058,.88)
}

function shelves(w) {
  w.shade(0,.493,3.74,2.02)
  w.box(0x222f2e,0,1.66,.111,3.12,3,.072)
  for(const x of [-1.57,0,1.57]) for(const z of [.156,.932]) {
    w.box(flange,x,1.664,z,.077,3.328,.071,'metal')
  }
  for(const y of [.137,.814,1.494,2.174,2.856]) {
    w.box(steel,0,y,.548,3.253,.063,.862,'metal')
    w.box(wood,0,y+.027,.548,3.152,.046,.836)
  }
  const r=pavingRandom(94)
  for(let j=0;j<5;j++) for(const d of [-1,1]) {
    const x=d*.789,y=.188+j*.68
    if((j+d)%3===0) {
      cans(w,x-.572,y,.655,6,j*274)
      continue
    }
    for(const side of [-1,1]) {
      const px=x+side*.344, h=.313+r()*.267
      const color=[0x8c7049,0x987e55,0x775739,0x6a694c][Math.floor(r()*4)]
      w.box(color,px,y+h/2,.521,.627,h,.512)
      w.box(0x705238,px,y+h-.041,.526,.652,.085,.541)
      w.box(oak,px,y+h/2,.789,.068,h,.016)
      w.print('tab'+Math.floor(r()*5),px+.132,y+h*.435,.791,.197,.09)
    }
  }
}

const flange=0x3e5554

function tyreRack(w) {
  w.shade(0,.5,4.26,1.9)
  for(const x of [-1.69,1.69]) for(const z of [.184,.86]) {
    w.box(iron,x,1.366,z,.086,2.732,.079,'metal')
  }
  for(let row=0;row<3;row++) {
    const y=.518+row*.837
    for(const z of [.271,.786]) w.box(row===0?wood:clay,0,y-.321,z,3.47,.099,.061,'metal')
    for(let i=0;i<9;i++) {
      if((row*9+i)%7===3)continue
      const x=(i-4)*.36
      w.tube(black,[x-.143,y,.535],[x+.143,y,.535],.336,.336,14,'solid')
      for(const d of [-1,1]) {
        w.tube(0x343632,[x+d*.077,y,.535],[x+d*.121,y,.535],.343,.343,14,'solid',false)
        w.tube(0x101514,[x+d*.144,y,.535],[x+d*.149,y,.535],.205,.204,11,'solid')
      }
    }
  }
  w.box(iron,0,2.647,.506,3.56,.075,.959)
  w.print('spares',0,2.944,.78,2.035,.436,0xfff8e6,.55)
  for(const x of [-.848,.848]) w.box(iron,x,2.784,.711,.048,.532,.078)
}

export function storeRoom({north,south,east,west}) {
  workbench(north.at(6.768,0,.485),fire)
  trolley(north.at(4.594,0,2.216,-.35),green)
  north.print('stop',6.912,3.704,.437,1.926,.588,0xfff8e8,.64)
  for(let i=0;i<4;i++) locker(north.at(-9.693,0,.412),.759*(i-1.5),i%2===0?green:0x456462,i+1)
  compressor(north.at(-6.238,0,1.445,-.165))
  hose(north,-5.27,2.392,.62,0x8f4e2c)
  north.print('calendar',-7.574,1.961,.038,.737,.987,0xffffff,.68)

  tyreRack(east.at(-3.241,0,.414))
  hose(east,-5.412,2.593,.612,fire)
  locker(east.at(-.814,0,.393),0,sage,3)
  shelves(east.at(8.617,0,.519))
  stool(east.at(1.775,0,2.045,.62))
  drum(east.at(5.301,0,1.26),green)

  workbench(south.at(-2.374,0,.531),green,1)
  workbench(south.at(2.075,0,.531),fire)
  trolley(south.at(4.781,0,1.545,.24),fire)
  drum(south.at(5.76,0,1.03),blue)
  stool(south.at(-.374,0,2.05,.21))
  shelves(south.at(8.442,0,.48))
  hose(south,-5.34,2.36,.639,black)
  drum(south.at(-5.325,0,1.239),fire)
  drum(south.at(-6.063,0,1.191),green)
  compressor(south.at(-8.14,0,1.426,.32))
  south.print('papers',-7.663,2.472,.049,.959,1.373,0xffffff,.54)

  for(const x of [-9,-3,3,9]) {
    const radiator=west.at(x,0,.45)
    radiator.box(0x3e453f,0,.717,.096,2.322,.869,.139)
    for(let i=0;i<20;i++) radiator.box(0x857f6e,(i-9.5)*.11,.708,.166,.081,.908,.216,'metal')
    radiator.shade(0,.21,3.141,1.28)
  }
  drum(west.at(-8.448,0,1.527),green)
  drum(west.at(-7.652,0,1.351),clay)
  trolley(west.at(-4.443,0,1.683,-.242),blue)
  compressor(west.at(3.21,0,1.314,.12))
  drum(west.at(7.434,0,1.267),blue)
}
