import { printHand } from './hands.js'
import { body, head, pelvis, prop, limbs, fingers } from './rig.js'
import { Tailor, coat, trousers, skin, hair, scarf, leather,
  wool, tweed, knit, plait, grain, print } from './tailor.js'
import { styles } from './profiles.js'
import { portrait } from './portrait.js'

const { PI, sin, cos, abs, max, min, sqrt }=Math
const tea=0xcabaa0, linen=0xe7d9bb, brass=0xcb9e57, sole=0x251d1a
const sizes=[-1,1]
const lerp=(a,b,t)=>a+(b-a)*t

function neck(g,p,high) {
  if(p.featured) {
    // Let the neck narrow inside the shirt and flare under the jaw.
    // Two low ridges run from the clavicle up behind the ears.
    g.loft(body,skin,[
      [.447,.081,.07,.009,.456],[.473,.068,.062,.009,.563],
      [.498,.056,.057,.01,.649],[.521,.053,.058,.013,.687,0,.126],
      [.539,.054,.057,.013,.618,0,.284],[.559,.055,.062,.015,.496,0,.46],
      [.588,.058,.064,.017,.498,0,.75],[.635,.061,.073,.024,.719,0,1]
    ],high?20:10,{blend:head,shape:(q,a,i,v)=>{
      const ridge=Math.exp(-(((abs(a)-.33-1.14*v)/.23)**2))
      q[0]+=.00414*ridge*sin(a)
      q[2]+=.00311*ridge*cos(a)
      q[3]*=.979+.124*ridge
    }})
  } else g.loft(body,skin,[
    [.489,.061,.061,.012,.54],[.536,.052,.059,.011,.63],
    [.598,.058,.067,.017,.74,0,.7],[.648,.06,.073,.025,.78,0,1]
  ],high?16:8,{blend:head})
  if(p.collar==='tie') {
    if(p.featured) {
      // A low shirt stand at the front and folded collar at the nape.
      // Leave the opening clear for the moving neck and jaw.
      g.loft(body,linen,[
        [.465,.079,.087,0,.71],[.483,.076,.081,.004,.919],
        [.506,.073,.078,.007,1.08],[.527,.062,.069,.01,.963],
        [.529,.052,.06,.011,.654]
      ],high?22:10,{cap:false,tile:wool,shape:(v,a)=>{
        v[1]-=.041*max(0,cos(a))**2
      }})
      return
    }
    const collar=[
      [.449,.089,.092,0,.76],[.479,.079,.087],[.506,.071,.078,.011],
      [.511,.075,.079,.011,.68],[.539,.067,.067,.007,1.05]
    ]
    g.loft(body,linen,collar,high?18:8,{tile:wool,shape:(q,a)=>{
      q[1]-=.033*max(0,cos(a))**2
    }})
  } else {
    const wrap=p.collar!=='knit'
    const w=wrap?.105:.073
    const rings=high ? [
      [.445,.081,.088,.011,.59],[.46,w*.92,w,.007,.82],
      [.476,w*1.04,w*1.03,.01,1.08],[.491,w,w*1.01,.012,.82],
      [.511,w*1.08,w*1.16,.009,1.05],[.522,w*1.04,w*1.13,.007,.72],
      [.545,w,w*1.07,.01,1],[.55,.059,.061,.014,.63]
    ] : [[.451,.077,.081],[.492,w,w*1.05,.011],[.546,w*.87,w,.012]]
    g.loft(body,scarf,rings,high?22:8,{tile:knit,shape:(q,a,i)=>{
      q[1]+=.008*sin(2*a+.32*i)+.007*sin(a)
      if(wrap)q[1]-=.033*max(0,cos(a))**2
    }})
  }
}

function jacket(g,p,high) {
  const tailored=p.collar==='tie'
  const feminine=p.feminine
  const patterned=p.hat==='cap'||p.cut==='bun'||p.collar==='scarf'
  const cloth=patterned?tweed:wool
  const waist=feminine?.142:.16
  const hem=feminine?-.047:-.065
  const cuts=[
    ...(p.overcoat?[
      [-.263,.205,.168,-.004,.71],[-.251,.205,.168,-.004,1.05],
      [-.191,.206,.168,-.007,.99],[-.125,.202,.166,-.006,.95],
      [-.061,.199,.161,-.005,1]
    ]:[
      [hem,.201,.166,-.002,.67,0,1],[hem+.009,.201,.166,-.002,1.02,0,1]
    ]),
    [.003,.189,.148,.002,.97,0,.78],[.063,.17,.121,.005,.86,0,.23],
    [.126,waist+.004,.111,.003,.98],[.166,waist,.106,.002,.96],
    [.205,waist+.004,.11,.001,.93],[.26,.166,.119,.003,.95],
    [.311,.175,.125,.007,1.056],[.354,.182,.122,.008,1.023],
    [.393,.186,.111,.002,.91],[.438,.191,.099,-.003,.94],
    [.466,.196,.085,-.009,1],[.498,.137,.074,-.005,1.03],
    [.519,.071,.068,-.002,.57]
  ]
  g.loft(pelvis,trousers,[[ -.109,.107,.079,-.004,.68],[-.059,.155,.108,-.009],[.034,.159,.112]],high?14:8)
  const medium=cuts.filter((row,i)=>i===0||row[0]===-.125||[.003,.166,.311,.393,.466,.519].includes(row[0]))
  g.loft(body,coat,high?cuts:medium,high?30:12,{
    tile:cloth,blend:pelvis,gain:patterned?1.27:1.07,shape:(q,a,i,v)=>{
      const fold=sin(8*a+v*1.32)+.41*sin(13*a-v*4)
      q[2]+=.0027*cos(a)*fold
      q[1]+=.0034*sin(a*4+v*7)
      if(p.featured&&q[1]>.438)q[1]-=.75*(q[1]-.438)*max(0,cos(a))**2
      q[3]*=.93+.084*fold
      // The left and right panels ride up independently as a knee lifts.
      if(p.overcoat&&q[1]<-.034) {
        pleat(q)
        if(abs(a)<.014)q[3]*=.639
      } else if(q[4]&&abs(q[0])>.009) {
        q[5]=limbs[q[0]>0?1:0]+3
        q[4]*=.586*min(1,abs(q[0])/.075)
      }
    }
  })
  // Buttons, braid and folded lapels follow the same cross sections as
  // the coat. A loose offset keeps them visible on the curve of the chest.
  function front(x,y) {
    let i=1
    while(i<cuts.length-1 && cuts[i][0]<y)i++
    const a=cuts[i-1],b=cuts[i],u=(y-a[0])/(b[0]-a[0])
    const w=lerp(a[1],b[1],u),d=lerp(a[2],b[2],u)
    return lerp(a[3],b[3],u)+sqrt(max(0,1-(x/w)**2))*d
  }
  function panel(dye,s,rows,z,tile,shadow=1) {
    g.panel(body,dye,high?5:1,rows.length-1,(u,v,j,i)=>{
      const [y,lo,hi]=rows[i],x=s*lerp(lo,hi,s>0?u:1-u)
      const ridge=sin(PI*u)
      return [x,y,front(x,y)+z+.006*ridge,(.81+.21*ridge)*shadow]
    },{tile})
  }
  // Shirtfront and reversible scarf.
  const inset=p.collar==='knit'
  const throat=[[.235,-.003,.003],[.32,-.033,.033],[.402,-.054,.054],[.458,-.06,.06]]
  throat.push([p.featured?.481:.493,-.061,.061])
  panel(tailored?linen:scarf,1,throat,.005,tailored?wool:knit)
  if(p.featured&&feminine) {
    // Folded silk neck ribbon above the apron and café pin.
    for(const s of sizes) {
      g.loft(body,scarf,[
        [.413,.016,.009,.118,.76,.035*s],[.423,.017,.017,.116,1.168,.031*s],
        [.438,.019,.021,.115,.891,.03*s],[.454,.019,.018,.113,1.099,.032*s],
        [.465,.014,.007,.11,.893,.036*s]
      ],high?10:6,{tile:plait,shape:v=>{v[2]+=.00367*cos(v[1]*167)}})
      panel(scarf,s,[[.351,.021,.037],[.403,.008,.029],[.44,.001,.014]],.024,plait)
    }
    g.loft(body,scarf,[
      [.421,.012,.011,.12,.72],[.426,.014,.014,.121,1.02],
      [.451,.014,.016,.119,1.081],[.455,.012,.012,.119,.916]
    ],10,{tile:plait})
    for(const y of [.287,.328,.377])g.oval(body,linen,0,y,front(0,y)+.017,.0052,.0052,.0027,7,4)
  } else if(tailored) {
    panel(scarf,1,[[.238,-.003,.004],[.307,-.021,.021],[.419,-.013,.014],[.467,-.018,.018]],.012,plait)
    if(high)g.loft(body,scarf,[
      [.425,.012,.007,.121,.64],[.433,.013,.012,.121],
      [.457,.021,.012,.114,1.12],[.461,.019,.009,.112,.84]
    ],10,{tile:plait})
    if(p.featured&&high) {
      // Bias-cut silk with narrow woven stripes and a polished tie bar.
      for(let i=0;i<4;i++) {
        const y=.301+i*.032
        const r=.019-.00161*i
        const row=Array.from({length:6},(_,j)=>{
          const x=r*(.4*j-1),h=y+x*.653
          return [x,h,front(x,h)+.014+.0057*sin(j*PI*.2)]
        })
        g.cord(body,0x9d6644,row,.00119,4)
        g.cord(body,0x611e17,row.map(([x,h,z])=>[x,h-.0034,z]),.00072,4)
      }
      g.box(body,brass,.004,.333,.154,.043,.004,.004)
      g.box(body,0xffdda0,.005,.334,.156,.038,.001,.001)
    }
  }
  if(!inset&&!tailored) {
    const end=p.collar==='wrap'?.192:.099
    panel(scarf,1,[[end,-.03,.046],[.232,-.014,.06],[.348,.002,.069],[.418,-.016,.053],[.476,-.039,.042]],.019,plait)
    if(high)for(let k=0;k<12;k++) {
      const x=-.028+.0065*k,y=end
      g.cord(body,scarf,[[x,y+.003,front(x,y)+.021],[x-.004,y-.022-.006*cos(k),front(x,y)+.023]],.0019,4)
    }
  }
  for(const s of sizes) {
    const rows=[[.22,.004,.009],[.282,.016,.051],[.338,.027,.077],
      [.389,.041,.106],[.412,.048,.125],[.425,.051,.092],
      [.442,.055,.119],[.471,.059,.096],[.49,.062,.083]]
    panel(coat,s,high?rows:rows.filter((_,i)=>i%2===0),.014,cloth,1.38)
    if(!high)continue
    // Narrow piped edges and welted pockets.
    const edge=rows.map(([y,,outer])=>[outer*s,y,front(outer*s,y)+.015])
    g.cord(body,coat,edge,.0017,4,{gain:.52})
    const welts=[]
    for(let i=0;i<5;i++) {
      const t=i*.25,x=s*(.058+.071*t),y=.052+t*.041
      welts.push([x,y,front(x,y)+.008])
    }
    g.cord(body,coat,welts,.006,5,{gain:1.17})
    g.cord(body,coat,welts.map(([x,y,z])=>[x,y-.005,z]),.0028,4,{gain:.37})
    if(p.featured) {
      g.panel(body,linen,6,5,(u,v)=>{
        const t=s>0?u:1-u
        const x=s*lerp(.028+.002*t,.012+.049*t,v)
        const y=lerp(.386,.476+.027*t,v)
        const z=lerp(.144,.091-.04*t,v*v)+.0053*sin(t*PI)
        return [x,y,z,.873+.291*sin(t*PI)]
      },{tile:wool})
    } else if(tailored)panel(linen,s,[[.392,.023,.025],[.438,.009,.048],[.474,.018,.063],[.492,.042,.065]],.018,wool)
  }
  if(!high)return
  const placket=cuts.filter(([y])=>y>=.003&&y<.32).map(([y])=>[.004,y,front(.004,y)+.005])
  g.cord(body,coat,placket,.0027,5,{gain:.58})
  for(const y of [.028,.094,.16,.224]) {
    const x=-.011,z=front(x,y)+.007
    g.oval(body,0x42322b,x,y,z,.0096,.0096,.0039,9,5)
    g.oval(body,brass,x,y,z+.0032,.0052,.0052,.0014,7,4)
  }
  if(feminine||p.overcoat) {
    g.loft(body,leather,[
      [.126,waist+.011,.12,.004,.53],[.129,waist+.012,.121,.005],
      [.152,waist+.008,.118,.004],[.155,waist+.007,.117,.004,.78]
    ],20,{tile:grain,cap:false})
    g.cord(body,brass,[[.039,.126,.127],[.039,.155,.127],[.08,.155,.11],[.08,.126,.11],[.039,.126,.127]],.0033,5)
  } else {
    g.cord(body,coat,[[.056,.34,.132],[.092,.346,.12],[.123,.352,.101]],.006,5,{gain:1.2})
    if(tailored)g.panel(body,tea,3,1,(u,v)=>{
      const x=.061+.051*u,y=.345+.004*u+v*(.015+.004*cos(8*u))
      return [x,y,front(x,y)+.007]
    })
  }
  // A centre seam down the back and a doubled storm flap.
  g.cord(body,coat,cuts.filter(([y])=>y>=.003&&y<.51).map(([y,,d,z])=>[0,y,z-d-.003]),.0021,4,{gain:.67})
  if(!tailored)g.cord(body,coat,Array.from({length:11},(_,j)=>{
    const a=1.77+(2*PI-3.54)*j/10
    return [.182*sin(a),.343-.032*cos((a-PI)*2),.128*cos(a)+.002]
  }),.004,6,{gain:.65})
}

function arm(g,p,high,j,s) {
  const cloth=p.hat==='cap'||p.cut==='bun'||p.collar==='scarf'?tweed:wool
  const rings=[
    [-.543,.042,.046,0,.63,0,1],[-.531,.044,.049,0,1,0,1],
    [-.49,.045,.051,0,.93,0,1],[-.477,.051,.055,.001,.75,0,1],
    [-.412,.053,.059,0,.94,0,1],[-.345,.056,.06,0,.94,0,.93],
    [-.316,.057,.061,0,.79,0,.79],[-.306,.06,.063,-.004,.88,0,.578],
    [-.284,.06,.065,-.004,.76,0,.321],[-.251,.057,.061,-.002,1,0,.087],
    [-.169,.059,.067,-.003],[ -.077,.067,.074,-.001],
    [-.015,.069,.077,-.005],[.018,.057,.066,-.004],[.036,.037,.042,-.006],
    [.043,.017,.024,-.006,.85]
  ]
  g.loft(j,coat,high?rings:rings.filter((_,i)=>[0,3,5,7,9,11,13,15].includes(i)),
    high?14:7,{blend:j+1,tile:cloth,gain:cloth===tweed?1.29:1.1,shape:(q,a,i,v)=>{
      q[1]+=.007*sin(a*2+v*6)*sin(v*PI)
      q[3]*=.9+.092*cos(a*7+v*2)
      if(p.featured) {
        const wrinkle=sin(2.641*i+1.137*sin(2.2*a+i*.155))*sin(PI*v)**2
        q[0]+=.00291*wrinkle*sin(a)
        q[2]+=.00336*wrinkle*cos(a)
        q[3]*=1+.136*wrinkle
        if(i<2)q[1]+=.005
      }
      // Let the sleeve cap follow the slope of the shoulder when the
      // arm lifts. Blend it into the yoke instead of a round hinge.
      if(q[1]>-.093) {
        const c=min(1,(q[1]+.093)/.133)
        q[5]=body
        q[4]=c*c*.774
        q[0]-=s*.011*c
        q[1]-=.019*s*sin(a)*c*c+(p.featured?.014:.005)*c
      }
    }})
  if(high) {
    if(p.featured) {
      // A turned cuff is hollow. The wrist emerges from the darker
      // interior, with only the folded edge visible straight on.
      g.loft(j+1,linen,[
        [-.253,.022,.028,0,.437],[-.253,.031,.036,0,.758],
        [-.251,.033,.038,0,1.169],[-.246,.033,.039,0,.984],
        [-.232,.035,.041,0,.746]
      ],14,{tile:wool,cap:false})
      g.oval(j+1,linen,.033*s,-.245,.006,.003,.005,.005,7,4)
    } else g.loft(j+1,linen,[[-.249,.039,.043],[-.231,.04,.045]],12)
    g.cord(j+1,coat,[[s*.047,-.209,-.01],[s*.049,-.158,-.013],[s*.055,-.049,-.01]],.0017,4,{gain:.55})
    for(const y of [-.21,-.19])g.oval(j+1,leather,s*.047,y,-.007,.0037,.0069,.0069,7,5)
  }
  // The thumb folds toward the other four fingers. A separate wrist
  // joint lets their orientation change when gripping a guide or camera.
  const h=j+2
  if(p.featured)return printHand(g,h,s,p.medium)
  if(!high) {
    g.oval(h,skin,0,-.055,0,.033,.077,.043,7,4)
    return
  }
  g.loft(h,skin,[
    [-.091,.016,.034,.002,.67],[-.086,.021,.039,.002,.86],
    [-.073,.023,.041,.003],[-.061,.024,.042,.005],
    [-.044,.027,.04,.005],[-.029,.026,.037,.003],
    [-.009,.024,.031,0,.87],[.009,.026,.032,0,.74],[.026,.03,.034,0,.54]
  ],14,{shape:(q,a,i,v)=>{
    const pad=max(0,-s*sin(a)),fold=sin(PI*v)
    q[0]-=s*.0027*pad*fold*cos(4*a)
    q[3]=[q[3],q[3]*(1-.155*pad*fold),q[3]*(1-.135*pad*fold)]
  }})
  // Flesh at the thumb base and the two shallow palm creases are visible
  // on the reverse grip of a print at arm's length.
  g.oval(h,skin,-s*.019,-.046,.026,.013,.027,.016,9,6)
  g.cord(h,skin,[[-s*.027,-.03,.014],[-s*.03,-.044,.009],
    [-s*.026,-.058,.01],[-s*.021,-.066,.018]],.00087,4,{gain:.607})
  g.cord(h,skin,[[-s*.022,-.072,-.02],[-s*.026,-.068,-.006],
    [-s*.025,-.07,.006],[-s*.022,-.074,.022]],.00081,4,{gain:.647})
  const lengths=[.049,.063,.071,.061]
  for(let f=0;f<4;f++) {
    const z=(f-1.5)*.019,d=lengths[f]
    g.cord(h,skin,[
      [.005*s,-.073,z,.011],[.002*s,-.097,z,.0094,1,.65],
      [-.005*s,-.086-.52*d,z,.0087,1,1],[-.017*s,-.083-d,z+.002,.008,1,1],
      [-.022*s,-.083-d,z+.001,.005,1,1]
    ],.009,6,{blend:fingers[s>0?1:0]})
  }
  g.cord(h,skin,[[-s*.003,-.03,.029,.017,.84],[-s*.018,-.053,.042,.014,1.08],
    [-s*.026,-.068,.044,.0117,.87],[-s*.03,-.078,.04,.011,1.03],
    [-s*.038,-.092,.028,.009,1.05],[-s*.039,-.096,.026,.004,.91]],.012,8)
  g.oval(h,skin,-s*.043,-.088,.036,.0043,.0075,.0056,7,5,{gain:1.27})
}

// The whole hem moves as a single piece of cloth. Each side is carried by
// the corresponding thigh. A bias strip crosses the two near the middle,
// allowing both a full stride and a seated pose without splitting a skirt.
function pleat(q) {
  if(q[1]>-.102) {
    q[6]=pelvis
    q[5]=limbs[q[0]>0?1:0]+3
    q[4]=min(1,abs(q[0])/.064)*min(1,-q[1]*6.727)
  } else {
    q[6]=limbs[0]+3
    q[5]=limbs[1]+3
    q[4]=min(1,max(0,.5+q[0]/.11))
  }
}

function drape(g,p,high,distant=false) {
  const hem=p.skirt?-.384:-.286
  const rows=[
    [hem,.237,.193,-.004,.69],[hem+.011,.236,.192,-.004,1.06],
    [hem*.79,.219,.182,-.006,.95],[hem*.47,.201,.168,-.006,.98],
    [-.092,.182,.137,-.004],[-.011,.166,.119,0,.84]
  ]
  g.loft(pelvis,p.skirt?trousers:coat,distant?[rows[0],rows[3],rows[5]]:rows,
    distant?10:high?32:16,{
      tile:p.skirt&&p.cut==='bun'?tweed:wool,gain:1.04,
      shape:(q,a,i,v)=>{
        pleat(q)
        if(distant)return
        const ridge=sin(10*a+.281*v)+.45*sin(5*a-.634*v)
        q[2]+=.009*ridge*(1-v)
        q[1]+=.004*sin(3*a+v*1.6)
        q[3]*=.92+.154*ridge
      }
    })
}

function leg(g,p,high,j,s) {
  const flare=p.feminine?.012:.003
  const rows=[
    [-.861,.063+flare,.075,.002,.64,0,1],[-.846,.066+flare,.078,.002,1.06,0,1],
    [-.821,.06+flare,.069,.001,.78,0,1],[-.806,.063,.074,.002,.95,0,1],
    [-.763,.058,.064,0,.91,0,1],[-.719,.056,.063,-.004,.94,0,1],
    [-.576,.063,.076,-.008,.96,0,1],[-.486,.064,.071,-.004,.904,0,1],
    [-.454,.061,.069,-.002,.73,0,.84],[-.437,.067,.073,.004,.81,0,.58],
    [-.414,.065,.074,.001,.94,0,.25],[-.383,.064,.072,0,.91],
    [-.322,.068,.078,-.004,1.021],[-.156,.078,.092,-.008,.946],
    [-.058,.084,.103,-.012,.72],[.023,.076,.085,0,.71]
  ]
  if(p.skirt) {
    rows.length=13
    rows[12][0]=-.245
    for(const row of rows) {
      row[1]*=.807
      row[2]*=.84
    }
    const shaft=[
      [-.423,.055,.064,0,.73],[-.401,.062,.07,.002],
      [-.378,.058,.068,-.002,.75],[-.355,.058,.069,-.005],
      [-.27,.054,.062,-.007],[-.177,.066,.077,-.011],
      [-.104,.068,.078,-.007],[-.089,.066,.075,-.006,.76],
      [-.081,.068,.076,-.006]
    ]
    g.loft(j+1,leather,high?shaft:shaft.filter((_,i)=>i%2===0),high?12:7,{tile:grain})
    if(high) {
      g.cord(j+1,leather,shaft.map(([y,w,,z])=>[(w+.001)*s,y,z]),.0028,4,{gain:1.36})
      g.oval(j+1,brass,s*.068,-.108,-.011,.003,.008,.006,6,4)
    }
  }
  g.loft(j,trousers,high?rows:rows.filter((_,i)=>[0,4,6,8,9,11,12,13,15].includes(i)),high?13:7,{
    tile:wool, blend:j+1,gain:p.skirt?1.48:1.1,shape:(q,a,i,v)=>{
      q[1]+=.011*cos(a*2+v*3.1)*sin(PI*v)
      q[2]+=.003*sin(a*5+v*7)
      q[3]*=.923+.076*sin(a*4+v*1.9)
    }
  })
  const foot=j+2
  if(!high) {
    g.loft(foot,leather,[[-.086,.053,.123,.051,.62],[-.042,.057,.127,.054],[.028,.051,.066]],8)
    return
  }
  g.loft(foot,sole,[[-.086,.048,.116,.05,.54],[-.078,.056,.125,.054],
    [-.062,.056,.132,.058],[-.058,.054,.127,.051]],16)
  g.loft(foot,leather,[[-.06,.054,.123,.054],[-.054,.056,.129,.054],
    [-.039,.056,.122,.049],[-.029,.056,.111,.043],[-.012,.052,.082,.022],
    [.019,.052,.068,.001],[.053,.049,.057,-.004]],16,{tile:grain,
    shape:(q,a,i)=>{q[0]-=s*.0065*max(0,cos(a))**2}})
  g.cord(foot,leather,Array.from({length:15},(_,i)=>{
    const a=-1.38+i*.197
    return [.057*sin(a)-s*.003,-.048+.006*cos(a),.128*cos(a)+.055]
  }),.0019,4,{gain:1.28})
  for(let i=0;i<4;i++) {
    const y=-.019+.007*i,z=.119-.011*i
    g.cord(foot,sole,[[-.029,y,z-.015],[0,y+.004,z],[.029,y,z-.015]],.0021,4)
  }
}

function silhouette(g,p,far) {
  g.loft(body,coat,[[-.061,.193,.144,0,.78],[.16,.154,.11],
    [.354,.18,.13],[.45,.197,.09],[.513,.093,.074]],far?5:7)
  g.loft(body,scarf,[[.468,.105,.113],[.546,.095,.093,.017]],6)
  g.loft(head,skin,[[-.111,.05,.06,.026,.68],[-.021,.077,.094],[.068,.078,.083]],6)
  g.loft(head,hair,[[-.025,.078,.067,-.047],[.076,.093,.114,-.013],[.126,.057,.066]],6)
  if(p.skirt||p.overcoat)drape(g,p,false,true)
  if(p.hat)g.loft(head,scarf,[[.066,.104,.128],[.112,.111,.134],[.148,.057,.077]],6)
  for(const i of limbs) {
    g.loft(i,coat,[[-.313,.054,.061],[-.041,.068,.076],[.032,.044,.051]],5)
    g.loft(i+1,coat,[[-.262,.043,.046],[.032,.057,.064]],5)
    if(!far)g.loft(i+2,skin,[[-.131,.031,.042],[.021,.029,.039]],4)
    g.loft(i+3,trousers,[[-.456,.065,.074],[-.011,.086,.099],[.027,.058,.072]],5)
    g.loft(i+4,trousers,[[-.439,.067,.071],[.032,.068,.076]],5)
    g.loft(i+5,leather,[[-.085,.057,.129,.055],[.009,.054,.083,.01]],5)
  }
}

function uniform(g,kind,high) {
  if(kind==='cafe') {
    // Traditional starched half-apron. A narrow woven band follows the
    // lower edge, with the same pleat weights as the skirt underneath.
    const porcelain=0xf5ebca
    const rows=[
      [-.283,.166,.208],[-.273,.166,.208],[-.269,.166,.207],
      [-.261,.165,.206],[-.258,.165,.205],[-.157,.159,.193],
      [-.087,.156,.188],[-.046,.151,.185],[.009,.143,.169],
      [.063,.139,.149],[.137,.132,.135]
    ]
    g.panel(body,porcelain,high?18:8,rows.length-1,(u,v,j,i)=>{
      const [y,w,d]=rows[i],x=w*(2*u-1),fold=sin(u*28+.75*v)
      const z=d*sqrt(1-.39*(2*u-1)**2)+.005*fold
      const shade=.91+.105*fold
      const q=[x,y+.004*cos(6*u),z,i===1||i===3?[.448,.167,.11]:shade]
      if(y<-.03)pleat(q)
      return q
    },{tile:wool})
    g.loft(body,porcelain,[
      [.109,.159,.142,.004,.719],[.121,.158,.147,.004],
      [.146,.155,.143,.003],[.15,.152,.14,.003,.84]
    ],high?20:10,{tile:wool})
    if(!high)return
    for(const s of sizes) {
      g.oval(body,porcelain,s*.038,.122,-.153,.049,.024,.021,8,5)
      g.cord(body,porcelain,[[s*.023,.122,-.167],[s*.06,.047,-.174],
        [s*.054,-.032,-.179]],.011,5)
    }
    // Small enamel cup on the lapel.
    g.oval(body,brass,-.096,.339,.126,.024,.024,.009,12,5)
    g.oval(body,0x56372b,-.096,.339,.131,.021,.021,.007,12,5)
    g.oval(body,porcelain,-.097,.338,.138,.011,.0062,.0027,9,5)
    g.cord(body,porcelain,[[-.109,.331,.138],[-.084,.331,.138]],.0015,4)
    for(const x of [-.099,-.094])g.cord(body,porcelain,[[x,.344,.138],
      [x+.0016,.348,.138],[x,.352,.138]],.0009,4)
  } else if(high) {
    // A brass miniature camera, pencil, and a silver fountain pen.
    g.box(body,brass,-.098,.361,.129,.052,.033,.011)
    g.box(body,0x251d1a,-.098,.359,.135,.048,.024,.004)
    g.oval(body,brass,-.098,.359,.137,.012,.012,.004,10,5)
    g.oval(body,0x252326,-.098,.359,.139,.008,.008,.004,9,5)
    g.cord(body,0xbaa17f,[[.089,.361,.124],[.091,.39,.118]],.0048,6)
    g.cord(body,0x955940,[[.106,.355,.118],[.109,.38,.115]],.0033,5)
  }
}

function accessories(g,kind,high) {
  if(kind==='studio'||kind==='cafe')uniform(g,kind,high)
  else if(kind==='photo') {
    const metal=0x928777, black=0x241e1b
    g.box(prop,black,0,0,0,.169,.093,.071)
    g.box(prop,metal,0,.042,.001,.174,.022,.076)
    g.box(prop,metal,0,-.046,.003,.177,.009,.074)
    g.box(prop,black,0,.059,0,.062,.028,.053)
    // Lens rings face along +Z, pointing away from the photographer.
    const n=high?18:8
    for(const [z,r,dye] of [[.039,.048,black],[.063,.043,metal],[.081,.04,black],[.097,.031,0x183238]]) {
      g.oval(prop,dye,0,0,z,r,r,.016,n,high?7:4)
    }
    if(high) {
      g.oval(prop,metal,-.06,.056,0,.018,.011,.02,10,4)
      g.oval(prop,metal,.062,.057,0,.014,.009,.018,10,4)
      g.oval(prop,0x86afa9,-.009,.01,.111,.006,.008,.003,8,4)
    }
  } else if(kind==='guidebook') {
    for(const s of sizes) {
      const side=s===1
      g.panel(prop,s===1?0x8e3830:0x9d4432,2,1,(u,v)=>{
        const x=(side?u:u-1)*.142
        return [x,(v-.5)*.183,.041-.34*abs(x)]
      })
      g.panel(prop,0xf5ebca,2,1,(u,v)=>{
        const x=(side?u:u-1)*.142
        return [x,(v-.5)*.183,.037-.34*abs(x)]
      },{tile:print,flip:true})
    }
    g.box(prop,tea,.069,.054,.018,.049,.004,.01)
    g.box(prop,tea,.069,.041,.018,.067,.004,.012)
  } else if(kind==='tote') {
    for(const x of [-.029,.029]) {
      g.cord(prop,leather,[[x,-.139,-.086],[x,-.031,-.032],
        [x,0,.002],[x,-.031,.034],[x,-.139,.088]],.006,5)
    }
    g.loft(prop,leather,[[-.401,.06,.135],[-.384,.081,.157],
      [-.15,.066,.148],[-.118,.052,.132]],high?12:6,{tile:grain})
    g.oval(prop,brass,-.065,-.182,0,.006,.012,.015,8,5)
  } else if(kind==='satchel') {
    g.loft(body,leather,[[-.092,.096,.06,.094,1,.136],[-.073,.107,.066,.094,1,.136],
      [.098,.102,.056,.091,1,.136],[.116,.094,.044,.091,1,.136]],high?14:7,{tile:grain})
    g.oval(body,brass,.135,.041,.163,.011,.017,.004,8,5)
    g.cord(body,leather,[[-.111,.472,-.071],[-.117,.51,.008],[-.09,.425,.106],
      [-.045,.344,.152],[.08,.144,.126],[.125,.081,.13]],.013,5)
  } else if(kind==='pack') {
    g.loft(body,leather,[[.035,.112,.063,-.172],[.061,.147,.089,-.171],
      [.356,.141,.075,-.166],[.421,.11,.041,-.153]],high?12:7,{tile:grain})
    g.loft(body,coat,[[.085,.103,.029,-.246],[.219,.111,.038,-.245],[.251,.088,.021,-.245]],high?12:7)
    for(const s of sizes)g.cord(body,leather,[[s*.096,.324,-.181],[s*.109,.492,-.062],
      [s*.103,.51,.052],[s*.121,.384,.11],[s*.141,.242,.079],[s*.161,.179,-.021],
      [s*.114,.106,-.153]],.015,6)
  }
}

// Eight umbrella gores, each slightly scalloped between its ribs. The
// lower shell shades the face from above when the canopy is backlit.
export function umbrella(level) {
  const high=level===3, far=level<2
  const key=high?'umbrella':far?'distant umbrella':'umbrella cloth'
  if(cache.has(key))return cache.get(key)
  const g=new Tailor(), metal=0x9a8b7b
  function canopy(a,r) {
    const seam=.5+.5*cos(a*8)
    const radius=.518*r*(.943+.057*seam)
    const z=.928-.169*r*r-.046*r**8-.008*seam*r
    return [sin(a)*radius,z,cos(a)*radius,.826+.166*sin(a*8.01)-.061*seam]
  }
  for(const top of [true,false]) {
    const n=high?48:far?8:24
    g.panel(prop,scarf,n,high?6:far?2:3,(u,v)=>{
      const q=canopy(u*PI*2,v)
      if(!top)q[1]-=.002
      return q
    },{wrap:true,flip:top,gain:top?1.115:.33,tile:wool})
  }
  if(!far) {
    g.cord(prop,metal,[[0,-.076,0],[0,.946,0]],.006,6)
    g.cord(prop,leather,[[0,.079,0],[0,-.084,0],[0,-.121,.007],
      [0,-.138,.033],[0,-.128,.061],[0,-.102,.067]],.013,7)
    g.oval(prop,brass,0,.063,0,.014,.006,.014,7,4)
    if(high) {
      g.oval(prop,leather,0,.932,0,.016,.028,.016,8,4)
      g.cord(prop,leather,Array.from({length:49},(_,i)=>canopy(i*PI/24,1).slice(0,3)),.004,4)
      for(let k=0;k<8;k++) {
        const a=k*PI/4
        const rib=Array.from({length:7},(_,i)=>{
          const [x,y,z]=canopy(a,i/6)
          return [x,y-.006,z]
        })
        g.cord(prop,metal,rib,.0028,4)
        g.cord(prop,metal,[[0,.59,0],rib[3]],.0025,4)
        g.oval(prop,brass,...rib[6],.006,.009,.006,5,3)
      }
    }
  }
  const geo=g.finish()
  geo.name=key
  cache.set(key,geo)
  return geo
}

const cache=new Map()
export function costume(p,level) {
  const featured=p.uniform&&level>2
  const base=styles[p.style]??{}
  const proxy=level===0?'far':base.skirt?'skirt':base.overcoat?'trench':base.hat?'hat':'base'
  const key=level<2?'silhouette '+proxy:level+'/'+p.style+(featured?' staff':'')
  if(cache.has(key))return cache.get(key)
  const style=featured?{...base,featured:true,medium:level<3}:base
  const g=new Tailor(),high=level===3
  if(level<2)silhouette(g,level===0?{}:style,level===0)
  else {
    neck(g,style,high)
    jacket(g,style,high)
    if(style.skirt)drape(g,style,high)
    portrait(g,style,high)
    for(let k=0;k<2;k++) {
      arm(g,style,high,limbs[k],2*k-1)
      leg(g,style,high&&!featured,limbs[k]+3,2*k-1)
    }
  }
  const geo=g.finish()
  geo.name='citizens '+key
  cache.set(key,geo)
  return geo
}
export function equipment(p,level) {
  const kind=p.uniform??(p.action==='guidebook'||p.action==='photo'?p.action:p.bag)
  if(!kind||kind==='none'||level<2||kind==='studio'&&level<=2)return
  const key=kind+level
  if(cache.has(key))return cache.get(key)
  const g=new Tailor()
  accessories(g,kind,level===3||kind==='studio')
  const geo=g.finish()
  geo.name=kind
  cache.set(key,geo)
  return geo
}

// Keep first-time cutting and normal generation off the driving path.
// Every cast, including the park, shares this small immutable wardrobe.
export function prepareWardrobe() {
  for(const level of [2,3]) {
    for(let style=0;style<styles.length;style++)costume({style},level)
    for(const bag of ['pack','tote','satchel','photo','guidebook'])equipment({bag},level)
  }
}
