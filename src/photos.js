const jpg='data:image/jpeg;base64,'
export function isPhoto(value){
  return typeof value==='string'&&value.length<800000&&value.length>32&&value.startsWith(jpg+'/9j/')
}
export const isProgramme=v=>Array.isArray(v)&&v.length===2&&v.every(isPhoto)

// Portable saves contain only the browser's own album-size JPEGs. Inspect
// the dimensions before handing an imported file to the image decoder.
export function assertPhoto(value){
  const fail=()=>{throw new Error('One of the saved photos cannot be read.')}
  if(!isPhoto(value))fail()
  let raw
  try{raw=atob(value.slice(jpg.length))}catch{fail()}
  const word=i=>raw.charCodeAt(i)*256+raw.charCodeAt(i+1)
  if(word(0)!==0xffd8||word(raw.length-2)!==0xffd9)fail()
  for(let i=2;i<raw.length-8;){
    if(raw.charCodeAt(i)!==255)fail()
    const kind=raw.charCodeAt(i+1)
    const size=word(i+2)
    if(size<2||i+size+2>raw.length||kind===218)fail()
    if(kind===192||kind===194){
      const h=word(i+5),w=word(i+7)
      if(w>0&&w<=768&&h>0&&h<=960)return
      fail()
    }
    i+=2+size
  }
  fail()
}
