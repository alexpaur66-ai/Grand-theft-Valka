import { blocks, segments, distance, location, clamp } from './city.js'
import { circuit, stops } from './journey.js'

const gold='#ffd05a',ink='#10191d'
const fullScale=2.45
const pinMap=(ctx,point,fill,s=1)=>{
  ctx.save()
  ctx.translate(point.x,point.z)
  ctx.rotate(Math.PI/4)
  ctx.fillStyle=ink
  ctx.fillRect(-6*s,-6*s,12*s,12*s)
  ctx.fillStyle=fill
  ctx.fillRect(-4.75*s,-4.75*s,9.5*s,9.5*s)
  ctx.fillStyle=ink
  ctx.fillRect(-1.85*s,-1.85*s,3.7*s,3.7*s)
  ctx.restore()
}
const rect=(c,x,y,w,h,fill)=>{
  c.fillStyle=fill
  c.fillRect(x,y,w,h)
}
function line(c,points,width,color,closed=false){
  c.beginPath()
  for(const p of points)c.lineTo(p.x,p.z)
  if(closed)c.closePath()
  c.lineWidth=width
  c.strokeStyle=color
  c.stroke()
}
function circle(c,x,y,r,color){
  c.beginPath()
  c.arc(x,y,r,0,Math.PI*2)
  c.fillStyle=color
  c.fill()
}
function label(c,text,x,y,size,color,rotation=0){
  c.save()
  c.translate(x,y)
  c.rotate(rotation)
  c.fillStyle=color
  c.font='600 '+size+'px Barlow, sans-serif'
  c.textAlign='center'
  c.textBaseline='middle'
  c.fillText(text,0,0)
  c.restore()
}

// Cache the cartography independently from overlays so rotating and zooming
// are cheap, and share the same world coordinates in both map views.
function basemap(){
  const base=document.createElement('canvas')
  base.width=1840
  base.height=2080
  const c=base.getContext('2d')
  c.scale(4,4)
  c.translate(122,193)
  rect(c,-122,-193,460,520,'#303a3e')
  for(let i=0;i<32;i++)for(let j=0;j<36;j++){
    const x=-120+i*15,z=-191+j*15
    rect(c,x,z,14.4,14.4,(i*7+j*3)%5===0?'#39464a':'#364246')
  }
  rect(c,220,-193,140,545,'#265168')
  for(let i=0;i<3;i++)rect(c,221+i*1.6,-193,.42,545,'#538294')
  for(const z of [-131,263])rect(c,218,z,136,9,'#667579')
  for(const b of blocks){
    const w=b.x1-b.x0-18,h=b.z1-b.z0-18,x=b.x0+9,z=b.z0+9
    if(b.park){
      rect(c,x,z,w,h,'#426653')
      for(let j=0;j<12;j++)for(let i=0;i<9;i++){
        circle(c,x+4+i*9.7,z+5+j*9.7,3.8+(i*j%3)*.65,(i+j)%3?'#3b5c4b':'#4a735e')
      }
      c.strokeStyle='#749073'
      c.lineWidth=1.6
      c.strokeRect(x+10,z+10,w-20,h-20)
      for(const sign of [-1,1]){
        line(c,[{x:x+w/2,z},{x:x+w/2,z:z+h/2},{x:x+w/2+sign*w/2,z:z+h/2}],1.9,'#839874')
        line(c,[{x:x+w/2,z:z+h/2},{x:x+w/2,z:z+h}],1.9,'#839874')
      }
      circle(c,x+w/2,z+h/2,8,'#3f7784')
      continue
    }
    rect(c,x,z,w,h,'#202a2d')
    for(let i=0;i<7;i++)for(let j=0;j<9;j++){
      if(i>=2&&i<=4&&j%4!==0)continue
      rect(c,x+i*w/7+.4,z+j*h/9+.4,w/7-.8,h/9-.8,(i+j*7)%4?'#424e52':'#485557')
    }
    for(const dir of [-1,1]){
      rect(c,x+w*.5-10,z+h*.5+dir*h*.25-5,20,10,'#384b41')
    }
  }
  c.lineCap=c.lineJoin='round'
  for(const [w,color] of [[17,'#1b262a'],[14,'#939991'],[11,'#677175']]){
    for(const s of segments)line(c,[s.a,s.b],w,color)
  }
  for(const x of [-.78,.78])rect(c,x,-94,.36,325,'#364045')
  for(const {a,b} of segments){
    for(let i=0;i<2;i++){
      const n=i?a:b
      const other=i?b:a
      const dx=Math.sign(other.x-n.x),dz=Math.sign(other.z-n.z)
      for(let k=-4;k<=4;k+=2)rect(c,n.x+dx*9+k*dz-.5,n.z+dz*9+k*dx-.5,1.25,1.25,'#909b99')
    }
  }
  return base
}
function playerArrow(ctx,heading,s){
  ctx.save()
  ctx.rotate(heading)
  ctx.scale(s,s)
  ctx.lineWidth=2.5
  ctx.strokeStyle='#11252d'
  ctx.lineJoin='round'
  ctx.fillStyle='white'
  ctx.beginPath()
  ctx.moveTo(0,-12)
  ctx.lineTo(8.7,8)
  ctx.lineTo(0,5)
  ctx.lineTo(-8.7,8)
  ctx.closePath()
  ctx.stroke()
  ctx.fill()
  ctx.restore()
}

export function createMap(mini,full,streetName){
  const base=basemap()
  const ctx=mini.getContext('2d')
  const board=full.getContext('2d')
  const angle=Math.PI/2
  function draw(view,{car,player,heading,nav,journey,tram,solids,ghost}){
    const detail=view==='full'
    const c=detail?board:ctx
    const scale=detail?fullScale:car.active?2.45-Math.min(.67,Math.abs(car.speed)*.034):5.7
    const rotation=detail?0:-heading
    c.setTransform(1,0,0,1,0,0)
    c.save()
    c.translate(c.canvas.width/2,c.canvas.height/2)
    c.fillStyle=ink
    c.fillRect(-c.canvas.width/2,-c.canvas.height/2,c.canvas.width,c.canvas.height)
    c.rotate(rotation)
    c.scale(scale,scale)
    c.translate(detail?-106:-player.x,detail?-68:-player.z)
    c.drawImage(base,-122,-193,460,520)
    c.lineJoin=c.lineCap='round'
    if(detail){
      for(const [text,x,z,r=0] of [
        ['MOSTECKÁ',102,-93],['VÍTĚZNÁ',106,228],['NA KAMPĚ',58,64],
        ['KARMELITSKÁ',-14,57,-angle],['ÚJEZD',91,4,-angle],
        ['VLTAVA',245,69,angle],['NÁBŘEŽÍ',198,19,-angle],['KAMPA',159,170]
      ])label(c,text,x,z,5.25,'#d7e2db',r)
      if(journey.race){
        line(c,circuit,3,'#fffaeabf',true)
        for(let i=0;i<circuit.length;i++){
          const gate=circuit[i]
          circle(c,gate.x,gate.z,4.8,i<journey.index?'#72c6aa':ink)
          label(c,String(i+1),gate.x,gate.z,5.4,'#fff')
        }
      }else{
        for(const [key,x,z] of [['pickup',34,16],['delivery',35,-36],['park',159,193],['river',171,-37]]){
          const p=stops[key]
          circle(c,p.x,p.z,2.4,'#f8eabf')
          rect(c,x-21,z-4.8,42,9.6,'#162126ee')
          label(c,p.name,x,z,5.1,'#fff1c8')
        }
      }
    }
    const route=nav.points
    if(route.length>1){
      line(c,route,detail?4.7:4.7*2.7/scale,'#261e16de')
      line(c,route,detail?2.8:3.1*2.7/scale,gold)
    }
    for(const b of solids){
      if(!b.traffic&&b!==tram)continue
      if(b.x>240)continue
      rect(c,b.x-b.hx,b.z-b.hz,2*b.hx,2*b.hz,b===tram?'#eb7360':'#dce1db')
    }
    if(!car.active){
      c.save()
      c.translate(car.x,car.z)
      c.rotate(car.heading)
      rect(c,-2.05,-3.3,4.1,6.6,ink)
      rect(c,-1.5,-2.75,3,5.5,'#ff9840')
      c.restore()
    }
    if(ghost){
      c.save()
      c.translate(ghost.x,ghost.z)
      c.globalAlpha=.6
      playerArrow(c,ghost.heading,1.35/scale)
      c.restore()
    }
    if(nav.goal){
      const frac=detail?1:Math.min(1,166/(distance(player,nav.goal)*scale||1))
      const marker={x:player.x+(nav.goal.x-player.x)*frac,z:player.z+(nav.goal.z-player.z)*frac}
      pinMap(c,marker,gold,detail?.93:2.05/scale)
    }
    c.translate(player.x,player.z)
    playerArrow(c,heading,(detail?15:19)/scale*.1)
    c.restore()
    if(!detail){
      const x=200-177*Math.sin(heading),y=200-177*Math.cos(heading)
      circle(c,x,y,17,'#122027')
      label(c,'N',x,y,22,'#fff')
      const name=location(player)
      if(streetName.textContent!==name)streetName.textContent=name
    }
  }
  function mapPoint(event){
    const r=full.getBoundingClientRect()
    return {x:106+((event.clientX-r.left)/r.width-.5)*full.width/fullScale,
      z:68+((event.clientY-r.top)/r.height-.5)*full.height/fullScale}
  }
  return {draw,mapPoint}
}

export function createGauge(canvas){
  const c=canvas.getContext('2d')
  const start=Math.PI*.77, sweep=Math.PI*1.46
  const base=document.createElement('canvas')
  base.width=base.height=420
  const bg=base.getContext('2d')
  bg.translate(210,210)
  const shade=bg.createRadialGradient(0,0,2,0,0,202)
  shade.addColorStop(0,'#091117ea')
  shade.addColorStop(.8,'#0c161cd9')
  shade.addColorStop(1,'#13212788')
  circle(bg,0,0,200,shade)
  const arc=(c,r,from,to,w,color)=>{
    c.beginPath()
    c.arc(0,0,r,from,to)
    c.lineWidth=w
    c.strokeStyle=color
    c.stroke()
  }
  arc(bg,199,0,Math.PI*2,2,'#ffffff8a')
  arc(bg,182,start,start+sweep,5,'#fbfff93d')
  for(let i=0;i<=50;i++){
    bg.save()
    bg.rotate(start+sweep*i/50)
    const w=i%5?2.2:3.8,len=i%5?10:21
    rect(bg,172-len,-w/2,len,w,i>=43?'#fa7f60':i%5?'#ffffff8a':'#fff')
    bg.restore()
    if(i%10===0){
      const a=start+sweep*i/50
      label(bg,String(i*2),Math.cos(a)*131,Math.sin(a)*131,21,'#e1e6e5')
    }
  }
  return car=>{
    c.setTransform(1,0,0,1,0,0)
    c.clearRect(0,0,420,420)
    c.drawImage(base,0,0)
    c.translate(210,210)
    const kmh=Math.round(Math.abs(car.speed)*3.6)
    const a=start+sweep*clamp(kmh/100,0,1)
    if(a>start)arc(c,183,start,a,8,gold)
    c.save()
    c.rotate(a)
    rect(c,138,-3.8,54,7.6,gold)
    c.restore()
    arc(c,96,start,start+sweep,3,'#ffffff2e')
    arc(c,96,start,start+sweep*clamp(car.rpm/6000,0,1),3,'#fffdf7')
    c.fillStyle='#fff'
    c.textAlign='center'
    c.font='700 111px "Barlow Condensed", sans-serif'
    c.fillText(String(kmh),0,26)
    c.font='600 25px "Barlow Condensed", sans-serif'
    c.fillText('KM/H',0,64)
    c.beginPath()
    c.roundRect(-29,90,58,51,9)
    c.fillStyle=car.reversing?'#ff8b67':gold
    c.fill()
    c.fillStyle=ink
    c.font='700 37px "Barlow Condensed", sans-serif'
    c.fillText(car.reversing?'R':String(car.gear),0,128)
    c.fillStyle='#f6f7f5bf'
    c.font='600 18px Barlow, sans-serif'
    c.fillText('VLTAVA  GT',0,169)
  }
}
