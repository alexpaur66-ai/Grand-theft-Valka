import { views } from './landmarks.js'
import { assertPhoto } from './photos.js'

const display='"Barlow Condensed", sans-serif'
const inks=['#cf482b','#da7a22','#186562','#315572','#b35236']

// Use the complete negative, even for portraits and ultrawide screenshots.
export function fit(width,height,x,y,w,h){
  const k=Math.min(w/width,h/height)
  const dw=width*k,dh=height*k
  return [x+(w-dw)/2,y+(h-dh)/2,dw,dh]
}
export async function expose(src){
  assertPhoto(src)
  const photo=new Image()
  photo.src=src
  await photo.decode()
  return photo
}

function label(p,ink,size,title,x,y,weight=700,anchor='left'){
  p.fillStyle=ink
  p.textAlign=anchor
  p.font=weight+' '+size+'px '+display
  p.fillText(title,x,y)
}
function band(p,x,y,w,h){
  p.save()
  p.translate(x,y)
  p.transform(1,0,-.23,1,0,0)
  for(const [j,color] of ['#e34b2a','#f97c25','#ffbc33'].entries()){
    p.fillStyle=color;p.fillRect(j*w*.35,0,w*.29,h)
  }
  p.restore()
}

// The 2×3 atlas never leaves the original display material. Repainting
// a mount adds no draw calls and keeps the real glass and brass hangers.
export function hang(p,photo,i){
  const {caption}=views[i]
  p.save()
  p.translate(i%3*400+22,Math.floor(i/3)*508+22)
  p.fillStyle='#19262a'
  p.fillRect(0,0,356,408)
  p.strokeStyle='#efd3a4';p.lineWidth=2
  p.strokeRect(7,7,342,394)
  band(p,22,20,48,17)
  label(p,'#edd5a8',21,'P R A H A    /    1 9 7 4',336,36,600,'right')
  const [x,y,w,h]=fit(photo.width,photo.height,16,50,324,287)
  p.fillStyle='#f4e7cc';p.fillRect(x-3,y-3,w+6,h+6)
  p.drawImage(photo,x,y,w,h)
  label(p,'#ffcf73',39,caption.toUpperCase(),178,382,700,'center')
  p.restore()
}

export function postcard(canvas,photo,i){
  const view=views[i]
  const portrait=photo.height>photo.width
  const w=canvas.width=portrait?1000:1500
  const h=canvas.height=portrait?1500:1000
  const p=canvas.getContext('2d')
  p.fillStyle='#f5e9d0';p.fillRect(0,0,w,h)
  const [x,y,dw,dh]=fit(photo.width,photo.height,35,35,w-70,h-217)
  p.fillStyle='#18272c';p.fillRect(35,35,w-70,h-217)
  p.drawImage(photo,x,y,dw,dh)
  p.fillStyle=inks[i];p.fillRect(35,h-174,w-70,6)
  p.fillStyle='#18272c';p.fillRect(35,h-162,w-70,2)
  const size=portrait?62:79
  label(p,'#19272b',size,view.caption.toUpperCase(),34,h-77)
  label(p,inks[i],26,'P R A H A    1     /     M A L Á    S T R A N A',38,h-34)
  band(p,w-177,h-138,61,21)
  label(p,'#19272b',26,'0'+(i+1)+' / 05',w-38,h-117,600,'right')
  label(p,inks[i],50,'PRAGUE DRIVE',w-35,h-66,700,'right')
  label(p,'#19272b',22,'G R A N D    T H E F T    V A L K A',w-38,h-33,600,'right')
  return canvas
}

export async function contactSheet(shots){
  const out=document.createElement('canvas')
  out.width=1920
  out.height=1064
  const p=out.getContext('2d')
  p.fillStyle='#efe3c8'
  p.fillRect(0,0,1920,1064)
  p.fillStyle='#17262a'
  p.fillRect(34,34,584,480)
  band(p,74,80,78,28)
  label(p,'#f9e5bb',27,'G R A N D    T H E F T    V A L K A',170,104)
  label(p,'#f5e9d0',95,'MALÁ STRANA',65,234)
  label(p,'#f8ab4b',72,'PRAHA   /   1974',68,317)
  p.fillStyle='#ddb472';p.fillRect(71,364,508,2)
  label(p,'#f8e7c8',31,'PRAGUE DRIVE',71,454)
  label(p,'#f8e7c8',31,Object.keys(shots).length+' / 5',579,454,700,'right')
  await Promise.all(views.map(async(view,i)=>{
    const x=34+634*((i+1)%3),y=i<2?34:550,w=584,h=402
    const photo=shots[view.id]?await expose(shots[view.id]).catch(()=>null):null
    p.fillStyle=photo?'#18272c':'#e1d6be'
    p.fillRect(x,y,w,h)
    if(photo)p.drawImage(photo,...fit(photo.width,photo.height,x,y,w,h))
    else{
      p.strokeStyle='#ab9e85'
      p.lineWidth=2
      p.strokeRect(x+10,y+10,w-20,h-20)
      label(p,'#aa9e85',102,'0'+(i+1),x+w/2,y+233,700,'center')
    }
    const ink=photo?inks[i]:'#82786a'
    p.fillStyle=ink;p.fillRect(x,y+h+8,w,4)
    label(p,ink,36,'0'+(i+1),x,y+h+57)
    label(p,'#232d2e',35,view.caption.toUpperCase(),x+62,y+h+57)
    label(p,'#5e554b',24,'V • 74',x+w,y+h+54,600,'right')
  }))
  return out
}

// A single picture sheet supplies all six prints. Keep the borders, captions
// and paper shadows of the original procedurally drawn mounts.
export function createExhibit(map,stock,decode=expose){
  const ctx=map.image.getContext('2d')
  let revision=0
  return async shots=>{
    const job=++revision
    const loading=views.map(({id})=>shots[id]?decode(shots[id]).catch(()=>null):null)
    const [image,...photos]=await Promise.all([stock,...loading])
    if(job!==revision)return
    for(let i=0;i<6;i++){
      if(photos[i])hang(ctx,photos[i],i)
      else if(image){
        const u=i%3,v=Math.floor(i/3)
        const w=image.width/3,h=image.height/2
        ctx.drawImage(image,u*w+30,v*h+4,w-60,h-8,u*400+22,v*508+22,356,408)
      }
    }
    map.needsUpdate=true
  }
}
