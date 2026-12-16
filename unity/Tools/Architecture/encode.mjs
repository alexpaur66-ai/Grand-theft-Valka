export async function encode(batches) {
  const json=JSON.stringify(batches)
  const stream=new Blob([json]).stream().pipeThrough(new CompressionStream('gzip'))
  const file=await new Response(stream).blob()
  const reader=new FileReader()
  return new Promise((resolve,reject)=>{
    reader.onload=()=>resolve(reader.result.split(',')[1])
    reader.onerror=()=>reject(reader.error)
    reader.readAsDataURL(file)
  })
}
