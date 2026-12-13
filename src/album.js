import { Vector3 } from 'three'
import { clamp, distance, headingTo, wrap } from './city.js'
import { read, save } from './storage.js'

// A viewpoint may include a separate parking spot for the approach. A subject is a real
// 3D feature of the scene viewed from there, sometimes across the river.
export const views=[
  {id:'tower',name:'Clock tower',x:0,z:30,radius:34,subject:[-1,39,-109],caption:'Karmelitská'},
  {id:'studio',name:'Fotografie',x:0,z:16,radius:14,subject:[-8.13,3.8,16],caption:'Fotografie'},
  {id:'bridge',name:'Stone bridge',x:212,z:-41,radius:28,subject:[255,3.6,-112],caption:'Vltava'},
  {id:'spires',name:'Twin spires',x:212,z:39,radius:28,subject:[334,36,42],caption:'Staré Město'},
  {id:'pavilion',name:'Kampa pavilion',x:159,z:121,radius:10,subject:[159,6.1,146],caption:'Sady Na Kampě',
    approach:{x:159,z:78,name:'Kampa north gate'}}
]
export const atView=(p,v)=>!!v&&distance(p,v)<=v.radius
const point=new Vector3()
export function framing(camera,player,view){
  if(!atView(player,view))return {ready:false,tip:'Move closer to the viewpoint'}
  point.set(...view.subject)
  const h=wrap(headingTo(camera.position,point)+camera.rotation.y)
  point.project(camera)
  if(point.z>1||point.z< -1||Math.abs(point.x)>.65){
    return {ready:false,tip:h>0?'Look right':'Look left'}
  }
  if(Math.abs(point.y)>.68)return {ready:false,tip:point.y>0?'Look up':'Look down'}
  return {ready:true,tip:'In frame'}
}

// Photo mode freezes the simulation. The second lens sits on the GT roof
// so a standing player and a driver can both freely compose an image.
export function createLens(){
  let free=false,h=0,pitch=0,fov=58
  function select(on,car){
    free=on&&car.active
    h=car.heading
    pitch=.03
    fov=58
  }
  function position(camera,car){
    camera.position.set(car.x,1.78,car.z)
    camera.rotation.set(pitch,-h,0,'YXZ')
    if(camera.fov!==fov){
      camera.fov=fov
      camera.updateProjectionMatrix()
    }
  }
  return {
    select,position,get free(){return free},
    turn(dx,dy){h=wrap(h+dx);pitch=clamp(pitch-dy,-1.13,1.35)},
    zoom(amount){fov=clamp(fov+amount*.026,25,82)}
  }
}
function picture(width,height){
  const c=document.createElement('canvas')
  c.width=width;c.height=height
  return c
}
export function photoCopy(canvas,cinematic,maxWidth=Infinity){
  const ratio=Math.min(1,maxWidth/canvas.width,maxWidth/canvas.height*1.25)
  const result=picture(Math.round(canvas.width*ratio),Math.round(canvas.height*ratio))
  const p=result.getContext('2d')
  if(cinematic&&!document.body.classList.contains('film'))p.filter='contrast(1.075) saturate(1.115)'
  p.drawImage(canvas,0,0,result.width,result.height)
  return result
}
export function download(canvas,name){
  canvas.toBlob(blob=>{
    if(!blob)return
    const link=document.createElement('a')
    link.download=name+'.png'
    link.href=URL.createObjectURL(blob)
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),4000)
  },'image/png')
}
const valid=src=>typeof src==='string'&&src.startsWith('data:image/jpeg;base64,')&&src.length<800000
export class Album{
  constructor(){
    this.shots={}
    for(const v of views){
      const src=read('view.'+v.id,null)
      if(valid(src))this.shots[v.id]=src
    }
  }
  get count(){return Object.keys(this.shots).length}
  capture(view,canvas,cinematic){
    const src=photoCopy(canvas,cinematic,768).toDataURL('image/jpeg',.91)
    this.shots[view.id]=src
    return save('view.'+view.id,src)
  }
  async sheet(){
    const out=picture(1920,1064)
    const p=out.getContext('2d')
    p.fillStyle='#13222a'
    p.fillRect(0,0,1920,1064)
    p.fillStyle='#ffd05a'
    p.font='700 36px "Barlow Condensed", sans-serif'
    p.fillText('GRAND THEFT VALKA    /    PRAHA 1',64,95)
    p.fillStyle='#f8f2e7'
    p.font='700 96px "Barlow Condensed", sans-serif'
    p.fillText('MALÁ STRANA',60,201)
    p.font='600 42px Barlow, sans-serif'
    p.fillText(this.count+' of 5 views',65,295)
    for(const [i,v] of views.entries()){
      const x=42+626*((i+1)%3),y=i<2?42:550,w=582,h=395
      p.fillStyle='#24353e'
      p.fillRect(x,y,w,h)
      if(this.shots[v.id]){
        const img=new Image()
        img.src=this.shots[v.id]
        await img.decode()
        const scale=Math.min(w/img.width,h/img.height)
        const dw=scale*img.width,dh=scale*img.height
        p.drawImage(img,x+(w-dw)*.5,y+(h-dh)*.5,dw,dh)
      }else{
        p.fillStyle='#60737d'
        p.font='700 82px "Barlow Condensed", sans-serif'
        p.fillText('0'+(i+1),x+240,y+219)
      }
      p.fillStyle=this.shots[v.id]?'#ffcf57':'#a3b2b5'
      p.font='600 34px Barlow, sans-serif'
      p.fillText('0'+(i+1)+'   /   '+v.caption,x,y+h+53)
    }
    return out
  }
}
