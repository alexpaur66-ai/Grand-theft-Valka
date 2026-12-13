import test from 'node:test'
import assert from 'node:assert/strict'
import { checkpoint, restoreCheckpoint, milestones, remember } from '../src/checkpoints.js'
import { Journey, circuit } from '../src/journey.js'
import { isClear } from '../src/driving.js'
import { exportSave, importSave, restoreSave, maxBytes } from '../src/save-file.js'
import { read, save, sessionOnly } from '../src/storage.js'
import { assertPhoto } from '../src/photos.js'

// Only frame metadata is needed to exercise the parser. The packaged
// keyboard test round-trips real game photographs and full image decoding.
function jpeg(w=640,h=480){
  const frame=[255,216,255,192,0,17,8,h>>8,h&255,w>>8,w&255,3,1,34,0,2,17,1,3,17,1,255,217]
  return 'data:image/jpeg;base64,'+btoa(String.fromCharCode(...frame))
}
function store(t){
  const data=new Map()
  globalThis.localStorage={
    getItem:key=>data.get(key)??null,
    setItem:(key,value)=>data.set(key,value),
    removeItem:key=>data.delete(key)
  }
  t.after(()=>{delete globalThis.localStorage})
  return data
}
function point(mode,stage,secondRoll=false){
  const slides=mode==='silver'?Array(stage==='spires'?1:2).fill(jpeg()):[]
  return {mode,stage,at:441,secondRoll,slides}
}
test('every resume location is derived from a legal stop and not from foreign coordinates',()=>{
  for(const [mode,stages] of [['story',['park','studio','pickup']],['silver',['spires','eastGate','audience']]]){
    for(const stage of stages){
      const {journey,car,foot}=restoreCheckpoint({...point(mode,stage),car:{x:1e5,z:2e5}})
      assert.ok(isClear(car,[]))
      assert.equal(journey.stage,stage)
      assert.equal(journey.foot,!!foot)
      assert.equal(journey.finished,false)
      assert.equal(journey.mission.elapsed,0)
      assert.ok(journey.goal)
      if(stage==='pickup')assert.ok(journey.inRange(foot))
    }
  }
  assert.ok(isClear(restoreCheckpoint(point('story','studio',true)).car,[]))
  assert.equal(checkpoint('story',point('story','park',true)),null)
  assert.equal(restoreCheckpoint({...point('silver','audience'),slides:[]}),null)
  assert.equal(restoreCheckpoint(point('silver','screened')),null)
  assert.equal(restoreCheckpoint(point('duel','race')),null)
})

test('timed attempts, side activities and a second story preserve separate checkpoints',t=>{
  store(t)
  const journey=new Journey('story')
  const stop=()=>({...journey.goal,speed:0,active:true})
  assert.equal(remember(journey),true)
  assert.deepEqual(milestones(),[])
  for(const stage of ['park','studio','pickup']){
    assert.ok(journey.collect(stop()))
    remember(journey)
    assert.equal(milestones()[0].stage,stage)
  }
  assert.ok(journey.handoff(stop()))
  journey.tick(32,{})
  remember(journey)
  remember(new Journey('free'))
  remember(new Journey('run'))
  assert.equal(milestones()[0].stage,'pickup')
  assert.ok(milestones()[0].secondRoll)
  const sequel=new Journey('silver')
  assert.ok(sequel.mountSlide({...sequel.goal,speed:0,active:true},'bridge',jpeg()))
  remember(sequel)
  assert.equal(milestones().length,2)
  assert.ok(journey.retry())
  assert.ok(journey.handoff(stop()))
  assert.ok(journey.handoff(stop()))
  remember(journey)
  assert.equal(milestones().length,1)
  assert.equal(milestones()[0].stage,'spires')
})

test('a portable profile transfers shots, both missions, mixes, finishes and a time trial without copying unrelated keys',t=>{
  const db=store(t)
  const lap=new Journey('trial')
  for(const gate of circuit)lap.tick(6,{...gate,heading:Math.PI},true)
  const best={time:lap.elapsed,splits:lap.splits,trace:lap.trace}
  save('circuit',best)
  save('duel',true)
  save('duelBest',59.7)
  save('kampa',true)
  save('fastest',17.3)
  save('exhibit',3)
  save('view.tower',jpeg())
  save('programme',[jpeg(),jpeg()])
  save('settings',{paint:6,radio:true,musicVolume:.64,masterVolume:.52})
  for(const mode of ['story','silver'])save('progress.'+mode,point(mode,mode==='story'?'pickup':'spires'))
  db.set('other.game','private')
  db.set('gtv.unrelated','private')
  const file=exportSave()
  assert.equal(file.includes('private'),false)
  save('view.studio',jpeg())
  save('exhibit',1)
  assert.ok(restoreSave(importSave(file).state))
  assert.equal(read('view.studio',null),null)
  assert.deepEqual(read('circuit'),best)
  assert.equal(read('settings').musicVolume,.64)
  assert.equal(read('duelBest'),59.7)
  assert.equal(read('view.tower'),jpeg())
  assert.equal(milestones().length,2)
  assert.equal(db.get('other.game'),'private')
  assert.equal(db.get('gtv.unrelated'),'private')
})
test('damaged saves, foreign files, invalid traces and oversized images are rejected before any write',t=>{
  const db=store(t)
  assert.throws(()=>importSave('bad JSON'))
  assert.throws(()=>importSave('0'.repeat(maxBytes+1)))
  assert.throws(()=>importSave('{"version":2}'))
  const file=JSON.parse(exportSave())
  file.state['view.bridge']='https://invalid.example/'
  assert.throws(()=>importSave(JSON.stringify(file)))
  delete file.state['view.bridge']
  file.state.constructor={}
  assert.throws(()=>importSave(JSON.stringify(file)))
  delete file.state.constructor
  file.state.circuit={time:15,splits:[1,2,3,4,5,6,7,8,9,15],trace:[[20,-124033,90,2]]}
  assert.throws(()=>importSave(JSON.stringify(file)))
  for(const item of [jpeg(768,961),jpeg(800,300),jpeg(0,0),jpeg().slice(0,-4)])assert.throws(()=>assertPhoto(item))
  assertPhoto(jpeg(768,960))
  assert.equal(db.size,0)
})
test('when storage is denied or full a player can still export, restore and continue',t=>{
  const db=store(t)
  save('exhibit',1)
  const file=JSON.parse(exportSave())
  file.state.exhibit=3
  file.state['view.bridge']=jpeg()
  const state=importSave(JSON.stringify(file)).state
  const fn=localStorage.setItem
  localStorage.setItem=(key,value)=>{
    if(key==='gtv.view.bridge')throw new Error('no room')
    fn(key,value)
  }
  assert.equal(restoreSave(state),false)
  assert.equal(db.get('gtv.exhibit'),'1')
  assert.equal(read('exhibit'),3)
  assert.equal(sessionOnly(),true)
  assert.equal(save('duel',true),false)
  const again=importSave(exportSave())
  assert.equal(again.state.duel,true)
  localStorage.setItem=fn
  assert.equal(restoreSave(again.state),true)
  assert.equal(sessionOnly(),false)
  assert.equal(db.get('gtv.exhibit'),'3')
})
