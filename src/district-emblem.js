// A hanging sign has to read at ninety degrees to the shop name. Repack
// the former rosette strip into small, double-sided enamel trade symbols.
export const seal=169
const gold='#e2af5c',ivory='#ffeab5',shadow='#302421'
const porcelain=[1,3,6,13,16,17,24,27,34,35,38]
const lettering=[10,11,13,14,16,21,22,23,26,27,29,31,32,34,35]

export function fascia(name,id,base,{rect,fade,label,line,circle,polygon},random){
  const pale=porcelain.includes(id),cinema=id===10
  const sign=pale?'#e9d4ac':base
  const paint=pale?base:cinema?ivory:'#fed391'
  const font=lettering.includes(id)?'Arial':'Georgia'
  rect(base,0,0,512,128)
  rect(gold,5,10,502,107)
  rect(sign,7,13,498,101)
  if(pale){
    rect(base,11,18,490,92)
    rect(sign,14,21,484,86)
  }
  for(const x of [28,484]){
    if(pale){
      circle(paint,x,64,7)
      circle(sign,x,64,3)
    }else{
      polygon(gold,x-8,64,x,47,x+8,64,x,81)
      for(const y of [26,101])circle(gold,x,y,3)
    }
  }
  if(cinema)for(let i=0;i<22;i++)for(const y of [22,105])circle(ivory,46+20*i,y,3.5)
  // Physical fascias are wider than this texture, with a narrow painted face.
  const letters=name.length>11?name:name.split('').join(' ')
  const size=name.length>11?52:cinema?58:61
  label(pale?'#bc9465':shadow,letters,258,69,size,428,font)
  label(paint,letters,256,65,size,428,font)
  for(let k=0;k<340;k++)rect(random()<.5?'#1206031d':'#e99e7013',random()*512,random()*128,random()*37,1)
  for(let k=0;k<9;k++){
    const x=random()*512
    fade(x,10,1+random()*5,15+random()*31,'#431e192a','#431e1900')
  }
  fade(0,0,512,36,'#20150f89','#24160900')
  line('#170a0b52',3,5,119,505,119)
}

export function seals(p,bounds,wood,{rect,fade,line,circle,polygon,label}){
  const W=p.canvas.width,H=p.canvas.height
  for(let id=0;id<24;id++){
    const x=id%6*85,y=2560+Math.floor(id/6)*64
    bounds[seal+id]=[(x+1.5)/W,1-(y+62.5)/H,82/W,61/H]
    p.save()
    p.translate(x,y)
    p.scale(85/128,64/128)
    const base=wood(id),c=ivory
    rect(base,0,0,128,128)
    circle(shadow,64,66,61)
    circle(gold,64,64,60)
    circle(base,64,64,55)
    circle(gold,64,64,50)
    circle(base,64,64,48)
    for(const cx of [10,118])for(const cy of [10,118])circle(gold,cx,cy,4)
    if(id===0||id===15||id===20){
      polygon(c,30,42,50,60,64,32,78,60,98,42,87,85,41,85)
      line(c,5,43,92,85,92)
      for(const cx of [29,64,99])circle(c,cx,cx===64?30:39,5)
    }else if(id===1){
      polygon(c,29,45,57,45,62,57,83,68,98,75,98,83,71,86,42,79,29,83)
      rect(c,29,79,13,10)
      for(let j=0;j<3;j++)line(base,4,55+j*6,56+j*4,60+j*6,52+j*4)
    }else if(id===2||id===9||id===13){
      circle(c,84,43,10)
      polygon(c,24,86,54,42,72,71,83,60,102,86)
    }else if(id===3){
      for(const d of [-1,1]){
        polygon(c,64+d*3,45,64+d*32,37,64+d*32,81,64+d*3,88)
        line(c,3,64+d*37,47,64+d*37,86,64+d*4,94)
      }
    }else if(id===4||id===5||id===18){
      circle(c,86,61,15)
      circle(base,86,61,8)
      polygon(c,32,50,82,50,76,80,42,80)
      line(c,6,31,87,90,87)
      for(const x of [49,65])line(c,4,x,43,x-4,37,x+1,29)
    }else if(id===6||id===14){
      line(c,5,64,99,64,32)
      for(let j=0;j<3;j++)for(const d of [-1,1]){
        const v=45+j*16
        polygon(c,64,v+9,64+d*22,v-7,64+d*20,v+4,64,v+17)
      }
      polygon(c,64,23,73,39,64,50,55,39)
    }else if(id===7||id===12||id===19){
      polygon(c,35,37,93,37,81,65,64,76,47,65)
      line(base,6,44,47,84,47)
      line(c,6,64,71,64,92)
      line(c,6,45,92,83,92)
    }else if(id===8){
      circle(c,64,64,36)
      circle(base,64,64,30)
      line(c,6,47,51,64,64,80,46)
    }else if(id===10){
      circle(c,64,64,35)
      for(let k=0;k<5;k++)circle(base,64+20*Math.sin(k*1.257),64-20*Math.cos(k*1.257),8)
      circle(base,64,64,4)
    }else if(id===11){
      line(c,6,48,82,48,46,88,35,88,75)
      line(c,6,48,52,88,41)
      circle(c,40,84,11)
      circle(c,80,76,11)
    }else if(id===16){
      rect(c,28,52,72,24)
      rect(c,52,28,24,72)
      rect('#009b72',32,57,64,14)
      rect('#009b72',57,32,14,64)
    }else if(id===17){
      for(let k=0;k<6;k++)circle(c,64+22*Math.sin(k*1.047),64-22*Math.cos(k*1.047),13)
      circle(base,64,64,16)
      circle(gold,64,64,11)
    }else if(id===21){
      label(c,'Ř',64,69,71,62)
    }else if(id===22){
      for(const d of [-1,1]){
        const cx=64+d*18
        circle(c,cx,84,13)
        circle(base,cx,84,7)
        line(c,6,cx-d*5,76,64-d*23,32)
      }
    }else if(id===23){
      line(c,7,48,66,80,66)
      for(const cx of [41,87]){
        circle(c,cx,65,19)
        circle(base,cx,65,13)
      }
    }
    fade(0,0,128,128,'#fff3d329','#2c17161e')
    p.restore()
  }
}
