import test from 'node:test'
import assert from 'node:assert/strict'
import { preferences,volumeSettings } from '../src/storage.js'

test('old saves keep the original mix and invalid channel gains never reach audio nodes',()=>{
  const values=volumeSettings({engineVolume:Infinity,musicVolume:'zero',ambientVolume:2,masterVolume:-2})
  assert.deepEqual(values,{masterVolume:0,engineVolume:1,musicVolume:1,ambientVolume:1})
  assert.deepEqual(volumeSettings(null),{masterVolume:1,engineVolume:1,musicVolume:1,ambientVolume:1})
})

test('the audio mix survives reload with radio and global mute preserved independently',t=>{
  const mix={engineVolume:.18,musicVolume:.7,masterVolume:.76,ambientVolume:0}
  globalThis.localStorage={getItem:()=>JSON.stringify({...mix,sound:false,radio:true})}
  t.after(()=>delete globalThis.localStorage)
  const saved=preferences()
  assert.equal(saved.sound,false)
  assert.equal(saved.radio,true)
  assert.deepEqual(volumeSettings(saved),mix)
})
