import { fingers, thumbs } from './rig.js'
import { skin, pores } from './tailor.js'

const { PI, sin, cos, max, min }=Math

// Right and left hands share the same pattern. The fingers run down -Y,
// the palm faces inward and the thumb lies on the +Z side of the wrist.
// In the close grip the paper sits 22 mm from the wrist centre. The
// index pad touches the back while only the thumb wraps onto the front.
export function printHand(g,h,side,medium) {
  const k=side===1?1:0
  const inward=-side
  const joints={tile:pores,blend:fingers[k]}
  const thumb={tile:pores,blend:thumbs[k]}
  if(medium) {
    g.loft(h,skin,[[-.096,.011,.032],[-.071,.017,.041],[-.034,.021,.036],[.026,.023,.031]],7)
    for(let i=0;i<4;i++) {
      const z=.0196*(i-1.5)
      const y=[-.137,-.157,-.169,-.161][i]
      g.cord(h,skin,[[0,-.078,z],[.005*inward,-.117,z,.0096,1,.78],
        [.011*inward,y,z*1.12,.0078,1,1]],.009,5,joints)
    }
    g.cord(h,skin,[[.011*inward,-.031,.032,.014],[.024*inward,-.061,.044,.012,.904,.72],
      [.032*inward,-.083,.033,.0096,1,1],[.031*inward,-.1,.024,.007,1,1]],.011,6,thumb)
    return
  }

  // Continue the radius under the shirt cuff. A small shared strip lets
  // the wrist bend toward the print without exposing the end of the arm.
  g.loft(h,skin,[
    [-.097,.007,.031,.002,.75],[-.086,.012,.038,.002,.836],
    [-.078,.016,.04,.002,.95],[-.064,.018,.041,.002],
    [-.053,.02,.04,.004],[-.035,.021,.036,.005],
    [-.022,.02,.032,.003,.959],[-.013,.019,.03,.001,.864],
    [-.009,.02,.03,0,.989],[.003,.021,.03,0,.911,0,.225],
    [.012,.022,.031,0,.842,0,.743],[.032,.027,.034,0,.628,0,1]
  ],20,{tile:pores,blend:h-1,shape:(v,a,i,t)=>{
    const palm=max(0,inward*sin(a))
    const pad=palm*sin(PI*t)
    // Shape both pads directly in the palm so there is no join where
    // the thumb rolls away from the forefinger.
    const thenar=Math.exp(-(((v[1]+.046)/.023)**2+((v[2]-.021)/.016)**2))
    const heel=Math.exp(-(((v[1]+.053)/.022)**2+((v[2]+.021)/.019)**2))
    v[0]+=inward*pad*(.00167*cos(3*a)+.0067*thenar+.00316*heel)
    v[1]+=.0042*cos(a)*min(1,1.19-1.19*t)
    v[3]=[v[3]*(1+.069*pad),v[3]*(1-.102*pad),v[3]*(1-.067*pad)]
  }})
  function crease(points,r=.000427) {
    g.cord(h,skin,points.map(([x,y,z])=>[x*inward,-y,z]),r,4,{gain:.803})
  }
  crease([[.021,.031,.013],[.022,.042,.009],[.021,.055,.011],[.018,.065,.017]])
  crease([[.013,.073,-.027],[.017,.069,-.017],[.019,.066,.001],[.017,.063,.012]])
  crease([[.015,.079,-.009],[.017,.075,0],[.015,.074,.021]],.00043)

  // Nail bed, narrow lighter tip and a rounded cuticle on the back.
  function nail(x,y,z,a,b,outward,opts) {
    g.panel(h,skin,6,5,(u,v)=>{
      const t=2*u-1,edge=1-t*t
      const length=.681+.319*edge
      const tone=v<.199?[1.272,1.397,1.742]:[1.117,.972,1.291]
      return [x+outward*(.0016*edge+.00047*sin(PI*v)),
        y+(v-.5)*b*length,z+a*t*(1-.211*(1-v)**4),tone,opts.flex??1]
    },{...opts,flip:outward>0})
  }
  // Four tapered fingers, with different knuckle spacing and independent
  // weights along their length. The near edge of each fingertip is rounded.
  const lengths=[.058,.075,.083,.074]
  for(let i=0;i<4;i++) {
    const z=(i-1.5)*.0196,base=.079+.0031*i
    const length=lengths[i],width=i===0?.0081:.00912
    const flex=[1,.912,.866,.729][i]
    const tip=[.0141,.0119,.0109,.0134][i]
    const spread=(i-1.53)*.00376
    const rings=[
      [1,.293,tip+.0014,.857],[.967,.702,tip+.0004,1.05],
      [.887,.869,tip,1.083],[.779,.849,tip-.0013,.958],
      [.715,.879,tip-.0019,.899],[.568,.869,.0052,1.01],
      [.491,.978,.0047,.925],[.438,.993,.0042,.867],
      [.357,.95,.0032,.986],[.154,1.021,0,1.009],[0,1.073,0,.836],
      [-.162,1.065,-.003,.66]
    ].map(([u,r,x,gain])=>[-base-u*length,width*r,width*r*.976,z+u*spread,
      gain,inward*x,max(0,min(1,4.926*u))*flex])
    g.loft(h,skin,rings,8,{...joints,shape:(v,a,j)=>{
      const facing=max(0,sin(a)*inward)
      const pad=j<4?facing*1.07:facing*.261
      v[3]=[v[3]*(1+.093*pad),v[3]*(.962-.145*pad),v[3]*(.962-.096*pad)]
    }})
    nail(inward*(tip-width*.899),-base-.854*length,z+.834*spread,width*.607,
      .0126,side,{...joints,flex})
  }
  const sections=[
    [-.101,.0035,.0043,.023,.91,.031,.99],[-.098,.0073,.0082,.025,1.08,.031,.984],
    [-.091,.009,.01,.029,1.062,.0312,.979],[-.084,.0096,.01,.034,.961,.0318,.964],
    [-.076,.0102,.0113,.039,.911,.0319,.923],[-.072,.0107,.0117,.041,.849,.031,.846],
    [-.066,.01,.012,.042,1.045,.0288,.778],[-.056,.0112,.0127,.043,1.026,.021,.526],
    [-.049,.013,.0141,.04,.911,.015,.39],[-.041,.0143,.0153,.036,.944,.009,.21],
    [-.031,.0137,.015,.029,1,.007,.081],[-.022,.0088,.011,.025,.761,.004,0]
  ]
  g.loft(h,skin,sections,12,{...thumb,shape:v=>{
    v[0]*=inward
    v[3]=[v[3]*1.037,v[3]*.957,v[3]*.987]
  }})
  nail(.0391*inward,-.09,.0297,.00647,.014,inward,thumb)
}
