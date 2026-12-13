// Real jambs and a shadowed soffit separate apartment glazing from the
// plaster skin, both at walking distance and while approaching a corner.
export const windowWall=168

export function windowChart(p,bounds,quoin,rand){
  const W=p.canvas.width,H=p.canvas.height
  // The quoin is narrow where it is used. Its former full-width slot
  // leaves room for a limewashed wall surrounding a sash.
  bounds[quoin]=[770/W,1-2302/H,92/W,252/H]
  bounds[windowWall]=[866/W,1-2302/H,156/W,252/H]
  p.save()
  p.translate(864,2048)
  p.beginPath()
  p.rect(0,0,160,256)
  p.clip()
  function fall(x,y,w,h,a,b,across=false){
    const g=p.createLinearGradient(x,y,x+(across?w:0),y+(across?0:h))
    g.addColorStop(0,a)
    g.addColorStop(1,b)
    p.fillStyle=g
    p.fillRect(x,y,w,h)
  }
  p.fillStyle='#fbf8f6'
  p.fillRect(0,0,160,256)
  fall(0,0,160,29,'#402b2040','#60443900')
  fall(0,232,160,24,'#7a573000','#58453012')
  // Water darkens the masonry below both ends of the sill.
  for(const x of [29,131]){
    for(let i=0;i<26;i++){
      const left=x+(rand()-.5)*17
      fall(left,207,1+rand()*4,18+rand()*41,'#50312015','#47312200')
    }
  }
  fall(22,207,117,27,'#341e1958','#45231800')
  for(const x of [17,136]){
    const left=x<80
    fall(x,40,9,175,left?'#2d211900':'#2c1f1841',left?'#2c1f183a':'#311c1200',true)
  }
  for(let i=0;i<70;i++){
    fall(rand()*159,rand()*247,1+rand()*4,9+rand()*36,'#6044230e','#58362300')
  }
  p.restore()
}

export function reveals(batch){
  const {quad,face}=batch
  function jambs(x,y,back,front,w,h,paint){
    const a=x-w*.5,b=x+w*.5,t=y+h
    for(const xx of [a,b]){
      quad([xx,y,back],[xx,y,front],[xx,t,front],[xx,t,back],paint,undefined,.4,.87,.72,.29)
    }
    quad([a,t,back],[b,t,back],[b,t,front],[a,t,front],paint,undefined,.28,.28,.76,.76)
  }
  function arch(x,y,back,w,h,trim,accent){
    const z=back+.129
    const rx=.379*w,ry=.381*h
    const band=Math.min(.17,w*.062)
    const t=y+h*.5
    for(const d of [-1,1]){
      const xx=x+d*rx
      face(xx+d*band*.5,y,z,band,h*.5,trim,undefined,.71,.96)
      quad([xx,y,back],[xx,y,z],[xx,t,z],[xx,t,back],trim,undefined,.38,.78,.99,.49)
      face(xx+d*band*.53,t-.037,z+.022,band*1.44,.081,accent)
    }
    const point=(a,d,depth=z)=>[x+(rx+d)*Math.cos(a),t+(ry+d)*Math.sin(a),depth]
    for(let j=0;j<10;j++){
      const lo=j*Math.PI/10,hi=(j+1)*Math.PI/10
      quad(point(lo,0),point(hi,0),point(hi,band),point(lo,band),trim,undefined,.69,.83,1.05,.91)
      quad(point(lo,0,back),point(hi,0,back),point(hi,0),point(lo,0),trim,undefined,.31,.31,.81,.81)
    }
    const top=t+ry
    quad([x-band*.63,top-.042,z+.014],[x+band*.63,top-.042,z+.014],
      [x+band,top+band+.11,z+.052],[x-band,top+band+.11,z+.052],accent)
  }
  return {jambs,arch}
}
