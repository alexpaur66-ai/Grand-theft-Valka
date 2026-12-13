import { assertPhoto } from './photos.js'

// This set is intentionally outside the progress schema. Only thumbnails
// generated on this device are accepted. Never use an arbitrary stored URL.
export const people=['You','Your wife','Valka']
const names=['driver','partner','valka']
export const portraitKey=id=>'gtv.portrait.'+names[id]
export const pictureSize=320
const limit=20*1024*1024
export function localThumb(text){
  if(typeof text!=='string'||text.length>=280000)return false
  try{assertPhoto(text);return true}catch{return false}
}
export function photoType(bytes){
  const match=(start,...values)=>values.every((v,i)=>bytes[i+start]===v)
  if(match(0,255,216,255))return 'image/jpeg'
  if(match(0,137,80,78,71,13,10,26,10))return 'image/png'
  if(match(0,82,73,70,70)&&match(8,87,69,66,80))return 'image/webp'
  return null
}
export async function readPicture(file){
  if(!file.size||file.size>limit)throw Error('Choose a picture up to 20 MB.')
  const type=photoType(new Uint8Array(await file.slice(0,12).arrayBuffer()))
  if(!type)throw Error('Choose a JPEG, PNG or WebP picture.')
  let picture
  try{
    picture=await createImageBitmap(file.slice(0,file.size,type),{imageOrientation:'from-image'})
  }catch{
    throw Error('This picture could not be opened. Try a JPEG, PNG or WebP.')
  }
  if(picture.width*picture.height>55000000){
    picture.close()
    throw Error('Choose a picture smaller than 55 megapixels.')
  }
  return picture
}
const clamp=(a,min,max)=>Math.max(min,Math.min(a,max))
export function cropSquare(image,x=.5,y=.5,zoom=1){
  const {width,height}=image
  const size=Math.min(width,height)/clamp(zoom,1,4)
  const left=clamp(x*width-size/2,0,width-size)
  const top=clamp(y*height-size/2,0,height-size)
  return {left,top,size,x:(left+size/2)/width,y:(top+size/2)/height}
}
