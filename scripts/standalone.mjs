import { build } from 'vite'
import { readFile,writeFile } from 'node:fs/promises'

// Bundle every asset locally for a portable offline playtest, without a server.
const outDir='dist/offline'
await build({ build:{outDir,assetsInlineLimit:6000000,copyPublicDir:false},logLevel:'error' })
const read=name=>readFile(outDir+'/'+name,'utf8')
let html=await read('index.html')
const script=html.match(/<script [^>]*src="\/([^"]+)"[^>]*><\/script>/)
const css=html.match(/<link [^>]*href="\/(assets\/[^"]+.css)"[^>]*>/)
// Vite copies link icons as files even with an unlimited inline budget.
const icon=html.match(/<link [^>]*href="\/(assets\/[^"]+\.svg)"[^>]*>/)
if(icon){
  const svg=await readFile(outDir+'/'+icon[1])
  html=html.replace('/'+icon[1],'data:image/svg+xml;base64,'+svg.toString('base64'))
}
const js=(await read(script[1])).replaceAll(/<\/script/gi,'<\\/script')
const styles=await read(css[1])
const licenses=await readFile('public/THIRD_PARTY_NOTICES.txt','utf8')
html=html.replace(script[0],()=>'<script type="module">'+js+'</script>')
  .replace(css[0],()=>'<style>'+styles+'</style>')
  .replace('</body>',()=>'<pre hidden>'+licenses.replaceAll('&','&amp;').replaceAll('<','&lt;')+'</pre></body>')
const loose=html.match(/\/assets\/[A-Za-z0-9._-]+/)
if(loose)throw new Error('Unbundled asset in portable edition: '+loose[0])
await writeFile(outDir+'/Last-Exposure.html',html)
