// Separate tooling build. None of the film controls are present in the
// production game or its offline HTML.
import { build } from 'vite'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'

const folder=resolve(process.argv[2]||'dist/camera')
await mkdir(folder,{recursive:true})
const actions=await readFile(new URL('camera.js',import.meta.url),'utf8')
const stills=await readFile(new URL('stills.js',import.meta.url),'utf8')
const result=await build({plugins:[{
  name:'reel',enforce:'pre',transform(src,id){
    if(id.endsWith('/src/main.js'))return src+'\n'+actions+'\n'+stills
    if(id.endsWith('/src/garage.js'))return src.replace('function openRoom()', 'export function openRoom()')
  }
}],build:{write:false,assetsInlineLimit:10000000,copyPublicDir:false,minify:false},logLevel:'error'})
const get=regex=>result.output.find(asset=>regex.test(asset.fileName))
const html=get(/index\.html$/).source.replace(/<link rel="icon"[^>]+>/,'<link rel="icon" href="data:,">')
  .replace(/<script [^>]*src="\/([^"]+)"[^>]*><\/script>/,()=>'<script type="module">'+get(/\.js$/).code.replaceAll(/<\/script/gi,'<\\/script')+'</script>')
  .replace(/<link [^>]*href="\/(assets\/[^"]+.css)"[^>]*>/,()=>'<style>'+get(/\.css$/).source+'</style>')
await writeFile(resolve(folder,'camera.html'),html)
