// Loads resident() and the outfit table from ../wardrobe.mjs without running
// its export (which rewrites Residents.bytes and Cloth.png). The generator
// text is copied to a temporary module with absolute imports.
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

export async function wardrobe() {
  const src = new URL('../wardrobe.mjs', import.meta.url)
  let text = readFileSync(src, 'utf8')
  const cut = text.indexOf('atlas(swatches().image)')
  if (cut < 0) throw Error('wardrobe.mjs export call not found')
  text = text.slice(0, cut)
  text = text.replace(/from '(\.{1,2}\/[^']+)'/g, (_, rel) => `from '${new URL(rel, src).href}'`)
  text = text.replace(/from 'three'/g, `from '${import.meta.resolve('three')}'`)
  text = text.replace(/^mkdirSync\(folder.*$/m, '')
  text += '\nexport { resident, fittedResident, outfits }\n'
  const file = join(mkdtempSync(join(tmpdir(), 'nearwardrobe-')), 'wardrobe.mjs')
  writeFileSync(file, text)
  return import(pathToFileURL(file).href)
}
