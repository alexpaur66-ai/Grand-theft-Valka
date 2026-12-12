import { build } from 'vite'
import { readFile,writeFile } from 'node:fs/promises'

// Bundle every asset locally for a portable offline playtest, without a server.
const outDir='dist/offline'
await build({ build:{outDir,assetsInlineLimit:2000000,copyPublicDir:false},logLevel:'error' })
const read=name=>readFile(outDir+'/'+name,'utf8')
let html=await read('index.html')
const script=html.match(/<script [^>]*src="\/([^"]+)"[^>]*><\/script>/)
const css=html.match(/<link [^>]*href="\/(assets\/[^"]+.css)"[^>]*>/)
const js=(await read(script[1])).replaceAll(/<\/script/gi,'<\\/script')
const styles=await read(css[1])
const licenses=await readFile('public/THIRD_PARTY_NOTICES.txt','utf8')
html=html.replace(script[0],()=>'<script type="module">'+js+'</script>')
  .replace(css[0],()=>'<style>'+styles+'</style>')
  .replace('</body>',()=>'<pre hidden>'+licenses.replaceAll('&','&amp;').replaceAll('<','&lt;')+'</pre></body>')
await writeFile(outDir+'/Last-Exposure.html',html)
